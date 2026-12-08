"""Paste a user-selected transcript into an open ChatGPT desktop composer.

Optionally submits the selected text when the user enables auto-send.
If the target or inserted text cannot be verified, leave the clipboard
available for manual paste.
"""


def paste_into_chatgpt(text, owner_hwnd, auto_send=False):
    # Lazy imports: a missing automation dependency must not prevent
    # Listener from starting or transcribing audio.
    import psutil
    import win32gui
    import win32process
    import win32clipboard
    import win32api
    import win32con
    from time import monotonic, sleep
    from pywinauto import Desktop

    # Publish actual Unicode text to the Windows clipboard rather than
    # relying on Qt's potentially delayed OLE clipboard rendering.
    deadline = monotonic() + 1.0
    while True:
        try:
            win32clipboard.OpenClipboard(owner_hwnd)
            break
        except Exception as e:
            if monotonic() >= deadline:
                raise RuntimeError("Буфер обмена Windows занят.") from e
            sleep(0.05)

    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
        if win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT) != text:
            raise RuntimeError("Не удалось проверить текст в буфере обмена.")
    finally:
        win32clipboard.CloseClipboard()

    handles = []

    def find_window(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd)
        if "chatgpt" not in title.lower():
            return True
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = psutil.Process(pid).name().lower()
        except (psutil.Error, OSError):
            return True
        if process_name in ("chatgpt.exe", "chatgpt classic.exe"):
            handles.append(hwnd)
        return True

    win32gui.EnumWindows(find_window, None)

    if not handles:
        raise RuntimeError("Откройте приложение ChatGPT для Windows.")
    if len(handles) != 1:
        raise RuntimeError("Оставьте открытым одно окно ChatGPT.")

    hwnd = handles[0]
    window = Desktop(backend="uia").window(handle=hwnd).wrapper_object()

    if win32gui.IsIconic(hwnd):
        window.restore()
    window.set_focus()

    names = {
        "ask chatgpt",
        "ask anything",
        "message chatgpt",
        "спросите chatgpt",
        "спросите что угодно",
        "запитайте chatgpt",
        "запитайте будь-що",
    }
    exact = []
    named = []

    for control in window.descendants():
        info = control.element_info
        if info.control_type not in ("Edit", "Document"):
            continue
        automation_id = (info.automation_id or "").strip().lower()
        name = (info.name or "").strip().lower()
        if automation_id != "prompt-textarea" and not (
            info.control_type == "Edit" and name in names
        ):
            continue
        if not control.is_visible() or not control.is_enabled():
            continue
        if automation_id == "prompt-textarea":
            exact.append(control)
        else:
            named.append(control)

    candidates = exact or named
    if len(candidates) != 1:
        raise RuntimeError(
            "Не удалось однозначно найти поле ввода ChatGPT."
        )

    field = candidates[0]

    # A WebView composer may expose a parent element while its editable
    # child actually owns keyboard focus. Allow either, not unrelated controls.
    from pywinauto.uia_defines import IUIA

    uia = IUIA().iuia
    target = field.element_info.element

    def composer_has_focus():
        if win32gui.GetForegroundWindow() != hwnd:
            return False
        try:
            if target.CurrentHasKeyboardFocus:
                return True
            focused = uia.GetFocusedElement()
            walker = uia.RawViewWalker
            for _ in range(64):
                if not focused:
                    return False
                if uia.CompareElements(focused, target):
                    return True
                focused = walker.GetParentElement(focused)
        except Exception:
            return False
        return False

    def wait_for_focus(timeout):
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            if composer_has_focus():
                return True
            sleep(0.05)
        return composer_has_focus()

    try:
        field.set_focus()
    except Exception:
        # Some WebView elements do not implement UIA SetFocus reliably.
        pass

    if not wait_for_focus(0.5):
        if win32gui.GetForegroundWindow() != hwnd:
            raise RuntimeError("Не удалось активировать окно ChatGPT.")
        # A real click gives the embedded editor time to receive focus.
        field.click_input()
        if not wait_for_focus(1.5):
            raise RuntimeError(
                "Не удалось активировать поле ввода ChatGPT после клика. "
                "Щёлкните по полю ввода и вставьте текст вручную."
            )

    # Use a real click even if UIA SetFocus reported success: WebView
    # editors can require pointer activation to accept clipboard input.
    if win32gui.GetForegroundWindow() != hwnd:
        raise RuntimeError("Фокус окна ChatGPT потерян.")
    field.click_input()
    if not wait_for_focus(1.5):
        raise RuntimeError("Не удалось активировать редактор ChatGPT.")

    # Do not inject keys while the user is holding a modifier.
    deadline = monotonic() + 1.0
    modifiers = (win32con.VK_CONTROL, win32con.VK_SHIFT, win32con.VK_MENU,
                 win32con.VK_LWIN, win32con.VK_RWIN)
    while any(win32api.GetAsyncKeyState(key) & 0x8000 for key in modifiers):
        if monotonic() >= deadline:
            raise RuntimeError("Отпустите клавиши Ctrl, Shift, Alt или Win.")
        sleep(0.05)

    if not composer_has_focus():
        raise RuntimeError("Фокус поля ввода ChatGPT потерян.")

    # Send virtual-key Ctrl+V instead of a Unicode packet for the letter V.
    # Only send Enter if explicitly enabled and the inserted text is verified.
    win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
    try:
        win32api.keybd_event(0x56, 0, 0, 0)
        win32api.keybd_event(0x56, 0, win32con.KEYEVENTF_KEYUP, 0)
    finally:
        win32api.keybd_event(
            win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0
        )


    if not auto_send:
        return

    def normalize(value):
        return str(value).replace("\r\n", "\n").replace("\r", "\n").strip()

    def composer_matches_text():
        # WebView versions expose the composer via ValuePattern,
        # TextPattern, or a nested editable element.
        elements = [field]
        try:
            elements.extend(
                child for child in field.descendants()
                if child.element_info.control_type in ("Edit", "Document")
            )
        except Exception:
            pass

        for element in elements:
            try:
                if normalize(element.iface_value.CurrentValue) == normalize(text):
                    return True
            except Exception:
                pass
            try:
                value = element.iface_text.DocumentRange.GetText(-1)
                if normalize(value) == normalize(text):
                    return True
            except Exception:
                pass
        return False

    # Wait for asynchronous paste and verify the whole draft before sending.
    # This avoids submitting an unrelated or pre-existing draft.
    deadline = monotonic() + 2.0
    while monotonic() < deadline:
        if not composer_has_focus():
            raise RuntimeError("Фокус ChatGPT потерян. Автоотправка отменена.")
        if composer_matches_text():
            break
        sleep(0.1)
    else:
        raise RuntimeError(
            "Не удалось подтвердить текст в поле ChatGPT. "
            "Автоотправка отменена; проверьте поле и отправьте вручную."
        )

    if not composer_has_focus() or any(
        win32api.GetAsyncKeyState(key) & 0x8000 for key in modifiers
    ):
        raise RuntimeError("Автоотправка отменена: фокус или клавиши изменились.")

    win32api.keybd_event(win32con.VK_RETURN, 0, 0, 0)
    win32api.keybd_event(win32con.VK_RETURN, 0, win32con.KEYEVENTF_KEYUP, 0)

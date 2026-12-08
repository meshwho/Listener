"""Paste a user-selected transcript into an open ChatGPT desktop composer.

Never submits the message. If the target cannot be verified, leave the
clipboard available for manual paste.
"""


def paste_into_chatgpt():
    # Lazy imports: a missing automation dependency must not prevent
    # Listener from starting or transcribing audio.
    import psutil
    import win32gui
    import win32process
    from pywinauto import Desktop
    from pywinauto.keyboard import send_keys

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
    from time import monotonic, sleep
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

    # Check again immediately before pasting; never submit automatically.
    if not composer_has_focus():
        raise RuntimeError("Фокус поля ввода ChatGPT потерян.")
    send_keys("^v")

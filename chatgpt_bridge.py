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
    field.set_focus()

    # Do not paste into an arbitrary focused application or control.
    if win32gui.GetForegroundWindow() != hwnd:
        raise RuntimeError("Не удалось активировать окно ChatGPT.")
    if not field.element_info.element.CurrentHasKeyboardFocus:
        raise RuntimeError("Не удалось активировать поле ввода ChatGPT.")

    # The user reviews the draft and presses Enter manually.
    send_keys("^v")

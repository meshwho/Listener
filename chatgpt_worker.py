"""Dedicated Qt worker thread for serialized Windows ChatGPT automation."""
import ctypes
from queue import Queue

from PySide6.QtCore import QThread, Signal

from chatgpt_bridge import paste_into_chatgpt


class ChatGPTWorker(QThread):
    completed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._jobs = Queue()

    def submit(self, text, owner_hwnd, auto_send):
        # Called only by the GUI, which permits one outstanding job.
        self._jobs.put((text, owner_hwnd, auto_send))

    def shutdown(self):
        # Called once by the GUI on close. The active job is allowed to finish.
        self._jobs.put(None)

    def run(self):
        ole32 = None
        initialized = False
        try:
            while True:
                job = self._jobs.get()
                if job is None:
                    break
                try:
                    if not initialized:
                        # Initialize COM on this thread before importing
                        # pywinauto. Keep all UIA objects on this same thread
                        # across requests (including its cached UIA singleton).
                        ole32 = ctypes.OleDLL("ole32")
                        ole32.CoInitializeEx.argtypes = (
                            ctypes.c_void_p, ctypes.c_ulong
                        )
                        ole32.CoInitializeEx.restype = ctypes.HRESULT
                        ole32.CoUninitialize.argtypes = ()
                        ole32.CoUninitialize.restype = None
                        ole32.CoInitializeEx(None, 0)  # COINIT_MULTITHREADED
                        initialized = True
                    text, owner_hwnd, auto_send = job
                    paste_into_chatgpt(text, owner_hwnd, auto_send=auto_send)
                except Exception as exc:
                    self.completed.emit(str(exc) or type(exc).__name__)
                else:
                    self.completed.emit("")
        finally:
            if initialized:
                ole32.CoUninitialize()

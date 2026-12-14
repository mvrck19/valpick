"""
Lightweight Windows global hotkey listener using Win32 RegisterHotKey.
Zero third-party dependencies, zero game hooks — standard OS hotkey API.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import threading
from typing import Callable, Optional

MOD_ALT = 0x0001
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
VK_V = 0x56  # 'V' key -> Alt+V


class GlobalHotkeyListener:
    """Listens for Alt+V globally on Windows and invokes `callback`."""

    def __init__(self, callback: Callable[[], None], hotkey_id: int = 1):
        self._callback = callback
        self._hotkey_id = hotkey_id
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._running = False
        self.registered = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            self._thread_id = kernel32.GetCurrentThreadId()

            ok = user32.RegisterHotKey(None, self._hotkey_id, MOD_ALT | MOD_NOREPEAT, VK_V)
            self.registered = bool(ok)
            if not ok:
                return

            msg = wintypes.MSG()
            while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == self._hotkey_id:
                    try:
                        self._callback()
                    except Exception:
                        pass
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            self.registered = False
        finally:
            try:
                ctypes.windll.user32.UnregisterHotKey(None, self._hotkey_id)
            except Exception:
                pass

    def stop(self) -> None:
        self._running = False
        if self._thread_id is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass

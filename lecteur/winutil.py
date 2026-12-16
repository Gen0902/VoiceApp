"""Petits utilitaires propres à Windows (sans effet ailleurs)."""

import ctypes
import logging
import os
import subprocess
import sys

log = logging.getLogger("lecteur.win")

IS_WINDOWS = sys.platform == "win32"

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008


def make_non_activating(hwnd: int) -> None:
    """La fenêtre reçoit les clics sans prendre le focus : la sélection reste active ailleurs."""
    if not IS_WINDOWS:
        return
    user32 = ctypes.windll.user32
    get = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
    set_ = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
    get.restype = ctypes.c_ssize_t
    get.argtypes = [ctypes.c_void_p, ctypes.c_int]
    set_.restype = ctypes.c_ssize_t
    set_.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    style = get(hwnd, GWL_EXSTYLE)
    set_(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST)


# ------------------------------------------------------------------ démarrage avec Windows

def _startup_link() -> str:
    return os.path.join(os.environ.get("APPDATA", ""),
                        r"Microsoft\Windows\Start Menu\Programs\Startup", "Lecteur vocal.lnk")


def startup_enabled() -> bool:
    return IS_WINDOWS and os.path.exists(_startup_link())


def _ps(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def set_startup(enabled: bool) -> bool:
    if not IS_WINDOWS:
        return False
    link = _startup_link()
    if not enabled:
        try:
            os.remove(link)
        except FileNotFoundError:
            pass
        return True
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = (
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_ps(link)});"
        f"$s.TargetPath={_ps(pythonw)};"
        f"$s.Arguments='-m lecteur --background';"
        f"$s.WorkingDirectory={_ps(root)};"
        f"$s.Save()"
    )
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", script], timeout=20,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
    except Exception:
        log.exception("Raccourci de démarrage")
    return os.path.exists(link)

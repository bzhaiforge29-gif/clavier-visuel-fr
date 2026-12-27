"""Intégration Windows : fenêtre non activable (WS_EX_NOACTIVATE), AppUserModelID."""

from __future__ import annotations

import sys


def is_windows() -> bool:
    return sys.platform == "win32"


def apply_no_activate(hwnd: int) -> bool:
    """Ajoute WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW à une fenêtre Win32.

    Complète ``Qt.WindowDoesNotAcceptFocus`` : même un clic sur le clavier ne
    peut pas activer la fenêtre, donc l'application cible garde le focus.
    """
    if not is_windows() or not hwnd:
        return False
    try:
        import ctypes

        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        WS_EX_TOPMOST = 0x00000008
        user32 = ctypes.windll.user32
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            get_long = user32.GetWindowLongPtrW
            set_long = user32.SetWindowLongPtrW
            get_long.restype = ctypes.c_longlong
            get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
            set_long.restype = ctypes.c_longlong
            set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong]
        else:
            get_long = user32.GetWindowLongW
            set_long = user32.SetWindowLongW
            get_long.restype = ctypes.c_long
            get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
            set_long.restype = ctypes.c_long
            set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        style = get_long(ctypes.c_void_p(hwnd), GWL_EXSTYLE)
        set_long(ctypes.c_void_p(hwnd), GWL_EXSTYLE,
                 style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST)
        return True
    except Exception:
        return False


def set_app_user_model_id(app_id: str) -> bool:
    """Identifiant applicatif Windows (icône/regroupement corrects dans la barre)."""
    if not is_windows():
        return False
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(app_id))
        return True
    except Exception:
        return False

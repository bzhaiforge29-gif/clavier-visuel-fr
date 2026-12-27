"""Codes de touches virtuelles Windows (VK_*) et aides associées."""

from __future__ import annotations

import sys

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12          # Alt
VK_CAPITAL = 0x14
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_INSERT = 0x2D
VK_DELETE = 0x2E
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_APPS = 0x5D
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5

# Touches étendues (drapeau KEYEVENTF_EXTENDEDKEY)
EXTENDED_VKS = frozenset({VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN, VK_INSERT, VK_DELETE,
                          VK_HOME, VK_END, VK_PRIOR, VK_NEXT, VK_LWIN, VK_RWIN, VK_APPS})

VK_NAMES = {v: k for k, v in list(globals().items()) if k.startswith("VK_") and isinstance(v, int)}

VK_A = 0x41
VK_V = 0x56


def is_extended(vk: int) -> bool:
    return vk in EXTENDED_VKS


def scan_code(vk: int) -> int:
    """Code de scan matériel d'une touche (0 hors Windows)."""
    if sys.platform != "win32":
        return 0
    try:
        import ctypes

        return int(ctypes.windll.user32.MapVirtualKeyW(vk, 0)) & 0xFF
    except Exception:
        return 0

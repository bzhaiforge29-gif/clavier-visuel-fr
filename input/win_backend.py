"""Backend d'injection Windows : SendInput (ctypes) avec repli keybd_event."""

from __future__ import annotations

import ctypes
import sys
from typing import Iterable

from input import vk as V
from input.injector import InjectionError

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

ULONG_PTR = ctypes.c_size_t
if sys.platform == "win32":
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


def is_windows() -> bool:
    return sys.platform == "win32"


class WinSendInputBackend:
    """Envoie les frappes via ``user32.SendInput`` (repli ``keybd_event``)."""

    def __init__(self) -> None:
        if not is_windows():
            raise RuntimeError("WinSendInputBackend n'est disponible que sous Windows")
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]
        self._user32.SendInput.restype = ctypes.c_uint
        self._user32.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_uint, ULONG_PTR]
        self._user32.keybd_event.restype = None
        self._user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
        self._user32.MapVirtualKeyW.restype = ctypes.c_uint

    # --- primitives -----------------------------------------------------
    def _key_input(self, vk: int, scan: int, flags: int) -> "INPUT":
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        inp.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        return inp

    def _scan(self, vk: int) -> int:
        if vk == 0:
            return 0
        return int(self._user32.MapVirtualKeyW(vk, 0)) & 0xFF

    def _send(self, inputs: list["INPUT"]) -> bool:
        n = len(inputs)
        if n == 0:
            return True
        arr = (INPUT * n)(*inputs)
        sent = self._user32.SendInput(n, arr, ctypes.sizeof(INPUT))
        return int(sent) == n

    def key_down(self, vk: int, extended: bool = False) -> None:
        flags = KEYEVENTF_EXTENDEDKEY if extended else 0
        if self._send([self._key_input(vk, self._scan(vk), flags)]):
            return
        # Repli : keybd_event (ignoré si l'application cible est élevée)
        self._user32.keybd_event(vk, self._scan(vk), flags, 0)

    def key_up(self, vk: int, extended: bool = False) -> None:
        flags = (KEYEVENTF_EXTENDEDKEY if extended else 0) | KEYEVENTF_KEYUP
        if self._send([self._key_input(vk, self._scan(vk), flags)]):
            return
        self._user32.keybd_event(vk, self._scan(vk), flags, 0)

    def type_unicode(self, text: str) -> None:
        """Envoie le texte en Unicode (UTF-16, paires de substitution gérées)."""
        if not text:
            return
        data = text.encode("utf-16-le")
        inputs: list[INPUT] = []
        for i in range(0, len(data), 2):
            unit = int.from_bytes(data[i:i + 2], "little")
            inputs.append(self._key_input(0, unit, KEYEVENTF_UNICODE))
            inputs.append(self._key_input(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
        # SendInput accepte un lot ; on découpe pour rester sous les limites système
        chunk = 64
        for start in range(0, len(inputs), chunk):
            batch = inputs[start:start + chunk]
            if not self._send(batch):
                raise InjectionError(
                    "SendInput a échoué pour la saisie Unicode (application cible élevée ?)"
                )


def send_input_struct_size() -> int:
    """Taille de la structure INPUT (40 octets sur x64, 28 sur x86)."""
    return ctypes.sizeof(INPUT) if is_windows() else 0

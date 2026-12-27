"""Point d'injection unique : toute frappe vers l'application cible passe ici.

Architecture
------------
``InjectionBackend`` est la couche bas niveau (SendInput sous Windows, un
backend d'enregistrement pour les tests). ``KeyInjector`` expose l'API
publique utilisée par le clavier, le presse-papiers et la dictée :

    press_key(vk, extended=False)
    press_combo(modifiers, vk, extended=False)
    type_text(text)
    press_backspace(n=1)
    copy() / cut() / paste() / select_all() / undo()

Aucun autre module ne doit appeler SendInput directement : c'est ce qui
garantit l'absence de double injection.
"""

from __future__ import annotations

import threading
import time
from typing import Iterable, Protocol, Sequence

from input import vk as V


class InjectionError(RuntimeError):
    """Échec de l'envoi d'une frappe au système."""


class InjectionBackend(Protocol):
    """Contrat bas niveau de la couche d'injection."""

    def key_down(self, vk: int, extended: bool = False) -> None: ...

    def key_up(self, vk: int, extended: bool = False) -> None: ...

    def type_unicode(self, text: str) -> None: ...


class RecordingBackend:
    """Backend de test/diagnostic : enregistre les événements sans effet réel."""

    def __init__(self, record_threads: bool = True) -> None:
        self.events: list[tuple] = []
        self._record_threads = record_threads
        self._lock = threading.Lock()

    def _thread(self) -> int | None:
        return threading.get_ident() if self._record_threads else None

    def key_down(self, vk: int, extended: bool = False) -> None:
        with self._lock:
            self.events.append(("down", vk, extended, self._thread()))

    def key_up(self, vk: int, extended: bool = False) -> None:
        with self._lock:
            self.events.append(("up", vk, extended, self._thread()))

    def type_unicode(self, text: str) -> None:
        with self._lock:
            self.events.append(("text", text, self._thread()))

    # --- aides de test -------------------------------------------------
    def reset(self) -> None:
        with self._lock:
            self.events.clear()

    def typed_text(self) -> str:
        """Texte assemblé à partir des frappes enregistrées (hors touches spéciales)."""
        out: list[str] = []
        for ev in self.events:
            if ev[0] == "text":
                out.append(ev[1])
            elif ev[0] == "down":
                vk = ev[1]
                if vk == V.VK_RETURN:
                    out.append("\n")
                elif vk == V.VK_TAB:
                    out.append("\t")
        return "".join(out)

    def count(self, kind: str | None = None) -> int:
        if kind is None:
            return len(self.events)
        return sum(1 for ev in self.events if ev[0] == kind)

    def key_downs(self, vk: int) -> int:
        return sum(1 for ev in self.events if ev[0] == "down" and ev[1] == vk)


class NullBackend:
    """Backend silencieux (démonstration hors Windows)."""

    def key_down(self, vk: int, extended: bool = False) -> None:  # noqa: D401
        return None

    def key_up(self, vk: int, extended: bool = False) -> None:
        return None

    def type_unicode(self, text: str) -> None:
        return None


class KeyInjector:
    """Façade unique d'injection clavier (thread-safe, réentrante)."""

    def __init__(self, backend: InjectionBackend, retry_delay: float = 0.0) -> None:
        self._backend = backend
        self._retry_delay = retry_delay
        self._lock = threading.RLock()
        self._injections = 0

    # --- introspection ---------------------------------------------------
    @property
    def backend(self) -> InjectionBackend:
        return self._backend

    @property
    def injection_count(self) -> int:
        """Nombre d'appels d'injection effectués (compteur de diagnostic)."""
        return self._injections

    def set_backend(self, backend: InjectionBackend) -> None:
        with self._lock:
            self._backend = backend

    # --- primitives --------------------------------------------------------
    def press_key(self, vk: int, extended: bool | None = None) -> None:
        ext = V.is_extended(vk) if extended is None else extended
        with self._lock:
            self._send_key(vk, ext, down=True)
            self._send_key(vk, ext, down=False)
            self._injections += 1

    def press_combo(self, modifiers: Iterable[int], vk: int, extended: bool | None = None) -> None:
        mods = list(modifiers)
        ext = V.is_extended(vk) if extended is None else extended
        with self._lock:
            for mod in mods:
                self._send_key(mod, V.is_extended(mod), down=True)
            try:
                self._send_key(vk, ext, down=True)
                self._send_key(vk, ext, down=False)
            finally:
                for mod in reversed(mods):
                    self._send_key(mod, V.is_extended(mod), down=False)
            self._injections += 1

    def type_text(self, text: str) -> None:
        """Tape un texte Unicode (accents, symboles) dans l'application active."""
        if not text:
            return
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        with self._lock:
            buffer: list[str] = []

            def flush() -> None:
                if buffer:
                    chunk = "".join(buffer)
                    buffer.clear()
                    self._send_unicode(chunk)

            for ch in text:
                if ch == "\n":
                    flush()
                    self._send_key(V.VK_RETURN, False, down=True)
                    self._send_key(V.VK_RETURN, False, down=False)
                elif ch == "\t":
                    flush()
                    self._send_key(V.VK_TAB, False, down=True)
                    self._send_key(V.VK_TAB, False, down=False)
                else:
                    buffer.append(ch)
            flush()
            self._injections += 1

    # --- raccourcis usuels ---------------------------------------------------
    def press_backspace(self, count: int = 1) -> None:
        with self._lock:
            for _ in range(max(0, count)):
                self._send_key(V.VK_BACK, False, down=True)
                self._send_key(V.VK_BACK, False, down=False)
            if count > 0:
                self._injections += 1

    def copy(self) -> None:
        self.press_combo([V.VK_CONTROL], 0x43)  # C

    def cut(self) -> None:
        self.press_combo([V.VK_CONTROL], 0x58)  # X

    def paste(self) -> None:
        self.press_combo([V.VK_CONTROL], V.VK_V)

    def undo(self) -> None:
        self.press_combo([V.VK_CONTROL], 0x5A)  # Z

    def select_all(self) -> None:
        self.press_combo([V.VK_CONTROL], 0x41)  # A

    # --- interne ---------------------------------------------------------------
    def _send_unicode(self, chunk: str) -> None:
        try:
            self._backend.type_unicode(chunk)
        except InjectionError:
            raise
        except Exception as exc:
            raise InjectionError(f"Échec d'injection de texte : {exc}") from exc

    def _send_key(self, vk: int, extended: bool, down: bool) -> None:
        try:
            if down:
                self._backend.key_down(vk, extended)
            else:
                self._backend.key_up(vk, extended)
        except InjectionError:
            raise
        except Exception as exc:  # backend exotique
            raise InjectionError(f"Échec d'injection (vk=0x{vk:02X}) : {exc}") from exc
        if self._retry_delay:
            time.sleep(self._retry_delay)


def make_injector() -> KeyInjector:
    """Crée l'injecteur adapté à la plateforme courante."""
    from input.win_backend import WinSendInputBackend, is_windows

    if is_windows():
        return KeyInjector(WinSendInputBackend())
    return KeyInjector(RecordingBackend())

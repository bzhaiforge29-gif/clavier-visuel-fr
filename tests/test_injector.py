"""Tests du point d'injection unique (backend enregistreur)."""

from __future__ import annotations

import threading

import pytest

from input import vk as V
from input.injector import InjectionError, KeyInjector, NullBackend, RecordingBackend


def kinds(backend):
    return [ev[0] for ev in backend.events]


def test_press_key_down_up(backend, injector):
    injector.press_key(V.VK_BACK)
    assert kinds(backend) == ["down", "up"]
    assert backend.events[0][1] == V.VK_BACK
    assert backend.events[1][1] == V.VK_BACK
    assert injector.injection_count == 1


def test_press_combo_order(backend, injector):
    injector.press_combo([V.VK_CONTROL, V.VK_SHIFT], 0x43)
    assert [(k, vk) for k, vk, *_ in backend.events] == [
        ("down", V.VK_CONTROL), ("down", V.VK_SHIFT), ("down", 0x43),
        ("up", 0x43), ("up", V.VK_SHIFT), ("up", V.VK_CONTROL),
    ]


def test_extended_flag_auto(backend, injector):
    injector.press_key(V.VK_LEFT)
    assert backend.events[0][2] is True
    backend.reset()
    injector.press_key(V.VK_A)
    assert backend.events[0][2] is False


def test_type_text_unicode(backend, injector):
    injector.type_text("éà€œ")
    assert kinds(backend) == ["text"]
    assert backend.typed_text() == "éà€œ"


def test_type_text_newlines_and_tabs(backend, injector):
    injector.type_text("a\nb\tc")
    assert backend.typed_text() == "a\nb\tc"
    downs = [ev[1] for ev in backend.events if ev[0] == "down"]
    assert downs == [V.VK_RETURN, V.VK_TAB]


def test_type_text_crlf_normalised(backend, injector):
    injector.type_text("a\r\nb")
    assert backend.typed_text() == "a\nb"
    assert sum(1 for ev in backend.events if ev[0] == "down" and ev[1] == V.VK_RETURN) == 1


def test_type_text_empty_no_event(backend, injector):
    injector.type_text("")
    assert backend.events == []
    assert injector.injection_count == 0


def test_press_backspace_multiple(backend, injector):
    injector.press_backspace(3)
    assert backend.key_downs(V.VK_BACK) == 3
    assert injector.injection_count == 1
    backend.reset()
    injector.press_backspace(0)
    assert backend.events == []


def test_clipboard_shortcuts(backend, injector):
    injector.copy()
    injector.cut()
    injector.paste()
    injector.undo()
    injector.select_all()
    combos = []
    cur = []
    for ev in backend.events:
        if ev[0] == "down":
            cur.append(ev[1])
        elif ev[0] == "up" and ev[1] in (0x43, 0x58, V.VK_V, 0x5A, 0x41):
            combos.append(ev[1])
    assert combos == [0x43, 0x58, V.VK_V, 0x5A, 0x41]
    assert all(ev[1] == V.VK_CONTROL for ev in backend.events if ev[0] == "down" and ev[1] not in combos)


class BoomBackend:
    def key_down(self, vk, extended=False):
        raise OSError("boom")

    def key_up(self, vk, extended=False):
        pass

    def type_unicode(self, text):
        raise OSError("boom")


def test_injection_error_wrapped():
    injector = KeyInjector(BoomBackend())
    with pytest.raises(InjectionError):
        injector.press_key(V.VK_A)
    with pytest.raises(InjectionError):
        injector.type_text("x")


def test_null_backend_is_noop():
    injector = KeyInjector(NullBackend())
    injector.press_key(V.VK_A)
    injector.type_text("abc")
    assert injector.injection_count == 2


def test_single_thread_of_injection(backend, injector):
    """Toutes les frappes d'une session passent par le même thread appelant."""
    for vk in (V.VK_A, 0x42, V.VK_RETURN):
        injector.press_key(vk)
    injector.type_text("é")
    threads = {ev[-1] for ev in backend.events}
    assert threads == {threading.get_ident()}


def test_concurrent_presses_are_serialised(backend):
    injector = KeyInjector(backend)
    threads = [threading.Thread(target=lambda: injector.type_text("ab")) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # 4 textes de 2 caractères = 8 caractères complets, aucun entrelacement
    texts = [ev[1] for ev in backend.events if ev[0] == "text"]
    assert sorted(texts) == ["ab"] * 4


def test_windows_backend_not_available_on_linux():
    import sys

    if sys.platform == "win32":
        pytest.skip("test réservé aux plateformes non Windows")
    from input.win_backend import WinSendInputBackend

    with pytest.raises(RuntimeError):
        WinSendInputBackend()


def test_make_injector_returns_recording_off_windows():
    import sys

    if sys.platform == "win32":
        pytest.skip("test réservé aux plateformes non Windows")
    from input.injector import make_injector

    inj = make_injector()
    assert isinstance(inj, KeyInjector)
    assert isinstance(inj.backend, RecordingBackend)


def test_set_backend(injector, backend):
    other = RecordingBackend()
    injector.set_backend(other)
    injector.type_text("x")
    assert other.count("text") == 1
    assert backend.events == []

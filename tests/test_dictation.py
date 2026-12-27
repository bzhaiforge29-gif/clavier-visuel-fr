"""Tests du contrôleur de dictée (enregistreur et moteur simulés)."""

from __future__ import annotations

import wave

import pytest

from conftest import FakeRecorder, SignalCollector, silence_block, speech_block, wait_until
from dictation.audio import SAMPLE_RATE, rms_level
from dictation.backends import (
    FasterWhisperBackend,
    StaticBackend,
    UnavailableBackend,
    normalize_transcript,
    write_wav,
)
from dictation.errors import (
    DictationError,
    MODEL_MISSING,
    NO_MICROPHONE,
    NO_SPEECH,
)


# --- utilitaires audio ----------------------------------------------------------
def test_rms_level_silence_and_speech():
    assert rms_level(b"") == 0.0
    assert rms_level(silence_block()) == 0.0
    loud = rms_level(speech_block(8000))
    assert 0.2 < loud < 0.3
    quiet = rms_level(speech_block(100))
    assert 0.001 < quiet < 0.01


def test_normalize_transcript():
    assert normalize_transcript("  Bonjour   le monde. \n") == "Bonjour le monde."
    assert normalize_transcript("") == ""
    assert normalize_transcript(None) == ""


def test_write_wav(tmp_path):
    path = tmp_path / "t.wav"
    write_wav(str(path), speech_block(1000, 1600), SAMPLE_RATE)
    with wave.open(str(path), "rb") as w:
        assert w.getnchannels() == 1
        assert w.getsampwidth() == 2
        assert w.getframerate() == SAMPLE_RATE
        assert w.getnframes() == 1600
        assert len(w.readframes(1600)) == 3200


def test_backends_availability():
    ok, msg = StaticBackend().availability()
    assert ok is True and msg
    ok, msg = UnavailableBackend("absent").availability()
    assert ok is False and "absent" in msg
    ok, msg = FasterWhisperBackend().availability()
    assert isinstance(ok, bool) and isinstance(msg, str)


def test_unavailable_backend_raises():
    with pytest.raises(DictationError) as exc:
        UnavailableBackend("absent").transcribe(b"", 16000, "fr-FR")
    assert "absent" in str(exc.value)


# --- contrôleur -------------------------------------------------------------------
def build(qapp, blocks, backend=None, delay=0.0, start_error=None, **kwargs):
    from dictation.controller import DictationController

    holder = {}

    def factory():
        rec = FakeRecorder(blocks, delay=delay, start_error=start_error)
        holder["recorder"] = rec
        return rec

    backend = backend or StaticBackend("Bonjour le monde")
    ctrl = DictationController(backend=backend, recorder_factory=factory, **kwargs)
    return ctrl, holder, backend


def test_push_to_talk_transcribes(qapp):
    ctrl, holder, backend = build(qapp, [speech_block()] * 20, delay=0.02, silence_seconds=5.0)
    texts, states, errors = [], [], []
    ctrl.text_ready.connect(lambda t: texts.append(t))
    ctrl.state_changed.connect(lambda s: states.append(s))
    ctrl.error.connect(lambda c, m: errors.append((c, m)))

    assert ctrl.start() is True
    assert ctrl.state.value == "listening"
    assert ctrl.start() is False  # déjà en cours
    assert wait_until(qapp, lambda: holder.get("recorder") is not None
                      and holder["recorder"].reads >= 5)
    ctrl.stop()
    assert wait_until(qapp, lambda: texts == ["Bonjour le monde"])
    assert errors == []
    assert states == ["listening", "transcribing", "idle"]
    assert backend.calls == 1
    assert backend.last_language == "fr-FR"
    assert holder["recorder"].started and holder["recorder"].closed
    assert ctrl.state.value == "idle"
    assert not ctrl.is_busy


def test_auto_stop_on_silence(qapp):
    blocks = [speech_block(), speech_block()] + [silence_block()] * 12
    ctrl, holder, backend = build(qapp, blocks, delay=0.02, silence_seconds=0.05)
    texts = []
    ctrl.text_ready.connect(lambda t: texts.append(t))
    assert ctrl.start()
    assert wait_until(qapp, lambda: texts == ["Bonjour le monde"], timeout=3)
    rec = holder["recorder"]
    # l'arrêt automatique intervient après quelques blocs de silence, pas 12
    assert 3 <= rec.reads < 12
    assert ctrl.state.value == "idle"


def test_language_provider_used(qapp):
    ctrl, holder, backend = build(qapp, [speech_block()] * 3, silence_seconds=5.0,
                                  language_provider=lambda: "en-US")
    texts = []
    ctrl.text_ready.connect(lambda t: texts.append(t))
    ctrl.start()
    wait_until(qapp, lambda: holder.get("recorder") is not None)
    ctrl.stop()
    assert wait_until(qapp, lambda: texts == ["Bonjour le monde"])
    assert backend.last_language == "en-US"


def test_no_speech_error(qapp):
    ctrl, holder, backend = build(qapp, [silence_block()] * 20, delay=0.01,
                                  max_seconds=0.08, silence_seconds=0.05)
    errors = []
    ctrl.error.connect(lambda c, m: errors.append((c, m)))
    ctrl.start()
    assert wait_until(qapp, lambda: bool(errors))
    assert errors[0][0] == NO_SPEECH
    assert backend.calls == 0
    assert ctrl.state.value == "idle"
    assert ctrl.last_error is not None


def test_no_microphone_error(qapp):
    ctrl, holder, backend = build(qapp, [], start_error=DictationError(NO_MICROPHONE, "Aucun micro"))
    errors = []
    ctrl.error.connect(lambda c, m: errors.append((c, m)))
    ctrl.start()
    assert wait_until(qapp, lambda: bool(errors))
    assert errors[0] == (NO_MICROPHONE, "Aucun micro")
    assert ctrl.state.value == "idle"


def test_backend_error_reported(qapp):
    backend = StaticBackend(error=DictationError(MODEL_MISSING, "Modèle absent"))
    ctrl, holder, _ = build(qapp, [speech_block()] * 3, backend=backend, silence_seconds=5.0)
    errors, texts = [], []
    ctrl.error.connect(lambda c, m: errors.append((c, m)))
    ctrl.text_ready.connect(lambda t: texts.append(t))
    ctrl.start()
    wait_until(qapp, lambda: holder.get("recorder") is not None)
    ctrl.stop()
    assert wait_until(qapp, lambda: bool(errors))
    assert errors[0][0] == MODEL_MISSING
    assert texts == []
    assert ctrl.state.value == "idle"


def test_cancel_discards_result(qapp):
    ctrl, holder, backend = build(qapp, [speech_block()] * 50, delay=0.02, silence_seconds=5.0)
    texts, errors = [], []
    ctrl.text_ready.connect(lambda t: texts.append(t))
    ctrl.error.connect(lambda c, m: errors.append((c, m)))
    ctrl.start()
    wait_until(qapp, lambda: holder.get("recorder") is not None and holder["recorder"].reads > 0)
    ctrl.cancel()
    assert wait_until(qapp, lambda: ctrl.state.value == "idle")
    assert ctrl.wait(2.0)
    assert texts == [] and errors == []
    assert backend.calls == 0
    assert holder["recorder"].closed


def test_shutdown_stops_thread(qapp):
    ctrl, holder, backend = build(qapp, [speech_block()] * 200, delay=0.05, silence_seconds=5.0)
    ctrl.start()
    wait_until(qapp, lambda: holder.get("recorder") is not None)
    ctrl.shutdown(timeout=2.0)
    assert ctrl.state.value == "idle"
    assert not ctrl.is_busy
    rec = holder["recorder"]
    assert rec.closed
    assert ctrl.wait(0.5) is True


def test_empty_transcript_is_error(qapp):
    backend = StaticBackend("   ")
    ctrl, holder, _ = build(qapp, [speech_block()] * 3, backend=backend, silence_seconds=5.0)
    errors = []
    ctrl.error.connect(lambda c, m: errors.append((c, m)))
    ctrl.start()
    wait_until(qapp, lambda: holder.get("recorder") is not None)
    ctrl.stop()
    assert wait_until(qapp, lambda: bool(errors))
    assert errors[0][0] == NO_SPEECH


def test_stop_without_start_is_noop(qapp):
    ctrl, holder, backend = build(qapp, [])
    ctrl.stop()
    ctrl.cancel()
    ctrl.shutdown(timeout=1.0)
    assert ctrl.state.value == "idle"
    assert backend.calls == 0


def test_set_silence_and_backend(qapp):
    ctrl, holder, backend = build(qapp, [])
    ctrl.set_silence_seconds(0.1)
    ctrl.set_silence_seconds(0.0)  # borné à 0.3
    assert ctrl._silence_seconds == 0.3
    other = StaticBackend("Autre")
    ctrl.set_backend(other)
    assert ctrl.backend is other

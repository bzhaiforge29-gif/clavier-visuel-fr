"""Contrôleur de dictée : machine à états, thread d'enregistrement, signaux Qt."""

from __future__ import annotations

import threading
import time
from enum import Enum
from typing import Callable

from PySide6.QtCore import QObject, Signal

from dictation.audio import AudioRecorder, SAMPLE_RATE, make_recorder, rms_level
from dictation.backends import DictationBackend, normalize_transcript
from dictation.errors import (
    DictationError,
    ENGINE_UNAVAILABLE,
    NO_SPEECH,
    TRANSCRIPTION_FAILED,
)

MIN_SPEECH_SECONDS = 0.2
MIN_PCM_BYTES = int(SAMPLE_RATE * 2 * MIN_SPEECH_SECONDS)


class DictationState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    ERROR = "error"


class DictationController(QObject):
    """Un seul point de capture micro de l'application.

    Signaux (thread-safe, livrés dans le thread Qt de l'interface) :

    * ``state_changed(str)`` : nouvel état (idle / listening / transcribing / error)
    * ``text_ready(str)``    : transcription prête à insérer
    * ``error(str, str)``    : (code, message) affichable

    Toutes les ressources (micro, thread) sont libérées par ``stop``/``cancel``
    puis ``shutdown`` (appelé à la fermeture de l'application).
    """

    state_changed = Signal(str)
    text_ready = Signal(str)
    error = Signal(str, str)

    def __init__(
        self,
        backend: DictationBackend,
        recorder_factory: Callable[[], AudioRecorder] | None = None,
        silence_seconds: float = 1.5,
        max_seconds: float = 30.0,
        speech_threshold: float = 0.02,
        language_provider: Callable[[], str] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._backend = backend
        self._recorder_factory = recorder_factory or make_recorder
        self._silence_seconds = float(silence_seconds)
        self._max_seconds = float(max_seconds)
        self._speech_threshold = float(speech_threshold)
        self._language_provider = language_provider or (lambda: "fr-FR")
        self._state = DictationState.IDLE
        self._stop_recording = threading.Event()
        self._cancelled = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._last_error: DictationError | None = None
        self._last_text = ""

    # --- propriétés ---------------------------------------------------------
    @property
    def state(self) -> DictationState:
        return self._state

    @property
    def is_busy(self) -> bool:
        return self._state != DictationState.IDLE

    @property
    def is_listening(self) -> bool:
        return self._state == DictationState.LISTENING

    @property
    def last_error(self) -> DictationError | None:
        return self._last_error

    @property
    def last_text(self) -> str:
        return self._last_text

    @property
    def backend(self) -> DictationBackend:
        return self._backend

    # --- configuration ---------------------------------------------------------
    def set_silence_seconds(self, seconds: float) -> None:
        self._silence_seconds = max(0.3, float(seconds))

    def set_backend(self, backend: DictationBackend) -> None:
        self._backend = backend

    def set_recorder_factory(self, factory: Callable[[], AudioRecorder]) -> None:
        self._recorder_factory = factory

    # --- pilotage ----------------------------------------------------------------
    def start(self) -> bool:
        """Démarre l'écoute ; retourne False si une dictée est déjà en cours."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_recording.clear()
            self._cancelled.clear()
            self._last_error = None
            self._set_state(DictationState.LISTENING)
            thread = threading.Thread(target=self._run, name="dictation-worker", daemon=True)
            self._thread = thread
            thread.start()
            return True

    def stop(self) -> None:
        """Demande la fin de l'enregistrement (la transcription suit)."""
        self._stop_recording.set()

    def cancel(self) -> None:
        """Annule l'écoute ou la transcription en cours (résultat ignoré)."""
        self._cancelled.set()
        self._stop_recording.set()

    def wait(self, timeout: float = 5.0) -> bool:
        """Attend la fin du thread de dictée ; True si terminé."""
        thread = self._thread
        if thread is None:
            return True
        if thread is not threading.current_thread():
            thread.join(timeout)
        return not thread.is_alive()

    def shutdown(self, timeout: float = 5.0) -> None:
        """Arrêt propre : annule puis joint le thread (à appeler à la fermeture)."""
        self.cancel()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout)
        if thread is None or not thread.is_alive():
            self._thread = None
            if self._state != DictationState.IDLE:
                self._set_state(DictationState.IDLE)

    # --- interne ------------------------------------------------------------------
    def _set_state(self, state: DictationState) -> None:
        if state != self._state:
            self._state = state
            self.state_changed.emit(state.value)

    def _fail(self, code: str, message: str) -> None:
        # L'état repasse à IDLE *avant* d'émettre ``error`` : quand un abonné
        # reçoit le signal (livraison différée vers le thread Qt), le contrôleur
        # est déjà prêt pour un nouveau démarrage. Évite une course où l'état
        # observé serait encore ERROR.
        self._last_error = DictationError(code, message)
        self._set_state(DictationState.ERROR)
        self._set_state(DictationState.IDLE)
        self.error.emit(code, message)

    @staticmethod
    def _close_recorder(recorder: AudioRecorder | None) -> None:
        if recorder is None:
            return
        for meth in ("stop", "close"):
            try:
                getattr(recorder, meth)()
            except Exception:
                pass

    def _run(self) -> None:
        recorder: AudioRecorder | None = None
        try:
            language = self._language_provider() or "fr-FR"
            recorder = self._recorder_factory()
            recorder.start()
            pcm = bytearray()
            speech = False
            silence_start: float | None = None
            started = time.monotonic()
            while not self._stop_recording.is_set() and not self._cancelled.is_set():
                block = recorder.read_block()
                if not block:
                    break
                pcm.extend(block)
                now = time.monotonic()
                if rms_level(block) >= self._speech_threshold:
                    speech = True
                    silence_start = None
                elif speech:
                    if silence_start is None:
                        silence_start = now
                    elif now - silence_start >= self._silence_seconds:
                        break
                if now - started >= self._max_seconds:
                    break
            self._close_recorder(recorder)
            recorder = None

            if self._cancelled.is_set():
                self._set_state(DictationState.IDLE)
                return
            if not speech or len(pcm) < MIN_PCM_BYTES:
                self._fail(NO_SPEECH, "Aucune parole détectée. Parlez plus près du micro.")
                return

            self._set_state(DictationState.TRANSCRIBING)
            text = normalize_transcript(self._backend.transcribe(bytes(pcm), SAMPLE_RATE, language))
            if self._cancelled.is_set():
                self._set_state(DictationState.IDLE)
                return
            if not text:
                self._fail(NO_SPEECH, "Transcription vide : aucune parole reconnue.")
                return
            self._last_text = text
            self._set_state(DictationState.IDLE)
            self.text_ready.emit(text)
        except DictationError as exc:
            self._fail(exc.code, exc.message)
        except Exception as exc:  # garde-fou : jamais de crash du thread
            self._fail(TRANSCRIPTION_FAILED, f"Erreur de dictée : {exc}")
        finally:
            self._close_recorder(recorder)


__all__ = ["DictationController", "DictationState", "ENGINE_UNAVAILABLE"]

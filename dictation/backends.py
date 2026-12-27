"""Moteurs de transcription hors-ligne (faster-whisper par défaut)."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import wave
from pathlib import Path
from typing import Protocol

from dictation.errors import (
    DictationError,
    ENGINE_UNAVAILABLE,
    MODEL_MISSING,
    TRANSCRIPTION_FAILED,
)


class DictationBackend(Protocol):
    """Contrat d'un moteur de transcription speech-to-text."""

    name: str

    def availability(self) -> tuple[bool, str]: ...

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str: ...


def normalize_transcript(text: str) -> str:
    """Nettoie la sortie du moteur : espaces normalisés, pas de blanc autour."""
    return " ".join((text or "").split()).strip()


def write_wav(path: str, pcm: bytes, sample_rate: int) -> None:
    """Écrit un WAV PCM 16 bits mono (stdlib)."""
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)


class FasterWhisperBackend:
    """Transcription locale via faster-whisper (CTranslate2, CPU).

    Le modèle (``small`` par défaut, ~470 Mo) est téléchargé au premier usage
    dans ``%APPDATA%\\ClavierVisuel\\models`` puis réutilisé hors-ligne.
    """

    name = "faster-whisper"

    def __init__(self, model_size: str = "small", model_dir: str | os.PathLike[str] | None = None,
                 device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self.model_dir = Path(model_dir) if model_dir is not None else None
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def availability(self) -> tuple[bool, str]:
        if importlib.util.find_spec("faster_whisper") is None:
            return False, ("Le moteur faster-whisper n'est pas installé "
                           "(pip install faster-whisper).")
        return True, "faster-whisper disponible"

    def _load_model(self):
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except Exception as exc:
            raise DictationError(ENGINE_UNAVAILABLE,
                                 "Le moteur faster-whisper n'est pas installé.") from exc
        try:
            if self.model_dir is not None:
                self.model_dir.mkdir(parents=True, exist_ok=True)
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=str(self.model_dir) if self.model_dir is not None else None,
            )
        except Exception as exc:
            raise DictationError(
                MODEL_MISSING,
                f"Modèle « {self.model_size} » indisponible : {exc}. "
                "Connexion requise au premier téléchargement.",
            ) from exc
        return self._model

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        model = self._load_model()
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="clavier-dictee-", suffix=".wav")
            os.close(fd)
            write_wav(tmp_path, pcm, sample_rate)
            segments, _info = model.transcribe(
                tmp_path,
                language=(language or "fr-FR").split("-")[0],
                beam_size=1,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            text = "".join(segment.text for segment in segments)
            return normalize_transcript(text)
        except DictationError:
            raise
        except Exception as exc:
            raise DictationError(TRANSCRIPTION_FAILED,
                                 f"Échec de la transcription : {exc}") from exc
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass


class StaticBackend:
    """Backend de test : retourne un texte prédéfini (ou lève une erreur)."""

    name = "static"

    def __init__(self, transcript: str = "Bonjour", error: DictationError | None = None) -> None:
        self.transcript = transcript
        self.error = error
        self.calls = 0
        self.last_language = ""

    def availability(self) -> tuple[bool, str]:
        return True, "backend de test"

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        self.calls += 1
        self.last_language = language
        if self.error is not None:
            raise self.error
        return normalize_transcript(self.transcript)


class UnavailableBackend:
    """Backend factice quand aucun moteur n'est disponible."""

    name = "unavailable"

    def __init__(self, reason: str = "Aucun moteur de dictée installé.") -> None:
        self.reason = reason

    def availability(self) -> tuple[bool, str]:
        return False, self.reason

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        raise DictationError(ENGINE_UNAVAILABLE, self.reason)

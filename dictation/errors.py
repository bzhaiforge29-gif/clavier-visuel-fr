"""Erreurs de dictée typées (message affichable à l'utilisateur)."""

from __future__ import annotations

# Codes d'erreur
NO_MICROPHONE = "no_microphone"
PERMISSION_DENIED = "permission_denied"
ENGINE_UNAVAILABLE = "engine_unavailable"
MODEL_MISSING = "model_missing"
NO_SPEECH = "no_speech"
TRANSCRIPTION_FAILED = "transcription_failed"
ALREADY_RUNNING = "already_running"


class DictationError(Exception):
    """Erreur de dictée portant un code stable et un message français."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return self.message

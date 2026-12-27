"""Dictée vocale hors-ligne : capture micro, moteurs, contrôleur.

Les symboles Qt (``DictationController``) sont exportés si PySide6 est présent ;
les modules ``audio``, ``backends`` et ``errors`` restent utilisables sans Qt.
"""

from dictation.audio import (
    AudioRecorder,
    BLOCK_BYTES,
    BLOCK_FRAMES,
    SAMPLE_RATE,
    SoundDeviceRecorder,
    make_recorder,
    rms_level,
)
from dictation.backends import (
    DictationBackend,
    FasterWhisperBackend,
    StaticBackend,
    UnavailableBackend,
    normalize_transcript,
)
from dictation.errors import DictationError

__all__ = [
    "AudioRecorder",
    "BLOCK_BYTES",
    "BLOCK_FRAMES",
    "DictationBackend",
    "DictationError",
    "FasterWhisperBackend",
    "SAMPLE_RATE",
    "SoundDeviceRecorder",
    "StaticBackend",
    "UnavailableBackend",
    "make_recorder",
    "normalize_transcript",
    "rms_level",
]

try:  # Qt est optionnel pour les parties non graphiques
    from dictation.controller import DictationController, DictationState  # noqa: F401

    __all__.extend(["DictationController", "DictationState"])
except Exception:  # pragma: no cover - PySide6 absent
    pass

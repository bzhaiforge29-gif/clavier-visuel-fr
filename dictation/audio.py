"""Capture micro : enregistreur sounddevice + détection de silence (sans Qt)."""

from __future__ import annotations

import array
import math
import sys
from typing import Protocol

from dictation.errors import DictationError, NO_MICROPHONE, PERMISSION_DENIED

SAMPLE_RATE = 16000          # Hz, mono, 16 bits signé little-endian
BLOCK_MS = 100
BLOCK_FRAMES = SAMPLE_RATE * BLOCK_MS // 1000   # 1600 échantillons
BLOCK_BYTES = BLOCK_FRAMES * 2                  # 3200 octets


def rms_level(pcm: bytes) -> float:
    """Niveau RMS normalisé (0.0 → 1.0) d'un bloc PCM 16 bits signé."""
    if len(pcm) < 2:
        return 0.0
    samples = array.array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    if not samples:
        return 0.0
    mean_square = sum(v * v for v in samples) / len(samples)
    return math.sqrt(mean_square) / 32768.0


class AudioRecorder(Protocol):
    """Contrat d'un enregistreur de blocs PCM 16 bits mono 16 kHz."""

    def start(self) -> None: ...

    def read_block(self) -> bytes: ...

    def stop(self) -> None: ...

    def close(self) -> None: ...


class SoundDeviceRecorder:
    """Enregistreur réel basé sur ``sounddevice`` (PortAudio)."""

    def __init__(self, device: int | None = None, samplerate: int = SAMPLE_RATE,
                 blocksize: int = BLOCK_FRAMES) -> None:
        self.device = device
        self.samplerate = samplerate
        self.blocksize = blocksize
        self._stream = None

    def start(self) -> None:
        try:
            import sounddevice as sd  # import tardif : dépendance optionnelle
        except Exception as exc:  # pragma: no cover - dépend de l'environnement
            raise DictationError(
                ENGINE_UNAVAILABLE,
                "Le module audio « sounddevice » n'est pas installé : la dictée est indisponible.",
            ) from exc
        try:
            if self.device is not None:
                try:
                    sd.check_input_settings(device=self.device, samplerate=self.samplerate,
                                            channels=1, dtype="int16")
                except Exception as exc:
                    raise DictationError(
                        NO_MICROPHONE,
                        "Microphone sélectionné introuvable ou inaccessible.",
                    ) from exc
            stream = sd.InputStream(
                samplerate=self.samplerate,
                channels=1,
                dtype="int16",
                blocksize=self.blocksize,
                device=self.device,
            )
            stream.start()
            self._stream = stream
        except DictationError:
            raise
        except Exception as exc:
            text = str(exc)
            code = NO_MICROPHONE
            if "permission" in text.lower() or "-9999" in text or "access" in text.lower():
                code = PERMISSION_DENIED
            raise DictationError(
                code, "Impossible d'accéder au microphone : " + (text or "périphérique absent")
            ) from exc

    def read_block(self) -> bytes:
        if self._stream is None:
            return b""
        try:
            data, _overflowed = self._stream.read(self.blocksize)
            return data.tobytes()
        except Exception as exc:  # pragma: no cover
            raise DictationError(NO_MICROPHONE, f"Lecture du microphone interrompue : {exc}") from exc

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
            except Exception:
                pass

    def close(self) -> None:
        if self._stream is not None:
            try:
                self._stream.close()
            except Exception:
                pass
            self._stream = None


def make_recorder(device: int | None = None) -> AudioRecorder:
    """Fabrique d'enregistreur réel (injectable dans les tests)."""
    return SoundDeviceRecorder(device=device)

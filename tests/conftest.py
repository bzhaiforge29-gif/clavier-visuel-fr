"""Fixtures partagées des tests (Qt hors écran, répertoires isolés)."""

from __future__ import annotations

import os
import sys
import time
from collections import deque
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false;qt.qpa.*=false")


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """Chaque test dispose de son propre dossier de données (pas de pollution)."""
    d = tmp_path / "appdata"
    d.mkdir()
    monkeypatch.setenv("CLAVIER_VISUEL_DATA_DIR", str(d))
    return d


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


@pytest.fixture(scope="session")
def lexicon():
    from correction.lexicon import Lexicon

    return Lexicon.default()


@pytest.fixture
def backend():
    from input.injector import RecordingBackend

    return RecordingBackend()


@pytest.fixture
def injector(backend):
    from input.injector import KeyInjector

    return KeyInjector(backend)


@pytest.fixture
def settings(tmp_path):
    from app.config import SettingsManager

    return SettingsManager(tmp_path / "settings.json")


@pytest.fixture
def controller(qapp, settings, injector, lexicon):
    from app.controller import AppController
    from clipboard.history import ClipboardHistory

    ctrl = AppController(
        settings,
        injector,
        lexicon=lexicon,
        clipboard=ClipboardHistory(max_entries=50),
    )
    yield ctrl
    ctrl.shutdown()


# ---------------------------------------------------------------------------
# Aides dictée
# ---------------------------------------------------------------------------
def speech_block(amplitude: int = 8000, frames: int = 1600) -> bytes:
    import array

    samples = array.array("h", [amplitude] * frames)
    return samples.tobytes()


def silence_block(frames: int = 1600) -> bytes:
    return b"\x00" * (frames * 2)


class FakeRecorder:
    """Enregistreur factice : rejoue des blocs PCM prédéfinis."""

    def __init__(self, blocks=(), delay: float = 0.0, start_error: Exception | None = None):
        self.blocks = deque(blocks)
        self.delay = delay
        self.start_error = start_error
        self.started = False
        self.stopped = False
        self.closed = False
        self.reads = 0

    def start(self) -> None:
        if self.start_error is not None:
            raise self.start_error
        self.started = True

    def read_block(self) -> bytes:
        self.reads += 1
        if self.delay:
            time.sleep(self.delay)
        if not self.blocks:
            return b""
        block = self.blocks.popleft()
        if isinstance(block, Exception):
            raise block
        return block

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


def wait_until(qapp, predicate, timeout: float = 5.0) -> bool:
    """Pompe la boucle d'événements Qt jusqu'à ce que le prédicat soit vrai."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    qapp.processEvents()
    return bool(predicate())


class SignalCollector:
    """Collecte les émissions d'un signal Qt."""

    def __init__(self, signal):
        self.calls: list[tuple] = []
        signal.connect(self._on_signal)

    def _on_signal(self, *args):
        self.calls.append(args)

    def __len__(self) -> int:
        return len(self.calls)

    def __iter__(self):
        return iter(self.calls)

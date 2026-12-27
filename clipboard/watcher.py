"""Surveillance du presse-papiers : logique pure + adaptateur Qt."""

from __future__ import annotations

from typing import Protocol

from clipboard.history import ClipboardEntry, ClipboardHistory


class ClipboardSource(Protocol):
    """Source de lecture/écriture du presse-papiers système."""

    def text(self) -> str: ...

    def set_text(self, text: str) -> None: ...


class ClipboardMonitor:
    """Détecte les nouveaux contenus texte du presse-papiers (sans Qt).

    On l'amorce avec le contenu courant (``prime``) pour ne pas capturer ce
    qui était déjà copié avant le démarrage de l'application.
    """

    def __init__(self, history: ClipboardHistory) -> None:
        self._history = history
        self._last_text: str | None = None

    def prime(self, text: str) -> None:
        self._last_text = text

    def ignore(self, text: str) -> None:
        """À appeler quand l'application écrit elle-même dans le presse-papiers."""
        self._last_text = text

    def poll(self, text: str) -> ClipboardEntry | None:
        if text == self._last_text:
            return None
        self._last_text = text
        if not text or not text.strip():
            return None
        return self._history.add(text)


def _qt():
    from PySide6.QtCore import QObject, QTimer, Signal  # import tardif
    return QObject, QTimer, Signal


class QtClipboardSource:
    """Presse-papiers Qt (QGuiApplication.clipboard())."""

    def __init__(self) -> None:
        from PySide6.QtGui import QGuiApplication

        self._clipboard = QGuiApplication.clipboard()

    def text(self) -> str:
        try:
            return self._clipboard.text() or ""
        except Exception:
            return ""

    def set_text(self, text: str) -> None:
        self._clipboard.setText(text)


def make_clipboard_watcher_class():
    """Construit la classe QObject ClipboardWatcher (Qt requis à l'appel)."""
    QObject, QTimer, Signal = _qt()

    class ClipboardWatcher(QObject):
        """Sonde le presse-papiers à intervalle régulier et alimente l'historique."""

        entry_added = Signal(object)

        def __init__(self, source: ClipboardSource, history: ClipboardHistory,
                     interval_ms: int = 400, parent=None) -> None:
            super().__init__(parent)
            self._source = source
            self._history = history
            self._monitor = ClipboardMonitor(history)
            self._timer = QTimer(self)
            self._timer.setInterval(max(50, int(interval_ms)))
            self._timer.timeout.connect(self.poll)

        @property
        def running(self) -> bool:
            return self._timer.isActive()

        def start(self) -> None:
            self._monitor.prime(self._source.text())
            self._timer.start()

        def stop(self) -> None:
            self._timer.stop()

        def poll(self) -> ClipboardEntry | None:
            entry = self._monitor.poll(self._source.text())
            if entry is not None:
                self.entry_added.emit(entry)
            return entry

        def set_text(self, text: str) -> None:
            """Écrit dans le presse-papiers sans créer de nouvelle entrée."""
            self._monitor.ignore(text)
            self._source.set_text(text)

    return ClipboardWatcher


class ClipboardWatcherProtocol(Protocol):
    entry_added: object
    running: bool

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def poll(self) -> ClipboardEntry | None: ...

    def set_text(self, text: str) -> None: ...

"""Historique et surveillance du presse-papiers."""

from clipboard.history import ClipboardEntry, ClipboardHistory
from clipboard.watcher import ClipboardMonitor, ClipboardSource, QtClipboardSource

__all__ = [
    "ClipboardEntry",
    "ClipboardHistory",
    "ClipboardMonitor",
    "ClipboardSource",
    "QtClipboardSource",
]

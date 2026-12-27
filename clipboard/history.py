"""Historique de presse-papiers (modèle indépendant de Qt, testable seul)."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

MAX_ENTRY_CHARS = 50_000
MAX_ENTRIES_CEILING = 500


@dataclass
class ClipboardEntry:
    id: int
    text: str
    created_at: float = field(default_factory=time.time)

    def preview(self, limit: int = 72) -> str:
        """Aperçu sur une ligne, espaces normalisés, tronqué avec ellipse."""
        flat = " ".join(self.text.split())
        if len(flat) > limit:
            return flat[: limit - 1].rstrip() + "…"
        return flat

    def timestamp_label(self) -> str:
        return datetime.fromtimestamp(self.created_at).strftime("%d/%m %H:%M")

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data: dict[str, Any], entry_id: int) -> "ClipboardEntry":
        text = str(data.get("text", ""))
        try:
            created = float(data.get("created_at", time.time()))
        except (TypeError, ValueError):
            created = time.time()
        return cls(id=entry_id, text=text, created_at=created)


class ClipboardHistory:
    """N dernières entrées texte du presse-papiers (plus récente en tête)."""

    def __init__(
        self,
        max_entries: int = 50,
        persist: bool = False,
        path: str | os.PathLike[str] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._max_entries = max(1, min(int(max_entries), MAX_ENTRIES_CEILING))
        self._persist = bool(persist)
        self._path = Path(path) if path is not None else None
        self._clock = clock
        self._entries: list[ClipboardEntry] = []
        self._next_id = 1
        if self._persist and self._path is not None:
            self.load()

    # --- propriétés -------------------------------------------------------
    @property
    def entries(self) -> list[ClipboardEntry]:
        return list(self._entries)

    @property
    def persist(self) -> bool:
        return self._persist

    @property
    def path(self) -> Path | None:
        return self._path

    @property
    def max_entries(self) -> int:
        return self._max_entries

    def __len__(self) -> int:
        return len(self._entries)

    # --- mutations ----------------------------------------------------------
    def add(self, text: str) -> ClipboardEntry | None:
        """Ajoute un texte ; ignore les vides et les doublons consécutifs."""
        if text is None:
            return None
        if not text.strip():
            return None
        if len(text) > MAX_ENTRY_CHARS:
            text = text[:MAX_ENTRY_CHARS]
        if self._entries and self._entries[0].text == text:
            return None
        entry = ClipboardEntry(id=self._next_id, text=text, created_at=self._clock())
        self._next_id += 1
        self._entries.insert(0, entry)
        if len(self._entries) > self._max_entries:
            del self._entries[self._max_entries:]
        self._schedule_save()
        return entry

    def remove(self, entry_id: int) -> bool:
        for idx, entry in enumerate(self._entries):
            if entry.id == entry_id:
                del self._entries[idx]
                self._schedule_save()
                return True
        return False

    def clear(self) -> None:
        if self._entries:
            self._entries.clear()
            self._schedule_save()

    def get(self, entry_id: int) -> ClipboardEntry | None:
        for entry in self._entries:
            if entry.id == entry_id:
                return entry
        return None

    def set_max_entries(self, max_entries: int) -> None:
        self._max_entries = max(1, min(int(max_entries), MAX_ENTRIES_CEILING))
        if len(self._entries) > self._max_entries:
            del self._entries[self._max_entries:]
            self._schedule_save()

    # --- persistance ----------------------------------------------------------
    def configure(self, persist: bool, path: str | os.PathLike[str] | None = None) -> None:
        """Active/désactive la persistance ; la désactivation efface le fichier."""
        if path is not None:
            self._path = Path(path)
        self._persist = bool(persist)
        if not self._persist:
            self._delete_file()
        elif self._path is not None:
            self.load() if not self._entries else self._schedule_save()
            self._schedule_save()

    def load(self) -> None:
        if self._path is None or not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        raw_entries = data.get("entries") if isinstance(data, dict) else None
        if not isinstance(raw_entries, list):
            return
        entries: list[ClipboardEntry] = []
        for item in raw_entries[: self._max_entries]:
            if not isinstance(item, dict):
                continue
            entry = ClipboardEntry.from_dict(item, self._next_id)
            if entry.text and entry.text.strip():
                entries.append(entry)
                self._next_id += 1
        self._entries = entries

    def save(self) -> None:
        if not self._persist or self._path is None:
            return
        payload = json.dumps(
            {"version": 1, "entries": [e.to_dict() for e in self._entries]},
            ensure_ascii=False,
        )
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self._path.parent), prefix=".clip-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self._path)
        except OSError:
            pass
        finally:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

    def _schedule_save(self) -> None:
        self.save()

    def _delete_file(self) -> None:
        if self._path is not None and self._path.exists():
            try:
                self._path.unlink()
            except OSError:
                pass

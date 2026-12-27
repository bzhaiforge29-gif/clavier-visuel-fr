"""Tests de l'historique du presse-papiers et du moniteur de changement."""

from __future__ import annotations

import json
import time

import pytest

from clipboard.history import ClipboardEntry, ClipboardHistory
from clipboard.watcher import ClipboardMonitor


@pytest.fixture
def history():
    return ClipboardHistory(max_entries=5, clock=lambda: 1_700_000_000.0)


# --- modèle ------------------------------------------------------------------
def test_add_and_order(history):
    history.add("premier")
    history.add("deuxième")
    assert [e.text for e in history.entries] == ["deuxième", "premier"]
    assert history.entries[0].id > history.entries[1].id


def test_consecutive_dedup(history):
    assert history.add("a") is not None
    assert history.add("a") is None
    assert history.add("b") is not None
    assert history.add("a") is not None  # doublon non consécutif accepté
    assert [e.text for e in history.entries] == ["a", "b", "a"]


def test_empty_and_whitespace_ignored(history):
    assert history.add("") is None
    assert history.add("   \n\t") is None
    assert history.add(None) is None
    assert len(history) == 0


def test_max_entries_trims_oldest(history):
    for i in range(8):
        history.add(f"texte {i}")
    assert len(history) == 5
    assert [e.text for e in history.entries] == [f"texte {i}" for i in (7, 6, 5, 4, 3)]


def test_remove_and_clear(history):
    e1 = history.add("un")
    e2 = history.add("deux")
    assert history.get(e1.id).text == "un"
    assert history.remove(e1.id) is True
    assert history.remove(999) is False
    assert [e.text for e in history.entries] == ["deux"]
    history.clear()
    assert history.entries == []
    assert history.get(e2.id) is None


def test_set_max_entries(history):
    for i in range(5):
        history.add(str(i))
    history.set_max_entries(2)
    assert len(history) == 2
    assert history.max_entries == 2


def test_set_max_entries_clamped():
    h = ClipboardHistory(max_entries=0)
    assert h.max_entries == 1
    h.set_max_entries(10_000)
    assert h.max_entries == 500


def test_entry_preview_and_timestamp():
    entry = ClipboardEntry(id=1, text="  Bonjour\n  le   monde  ", created_at=0)
    assert entry.preview(12) == "Bonjour le…"
    assert entry.preview(50) == "Bonjour le monde"
    assert len(entry.timestamp_label()) == 11  # jj/mm hh:mm
    assert entry.to_dict()["text"].startswith("  Bonjour")


def test_long_text_truncated():
    h = ClipboardHistory()
    h.add("x" * 100_000)
    assert len(h.entries[0].text) == 50_000


# --- persistance -------------------------------------------------------------------
def test_no_disk_write_when_persistence_disabled(tmp_path):
    path = tmp_path / "clipboard.json"
    h = ClipboardHistory(max_entries=10, persist=False, path=path)
    h.add("secret")
    h.remove(h.entries[0].id)
    h.add("auttre")
    assert not path.exists()


def test_persistence_roundtrip(tmp_path):
    path = tmp_path / "clipboard.json"
    h = ClipboardHistory(max_entries=10, persist=True, path=path)
    h.add("alpha")
    h.add("beta")
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert [e["text"] for e in data["entries"]] == ["beta", "alpha"]

    h2 = ClipboardHistory(max_entries=10, persist=True, path=path)
    assert [e.text for e in h2.entries] == ["beta", "alpha"]
    assert len({e.id for e in h2.entries}) == 2
    # les nouveaux ajouts restent uniques
    e = h2.add("gamma")
    assert e.id not in {x.id for x in h2.entries[1:]}


def test_disable_persistence_deletes_file(tmp_path):
    path = tmp_path / "clipboard.json"
    h = ClipboardHistory(max_entries=10, persist=True, path=path)
    h.add("alpha")
    assert path.exists()
    h.configure(False, path)
    assert not path.exists()
    h.add("beta")
    assert not path.exists()


def test_enable_persistence_writes_existing_history(tmp_path):
    path = tmp_path / "clipboard.json"
    h = ClipboardHistory(max_entries=10, persist=False, path=path)
    h.add("en mémoire")
    h.configure(True, path)
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8"))["entries"][0]["text"] == "en mémoire"


def test_corrupted_file_ignored(tmp_path):
    path = tmp_path / "clipboard.json"
    path.write_text("{pas du json", encoding="utf-8")
    h = ClipboardHistory(max_entries=10, persist=True, path=path)
    assert h.entries == []
    h.add("ok")
    assert h.entries[0].text == "ok"


def test_load_limited_to_max_entries(tmp_path):
    path = tmp_path / "clipboard.json"
    entries = [{"text": f"t{i}", "created_at": 0} for i in range(10)]
    path.write_text(json.dumps({"version": 1, "entries": entries}), encoding="utf-8")
    h = ClipboardHistory(max_entries=3, persist=True, path=path)
    assert len(h.entries) == 3


# --- moniteur ---------------------------------------------------------------------------
def test_monitor_ignores_primed_value():
    h = ClipboardHistory()
    mon = ClipboardMonitor(h)
    mon.prime("déjà là")
    assert mon.poll("déjà là") is None
    assert h.entries == []


def test_monitor_detects_new_value():
    h = ClipboardHistory()
    mon = ClipboardMonitor(h)
    mon.prime("")
    entry = mon.poll("nouveau")
    assert entry is not None and entry.text == "nouveau"
    assert mon.poll("nouveau") is None
    entry2 = mon.poll("encore")
    assert entry2.text == "encore"
    assert [e.text for e in h.entries] == ["encore", "nouveau"]


def test_monitor_ignore_self_copy():
    h = ClipboardHistory()
    mon = ClipboardMonitor(h)
    mon.prime("x")
    mon.ignore("écrit par nous")
    assert mon.poll("écrit par nous") is None
    assert h.entries == []


def test_monitor_ignores_empty():
    h = ClipboardHistory()
    mon = ClipboardMonitor(h)
    mon.prime("x")
    assert mon.poll("") is None
    assert mon.poll("   ") is None
    assert h.entries == []


# --- adaptateur Qt -------------------------------------------------------------------------
def test_qt_watcher_polls_source(qapp):
    from PySide6.QtCore import Qt

    from clipboard.watcher import make_clipboard_watcher_class

    class FakeSource:
        def __init__(self):
            self.value = ""
            self.sets = []

        def text(self):
            return self.value

        def set_text(self, text):
            self.value = text
            self.sets.append(text)

    Watcher = make_clipboard_watcher_class()
    source = FakeSource()
    h = ClipboardHistory(max_entries=10)
    watcher = Watcher(source, h, interval_ms=1000)
    received = []
    watcher.entry_added.connect(lambda e: received.append(e))
    source.value = "avant démarrage"
    watcher.start()
    assert watcher.running
    qapp.processEvents()
    assert received == []  # amorçage : pas de capture de l'existant

    source.value = "copié après"
    watcher.poll()
    qapp.processEvents()
    assert [e.text for e in received] == ["copié après"]

    watcher.set_text("écrit par l'appli")
    watcher.poll()
    assert len(received) == 1  # pas de nouvelle entrée

    watcher.stop()
    assert not watcher.running
    watcher.deleteLater()
    qapp.processEvents()

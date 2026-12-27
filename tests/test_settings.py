"""Tests des réglages persistants (validation, bornes, notifications)."""

from __future__ import annotations

import json

import pytest

from app.config import (
    AppSettings,
    LANGUAGES,
    SettingsManager,
    validate_settings,
)


def test_defaults():
    s = AppSettings()
    assert s.scale == 1.0
    assert s.opacity == 0.96
    assert s.geometry is None
    assert s.language == "fr-FR"
    assert s.dictation_enabled and s.clipboard_enabled and s.corrector_enabled
    assert s.autocorrect_enabled is False
    assert s.clipboard_persistence is False
    assert s.clipboard_max_entries == 50
    assert s.dictation_model == "small"
    assert s.dictation_silence_seconds == 1.5


def test_update_persists_and_reloads(tmp_path):
    path = tmp_path / "settings.json"
    mgr = SettingsManager(path)
    changed = mgr.update(scale=1.3, opacity=0.7, language="en-GB", corrector_enabled=False)
    assert changed == {"scale", "opacity", "language", "corrector_enabled"}
    assert path.exists()

    mgr2 = SettingsManager(path)
    assert mgr2.scale == 1.3
    assert mgr2.opacity == 0.7
    assert mgr2.language == "en-GB"
    assert mgr2.corrector_enabled is False


def test_update_no_change_does_not_notify(tmp_path):
    mgr = SettingsManager(tmp_path / "s.json")
    seen = []
    mgr.add_listener(lambda s, c: seen.append(c))
    assert mgr.update(scale=1.0) == set()
    assert seen == []
    assert mgr.update(scale=1.1) == {"scale"}
    assert seen == [{"scale"}]


def test_clamping_and_validation():
    s = validate_settings({
        "scale": 99, "opacity": 0.01, "clipboard_max_entries": 100000,
        "dictation_silence_seconds": 99, "language": "xx-XX",
        "dictation_model": "huge", "geometry": [0, 0, 10, 10],
        "scale_typo": "ignored", "corrector_enabled": "false",
    })
    assert s.scale == 1.6
    assert s.opacity == 0.40
    assert s.clipboard_max_entries == 200
    assert s.dictation_silence_seconds == 5.0
    assert s.language == "fr-FR"
    assert s.dictation_model == "small"
    assert s.geometry is None
    assert s.corrector_enabled is False


def test_validate_non_dict_and_garbage():
    assert validate_settings(None).scale == 1.0
    assert validate_settings("nope").scale == 1.0
    s = validate_settings({"scale": "abc", "opacity": None, "dictation_enabled": "oui",
                           "clipboard_enabled": 0, "geometry": "bad"})
    assert s.scale == 1.0
    assert s.opacity == 0.96
    assert s.dictation_enabled is True
    assert s.clipboard_enabled is False
    assert s.geometry is None


def test_geometry_validation():
    s = validate_settings({"geometry": [100, 200, 800, 400]})
    assert s.geometry == [100, 200, 800, 400]
    assert validate_settings({"geometry": [0, 0, 10, 10]}).geometry is None
    assert validate_settings({"geometry": [999999, 0, 800, 400]}).geometry is None
    assert validate_settings({"geometry": [0, 0, 800]}).geometry is None


def test_corrupted_file_falls_back_to_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken json", encoding="utf-8")
    mgr = SettingsManager(path)
    assert mgr.settings == AppSettings()


def test_partial_file_fills_missing_fields(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"scale": 1.2}), encoding="utf-8")
    mgr = SettingsManager(path)
    assert mgr.scale == 1.2
    assert mgr.opacity == 0.96


def test_reset(tmp_path):
    mgr = SettingsManager(tmp_path / "s.json")
    mgr.update(scale=1.5, language="de-DE")
    seen = []
    mgr.add_listener(lambda s, c: seen.append(c))
    mgr.reset()
    assert mgr.scale == 1.0 and mgr.language == "fr-FR"
    assert "scale" in seen[0] and "language" in seen[0]


def test_listener_failure_does_not_break_update(tmp_path):
    mgr = SettingsManager(tmp_path / "s.json")

    def boom(settings, changed):
        raise RuntimeError("listener cassé")

    mgr.add_listener(boom)
    ok = []
    mgr.add_listener(lambda s, c: ok.append(c))
    assert mgr.update(scale=1.2) == {"scale"}
    assert ok == [{"scale"}]


def test_languages_catalogue():
    assert "fr-FR" in LANGUAGES
    assert len(LANGUAGES) == len(set(LANGUAGES))


def test_settings_attribute_access(tmp_path):
    mgr = SettingsManager(tmp_path / "s.json")
    assert mgr.scale == 1.0
    with pytest.raises(AttributeError):
        _ = mgr.inconnu

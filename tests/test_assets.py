"""Vérifie la cohérence des livrables : icône, packaging, README, checklist."""

from __future__ import annotations

import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_icon_files_are_valid():
    ico = ROOT / "assets" / "icon.ico"
    assert ico.exists() and ico.stat().st_size > 5000
    data = ico.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data, 0)
    assert (reserved, kind) == (0, 1)  # 0 = ICO, 1 = type icône
    assert count >= 5  # 16, 24, 32, 48, 64, 128, 256
    png = ROOT / "assets" / "icon.png"
    assert png.exists() and png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_pyinstaller_spec_contents():
    spec = read("packaging/clavier_visuel.spec")
    for needle in (
        "clavier_visuel.py",
        "lexique_fr.tsv",
        "icon.ico",
        "version_info.txt",
        "console=False",
        "CLAVIER_FULL",
        "faster_whisper",
        "ui.main_window",
    ):
        assert needle in spec, needle


def test_version_info_resource():
    text = read("packaging/version_info.txt")
    for needle in ("Clavier Visuel FR", "ClavierVisuel.exe", "1.0.0.0", "040C04B0"):
        assert needle in text, needle


def test_build_script_steps():
    text = read("packaging/build_windows.ps1")
    for needle in ("PyInstaller", "clavier_visuel.spec", "requirements-dev.txt",
                   "requirements-dictation.txt", "--self-test", "ClavierVisuel.exe"):
        assert needle in text, needle


def test_install_script_features():
    text = read("packaging/install.ps1")
    for needle in ("Programs\\ClavierVisuel", "StartWithWindows", "Startup",
                   "GetFolderPath(\"Programs\")", "CreateShortcut", "UninstallString"):
        assert needle in text, needle


def test_uninstall_script_exists():
    text = read("packaging/uninstall.ps1")
    assert "Remove-Item" in text and "ClavierVisuel" in text


def test_inno_setup_script():
    text = read("packaging/installer.iss")
    for needle in ("[Files]", "ClavierVisuel.exe", "[Icons]", "userstartup", "SetupIconFile"):
        assert needle in text, needle


def test_readme_is_complete():
    text = read("README.md")
    for needle in (
        "Installation sur Windows 11",
        "Raccourcis et gestes",
        "Dictée vocale : moteur, limites",
        "Presse-papiers",
        "Correcteur orthographique",
        "Confidentialité",
        "Dépannage",
        "faster-whisper",
        "tout est local",
        "ClavierVisuel.exe",
        "install.ps1",
        "%APPDATA%\\ClavierVisuel",
    ):
        assert needle.lower() in text.lower(), needle
    assert len(text) > 8000


def test_manual_checklist_covers_required_targets():
    text = read("docs/MANUAL_TEST_WINDOWS11.md")
    for needle in ("Windows 11", "Bloc-notes", "Navigateur", "Word", "Outlook",
                   "tactile", "Multi-écrans", "Redémarrage", "vierge", "sans Python"):
        assert needle.lower() in text.lower(), needle


def test_architecture_doc():
    text = read("docs/ARCHITECTURE.md")
    for needle in ("KeyInjector", "SendInput", "WS_EX_NOACTIVATE",
                   "WindowDoesNotAcceptFocus", "DictationController", "shutdown",
                   "ClipboardHistory", "SuggestionEngine"):
        assert needle in text, needle


def test_requirements_files():
    assert "PySide6-Essentials" in read("requirements.txt")
    assert "faster-whisper" in read("requirements-dictation.txt")
    assert "pyinstaller" in read("requirements-dev.txt")
    assert "PySide6-Essentials" in read("pyproject.toml")


def test_lexicon_license_notice():
    text = read("correction/data/LICENCE-LEXIQUE.md")
    assert "Lexique 3.83" in text
    assert "CC BY-SA 4.0" in text


def test_lexicon_data_file_present():
    path = ROOT / "correction" / "data" / "lexique_fr.tsv"
    assert path.exists()
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 80_000
    assert lines[0].split("\t")[0]


def test_entry_points_exist():
    for name in ("main.py", "clavier_visuel.py", "app/__main__.py", "app/main.py"):
        assert (ROOT / name).exists(), name


def test_docs_directory_files():
    for name in ("ARCHITECTURE.md", "MANUAL_TEST_WINDOWS11.md", "TEST_REPORT.md"):
        assert (ROOT / "docs" / name).exists(), name

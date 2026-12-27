# -*- mode: python ; coding: utf-8 -*-
"""Spécification PyInstaller one-file pour Clavier Visuel FR.

Construction (Windows) :
    pyinstaller --noconfirm --clean packaging\\clavier_visuel.spec

Variante complète avec dictée embarquée (faster-whisper + sounddevice) :
    set CLAVIER_FULL=1
    pyinstaller --noconfirm --clean packaging\\clavier_visuel.spec
"""

import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
FULL = os.environ.get("CLAVIER_FULL", "") not in ("", "0", "false", "False")

datas = [
    (str(ROOT / "correction" / "data" / "lexique_fr.tsv"), "correction/data"),
    (str(ROOT / "assets" / "icon.ico"), "assets"),
    (str(ROOT / "assets" / "icon.png"), "assets"),
]

hiddenimports = [
    "clipboard.watcher",
    "dictation.controller",
    "input.win_backend",
    "ui.win",
    "ui.main_window",
    "ui.clipboard_panel",
    "ui.settings_panel",
    "ui.suggestion_bar",
    "ui.widgets",
    "ui.theme",
]

excludes = [
    "tkinter",
    "unittest",
    "pydoc",
    "test",
    "pytest",
    "pytest_timeout",
    "PIL",
]

if not FULL:
    # Build léger : la dictée affiche un message clair invitant à installer
    # faster-whisper (ou à utiliser la variante « full »).
    excludes += ["faster_whisper", "ctranslate2", "sounddevice", "numpy", "av", "tokenizers",
                 "onnxruntime", "huggingface_hub"]
else:
    hiddenimports += ["faster_whisper", "sounddevice"]

a = Analysis(
    [str(ROOT / "clavier_visuel.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ClavierVisuel",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "icon.ico"),
    version=str(ROOT / "packaging" / "version_info.txt"),
)

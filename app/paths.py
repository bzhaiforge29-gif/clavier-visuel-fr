"""Chemins de données et de ressources (compatibles PyInstaller one-file)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from app.version import APP_NAME


def resource_path(*parts: str) -> Path:
    """Retourne le chemin d'une ressource embarquée.

    En exécutable PyInstaller one-file, les données sont extraites dans
    ``sys._MEIPASS`` ; en développement, la racine est le dossier du projet.
    """
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base).joinpath(*parts)
    return Path(__file__).resolve().parent.parent.joinpath(*parts)


def app_data_dir() -> Path:
    """Dossier de données utilisateur : %APPDATA%\\ClavierVisuel (Windows)."""
    override = os.environ.get("CLAVIER_VISUEL_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_NAME
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "clavier-visuel"


def ensure_app_data_dir() -> Path:
    d = app_data_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def settings_path() -> Path:
    return app_data_dir() / "settings.json"


def clipboard_path() -> Path:
    return app_data_dir() / "clipboard.json"


def personal_lexicon_path() -> Path:
    return app_data_dir() / "lexique_personnel.json"


def models_dir() -> Path:
    return app_data_dir() / "models"


def lock_path() -> Path:
    return app_data_dir() / "instance.lock"

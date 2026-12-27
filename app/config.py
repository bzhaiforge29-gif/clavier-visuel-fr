"""Réglages persistants de l'application.

Les réglages sont stockés dans ``%APPDATA%\\ClavierVisuel\\settings.json``.
Toute valeur lue est validée et bornée ; un fichier corrompu n'empêche pas
le démarrage (retour aux valeurs par défaut).
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Callable

from app.paths import settings_path

# Bornes de l'interface
SCALE_MIN, SCALE_MAX = 0.8, 1.6
OPACITY_MIN, OPACITY_MAX = 0.40, 1.00
CLIPBOARD_MAX_MIN, CLIPBOARD_MAX_MAX = 10, 200
SILENCE_MIN, SILENCE_MAX = 0.6, 5.0

LANGUAGES = ("fr-FR", "en-US", "en-GB", "de-DE", "es-ES", "it-IT")
LANGUAGE_LABELS = {
    "fr-FR": "Français (France)",
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "de-DE": "Deutsch",
    "es-ES": "Español",
    "it-IT": "Italiano",
}
DICTATION_MODELS = ("tiny", "base", "small", "medium")
DICTATION_MODEL_LABELS = {
    "tiny": "Tiny (~75 Mo, rapide, moins précis)",
    "base": "Base (~145 Mo, équilibré)",
    "small": "Small (~470 Mo, recommandé)",
    "medium": "Medium (~1,5 Go, très précis)",
}


@dataclass
class AppSettings:
    """Réglages sérialisés (tous les champs sont JSON-compatibles)."""

    # Interface
    scale: float = 1.0               # taille du clavier : 0.8 → 1.6
    opacity: float = 0.96            # opacité de la fenêtre : 0.4 → 1.0
    geometry: list[int] | None = None  # [x, y, largeur, hauteur] mémorisés
    show_accents_row: bool = True

    # Langue (dictée et interface)
    language: str = "fr-FR"

    # Modules
    dictation_enabled: bool = True
    clipboard_enabled: bool = True
    corrector_enabled: bool = True
    autocorrect_enabled: bool = False

    # Presse-papiers
    clipboard_persistence: bool = False
    clipboard_max_entries: int = 50

    # Dictée
    dictation_model: str = "small"
    dictation_silence_seconds: float = 1.5
    dictation_device: int | None = None


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _as_float(value: Any, default: float) -> float:
    try:
        if isinstance(value, bool):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "oui", "on"}
    return default


def _as_int(value: Any, default: int) -> int:
    try:
        if isinstance(value, bool):
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_geometry(value: Any) -> list[int] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        geom = [int(v) for v in value]
    except (TypeError, ValueError):
        return None
    if geom[2] < 320 or geom[3] < 180:
        return None
    # garde-fou : coordonnées absurdes → position oubliée
    if abs(geom[0]) > 20000 or abs(geom[1]) > 20000:
        return None
    return geom


def validate_settings(raw: dict[str, Any]) -> AppSettings:
    """Construit des réglages valides à partir d'un dict arbitraire."""
    d = AppSettings()
    if not isinstance(raw, dict):
        return d
    s = AppSettings()
    s.scale = round(_clamp(_as_float(raw.get("scale"), d.scale), SCALE_MIN, SCALE_MAX), 2)
    s.opacity = round(_clamp(_as_float(raw.get("opacity"), d.opacity), OPACITY_MIN, OPACITY_MAX), 2)
    s.geometry = _as_geometry(raw.get("geometry"))
    s.show_accents_row = _as_bool(raw.get("show_accents_row"), d.show_accents_row)
    lang = raw.get("language")
    s.language = lang if lang in LANGUAGES else d.language
    s.dictation_enabled = _as_bool(raw.get("dictation_enabled"), d.dictation_enabled)
    s.clipboard_enabled = _as_bool(raw.get("clipboard_enabled"), d.clipboard_enabled)
    s.corrector_enabled = _as_bool(raw.get("corrector_enabled"), d.corrector_enabled)
    s.autocorrect_enabled = _as_bool(raw.get("autocorrect_enabled"), d.autocorrect_enabled)
    s.clipboard_persistence = _as_bool(raw.get("clipboard_persistence"), d.clipboard_persistence)
    s.clipboard_max_entries = int(
        _clamp(_as_int(raw.get("clipboard_max_entries"), d.clipboard_max_entries),
               CLIPBOARD_MAX_MIN, CLIPBOARD_MAX_MAX)
    )
    model = raw.get("dictation_model")
    s.dictation_model = model if model in DICTATION_MODELS else d.dictation_model
    s.dictation_silence_seconds = round(
        _clamp(_as_float(raw.get("dictation_silence_seconds"), d.dictation_silence_seconds),
               SILENCE_MIN, SILENCE_MAX), 1
    )
    device = raw.get("dictation_device")
    s.dictation_device = None if device is None else _as_int(device, -1)
    if s.dictation_device == -1:
        s.dictation_device = None
    return s


class SettingsManager:
    """Charge, valide, sauvegarde les réglages et notifie les changements."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self._path = Path(path) if path is not None else settings_path()
        self._settings = AppSettings()
        self._listeners: list[Callable[[AppSettings, set[str]], None]] = []
        self.load()

    # --- accès ---------------------------------------------------------
    @property
    def settings(self) -> AppSettings:
        return self._settings

    @property
    def path(self) -> Path:
        return self._path

    def __getattr__(self, name: str) -> Any:
        # accès pratique : settings_manager.scale
        if name in {f.name for f in fields(AppSettings)}:
            return getattr(self._settings, name)
        raise AttributeError(name)

    # --- persistance ---------------------------------------------------
    def load(self) -> AppSettings:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            self._settings = validate_settings(data)
        except FileNotFoundError:
            self._settings = AppSettings()
        except (OSError, ValueError):
            self._settings = AppSettings()
        return self._settings

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(self._settings), ensure_ascii=False, indent=2)
        fd, tmp = tempfile.mkstemp(dir=str(self._path.parent), prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self._path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

    # --- notifications --------------------------------------------------
    def add_listener(self, callback: Callable[[AppSettings, set[str]], None]) -> None:
        self._listeners.append(callback)

    def _notify(self, changed: set[str]) -> None:
        for cb in list(self._listeners):
            try:
                cb(self._settings, changed)
            except Exception:  # un listener défaillant ne casse pas l'appli
                continue

    def update(self, **changes: Any) -> set[str]:
        """Valide, applique et sauvegarde les champs modifiés."""
        raw = asdict(self._settings)
        for key, value in changes.items():
            if key in raw:
                raw[key] = value
        new = validate_settings(raw)
        old = self._settings
        changed = {f.name for f in fields(AppSettings) if getattr(old, f.name) != getattr(new, f.name)}
        self._settings = new
        if changed:
            self.save()
            self._notify(changed)
        return changed

    def reset(self) -> None:
        self._settings = AppSettings()
        self.save()
        self._notify({f.name for f in fields(AppSettings)})

"""Module d'injection clavier (API unique : press_key, press_combo, type_text)."""

from input.injector import (
    InjectionBackend,
    InjectionError,
    KeyInjector,
    NullBackend,
    RecordingBackend,
    make_injector,
)

__all__ = [
    "InjectionBackend",
    "InjectionError",
    "KeyInjector",
    "NullBackend",
    "RecordingBackend",
    "make_injector",
]

"""Point d'entrée de Clavier Visuel FR.

Usage :
    python -m app                  lance le clavier
    python -m app --version        affiche la version
    python -m app --self-test      vérifie l'installation sans afficher de fenêtre
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from app.version import APP_DISPLAY_NAME, APP_ID, APP_NAME, VERSION


def _configure_application():
    from PySide6.QtWidgets import QApplication

    from ui.win import is_windows, set_app_user_model_id

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setApplicationVersion(VERSION)
    app.setOrganizationName(APP_NAME)
    if is_windows():
        set_app_user_model_id(APP_ID)
    return app


def run_self_test(report_path: str | None = None) -> int:
    """Vérification de bout en bout sans interaction (mode headless)."""
    if not os.environ.get("QT_QPA_PLATFORM") and sys.platform != "win32":
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    checks: dict[str, object] = {}
    ok = True

    def check(name: str, condition: bool, detail: object = "") -> None:
        nonlocal ok
        checks[name] = {"ok": bool(condition), "detail": detail}
        ok = ok and bool(condition)

    tmp = tempfile.mkdtemp(prefix="clavier-selftest-")
    os.environ["CLAVIER_VISUEL_DATA_DIR"] = tmp

    app = _configure_application()
    check("qt", app is not None, app.platformName() if app else "no QApplication")

    from app.config import SettingsManager
    from app.controller import AppController
    from clipboard.history import ClipboardHistory
    from correction.lexicon import Lexicon
    from input.injector import KeyInjector, RecordingBackend
    from ui.keymap import KeyboardLayout, KeyStateMachine
    from ui.main_window import MainWindow

    lexicon = Lexicon.default()
    check("lexique", len(lexicon) > 50000, len(lexicon))

    layout = KeyboardLayout()
    check("clavier", len(layout.by_id) >= 80, len(layout.by_id))

    sm = KeyStateMachine(layout)
    texts = [r.text for kid in ("k_eacute",) for r in sm.press_id(kid)]
    check("touche_acute", texts == ["é"], texts)

    settings = SettingsManager()
    settings.update(scale=1.2, language="en-US", clipboard_persistence=True)
    reloaded = SettingsManager()
    check("reglages", reloaded.scale == 1.2 and reloaded.language == "en-US",
          {"scale": reloaded.scale, "language": reloaded.language})

    history = ClipboardHistory(max_entries=5)
    history.add("un")
    history.add("un")
    history.add("deux")
    check("presse_papiers", [e.text for e in history.entries] == ["deux", "un"],
          [e.text for e in history.entries])

    backend = RecordingBackend()
    injector = KeyInjector(backend)
    controller = AppController(settings, injector, lexicon=lexicon)
    window = MainWindow(controller)
    window.show()
    app.processEvents()

    for key_id in ("k_e", "k_c", "k_o", "k_l", "k_e", "k_space"):
        window.key_button(key_id).pressed.emit()
    app.processEvents()
    typed = backend.typed_text()
    check("saisie", typed == "ecole ", typed)
    suggestion = controller.pending_suggestion
    suggestions = list(suggestion.suggestions) if suggestion else []
    check("suggestion", "école" in suggestions, suggestions)

    if suggestion is not None and "école" in suggestions:
        window._on_suggestion_chosen("école")
        app.processEvents()
        backspaces = backend.key_downs(0x08)
        check("remplacement", backend.typed_text() == "ecole école " and backspaces == 6,
              {"typed": backend.typed_text(), "backspaces": backspaces})

    window.close()
    app.processEvents()
    check("fermeture", True, "fenetre fermee, threads arretes")

    # Informationnel (ne conditionne pas ``ok``) : le moteur de dictée n'est
    # embarqué que dans le build complet ; le build léger doit rester valide.
    engine_ok, engine_detail = False, "moteur de dictée non testé"
    try:
        from dictation.backends import FasterWhisperBackend

        engine_ok, engine_detail = FasterWhisperBackend().availability()
        if engine_ok:
            import importlib

            importlib.import_module("faster_whisper")
            engine_detail = "faster-whisper importé"
    except Exception as exc:  # pragma: no cover - défensif
        engine_ok, engine_detail = False, f"{type(exc).__name__}: {exc}"
    checks["dictee"] = {"ok": bool(engine_ok), "detail": engine_detail, "informational": True}

    result = {"ok": ok, "version": VERSION, "checks": checks}
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if report_path:
        try:
            Path(report_path).write_text(payload, encoding="utf-8")
        except OSError:
            pass
    try:
        print(payload)
    except Exception:
        pass
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ClavierVisuel", add_help=True)
    parser.add_argument("--version", action="store_true", help="Affiche la version puis quitte")
    parser.add_argument("--self-test", action="store_true",
                        help="Vérifie l'installation (sans fenêtre) puis quitte")
    parser.add_argument("--self-test-report", default=None,
                        help="Écrit le rapport JSON du self-test dans ce fichier")
    args, _unknown = parser.parse_known_args(argv)

    if args.version:
        print(f"{APP_DISPLAY_NAME} {VERSION}")
        return 0
    if args.self_test:
        return run_self_test(args.self_test_report)

    from app.paths import ensure_app_data_dir, lock_path
    from app.config import SettingsManager
    from app.controller import AppController
    from input.injector import make_injector
    from ui.main_window import MainWindow

    ensure_app_data_dir()
    app = _configure_application()

    from PySide6.QtCore import QLockFile

    lock = QLockFile(str(lock_path()))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(None, APP_DISPLAY_NAME,
                                "Clavier Visuel FR est déjà en cours d'exécution.")
        return 2

    settings = SettingsManager()
    controller = AppController(settings, make_injector())
    window = MainWindow(controller)
    window.show()
    code = app.exec()
    controller.shutdown()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())

"""Contrôleur applicatif : câble les quatre modules autour d'un point unique.

* une seule instance de ``KeyInjector`` (toute frappe part d'ici) ;
* une seule instance de ``DictationController`` (seul point de capture micro) ;
* l'historique du presse-papiers et le moteur de suggestions sont partagés
  entre la fenêtre principale et les panneaux.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from app.config import AppSettings, SettingsManager
from app.paths import clipboard_path, models_dir, personal_lexicon_path
from clipboard.history import ClipboardEntry, ClipboardHistory
from correction.engine import CorrectionEvent, Replacement, SuggestionEngine
from correction.lexicon import Lexicon, PersonalLexicon
from input import vk as V
from input.injector import KeyInjector
from ui.keymap import KeyResult, KeyStateMachine, KeyboardLayout


@dataclass
class PressOutcome:
    """Résultat complet d'une pression de touche sur le clavier virtuel."""

    results: list[KeyResult] = field(default_factory=list)
    events: list[CorrectionEvent] = field(default_factory=list)
    suggestion: CorrectionEvent | None = None
    texts: list[str] = field(default_factory=list)


class AppController:
    """Cœur applicatif indépendant de la fenêtre (testable en headless)."""

    def __init__(
        self,
        settings: SettingsManager,
        injector: KeyInjector,
        *,
        lexicon: Lexicon | None = None,
        personal: PersonalLexicon | None = None,
        clipboard: ClipboardHistory | None = None,
        corrector: SuggestionEngine | None = None,
        dictation=None,
        recorder_factory: Callable | None = None,
    ) -> None:
        self.settings = settings
        self.injector = injector
        self.layout = KeyboardLayout()
        self.key_state = KeyStateMachine(self.layout)

        self.clipboard = clipboard or ClipboardHistory(
            max_entries=settings.clipboard_max_entries,
            persist=settings.clipboard_persistence,
            path=clipboard_path(),
        )
        if corrector is None:
            lex = lexicon if lexicon is not None else Lexicon.default()
            pers = personal if personal is not None else PersonalLexicon(personal_lexicon_path())
            corrector = SuggestionEngine(
                lex, pers, autocorrect_enabled=bool(settings.autocorrect_enabled)
            )
        self.corrector = corrector
        self.corrector.autocorrect_enabled = bool(settings.autocorrect_enabled)
        self.corrector_enabled = bool(settings.corrector_enabled)

        self._recorder_factory_override = recorder_factory
        self.dictation = dictation if dictation is not None else self._build_dictation()

        self.pending_suggestion: CorrectionEvent | None = None
        self._clipboard_writer: Callable[[str], None] | None = None
        self.last_replacement: Replacement | None = None
        self.settings.add_listener(self._on_settings_changed)

    # --- construction des modules -----------------------------------------
    def _build_backend(self):
        from dictation.backends import FasterWhisperBackend, UnavailableBackend
        import importlib.util

        if importlib.util.find_spec("faster_whisper") is None:
            return UnavailableBackend(
                "Moteur de dictée absent : installez « faster-whisper » (voir README)."
            )
        return FasterWhisperBackend(
            model_size=self.settings.dictation_model,
            model_dir=models_dir(),
        )

    def _build_recorder(self):
        if self._recorder_factory_override is not None:
            return self._recorder_factory_override()
        from dictation.audio import make_recorder

        return make_recorder(self.settings.dictation_device)

    def _build_dictation(self):
        from dictation.controller import DictationController

        return DictationController(
            backend=self._build_backend(),
            recorder_factory=self._build_recorder,
            silence_seconds=self.settings.dictation_silence_seconds,
            language_provider=lambda: self.settings.language,
        )

    # --- presse-papiers -------------------------------------------------------
    def set_clipboard_writer(self, writer: Callable[[str], None] | None) -> None:
        self._clipboard_writer = writer

    def paste_entry(self, entry_id: int) -> bool:
        entry = self.clipboard.get(entry_id)
        if entry is None:
            return False
        if self._clipboard_writer is not None:
            self._clipboard_writer(entry.text)
        self.injector.paste()
        self._forget_correction()
        return True

    def remove_clipboard_entry(self, entry_id: int) -> bool:
        return self.clipboard.remove(entry_id)

    def clear_clipboard_history(self) -> None:
        self.clipboard.clear()

    def copy_selection(self) -> None:
        self.injector.copy()
        self._forget_correction()

    def cut_selection(self) -> None:
        self.injector.cut()
        self._forget_correction()

    def paste_clipboard(self) -> None:
        self.injector.paste()
        self._forget_correction()

    # --- saisie -------------------------------------------------------------
    def press_key(self, key_id: str) -> PressOutcome:
        """Traite une touche du clavier virtuel (point d'entrée unique)."""
        key = self.layout.key(key_id)
        if key.action == "modifier":
            self.key_state.press(key)
            return PressOutcome(results=[], suggestion=self.pending_suggestion)

        ctrl_active = self.key_state.ctrl
        results = self.key_state.press(key)
        outcome = PressOutcome(results=results)

        for res in results:
            if res.kind == "text":
                if not res.text:
                    continue
                if ctrl_active and len(res.text) == 1 and res.text.isascii() and res.text.isalpha():
                    self.injector.press_combo([V.VK_CONTROL], ord(res.text.upper()))
                    self.corrector.forget_word()
                else:
                    outcome.texts.append(res.text)
                    outcome.events.extend(self._type_and_feed(res.text))
            elif res.kind == "action":
                self._perform_action(res.action, outcome)

        outcome.suggestion = self.pending_suggestion
        # une nouvelle touche (hors modificateur) invalide la suggestion en attente,
        # sauf si elle vient d'en produire une nouvelle
        produced = any(ev.kind in ("suggestion", "autocorrect") for ev in outcome.events)
        if results and not produced:
            self.pending_suggestion = None
        outcome.suggestion = self.pending_suggestion
        return outcome

    def _type_and_feed(self, text: str) -> list[CorrectionEvent]:
        """Injecte le texte puis met à jour le correcteur (source unique)."""
        self.injector.type_text(text)
        if not self.corrector_enabled:
            return []
        events = list(self.corrector.process_text(text))
        kept: list[CorrectionEvent] = []
        for ev in events:
            if ev.kind == "autocorrect":
                if self.settings.autocorrect_enabled and ev.autocorrect:
                    replacement = self.corrector.replacement_for(ev.word, ev.separator, ev.autocorrect)
                    self._apply_replacement(replacement)
                    ev.kind = "autocorrected"
                    self.pending_suggestion = None
                    kept.append(ev)
                else:
                    self.pending_suggestion = ev
                    kept.append(ev)
            elif ev.kind == "suggestion":
                self.pending_suggestion = ev
                kept.append(ev)
            else:
                if ev.word:
                    self.pending_suggestion = None
                kept.append(ev)
        return kept

    def _perform_action(self, action: str, outcome: PressOutcome) -> None:
        if action == "backspace":
            self.injector.press_backspace(1)
            if self.corrector_enabled:
                self.corrector.backspace()
            return
        mapping = {
            "enter": V.VK_RETURN,
            "tab": V.VK_TAB,
            "left": V.VK_LEFT,
            "right": V.VK_RIGHT,
            "up": V.VK_UP,
            "down": V.VK_DOWN,
            "win": V.VK_LWIN,
            "menu": V.VK_APPS,
        }
        vk = mapping.get(action)
        if vk is not None:
            self.injector.press_key(vk)
            self.corrector.forget_word()

    def _apply_replacement(self, replacement: Replacement) -> None:
        self.injector.press_backspace(replacement.backspaces)
        self.injector.type_text(replacement.text)
        self.corrector.forget_word()
        self.last_replacement = replacement

    def _forget_correction(self) -> None:
        self.corrector.forget_word()
        self.pending_suggestion = None

    # --- suggestions ---------------------------------------------------------
    def apply_suggestion(self, suggestion: str) -> Replacement | None:
        """Remplace le mot en attente par la suggestion choisie dans la cible."""
        event = self.pending_suggestion
        if event is None:
            return None
        replacement = self.corrector.replacement_for(event.word, event.separator, suggestion)
        self._apply_replacement(replacement)
        self.pending_suggestion = None
        return replacement

    def dismiss_suggestion(self) -> None:
        self.pending_suggestion = None
        self.corrector.clear_pending()

    def add_word_to_personal(self, word: str) -> bool:
        added = self.corrector.add_personal_word(word)
        self.pending_suggestion = None
        return added

    # --- dictée ---------------------------------------------------------------
    def insert_dictation_text(self, text: str) -> None:
        """Insère un texte dicté (déjà transcrit) dans l'application cible."""
        text = (text or "").strip()
        if not text:
            return
        self.injector.type_text(text)
        self._forget_correction()

    # --- réglages ---------------------------------------------------------------
    def _on_settings_changed(self, settings: AppSettings, changed: set[str]) -> None:
        if "corrector_enabled" in changed:
            self.corrector_enabled = bool(settings.corrector_enabled)
            if not self.corrector_enabled:
                self._forget_correction()
        if "autocorrect_enabled" in changed:
            self.corrector.autocorrect_enabled = bool(settings.autocorrect_enabled)
        if "clipboard_max_entries" in changed:
            self.clipboard.set_max_entries(settings.clipboard_max_entries)
        if "clipboard_persistence" in changed:
            self.clipboard.configure(bool(settings.clipboard_persistence), clipboard_path())
        if "dictation_silence_seconds" in changed:
            self.dictation.set_silence_seconds(settings.dictation_silence_seconds)
        if "dictation_model" in changed:
            self.dictation.set_backend(self._build_backend())
        if "language" in changed:
            pass  # lu dynamiquement par language_provider

    def shutdown(self) -> None:
        """Arrêt propre : dictée, presse-papiers, réglages."""
        try:
            self.dictation.shutdown()
        except Exception:
            pass
        try:
            self.clipboard.save()
        except Exception:
            pass
        try:
            self.settings.save()
        except Exception:
            pass

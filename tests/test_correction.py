"""Tests du moteur de suggestions et d'autocorrection (hors-ligne)."""

from __future__ import annotations

import pytest

from correction.engine import (
    AUTOCORRECT_MAP,
    CorrectionEvent,
    Replacement,
    SuggestionEngine,
    adapt_case,
    damerau_levenshtein,
)
from correction.lexicon import CompositeLexicon, Lexicon, PersonalLexicon, fold


# --- lexique -------------------------------------------------------------------
def test_fold_removes_accents_and_ligatures():
    assert fold("École") == "ecole"
    assert fold("Cœur") == "coeur"
    assert fold("Æther") == "aether"
    assert fold("Ça") == "ca"
    assert fold("Noël") == "noel"


def test_lexicon_contains_common_words(lexicon):
    assert len(lexicon) > 80_000
    for word in ("école", "bonjour", "maison", "fenêtre", "être", "beaucoup", "cœur"):
        assert lexicon.contains(word), word
    assert lexicon.contains("ÉCOLE")
    assert not lexicon.contains("xyzxyz")
    assert lexicon.frequency("de") > lexicon.frequency("xylophone")


def test_lexicon_frequency_ordering(lexicon):
    assert lexicon.frequency("ecole") == 0.0


def test_personal_lexicon_persists(tmp_path):
    path = tmp_path / "perso.json"
    p = PersonalLexicon(path)
    assert p.add("Thibo") is True
    assert p.add("thibo") is False
    assert "thibo" in p
    p2 = PersonalLexicon(path)
    assert "Thibo" in p2
    assert p2.remove("thibo") is True
    assert len(PersonalLexicon(path)) == 0


def test_personal_lexicon_rejects_non_words(tmp_path):
    p = PersonalLexicon(tmp_path / "p.json")
    assert p.add("") is False
    assert p.add("123") is False
    assert p.add("  ") is False


def test_composite_lexicon_prioritises_personal(lexicon):
    comp = CompositeLexicon(lexicon, PersonalLexicon(words=["Thibo"]))
    assert comp.contains("thibo")
    assert comp.frequency("thibo") == 1e6


# --- distance d'édition ------------------------------------------------------------------
def test_damerau_levenshtein():
    assert damerau_levenshtein("ecole", "ecole") == 0
    assert damerau_levenshtein("ecole", "ecolle") == 1
    assert damerau_levenshtein("maison", "maison") == 0
    assert damerau_levenshtein("bsiou", "bisou") == 1  # transposition
    assert damerau_levenshtein("", "abc", 3) == 3
    assert damerau_levenshtein("abc", "xyz", 2) == 3  # plafonné à max_dist+1
    assert damerau_levenshtein("chat", "chien", 2) == 3
    assert damerau_levenshtein("a", "a") == 0


def test_adapt_case():
    assert adapt_case("école", "Ecole") == "École"
    assert adapt_case("école", "ECOLE") == "ÉCOLE"
    assert adapt_case("école", "ecole") == "école"
    assert adapt_case("beaucoup", "Bcp") == "Beaucoup"


# --- suggestions ------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def engine_factory():
    lex = Lexicon.default()

    def make(**kwargs):
        return SuggestionEngine(lex, **kwargs)

    return make


def test_suggest_ecole_restores_accent(engine_factory):
    eng = engine_factory()
    suggestions = eng.suggest("ecole")
    assert suggestions[0] == "école"
    assert len(suggestions) <= 5
    assert "école" in suggestions


def test_suggest_coeur_ligature(engine_factory):
    eng = engine_factory()
    assert eng.suggest("coeur")[0] == "cœur"


def test_suggest_typo_distance_1(engine_factory):
    eng = engine_factory()
    top = eng.suggest("maisson")[:3]
    assert "maison" in top
    top = eng.suggest("fenetre")[:2]
    assert "fenêtre" in top
    assert eng.suggest("vraimment")[0] == "vraiment"


def test_suggest_eleve(engine_factory):
    eng = engine_factory()
    top = eng.suggest("eleve")[:2]
    assert "élève" in top or "élevé" in top
    assert set(top) <= {"élève", "élevé"}


def test_suggest_max_five(engine_factory):
    eng = engine_factory()
    assert len(eng.suggest("ordinateurr")) <= 5


def test_suggest_unknown_word_returns_empty_or_short(engine_factory):
    eng = engine_factory()
    assert eng.suggest("xqjkwvz") == []
    assert eng.suggest("") == []


def test_valid_word_no_suggestion(engine_factory):
    eng = engine_factory()
    ev = eng.process_text("bonjour ")[0]
    assert ev.kind == "none" and ev.accepted is True


def test_suggest_case_insensitive_input(engine_factory):
    eng = engine_factory()
    assert eng.suggest("Ecole")[0] == "école"


# --- flux de frappe ------------------------------------------------------------------------------
def test_process_text_valid_word_accepted(engine_factory):
    eng = engine_factory()
    events = eng.process_text("bonjour ")
    assert len(events) == 1
    assert events[0].kind == "none"
    assert events[0].accepted is True
    assert events[0].suggestions == []


def test_process_text_unknown_word_flagged(engine_factory):
    eng = engine_factory()
    events = eng.process_text("ecole ")
    assert len(events) == 1
    ev = events[0]
    assert ev.kind == "suggestion"
    assert ev.word == "ecole"
    assert ev.separator == " "
    assert ev.accepted is False
    assert ev.suggestions[0] == "école"
    assert eng.pending_event is ev


def test_process_text_punctuation_separator(engine_factory):
    eng = engine_factory()
    events = eng.process_text("vraimment!")
    assert events[-1].separator == "!"
    assert events[-1].suggestions[0] == "vraiment"


def test_process_text_elisions_not_flagged(engine_factory):
    eng = engine_factory()
    for phrase in ("j'ai ", "c'est ", "l'école ", "aujourd'hui ", "qu'il ", "peut-être "):
        events = eng.process_text(phrase)
        assert all(e.kind == "none" for e in events), (phrase, events)


def test_process_text_numbers_ignored(engine_factory):
    eng = engine_factory()
    events = eng.process_text("abc123 ")
    assert events[0].kind == "none"


def test_process_text_single_letters_ignored(engine_factory):
    eng = engine_factory()
    for phrase in ("a ", "y "):
        events = eng.process_text(phrase)
        assert all(e.accepted is True and e.suggestions == [] for e in events)


def test_backspace_updates_buffer(engine_factory):
    eng = engine_factory()
    eng.process_text("ecol")
    assert eng.current_word == "ecol"
    eng.backspace()
    eng.process_text("le ")
    assert eng.pending_event is not None
    assert eng.pending_event.word == "ecole"


def test_word_without_separator_then_validation(engine_factory):
    eng = engine_factory()
    assert eng.process_text("ecole") == []
    ev = eng.check_word(" ")
    assert ev is not None and ev.word == "ecole"


def test_reset_and_forget(engine_factory):
    eng = engine_factory()
    eng.process_text("ecol")
    eng.forget_word()
    assert eng.current_word == ""
    eng.process_text("ecole ")
    eng.reset()
    assert eng.pending_event is None


# --- remplacement ----------------------------------------------------------------------------------
def test_replacement_for_includes_separator(engine_factory):
    eng = engine_factory()
    r = eng.replacement_for("ecole", " ", "école")
    assert r == Replacement(backspaces=6, text="école ")
    r2 = eng.replacement_for("Ecole", " ", "école")
    assert r2.text == "École "
    r3 = eng.replacement_for("ECOLE", "!", "école")
    assert r3.backspaces == 6 and r3.text == "ÉCOLE!"


# --- autocorrection ---------------------------------------------------------------------------------
def test_autocorrect_map_common_typos(engine_factory):
    eng = engine_factory()
    events = eng.process_text("bcp ")
    ev = events[0]
    assert ev.kind == "autocorrect"
    assert ev.autocorrect == "beaucoup"
    assert AUTOCORRECT_MAP["bcp"] == "beaucoup"


def test_autocorrect_preserves_case(engine_factory):
    eng = engine_factory()
    ev = eng.process_text("Tjs ")[0]
    assert ev.kind == "autocorrect" and ev.autocorrect == "Toujours"


def test_autocorrect_custom_map(engine_factory):
    eng = engine_factory(autocorrect_map={"mdrr": "mort de rire"})
    ev = eng.process_text("mdrr ")[0]
    assert ev.kind == "autocorrect" and ev.autocorrect == "mort de rire"
    # un mot correct du dictionnaire n'est jamais autocorrigé
    ev2 = eng.process_text("bonjour ")[0]
    assert ev2.kind == "none"


# --- lexique personnel ------------------------------------------------------------------------------
def test_personal_word_never_corrected(lexicon, tmp_path):
    personal = PersonalLexicon(tmp_path / "perso.json")
    eng = SuggestionEngine(lexicon, personal)
    first = eng.process_text("thibo ")[0]
    assert first.accepted is False  # inconnu au départ
    assert eng.add_personal_word("Thibo") is True
    assert eng.process_text("thibo ")[0].kind == "none"  # plus jamais corrigé
    assert eng.process_text("thibo ")[0].accepted is True
    assert eng.process_text("Thibo ")[0].accepted is True
    assert eng.personal.contains("thibo")


def test_autocorrect_does_not_override_personal_word(lexicon, tmp_path):
    personal = PersonalLexicon(tmp_path / "perso.json", words=["bcp"])
    eng = SuggestionEngine(lexicon, personal)
    assert eng.process_text("bcp ")[0].kind == "none"


def test_event_dataclass_defaults():
    ev = CorrectionEvent()
    assert ev.kind == "none" and ev.suggestions == [] and ev.accepted is True

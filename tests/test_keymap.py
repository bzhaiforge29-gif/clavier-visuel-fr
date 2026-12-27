"""Tests de la disposition AZERTY et de l'automate d'états."""

from __future__ import annotations

import pytest

from ui.keymap import (
    DEAD_COMPOSE,
    KeyDef,
    KeyStateMachine,
    KeyboardLayout,
    compose,
)

REQUIRED_IDS = [
    "k_a", "k_z", "k_e", "k_r", "k_t", "k_y", "k_u", "k_i", "k_o", "k_p",
    "k_q", "k_s", "k_d", "k_f", "k_g", "k_h", "k_j", "k_k", "k_l", "k_m",
    "k_w", "k_x", "k_c", "k_v", "k_b", "k_n",
    "k_space", "k_enter", "k_backspace", "k_tab", "k_lshift", "k_rshift",
    "k_caps", "k_ctrl", "k_alt", "k_altgr", "k_win", "k_menu",
    "k_left", "k_right", "k_up", "k_down",
    "k_circumflex", "k_eacute", "k_egrave", "k_ccedil", "k_agrave",
    "k_ugrave", "k_sup2",
    "acc_eacute", "acc_egrave", "acc_ccedil", "acc_agrave", "acc_oe", "acc_euro",
    "acc_dead_acute", "acc_dead_grave",
]


@pytest.fixture
def layout():
    return KeyboardLayout()


@pytest.fixture
def sm(layout):
    return KeyStateMachine(layout)


def text_of(sm, key_id):
    return "".join(r.text for r in sm.press_id(key_id) if r.kind == "text")


# --- structure -------------------------------------------------------------
def test_layout_contains_required_keys(layout):
    for key_id in REQUIRED_IDS:
        assert key_id in layout.by_id, f"touche manquante : {key_id}"


def test_layout_rows_and_unique_ids(layout):
    names = [row.name for row in layout.rows]
    assert names[:5] == ["numbers", "azerty", "home", "bottom", "space"]
    assert "accents" in names
    assert len(layout.by_id) == len(layout.all_keys())
    assert len(layout.by_id) >= 80


def test_layout_is_declarative():
    rows = KeyboardLayout().rows
    numbers = rows[0]
    labels = [k.label for k in numbers.keys]
    assert labels[:13] == ["²", "&", "é", '"', "'", "(", "-", "è", "_", "ç", "à", ")", "="]
    # chaque touche de caractère a une légende non vide
    for row in rows:
        for key in row.keys:
            assert key.label, key.id
            if key.action == "char":
                assert key.char != "" or key.shift_char != "" or key.altgr_char != ""


# --- lettres, majuscules, verrouillage ------------------------------------------
def test_letter_normal(sm):
    assert text_of(sm, "k_a") == "a"
    assert text_of(sm, "k_z") == "z"
    assert text_of(sm, "k_m") == "m"


def test_shift_is_one_shot(sm):
    assert sm.press_id("k_lshift") == []
    assert text_of(sm, "k_a") == "A"
    assert sm.shift is False
    assert text_of(sm, "k_a") == "a"


def test_caps_lock_persists_and_shift_inverts(sm):
    sm.press_id("k_caps")
    assert sm.caps is True
    assert text_of(sm, "k_q") == "Q"
    assert text_of(sm, "k_q") == "Q"
    sm.press_id("k_lshift")
    assert text_of(sm, "k_q") == "q"  # Maj + Verr. Maj = minuscule
    sm.press_id("k_caps")
    assert sm.caps is False
    assert text_of(sm, "k_q") == "q"
    assert sm.shift is False


def test_digit_row_shift_and_caps(sm):
    assert text_of(sm, "k_amp") == "&"
    sm.press_id("k_lshift")
    assert text_of(sm, "k_amp") == "1"
    assert text_of(sm, "k_eacute") == "é"
    sm.press_id("k_lshift")
    assert text_of(sm, "k_eacute") == "2"
    # Verr. Maj met les voyelles accentuées en majuscule (comportement Windows)
    sm.press_id("k_caps")
    assert text_of(sm, "k_eacute") == "É"
    assert text_of(sm, "k_egrave") == "È"
    assert text_of(sm, "k_ccedil") == "Ç"
    assert text_of(sm, "k_agrave") == "À"


def test_accents_row_shift_uppercase(sm):
    sm.press_id("k_lshift")
    assert text_of(sm, "acc_eacute") == "É"
    sm.press_id("k_lshift")
    assert text_of(sm, "acc_egrave") == "È"
    assert text_of(sm, "acc_ccedil") == "ç"
    assert text_of(sm, "acc_euro") == "€"
    assert text_of(sm, "acc_oe") == "œ"


def test_altgr_symbols(sm):
    cases = {
        "k_e": "€",
        "k_o": "œ",
        "k_a": "æ",
        "k_quot": "#",
        "k_apos": "{",
        "k_lparen": "[",
        "k_minus": "|",
        "k_underscore": "\\",
        "k_rparen": "]",
        "k_equal": "}",
        "k_agrave": "@",
        "k_ccedil_dup": None,
    }
    for key_id, expected in cases.items():
        if expected is None:
            continue
        sm.press_id("k_altgr")
        assert text_of(sm, key_id) == expected, key_id
        assert sm.altgr is False  # AltGr est ponctuel


def test_altgr_is_one_shot(sm):
    sm.press_id("k_altgr")
    assert sm.altgr is True
    text_of(sm, "k_e")
    assert sm.altgr is False
    assert text_of(sm, "k_e") == "e"


def test_punctuation_and_symbols(sm):
    assert text_of(sm, "k_lt") == "<"
    sm.press_id("k_lshift")
    assert text_of(sm, "k_lt") == ">"
    assert text_of(sm, "k_comma") == ","
    sm.press_id("k_lshift")
    assert text_of(sm, "k_comma") == "?"
    assert text_of(sm, "k_semicolon") == ";"
    assert text_of(sm, "k_colon") == ":"
    assert text_of(sm, "k_exclam") == "!"
    assert text_of(sm, "k_dollar") == "$"
    sm.press_id("k_lshift")
    assert text_of(sm, "k_dollar") == "£"
    assert text_of(sm, "k_asterisk") == "*"
    sm.press_id("k_lshift")
    assert text_of(sm, "k_asterisk") == "µ"


# --- touches mortes ---------------------------------------------------------------
def test_dead_circumflex(sm):
    assert sm.press_id("k_circumflex") == []
    assert sm.dead == "^"
    res = sm.press_id("k_e")
    assert [(r.kind, r.text, r.from_dead) for r in res] == [("text", "ê", True)]
    assert sm.dead == ""


def test_dead_circumflex_uppercase(sm):
    sm.press_id("k_circumflex")
    sm.press_id("k_lshift")
    res = sm.press_id("k_e")
    assert res[0].text == "Ê"


def test_dead_diaeresis_via_shift(sm):
    sm.press_id("k_lshift")
    assert sm.press_id("k_circumflex") == []
    assert sm.dead == "¨"
    assert sm.press_id("k_i")[0].text == "ï"


def test_dead_acute_and_grave_via_altgr(sm):
    sm.press_id("k_altgr")
    sm.press_id("k_ugrave")  # AltGr + ù = touche morte ´
    assert sm.dead == "´"
    assert sm.press_id("k_e")[0].text == "é"

    sm.press_id("k_altgr")
    sm.press_id("k_egrave")  # AltGr + è = touche morte `
    assert sm.dead == "`"
    assert sm.press_id("k_e")[0].text == "è"


def test_dead_tilde_via_altgr(sm):
    sm.press_id("k_altgr")
    sm.press_id("k_sup2")
    assert sm.dead == "~"
    assert sm.press_id("k_n")[0].text == "ñ"


def test_dead_circumflex_via_altgr_ccedil(sm):
    sm.press_id("k_altgr")
    sm.press_id("k_ccedil")  # AltGr + ç = touche morte ^
    assert sm.dead == "^"
    assert sm.press_id("k_a")[0].text == "â"


def test_dead_plus_space_outputs_dead_char(sm):
    sm.press_id("k_circumflex")
    res = sm.press_id("k_space")
    assert res[0].text == "^"
    assert sm.dead == ""


def test_dead_plus_unknown_flushes_dead_and_char(sm):
    sm.press_id("k_circumflex")
    res = sm.press_id("k_b")
    assert [r.text for r in res] == ["^b"]
    assert sm.dead == ""


def test_dead_plus_dead_emits_first(sm):
    sm.press_id("k_circumflex")
    sm.press_id("k_altgr")
    res = sm.press_id("k_ugrave")  # ´
    assert [r.text for r in res] == ["^"]
    assert sm.dead == "´"


def test_dead_plus_backspace_cancels(sm):
    sm.press_id("k_circumflex")
    res = sm.press_id("k_backspace")
    assert res == []
    assert sm.dead == ""


def test_dead_plus_enter_flushes_then_enter(sm):
    sm.press_id("k_circumflex")
    res = sm.press_id("k_enter")
    assert [r.kind for r in res] == ["text", "action"]
    assert res[0].text == "^"
    assert res[1].action == "enter"
    assert sm.dead == ""


def test_dead_key_not_cleared_by_modifier(sm):
    sm.press_id("k_circumflex")
    sm.press_id("k_lshift")
    assert sm.dead == "^"
    assert sm.press_id("k_o")[0].text == "Ô"


def test_compose_table():
    assert compose("^", "e") == "ê"
    assert compose("^", "E") == "Ê"
    assert compose("¨", "i") == "ï"
    assert compose("´", "e") == "é"
    assert compose("`", "a") == "à"
    assert compose("~", "n") == "ñ"
    assert compose("^", "z") == "ẑ"
    assert compose("^", "b") is None
    assert compose("?", "a") is None
    assert set(DEAD_COMPOSE) == {"^", "¨", "´", "`", "~"}


# --- actions et modificateurs ---------------------------------------------------------------
def test_action_keys(sm):
    assert sm.press_id("k_backspace")[0].action == "backspace"
    assert sm.press_id("k_enter")[0].action == "enter"
    assert sm.press_id("k_tab")[0].action == "tab"
    assert sm.press_id("k_win")[0].action == "win"
    assert sm.press_id("k_menu")[0].action == "menu"
    for kid, act in (("k_left", "left"), ("k_right", "right"), ("k_up", "up"), ("k_down", "down")):
        assert sm.press_id(kid)[0].action == act


def test_ctrl_is_one_shot(sm):
    assert sm.press_id("k_ctrl") == []
    assert sm.ctrl is True
    assert text_of(sm, "k_c") == "c"
    assert sm.ctrl is False


def test_modifier_keys_do_not_emit(sm):
    for kid in ("k_lshift", "k_rshift", "k_caps", "k_ctrl", "k_alt", "k_altgr"):
        assert sm.press_id(kid) == []


def test_modifiers_active_labels(sm):
    sm.press_id("k_lshift")
    sm.press_id("k_caps")
    labels = sm.modifiers_active()
    assert "maj" in labels and "verr.maj" in labels
    sm.press_id("k_lshift")  # relâche Maj
    sm.press_id("k_circumflex")
    assert sm.modifiers_active() == ["verr.maj"]  # Maj est ponctuel
    assert sm.dead == "^"


def test_key_def_defaults():
    k = KeyDef(id="x", label="x", action="char", char="x")
    assert k.width == 1.0 and k.repeat is True and k.rowspan == 1


def test_space_key_is_text(sm):
    res = sm.press_id("k_space")
    assert res[0].kind == "text" and res[0].text == " "


def test_reset_clears_state(sm):
    sm.press_id("k_caps")
    sm.press_id("k_circumflex")
    sm.reset()
    assert (sm.shift, sm.caps, sm.altgr, sm.dead) == (False, False, False, "")

"""Tests d'intégration du contrôleur (clavier + correcteur + presse-papiers + dictée)."""

from __future__ import annotations

import threading

import pytest

from input import vk as V


def press(controller, *key_ids):
    return [controller.press_key(kid) for kid in key_ids]


def test_typing_injects_once_per_key(controller, backend):
    press(controller, "k_a", "k_z", "k_e")
    assert [ev[1] for ev in backend.events if ev[0] == "text"] == ["a", "z", "e"]
    assert controller.injector.injection_count == 3


def test_typing_word_produces_suggestion(controller, backend):
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    assert backend.typed_text() == "ecole "
    assert backend.count("text") == 6
    pending = controller.pending_suggestion
    assert pending is not None
    assert pending.word == "ecole"
    assert pending.suggestions[0] == "école"


def test_apply_suggestion_replaces_exactly(controller, backend):
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    replacement = controller.apply_suggestion("école")
    assert replacement.backspaces == 6
    assert replacement.text == "école "
    assert backend.key_downs(V.VK_BACK) == 6
    assert backend.typed_text() == "ecole école "
    assert controller.pending_suggestion is None
    # aucune injection en double : 6 frappes + 6 retours + 1 texte
    assert backend.count("text") == 7


def test_apply_suggestion_without_pending_returns_none(controller):
    assert controller.apply_suggestion("école") is None


def test_suggestion_cleared_by_next_letter(controller):
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    assert controller.pending_suggestion is not None
    outcome = controller.press_key("k_b")
    assert outcome.suggestion is None
    assert controller.pending_suggestion is None


def test_suggestion_survives_modifier_but_not_space(controller):
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    outcome = controller.press_key("k_lshift")
    assert outcome.suggestion is not None
    controller.press_key("k_space")
    assert controller.pending_suggestion is None


def test_dismiss_suggestion(controller):
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    controller.dismiss_suggestion()
    assert controller.pending_suggestion is None
    assert controller.corrector.pending_event is None


def test_autocorrect_disabled_by_default(controller, backend):
    press(controller, "k_b", "k_c", "k_p", "k_space")
    assert backend.typed_text() == "bcp "
    assert backend.key_downs(V.VK_BACK) == 0
    assert controller.pending_suggestion is not None
    assert controller.pending_suggestion.autocorrect == "beaucoup"


def test_autocorrect_enabled_replaces_word(controller, backend, settings):
    settings.update(autocorrect_enabled=True)
    outcomes = press(controller, "k_b", "k_c", "k_p", "k_space")
    assert backend.typed_text() == "bcp beaucoup "
    assert backend.key_downs(V.VK_BACK) == 4
    assert outcomes[-1].events[-1].kind == "autocorrected"
    assert controller.pending_suggestion is None


def test_corrector_disabled(controller, backend, settings):
    settings.update(corrector_enabled=False)
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    assert controller.pending_suggestion is None
    assert controller.corrector.current_word == ""
    assert backend.typed_text() == "ecole "


def test_corrector_reenabled(controller, settings):
    settings.update(corrector_enabled=False)
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    settings.update(corrector_enabled=True)
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    assert controller.pending_suggestion is not None


def test_shift_and_caps_through_controller(controller, backend):
    press(controller, "k_lshift", "k_a")
    assert backend.typed_text() == "A"
    press(controller, "k_caps", "k_b", "k_caps", "k_b")
    assert backend.typed_text() == "ABb"


def test_dead_key_injected_once(controller, backend):
    press(controller, "k_circumflex", "k_e")
    assert backend.typed_text() == "ê"
    assert backend.count("text") == 1


def test_backspace_updates_corrector(controller, backend):
    press(controller, "k_a", "k_b")
    controller.press_key("k_backspace")
    assert backend.key_downs(V.VK_BACK) == 1
    assert controller.corrector.current_word == "a"


def test_enter_resets_word_buffer(controller, backend):
    press(controller, "k_e", "k_c", "k_o", "k_l")
    controller.press_key("k_enter")
    assert backend.key_downs(V.VK_RETURN) == 1
    assert controller.corrector.current_word == ""


def test_ctrl_shortcut_no_text_injection(controller, backend):
    press(controller, "k_ctrl", "k_c")
    assert backend.count("text") == 0
    downs = [ev[1] for ev in backend.events if ev[0] == "down"]
    ups = [ev[1] for ev in backend.events if ev[0] == "up"]
    assert downs == [V.VK_CONTROL, 0x43]
    assert ups == [0x43, V.VK_CONTROL]


def test_arrow_keys_extended(controller, backend):
    controller.press_key("k_left")
    ev = backend.events[0]
    assert ev[0] == "down" and ev[1] == V.VK_LEFT and ev[2] is True


def test_add_personal_word_blocks_correction(controller, backend):
    assert controller.add_word_to_personal("ecole") is True
    press(controller, "k_e", "k_c", "k_o", "k_l", "k_e", "k_space")
    assert controller.pending_suggestion is None
    assert controller.add_word_to_personal("ecole") is False


def test_modifier_keys_do_not_inject(controller, backend):
    for kid in ("k_lshift", "k_lshift", "k_caps", "k_caps", "k_altgr", "k_ctrl", "k_alt"):
        controller.press_key(kid)
    assert backend.events == []


def test_insert_dictation_text(controller, backend):
    controller.insert_dictation_text("  Bonjour à tous.  ")
    assert backend.typed_text() == "Bonjour à tous."
    assert controller.corrector.current_word == ""


def test_insert_dictation_text_empty_noop(controller, backend):
    controller.insert_dictation_text("   ")
    assert backend.events == []


def test_dictation_text_from_other_thread_injected_once(controller, backend, qapp):
    """Le texte dicté est injecté dans le thread appelant (interface), une fois."""
    thread = threading.Thread(target=lambda: controller.insert_dictation_text("Salut"))
    thread.start()
    thread.join()
    assert backend.count("text") == 1
    assert backend.typed_text() == "Salut"


# --- presse-papiers ---------------------------------------------------------------------
def test_paste_entry_writes_clipboard_and_presses_ctrl_v(controller, backend):
    entry = controller.clipboard.add("Texte à recoller")
    written = []
    controller.set_clipboard_writer(written.append)
    assert controller.paste_entry(entry.id) is True
    assert written == ["Texte à recoller"]
    downs = [ev[1] for ev in backend.events if ev[0] == "down"]
    assert downs == [V.VK_CONTROL, V.VK_V]
    assert backend.count("text") == 0
    assert controller.paste_entry(424242) is False


def test_paste_entry_without_writer(controller, backend):
    entry = controller.clipboard.add("Sans écrivain")
    assert controller.paste_entry(entry.id) is True
    assert [ev[1] for ev in backend.events if ev[0] == "down"] == [V.VK_CONTROL, V.VK_V]


def test_copy_cut_paste_actions(controller, backend):
    controller.copy_selection()
    controller.cut_selection()
    controller.paste_clipboard()
    keys = [ev[1] for ev in backend.events if ev[0] == "down" and ev[1] != V.VK_CONTROL]
    assert keys == [0x43, 0x58, V.VK_V]


def test_clipboard_remove_and_clear(controller):
    e1 = controller.clipboard.add("un")
    controller.clipboard.add("deux")
    assert controller.remove_clipboard_entry(e1.id) is True
    controller.clear_clipboard_history()
    assert controller.clipboard.entries == []


def test_clipboard_settings_propagate(controller, settings):
    settings.update(clipboard_max_entries=12, clipboard_persistence=True)
    assert controller.clipboard.max_entries == 12
    assert controller.clipboard.persist is True
    controller.clipboard.add("persisté")
    assert controller.clipboard.path.exists()
    settings.update(clipboard_persistence=False)
    assert controller.clipboard.persist is False
    assert not controller.clipboard.path.exists()


def test_dictation_settings_propagate(controller, settings):
    settings.update(dictation_silence_seconds=2.4)
    assert controller.dictation._silence_seconds == 2.4


def test_single_injection_point(controller, injector):
    assert controller.injector is injector
    # le contrôleur n'expose qu'un seul injecteur, partagé par tous les modules
    assert controller.dictation is not None
    assert controller.corrector is not None


def test_shutdown_is_idempotent(controller):
    controller.shutdown()
    controller.shutdown()

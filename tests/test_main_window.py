"""Tests de la fenêtre principale (Qt hors écran) et des interactions entre modules."""

from __future__ import annotations

import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from app.config import SettingsManager
from app.controller import AppController
from clipboard.history import ClipboardHistory
from conftest import FakeRecorder, SignalCollector, silence_block, speech_block, wait_until
from input.injector import KeyInjector, RecordingBackend
from input import vk as V
from ui.main_window import PAGE_CLIPBOARD, PAGE_KEYBOARD, PAGE_SETTINGS, MainWindow


@pytest.fixture
def window(qapp, controller):
    win = MainWindow(controller)
    win.show()
    qapp.processEvents()
    yield win
    win.close()
    qapp.processEvents()


def click(qapp, button):
    QTest.mouseClick(button, Qt.LeftButton)
    qapp.processEvents()


# --- fenêtre non activable -------------------------------------------------------------
def test_window_flags_prevent_focus_stealing(window):
    flags = window.windowFlags()
    assert flags & Qt.FramelessWindowHint
    assert flags & Qt.WindowStaysOnTopHint
    assert flags & Qt.WindowDoesNotAcceptFocus
    assert window.testAttribute(Qt.WA_ShowWithoutActivating)
    assert window.focusPolicy() == Qt.NoFocus


def test_all_key_buttons_have_no_focus(window):
    buttons = list(window._buttons.values())
    assert len(buttons) >= 80
    assert all(b.focusPolicy() == Qt.NoFocus for b in buttons)
    assert all(b.testAttribute(Qt.WA_ShowWithoutActivating) for b in buttons)


def test_clicking_key_does_not_grab_focus(qapp, window, backend):
    assert qapp.focusWidget() is None
    click(qapp, window.key_button("k_a"))
    assert qapp.focusWidget() is None
    assert window.focusWidget() is None
    assert backend.typed_text() == "a"


# --- clavier -----------------------------------------------------------------------------
def test_click_key_injects_text_once(qapp, window, backend):
    click(qapp, window.key_button("k_a"))
    assert backend.typed_text() == "a"
    assert backend.count("text") == 1
    assert window.controller.injector.injection_count == 1


def test_click_shift_then_letter(qapp, window, backend):
    click(qapp, window.key_button("k_lshift"))
    click(qapp, window.key_button("k_a"))
    assert backend.typed_text() == "A"
    click(qapp, window.key_button("k_a"))
    assert backend.typed_text() == "Aa"


def test_shift_double_click_toggles_caps(qapp, window, backend):
    btn = window.key_button("k_lshift")
    btn.double_clicked.emit()
    assert window.controller.key_state.caps is True
    click(qapp, window.key_button("k_q"))
    assert backend.typed_text() == "Q"
    btn.double_clicked.emit()
    assert window.controller.key_state.caps is False


def test_modifier_indicator_updates(qapp, window):
    click(qapp, window.key_button("k_lshift"))
    assert "maj" in window.modifier_label.text().split(" · ")
    click(qapp, window.key_button("k_caps"))
    labels = window.modifier_label.text().split(" · ")
    assert "maj" in labels and "verr.maj" in labels
    click(qapp, window.key_button("k_a"))
    assert "maj" not in window.modifier_label.text().split(" · ")


def test_dead_key_indicator_and_composition(qapp, window, backend):
    click(qapp, window.key_button("k_circumflex"))
    assert "touche morte" in window.modifier_label.text()
    click(qapp, window.key_button("k_o"))
    assert backend.typed_text() == "ô"
    assert "touche morte" not in window.modifier_label.text()


def test_repeated_press_emits_once_per_press(qapp, window, backend):
    button = window.key_button("k_a")
    for _ in range(3):
        click(qapp, button)
    assert backend.count("text") == 3


# --- suggestions ----------------------------------------------------------------------------
def type_word(qapp, window, keys):
    for kid in keys:
        click(qapp, window.key_button(kid))


def test_suggestion_bar_appears_and_replaces(qapp, window, backend):
    assert not window.suggestion_bar.isVisible()
    type_word(qapp, window, ["k_e", "k_c", "k_o", "k_l", "k_e", "k_space"])
    assert window.suggestion_bar.isVisible()
    labels = [b.text() for b in window.suggestion_bar._buttons]
    assert labels[0] == "école"
    assert "inconnu" in window.status_label.text()
    click(qapp, window.suggestion_bar._buttons[0])
    assert not window.suggestion_bar.isVisible()
    assert backend.typed_text() == "ecole école "
    assert backend.key_downs(V.VK_BACK) == 6


def test_suggestion_bar_add_to_lexicon(qapp, window, backend):
    type_word(qapp, window, ["k_e", "k_c", "k_o", "k_l", "k_e", "k_space"])
    window.suggestion_bar._add_button.click()
    qapp.processEvents()
    assert not window.suggestion_bar.isVisible()
    assert window.controller.corrector.personal.contains("ecole")
    assert "lexique" in window.status_label.text().lower()
    type_word(qapp, window, ["k_e", "k_c", "k_o", "k_l", "k_e", "k_space"])
    assert not window.suggestion_bar.isVisible()


def test_suggestion_bar_cleared_on_next_key(qapp, window):
    type_word(qapp, window, ["k_e", "k_c", "k_o", "k_l", "k_e", "k_space"])
    assert window.suggestion_bar.isVisible()
    click(qapp, window.key_button("k_b"))
    assert not window.suggestion_bar.isVisible()


def test_autocorrect_status(qapp, window, settings, backend):
    settings.update(autocorrect_enabled=True)
    type_word(qapp, window, ["k_b", "k_c", "k_p", "k_space"])
    assert backend.typed_text() == "bcp beaucoup "
    assert "beaucoup" in window.status_label.text()


# --- barre d'outils et panneaux -----------------------------------------------------------------
def test_settings_button_toggles_page(qapp, window):
    assert window.stack.currentIndex() == PAGE_KEYBOARD
    click(qapp, window.btn_settings)
    assert window.stack.currentIndex() == PAGE_SETTINGS
    click(qapp, window.btn_settings)
    assert window.stack.currentIndex() == PAGE_KEYBOARD


def test_corrector_toggle_updates_settings(qapp, window, settings):
    assert window.btn_corrector.isChecked() is True
    click(qapp, window.btn_corrector)
    assert settings.corrector_enabled is False
    assert window.btn_corrector.isChecked() is False
    click(qapp, window.btn_corrector)
    assert settings.corrector_enabled is True


def test_clipboard_panel_lists_entries(qapp, window, controller):
    controller.clipboard.add("premier texte")
    controller.clipboard.add("second texte")
    click(qapp, window.btn_clipboard)
    assert window.stack.currentIndex() == PAGE_CLIPBOARD
    assert window.clipboard_panel.list.count() == 2
    textes = [e.text for e in controller.clipboard.entries]
    assert textes == ["second texte", "premier texte"]


def test_clipboard_panel_paste_returns_to_keyboard(qapp, window, controller, backend):
    entry = controller.clipboard.add("à recoller")
    written = []
    controller.set_clipboard_writer(written.append)
    click(qapp, window.btn_clipboard)
    row = window.clipboard_panel.list.itemWidget(window.clipboard_panel.list.item(0))
    # retrouve le bouton « Coller » de la ligne
    from PySide6.QtWidgets import QPushButton

    buttons = row.findChildren(QPushButton)
    paste = next(b for b in buttons if b.text() == "Coller")
    click(qapp, paste)
    assert window.stack.currentIndex() == PAGE_KEYBOARD
    assert written == ["à recoller"]
    downs = [ev[1] for ev in backend.events if ev[0] == "down"]
    assert downs == [V.VK_CONTROL, V.VK_V]


def test_clipboard_panel_delete_and_clear(qapp, window, controller):
    e1 = controller.clipboard.add("un")
    controller.clipboard.add("deux")
    click(qapp, window.btn_clipboard)
    window._on_clipboard_delete(e1.id)
    qapp.processEvents()
    assert window.clipboard_panel.list.count() == 1
    window._on_clipboard_clear()
    qapp.processEvents()
    assert window.clipboard_panel.list.count() == 0
    assert window.clipboard_panel.empty_label.isVisible()


def test_clipboard_page_controls_emit_injections(qapp, window, backend):
    window.clipboard_panel.btn_copy.click()
    window.clipboard_panel.btn_cut.click()
    window.clipboard_panel.btn_paste.click()
    qapp.processEvents()
    keys = [ev[1] for ev in backend.events if ev[0] == "down" and ev[1] != V.VK_CONTROL]
    assert keys == [0x43, 0x58, V.VK_V]


def test_clipboard_watcher_new_entry_indicator(qapp, window, controller):
    click(qapp, window.btn_clipboard)
    click(qapp, window.clipboard_panel.btn_back)
    QGuiApplication.clipboard().setText("texte copié ailleurs")
    qapp.processEvents()
    window._watcher.poll()
    qapp.processEvents()
    assert controller.clipboard.entries[0].text == "texte copié ailleurs"
    assert "●" in window.btn_clipboard.text()
    click(qapp, window.btn_clipboard)
    assert "●" not in window.btn_clipboard.text()
    assert window.clipboard_panel.list.count() == 1


def test_clipboard_disabled_stops_watcher(qapp, window, settings):
    assert window._watcher.running is True
    settings.update(clipboard_enabled=False)
    qapp.processEvents()
    assert window._watcher.running is False
    assert window.btn_clipboard.isHidden()
    settings.update(clipboard_enabled=True)
    qapp.processEvents()
    assert window._watcher.running is True
    assert not window.btn_clipboard.isHidden()


# --- réglages ------------------------------------------------------------------------------------
def test_settings_panel_change_scale(qapp, window, settings):
    click(qapp, window.btn_settings)
    window.settings_panel.scale_slider.setValue(130)
    qapp.processEvents()
    assert settings.scale == 1.3
    assert window.keyboard_page is not None
    btn = window.key_button("k_a")
    assert btn.sizeHint().width() == int(round(46 * 1.3))
    # retour aux réglages initiaux pour les tests suivants
    window.settings_panel.scale_slider.setValue(100)
    qapp.processEvents()


def test_opacity_applied(qapp, window, settings):
    settings.update(opacity=0.8)
    qapp.processEvents()
    assert window.windowOpacity() == pytest.approx(0.8, abs=0.01)
    click(qapp, window.btn_settings)
    window.settings_panel.opacity_slider.setValue(60)
    qapp.processEvents()
    assert settings.opacity == pytest.approx(0.6)
    assert window.windowOpacity() == pytest.approx(0.6, abs=0.01)


def test_accents_row_visibility_toggle(qapp, window, settings):
    assert window._accents_row.isVisible() is True
    settings.update(show_accents_row=False)
    qapp.processEvents()
    assert window._accents_row.isVisible() is False
    settings.update(show_accents_row=True)
    qapp.processEvents()
    assert window._accents_row.isVisible() is True


def test_language_combo_updates_settings(qapp, window, settings):
    click(qapp, window.btn_settings)
    idx = window.settings_panel.cmb_language.findData("en-US")
    window.settings_panel.cmb_language.setCurrentIndex(idx)
    qapp.processEvents()
    assert settings.language == "en-US"


def test_settings_reset_button(qapp, window, settings):
    settings.update(scale=1.4, language="de-DE")
    click(qapp, window.btn_settings)
    window.settings_panel.btn_reset.click()
    qapp.processEvents()
    assert settings.scale == 1.0
    assert settings.language == "fr-FR"


def test_module_checkboxes(qapp, window, settings):
    click(qapp, window.btn_settings)
    panel = window.settings_panel
    panel.chk_dictation.setChecked(False)
    panel.chk_corrector.setChecked(False)
    panel.chk_autocorrect.setChecked(True)
    qapp.processEvents()
    assert settings.dictation_enabled is False
    assert settings.corrector_enabled is False
    assert settings.autocorrect_enabled is True
    assert window.btn_dictation.isHidden()
    assert window.btn_corrector.isChecked() is False


def test_collapse_toggle(qapp, window):
    click(qapp, window.btn_collapse)
    assert window.stack.isHidden()
    assert window.btn_collapse.text() == "▢"
    click(qapp, window.btn_collapse)
    assert not window.stack.isHidden()
    assert window.btn_collapse.text() == "▁"


# --- dictée dans l'interface ----------------------------------------------------------------------
def make_window_with_dictation(qapp, tmp_path, blocks, backend_text="Salut tout le monde",
                               start_error=None, silence_seconds=5.0):
    from dictation.backends import StaticBackend
    from dictation.controller import DictationController

    settings = SettingsManager(tmp_path / "s.json")
    backend = RecordingBackend()
    ctrl = AppController(settings, KeyInjector(backend), clipboard=ClipboardHistory())
    holder = {}

    def factory():
        rec = FakeRecorder(blocks, delay=0.02, start_error=start_error)
        holder["recorder"] = rec
        return rec

    d_backend = StaticBackend(backend_text)
    dct = DictationController(backend=d_backend, recorder_factory=factory,
                              silence_seconds=silence_seconds)
    ctrl.dictation.shutdown()
    ctrl.dictation = dct
    win = MainWindow(ctrl)
    win.show()
    qapp.processEvents()
    return win, ctrl, backend, d_backend, holder


def test_dictation_button_full_flow(qapp, tmp_path):
    win, ctrl, backend, d_backend, holder = make_window_with_dictation(
        qapp, tmp_path, [speech_block()] * 60)
    try:
        click(qapp, win.btn_dictation)
        assert ctrl.dictation.state.value == "listening"
        assert wait_until(qapp, lambda: win.btn_dictation.text() == "● Écoute…")
        assert "parlez" in win.status_label.text().lower()
        assert wait_until(qapp, lambda: holder.get("recorder") is not None
                          and holder["recorder"].reads >= 5)
        click(qapp, win.btn_dictation)
        assert wait_until(qapp, lambda: backend.typed_text() == "Salut tout le monde")
        assert wait_until(qapp, lambda: win.btn_dictation.text() == "Dictée")
        assert backend.count("text") == 1
        assert "Dictée insérée" in win.status_label.text()
        assert d_backend.calls == 1
    finally:
        win.close()
        qapp.processEvents()


def test_dictation_error_displayed(qapp, tmp_path):
    from dictation.errors import DictationError, NO_MICROPHONE

    win, ctrl, backend, d_backend, holder = make_window_with_dictation(
        qapp, tmp_path, [], start_error=DictationError(NO_MICROPHONE, "Micro absent"))
    try:
        click(qapp, win.btn_dictation)
        assert wait_until(qapp, lambda: "Micro absent" in win.status_label.text())
        assert win.status_label.property("kind") == "error"
        assert wait_until(qapp, lambda: win.btn_dictation.text() == "Dictée")
        assert backend.events == []
    finally:
        win.close()
        qapp.processEvents()


def test_dictation_unavailable_backend(qapp, tmp_path):
    settings = SettingsManager(tmp_path / "s.json")
    backend = RecordingBackend()
    ctrl = AppController(settings, KeyInjector(backend), clipboard=ClipboardHistory())
    from dictation.backends import UnavailableBackend

    ctrl.dictation.set_backend(UnavailableBackend("faster-whisper non installé"))
    win = MainWindow(ctrl)
    win.show()
    qapp.processEvents()
    try:
        click(qapp, win.btn_dictation)
        assert "indisponible" in win.status_label.text().lower()
        assert win.status_label.property("kind") == "error"
        assert ctrl.dictation.is_busy is False
        assert backend.events == []
    finally:
        win.close()
        qapp.processEvents()


# --- géométrie ---------------------------------------------------------------------------------------
def test_geometry_saved_on_close(qapp, controller, settings):
    win = MainWindow(controller)
    win.show()
    qapp.processEvents()
    win.move(37, 48)
    qapp.processEvents()
    win.close()
    qapp.processEvents()
    assert settings.geometry is not None
    assert settings.geometry[0] == 37 and settings.geometry[1] == 48
    assert settings.geometry[2] == win.width() and settings.geometry[3] == win.height()


def test_geometry_restored(qapp, tmp_path):
    settings = SettingsManager(tmp_path / "s.json")
    settings.update(geometry=[40, 55, 760, 420])
    ctrl = AppController(settings, KeyInjector(RecordingBackend()), clipboard=ClipboardHistory())
    win = MainWindow(ctrl)
    win.show()
    qapp.processEvents()
    try:
        assert win.x() == 40 and win.y() == 55
        assert win.width() == 760 and win.height() == 420
    finally:
        win.close()
        qapp.processEvents()


def test_offscreen_geometry_reset(qapp, tmp_path):
    settings = SettingsManager(tmp_path / "s.json")
    settings.update(geometry=[9000, 9000, 700, 300])
    ctrl = AppController(settings, KeyInjector(RecordingBackend()), clipboard=ClipboardHistory())
    win = MainWindow(ctrl)
    win.show()
    qapp.processEvents()
    try:
        assert win.x() < 9000
    finally:
        win.close()
        qapp.processEvents()


def test_recenter_button(qapp, window):
    window.move(0, 0)
    qapp.processEvents()
    window._on_settings_clicked()
    qapp.processEvents()
    window.settings_panel.btn_recenter.click()
    qapp.processEvents()
    assert window.x() >= 0 and window.y() >= 0


# --- fermeture propre ---------------------------------------------------------------------------------
def test_close_stops_dictation_and_saves(qapp, tmp_path):
    win, ctrl, backend, d_backend, holder = make_window_with_dictation(
        qapp, tmp_path, [speech_block()] * 100, silence_seconds=5.0)
    click(qapp, win.btn_dictation)
    assert wait_until(qapp, lambda: ctrl.dictation.state.value == "listening")
    assert "recorder" in holder or wait_until(qapp, lambda: "recorder" in holder)
    t0 = time.monotonic()
    win.close()
    qapp.processEvents()
    assert time.monotonic() - t0 < 3.0
    assert ctrl.dictation.state.value == "idle"
    assert ctrl.dictation._thread is None or not ctrl.dictation._thread.is_alive()
    assert holder["recorder"].closed
    assert ctrl.settings.path.exists()


def test_window_title_and_size(qapp, window):
    from app.version import APP_DISPLAY_NAME

    assert APP_DISPLAY_NAME in window.windowTitle()
    assert window.width() > 500
    assert window.height() > 250

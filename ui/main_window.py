"""Fenêtre principale : barre d'outils harmonisée, clavier AZERTY, panneaux.

La fenêtre est sans cadre, toujours au premier plan et NON activable : cliquer
dessus ne retire jamais le focus à l'application cible.
"""

from __future__ import annotations

from functools import partial

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizeGrip,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import AppSettings
from app.controller import AppController
from app.paths import resource_path
from app.version import APP_DISPLAY_NAME, VERSION
from clipboard.history import ClipboardEntry
from correction.engine import CorrectionEvent
from ui.clipboard_panel import ClipboardPanel
from ui.keymap import KeyDef, Row
from ui.settings_panel import SettingsPanel
from ui.suggestion_bar import SuggestionBar
from ui.theme import STYLESHEET, COLORS
from ui.widgets import KeyButton, ToolButton
from ui.win import apply_no_activate, is_windows

PAGE_KEYBOARD = 0
PAGE_CLIPBOARD = 1
PAGE_SETTINGS = 2


class PageStack(QStackedWidget):
    """Pile de pages dont la taille préférée suit la page courante."""

    def sizeHint(self) -> QSize:  # noqa: N802
        widget = self.currentWidget()
        return widget.sizeHint() if widget is not None else super().sizeHint()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        widget = self.currentWidget()
        return widget.minimumSizeHint() if widget is not None else super().minimumSizeHint()


class TitleBar(QWidget):
    """Barre de titre déplaçable (glisser-déposer de la fenêtre)."""

    drag_started = Signal()
    drag_finished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedHeight(40)
        self._drag_offset: QPoint | None = None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            window = self.window()
            self._drag_offset = event.globalPosition().toPoint() - window.frameGeometry().topLeft()
            self.drag_started.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None:
            self._drag_offset = None
            self.drag_finished.emit()
        super().mouseReleaseEvent(event)


class MainWindow(QWidget):
    """Fenêtre du clavier visuel, câblée sur ``AppController``."""

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.settings = controller.settings
        self.setObjectName("MainWindow")
        self.setWindowTitle(f"{APP_DISPLAY_NAME} {VERSION}")
        self.setWindowFlags(
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setStyleSheet(STYLESHEET)
        self.setWindowIcon(self._load_icon())

        self._buttons: dict[str, KeyButton] = {}
        self._modifier_keys: dict[str, list[KeyButton]] = {
            "shift": [], "caps": [], "altgr": [], "ctrl": [], "alt": [],
        }
        self._collapsed = False
        self._expanded_min_height = 0
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(lambda: self._status("", None, 0))
        self._geometry_timer = QTimer(self)
        self._geometry_timer.setSingleShot(True)
        self._geometry_timer.setInterval(500)
        self._geometry_timer.timeout.connect(self._save_geometry)

        self._build_ui()
        self._build_clipboard_watcher()
        self._connect_dictation()

        self.settings.add_listener(self._on_settings_changed)
        self._apply_settings(self.settings.settings, initial=True)
        self._restore_geometry()

    # ------------------------------------------------------------------ UI
    def _load_icon(self) -> QIcon:
        for name in ("icon.ico", "icon.png"):
            path = resource_path("assets", name)
            if path.exists():
                return QIcon(str(path))
        return QIcon()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.frame = QFrame(self)
        self.frame.setObjectName("MainFrame")
        outer.addWidget(self.frame)
        frame_layout = QVBoxLayout(self.frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)

        # --- Barre de titre + barre d'outils ------------------------------
        self.title_bar = TitleBar(self.frame)
        self.title_bar.drag_finished.connect(self._on_drag_finished)
        title_layout = QHBoxLayout(self.title_bar)
        title_layout.setContentsMargins(10, 4, 4, 4)
        title_layout.setSpacing(2)

        self.title_label = QLabel(f"⌨  {APP_DISPLAY_NAME}", self.title_bar)
        self.title_label.setObjectName("AppTitle")
        title_layout.addWidget(self.title_label)
        title_layout.addStretch(1)

        self.btn_dictation = ToolButton("Dictée", "Démarrer/arrêter la dictée vocale", self.title_bar)
        self.btn_dictation.setProperty("role", "dictation")
        self.btn_dictation.setProperty("state", "idle")
        self.btn_dictation.clicked.connect(self._on_dictation_clicked)
        title_layout.addWidget(self.btn_dictation)

        self.btn_clipboard = ToolButton("📋 Presse-papiers", "Ouvrir l'historique du presse-papiers",
                                        self.title_bar)
        self.btn_clipboard.clicked.connect(self._on_clipboard_clicked)
        title_layout.addWidget(self.btn_clipboard)

        self.btn_corrector = ToolButton("✓ Correcteur", "Activer/désactiver le correcteur", self.title_bar)
        self.btn_corrector.setCheckable(True)
        self.btn_corrector.clicked.connect(self._on_corrector_toggled)
        title_layout.addWidget(self.btn_corrector)

        self.btn_settings = ToolButton("⚙", "Réglages", self.title_bar)
        self.btn_settings.clicked.connect(self._on_settings_clicked)
        title_layout.addWidget(self.btn_settings)

        self.btn_collapse = ToolButton("▁", "Réduire le clavier / le déployer", self.title_bar)
        self.btn_collapse.clicked.connect(self._on_collapse_clicked)
        title_layout.addWidget(self.btn_collapse)

        self.btn_close = ToolButton("✕", "Quitter", self.title_bar)
        self.btn_close.setProperty("danger", "true")
        self.btn_close.clicked.connect(self.close)
        title_layout.addWidget(self.btn_close)
        frame_layout.addWidget(self.title_bar)

        # --- Suggestions ------------------------------------------------------
        self.suggestion_bar = SuggestionBar(self.frame)
        self.suggestion_bar.suggestion_chosen.connect(self._on_suggestion_chosen)
        self.suggestion_bar.add_word_requested.connect(self._on_add_word_requested)
        frame_layout.addWidget(self.suggestion_bar)

        # --- Pages -------------------------------------------------------------
        self.stack = PageStack(self.frame)
        self.stack.setFocusPolicy(Qt.NoFocus)
        self.keyboard_page = self._build_keyboard_page()
        self.clipboard_panel = ClipboardPanel(self.stack)
        self.settings_panel = SettingsPanel(self.stack)
        self.stack.addWidget(self.keyboard_page)
        self.stack.addWidget(self.clipboard_panel)
        self.stack.addWidget(self.settings_panel)
        keyboard_width = self.keyboard_page.sizeHint().width()
        self.clipboard_panel.setMinimumWidth(keyboard_width)
        self.settings_panel.setMinimumWidth(keyboard_width)
        frame_layout.addWidget(self.stack)

        for sig, slot in (
            (self.clipboard_panel.paste_requested, self._on_clipboard_paste),
            (self.clipboard_panel.delete_requested, self._on_clipboard_delete),
            (self.clipboard_panel.clear_requested, self._on_clipboard_clear),
            (self.clipboard_panel.copy_requested, self.controller.copy_selection),
            (self.clipboard_panel.cut_requested, self.controller.cut_selection),
            (self.clipboard_panel.paste_clipboard_requested, self.controller.paste_clipboard),
            (self.clipboard_panel.close_requested, lambda: self._show_page(PAGE_KEYBOARD)),
            (self.settings_panel.changed, self._on_settings_form_changed),
            (self.settings_panel.close_requested, lambda: self._show_page(PAGE_KEYBOARD)),
            (self.settings_panel.reset_requested, self._on_reset_settings),
            (self.settings_panel.recenter_requested, self.recenter),
        ):
            sig.connect(slot)

        # --- Barre d'état ---------------------------------------------------------
        self.status_bar = QWidget(self.frame)
        self.status_bar.setObjectName("StatusBar")
        self.status_bar.setFixedHeight(22)
        status_layout = QHBoxLayout(self.status_bar)
        status_layout.setContentsMargins(4, 0, 0, 0)
        status_layout.setSpacing(4)
        self.status_label = QLabel("", self.status_bar)
        self.status_label.setObjectName("StatusLabel")
        self.status_label.setProperty("kind", "")
        status_layout.addWidget(self.status_label, 1)
        self.modifier_label = QLabel("", self.status_bar)
        self.modifier_label.setObjectName("ModifierLabel")
        status_layout.addWidget(self.modifier_label)
        self.size_grip = QSizeGrip(self.status_bar)
        self.size_grip.setFixedSize(16, 16)
        status_layout.addWidget(self.size_grip, 0, Qt.AlignBottom | Qt.AlignRight)
        frame_layout.addWidget(self.status_bar)

    def _build_keyboard_page(self) -> QWidget:
        page = QWidget(self.stack)
        page.setFocusPolicy(Qt.NoFocus)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)
        self._accents_row: QWidget | None = None
        for row in self.controller.layout.rows:
            widget = self._build_row(row, page)
            if row.name == "accents":
                self._accents_row = widget
            layout.addWidget(widget)
        layout.addStretch(0)
        return page

    def _build_row(self, row: Row, parent: QWidget) -> QWidget:
        widget = QWidget(parent)
        widget.setFocusPolicy(Qt.NoFocus)
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        for key in row.keys:
            button = KeyButton(key, self.settings.scale, widget)
            button.pressed.connect(partial(self._on_key_pressed, key.id))
            if key.action == "modifier" and key.modifier == "shift":
                button.double_clicked.connect(self._on_shift_double_click)
            layout.addWidget(button, int(round(key.width * 100)))
            self._buttons[key.id] = button
            if key.action == "modifier" and key.modifier in self._modifier_keys:
                self._modifier_keys[key.modifier].append(button)
        return widget

    # -------------------------------------------------------- presse-papiers
    def _build_clipboard_watcher(self) -> None:
        from clipboard.watcher import QtClipboardSource, make_clipboard_watcher_class

        watcher_class = make_clipboard_watcher_class()
        self._watcher = watcher_class(QtClipboardSource(), self.controller.clipboard, parent=self)
        self._watcher.entry_added.connect(self._on_clipboard_entry)
        self.controller.set_clipboard_writer(self._watcher.set_text)

    def _on_clipboard_entry(self, entry: ClipboardEntry) -> None:
        if self.stack.currentIndex() == PAGE_CLIPBOARD:
            self.clipboard_panel.refresh(self.controller.clipboard.entries,
                                         self.controller.clipboard.persist)
        if not self.btn_clipboard.text().endswith("●"):
            self.btn_clipboard.setText("📋 Presse-papiers ●")
            self.btn_clipboard.setToolTip("Nouveau texte copié — ouvrir l'historique")

    def _on_clipboard_clicked(self) -> None:
        if self.stack.currentIndex() == PAGE_CLIPBOARD:
            self._show_page(PAGE_KEYBOARD)
            return
        self.clipboard_panel.refresh(self.controller.clipboard.entries,
                                     self.controller.clipboard.persist)
        self.btn_clipboard.setText("📋 Presse-papiers")
        self.btn_clipboard.setToolTip("Ouvrir l'historique du presse-papiers")
        self._show_page(PAGE_CLIPBOARD)

    def _on_clipboard_paste(self, entry_id: int) -> None:
        entry = self.controller.clipboard.get(entry_id)
        if self.controller.paste_entry(entry_id):
            self._show_page(PAGE_KEYBOARD)
            preview = entry.preview(32) if entry else ""
            self._status(f"Collé : « {preview} »", "ok")

    def _on_clipboard_delete(self, entry_id: int) -> None:
        self.controller.remove_clipboard_entry(entry_id)
        self.clipboard_panel.refresh(self.controller.clipboard.entries,
                                     self.controller.clipboard.persist)

    def _on_clipboard_clear(self) -> None:
        self.controller.clear_clipboard_history()
        self.clipboard_panel.refresh(self.controller.clipboard.entries,
                                     self.controller.clipboard.persist)
        self._status("Historique du presse-papiers vidé", None)

    # ---------------------------------------------------------------- dictée
    def _connect_dictation(self) -> None:
        d = self.controller.dictation
        d.state_changed.connect(self._on_dictation_state)
        d.text_ready.connect(self._on_dictation_text)
        d.error.connect(self._on_dictation_error)

    def _on_dictation_clicked(self) -> None:
        if not self.settings.dictation_enabled:
            return
        d = self.controller.dictation
        if d.is_listening:
            d.stop()
            self._status("Dictée : transcription en cours…", None)
            return
        if d.is_busy:
            return
        ok, reason = d.backend.availability()
        if not ok:
            self._status(f"Dictée indisponible : {reason}", "error", 6000)
            return
        if d.start():
            self._status("Dictée : parlez… (cliquez sur « Écoute » pour terminer)", None)

    def _on_dictation_state(self, state: str) -> None:
        btn = self.btn_dictation
        if state == "listening":
            btn.setText("● Écoute…")
            btn.setToolTip("Cliquez pour terminer l'écoute et transcrire")
        elif state == "transcribing":
            btn.setText("… Transcription")
            btn.setToolTip("Transcription en cours")
        else:
            btn.setText("Dictée")
            btn.setToolTip("Démarrer/arrêter la dictée vocale")
        btn.setProperty("state", state)
        btn.style().unpolish(btn)
        btn.style().polish(btn)
        btn.update()

    def _on_dictation_text(self, text: str) -> None:
        self.controller.insert_dictation_text(text)
        preview = text if len(text) <= 48 else text[:47] + "…"
        self._status(f"Dictée insérée : « {preview} »", "ok", 5000)

    def _on_dictation_error(self, code: str, message: str) -> None:
        self._status(f"Dictée : {message}", "error", 8000)

    # ---------------------------------------------------------------- clavier
    def _on_key_pressed(self, key_id: str) -> None:
        button = self._buttons.get(key_id)
        if button is None:
            return
        button.flash()
        outcome = self.controller.press_key(key_id)
        self._refresh_modifiers()
        self._set_suggestion_bar(outcome.suggestion)
        for event in outcome.events:
            if event.kind == "autocorrected":
                self._status(f"Corrigé : « {event.word} » → « {event.autocorrect} »", "ok")
            elif event.kind == "suggestion":
                self._status(f"« {event.word} » inconnu — choisissez une suggestion", None)

    def _on_shift_double_click(self) -> None:
        state = self.controller.key_state
        state.caps = not state.caps
        state.shift = False
        self._refresh_modifiers()

    def _refresh_modifiers(self) -> None:
        state = self.controller.key_state
        for modifier, buttons in self._modifier_keys.items():
            active = bool(getattr(state, modifier, False))
            for btn in buttons:
                btn.set_highlight(active)
        active_labels = state.modifiers_active()
        if state.dead:
            active_labels.append(f"touche morte « {state.dead} »")
        self.modifier_label.setText(" · ".join(active_labels))

    def _on_suggestion_chosen(self, suggestion: str) -> None:
        event = self.controller.pending_suggestion
        word = event.word if event else ""
        replacement = self.controller.apply_suggestion(suggestion)
        self.suggestion_bar.clear()
        if replacement is not None:
            self._status(f"« {word} » → « {suggestion} »", "ok", 2500)

    def _on_add_word_requested(self, word: str) -> None:
        added = self.controller.add_word_to_personal(word)
        self.suggestion_bar.clear()
        self._status(
            f"« {word} » ajouté au lexique personnel" if added
            else f"« {word} » est déjà dans le lexique",
            "ok",
        )

    def _on_corrector_toggled(self, checked: bool) -> None:
        self.settings.update(corrector_enabled=bool(checked))

    # ---------------------------------------------------------------- réglages
    def _on_settings_clicked(self) -> None:
        if self.stack.currentIndex() == PAGE_SETTINGS:
            self._show_page(PAGE_KEYBOARD)
            return
        self.settings_panel.load_from(self.settings.settings)
        self._show_page(PAGE_SETTINGS)

    def _on_settings_form_changed(self, change: dict) -> None:
        self.settings.update(**change)

    def _on_reset_settings(self) -> None:
        self.settings.reset()
        self.settings_panel.load_from(self.settings.settings)
        self._status("Réglages réinitialisés", "ok")

    def _show_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.stack.updateGeometry()
        if index == PAGE_KEYBOARD:
            if self.controller.pending_suggestion is not None and not self._collapsed:
                self.suggestion_bar.show_event(self.controller.pending_suggestion)
            self._geometry_timer.start()
        else:
            self.suggestion_bar.clear()
        if index != PAGE_CLIPBOARD:
            self.btn_settings.setProperty("active", index == PAGE_SETTINGS)
            for btn in (self.btn_settings,):
                btn.style().unpolish(btn)
                btn.style().polish(btn)
        if not self._collapsed:
            self._resize_to_page()

    def _resize_to_page(self) -> None:
        target = max(self.sizeHint().height(), self.minimumSizeHint().height())
        if target != self.height():
            self.resize(self.width(), target)

    def _set_suggestion_bar(self, event: CorrectionEvent | None) -> None:
        was_visible = self.suggestion_bar.isVisible()
        if event is not None:
            self.suggestion_bar.show_event(event)
        else:
            self.suggestion_bar.clear()
        now_visible = self.suggestion_bar.isVisible()
        if (now_visible != was_visible and not self._collapsed
                and self.stack.currentIndex() == PAGE_KEYBOARD):
            delta = self.suggestion_bar.sizeHint().height()
            target = max(self.height() + (delta if now_visible else -delta),
                         self.minimumSizeHint().height())
            self.resize(self.width(), target)

    def _on_collapse_clicked(self) -> None:
        self._collapsed = not self._collapsed
        self.stack.setVisible(not self._collapsed)
        self.status_bar.setVisible(not self._collapsed)
        self.suggestion_bar.setVisible(False)
        self.btn_collapse.setText("▢" if self._collapsed else "▁")
        if self._collapsed:
            self._expanded_min_height = self.height()
            self.adjustSize()
        else:
            if self.controller.pending_suggestion is not None:
                self.suggestion_bar.show_event(self.controller.pending_suggestion)
            self.resize(self.width(), max(self._expanded_min_height, self.sizeHint().height()))

    # --- application des réglages ------------------------------------------------
    def _on_settings_changed(self, settings: AppSettings, changed: set[str]) -> None:
        self._apply_settings(settings, initial=False, changed=changed)

    def _apply_settings(self, settings: AppSettings, initial: bool = False,
                        changed: set[str] | None = None) -> None:
        changed = changed or set()
        if initial or "opacity" in changed:
            self.setWindowOpacity(float(settings.opacity))
        if initial or "scale" in changed:
            self._apply_scale(float(settings.scale))
        if initial or "show_accents_row" in changed:
            if self._accents_row is not None:
                self._accents_row.setVisible(bool(settings.show_accents_row))
        if initial or "corrector_enabled" in changed:
            self.btn_corrector.setChecked(bool(settings.corrector_enabled))
        if initial or "dictation_enabled" in changed:
            self.btn_dictation.setVisible(bool(settings.dictation_enabled))
            if not settings.dictation_enabled and self.controller.dictation.is_busy:
                self.controller.dictation.cancel()
        if initial or "clipboard_enabled" in changed:
            self.btn_clipboard.setVisible(bool(settings.clipboard_enabled))
            if settings.clipboard_enabled:
                if not self._watcher.running:
                    self._watcher.start()
            else:
                self._watcher.stop()
                if self.stack.currentIndex() == PAGE_CLIPBOARD:
                    self._show_page(PAGE_KEYBOARD)

    def _apply_scale(self, scale: float) -> None:
        for button in self._buttons.values():
            button.set_scale(scale)
        self.keyboard_page.layout().invalidate()
        self.adjustSize()

    # --- géométrie ------------------------------------------------------------------
    def _restore_geometry(self) -> None:
        geometry = self.settings.geometry
        if geometry and self._geometry_on_screen(geometry):
            self.setGeometry(QRect(*geometry))
        else:
            self.adjustSize()
            self.recenter()

    def _geometry_on_screen(self, geom: list[int]) -> bool:
        rect = QRect(*geom)
        for screen in QGuiApplication.screens():
            avail = screen.availableGeometry()
            inter = avail.intersected(rect)
            if inter.width() >= 120 and inter.height() >= 40:
                return True
        return False

    def recenter(self) -> None:
        screen = QGuiApplication.screenAt(self.cursor().pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        if self.width() < 100:
            self.adjustSize()
        x = avail.x() + (avail.width() - self.width()) // 2
        y = avail.y() + avail.height() - self.height() - 48
        self.move(max(avail.x(), x), max(avail.y(), y))

    def _on_drag_finished(self) -> None:
        self._geometry_timer.start()

    def _save_geometry(self) -> None:
        if self._collapsed or self.stack.currentIndex() != PAGE_KEYBOARD:
            return
        self.settings.update(geometry=[self.x(), self.y(), self.width(), self.height()])

    # --- divers ------------------------------------------------------------------------
    def _status(self, text: str, kind: str | None = None, timeout_ms: int = 3000) -> None:
        self.status_label.setText(text)
        self.status_label.setProperty("kind", kind or "")
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        if text and timeout_ms > 0:
            self._status_timer.start(timeout_ms)
        else:
            self._status_timer.stop()

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        if self.isVisible():
            self._geometry_timer.start()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.isVisible():
            self._geometry_timer.start()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if is_windows():
            apply_no_activate(int(self.winId()))

    def closeEvent(self, event) -> None:  # noqa: N802
        self._geometry_timer.stop()
        self._save_geometry()
        try:
            self._watcher.stop()
        except Exception:
            pass
        self.controller.shutdown()
        super().closeEvent(event)

    # --- aides de test ---------------------------------------------------------------
    def key_button(self, key_id: str) -> KeyButton:
        return self._buttons[key_id]

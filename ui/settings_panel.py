"""Panneau de réglages : affichage, langue, modules, presse-papiers, dictée."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.config import (
    AppSettings,
    CLIPBOARD_MAX_MAX,
    CLIPBOARD_MAX_MIN,
    DICTATION_MODEL_LABELS,
    DICTATION_MODELS,
    LANGUAGE_LABELS,
    LANGUAGES,
    OPACITY_MAX,
    OPACITY_MIN,
    SCALE_MAX,
    SCALE_MIN,
    SILENCE_MAX,
    SILENCE_MIN,
)
from ui.theme import STYLESHEET


class SettingsPanel(QWidget):
    """Formulaire de réglages ; chaque changement émet ``changed`` (dict)."""

    changed = Signal(dict)
    reset_requested = Signal()
    recenter_requested = Signal()
    close_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("Réglages", self)
        title.setObjectName("PanelTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.btn_back = QPushButton("← Clavier", self)
        self.btn_back.setObjectName("SecondaryButton")
        self.btn_back.setFocusPolicy(Qt.NoFocus)
        self.btn_back.clicked.connect(self.close_requested.emit)
        header.addWidget(self.btn_back)
        outer.addLayout(header)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget(scroll)
        self._body_layout = QVBoxLayout(body)
        self._body_layout.setContentsMargins(0, 0, 4, 0)
        self._body_layout.setSpacing(10)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        # --- Affichage ---------------------------------------------------
        grid = self._section("Affichage")
        self.scale_slider = self._slider(int(SCALE_MIN * 100), int(SCALE_MAX * 100))
        self.scale_value = QLabel("100 %", body)
        row = QHBoxLayout()
        row.addWidget(self.scale_slider, 1)
        row.addWidget(self.scale_value)
        grid.addWidget(QLabel("Taille du clavier", body), 0, 0)
        grid.addLayout(row, 0, 1)

        self.opacity_slider = self._slider(int(OPACITY_MIN * 100), int(OPACITY_MAX * 100))
        self.opacity_value = QLabel("96 %", body)
        row2 = QHBoxLayout()
        row2.addWidget(self.opacity_slider, 1)
        row2.addWidget(self.opacity_value)
        grid.addWidget(QLabel("Opacité", body), 1, 0)
        grid.addLayout(row2, 1, 1)

        self.chk_accents = QCheckBox("Afficher la rangée « Accents »", body)
        grid.addWidget(self.chk_accents, 2, 0, 1, 2)

        self.btn_recenter = QPushButton("Recentrer la fenêtre", body)
        self.btn_recenter.setObjectName("SecondaryButton")
        self.btn_recenter.setFocusPolicy(Qt.NoFocus)
        self.btn_recenter.setToolTip("La position et la taille sont mémorisées automatiquement")
        self.btn_recenter.clicked.connect(self.recenter_requested.emit)
        grid.addWidget(self.btn_recenter, 3, 0, 1, 2)

        # --- Langue --------------------------------------------------------
        grid = self._section("Langue (dictée)")
        self.cmb_language = QComboBox(body)
        self.cmb_language.setFocusPolicy(Qt.NoFocus)
        for code in LANGUAGES:
            self.cmb_language.addItem(LANGUAGE_LABELS.get(code, code), code)
        grid.addWidget(self.cmb_language, 0, 0, 1, 2)

        # --- Modules ---------------------------------------------------------
        grid = self._section("Modules")
        self.chk_dictation = QCheckBox("Activer la dictée vocale", body)
        self.chk_clipboard = QCheckBox("Activer le presse-papiers", body)
        self.chk_corrector = QCheckBox("Activer le correcteur orthographique", body)
        self.chk_autocorrect = QCheckBox("Correction automatique des fautes fréquentes", body)
        for i, chk in enumerate((self.chk_dictation, self.chk_clipboard, self.chk_corrector,
                                 self.chk_autocorrect)):
            grid.addWidget(chk, i, 0, 1, 2)

        # --- Presse-papiers ----------------------------------------------------
        grid = self._section("Presse-papiers")
        self.chk_clipboard_persist = QCheckBox(
            "Conserver l'historique sur le disque (%APPDATA%\\ClavierVisuel)", body)
        grid.addWidget(self.chk_clipboard_persist, 0, 0, 1, 2)
        self.spn_clipboard_max = QSpinBox(body)
        self.spn_clipboard_max.setRange(CLIPBOARD_MAX_MIN, CLIPBOARD_MAX_MAX)
        self.spn_clipboard_max.setFocusPolicy(Qt.NoFocus)
        grid.addWidget(QLabel("Nombre d'entrées conservées", body), 1, 0)
        grid.addWidget(self.spn_clipboard_max, 1, 1, Qt.AlignRight)

        # --- Dictée ---------------------------------------------------------------
        grid = self._section("Dictée")
        self.cmb_model = QComboBox(body)
        self.cmb_model.setFocusPolicy(Qt.NoFocus)
        for model in DICTATION_MODELS:
            self.cmb_model.addItem(DICTATION_MODEL_LABELS.get(model, model), model)
        grid.addWidget(QLabel("Modèle de transcription", body), 0, 0)
        grid.addWidget(self.cmb_model, 0, 1)
        self.spn_silence = QDoubleSpinBox(body)
        self.spn_silence.setRange(SILENCE_MIN, SILENCE_MAX)
        self.spn_silence.setSingleStep(0.1)
        self.spn_silence.setDecimals(1)
        self.spn_silence.setSuffix(" s")
        self.spn_silence.setFocusPolicy(Qt.NoFocus)
        grid.addWidget(QLabel("Silence avant arrêt automatique", body), 1, 0)
        grid.addWidget(self.spn_silence, 1, 1, Qt.AlignRight)
        note = QLabel(
            "La dictée fonctionne hors-ligne avec faster-whisper. Le modèle choisi est "
            "téléchargé une seule fois (~75 Mo à 1,5 Go) puis réutilisé sans connexion. "
            "Les réglages sont enregistrés immédiatement.", body)
        note.setObjectName("PanelSubtitle")
        note.setWordWrap(True)
        grid.addWidget(note, 2, 0, 1, 2)

        # --- Pied -------------------------------------------------------------------
        footer = QHBoxLayout()
        self.btn_reset = QPushButton("Réinitialiser les réglages", body)
        self.btn_reset.setObjectName("SecondaryButton")
        self.btn_reset.setProperty("danger", "true")
        self.btn_reset.setFocusPolicy(Qt.NoFocus)
        self.btn_reset.clicked.connect(self.reset_requested.emit)
        footer.addWidget(self.btn_reset)
        footer.addStretch(1)
        self._body_layout.addLayout(footer)
        self._body_layout.addStretch(1)

        self._connect_signals()

    # --- construction ---------------------------------------------------------
    def _section(self, title: str):
        box = QWidget(self)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lbl = QLabel(title, box)
        lbl.setStyleSheet("font-weight: 600; font-size: 13px; padding-top: 4px;")
        lay.addWidget(lbl)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        self._body_layout.addWidget(box)
        return grid

    def _slider(self, lo: int, hi: int) -> QSlider:
        slider = QSlider(Qt.Horizontal, self)
        slider.setRange(lo, hi)
        slider.setSingleStep(5)
        slider.setFocusPolicy(Qt.NoFocus)
        return slider

    def _connect_signals(self) -> None:
        self.scale_slider.valueChanged.connect(self._on_scale)
        self.opacity_slider.valueChanged.connect(self._on_opacity)
        self.chk_accents.toggled.connect(lambda v: self._emit(show_accents_row=bool(v)))
        self.cmb_language.currentIndexChanged.connect(self._on_language)
        self.chk_dictation.toggled.connect(lambda v: self._emit(dictation_enabled=bool(v)))
        self.chk_clipboard.toggled.connect(lambda v: self._emit(clipboard_enabled=bool(v)))
        self.chk_corrector.toggled.connect(lambda v: self._emit(corrector_enabled=bool(v)))
        self.chk_autocorrect.toggled.connect(lambda v: self._emit(autocorrect_enabled=bool(v)))
        self.chk_clipboard_persist.toggled.connect(
            lambda v: self._emit(clipboard_persistence=bool(v)))
        self.spn_clipboard_max.valueChanged.connect(
            lambda v: self._emit(clipboard_max_entries=int(v)))
        self.cmb_model.currentIndexChanged.connect(self._on_model)
        self.spn_silence.valueChanged.connect(
            lambda v: self._emit(dictation_silence_seconds=float(v)))

    # --- chargement ------------------------------------------------------------
    def load_from(self, settings: AppSettings) -> None:
        self._loading = True
        try:
            self.scale_slider.setValue(int(round(settings.scale * 100)))
            self.scale_value.setText(f"{int(round(settings.scale * 100))} %")
            self.opacity_slider.setValue(int(round(settings.opacity * 100)))
            self.opacity_value.setText(f"{int(round(settings.opacity * 100))} %")
            self.chk_accents.setChecked(settings.show_accents_row)
            idx = self.cmb_language.findData(settings.language)
            self.cmb_language.setCurrentIndex(idx if idx >= 0 else 0)
            self.chk_dictation.setChecked(settings.dictation_enabled)
            self.chk_clipboard.setChecked(settings.clipboard_enabled)
            self.chk_corrector.setChecked(settings.corrector_enabled)
            self.chk_autocorrect.setChecked(settings.autocorrect_enabled)
            self.chk_clipboard_persist.setChecked(settings.clipboard_persistence)
            self.spn_clipboard_max.setValue(settings.clipboard_max_entries)
            idx = self.cmb_model.findData(settings.dictation_model)
            self.cmb_model.setCurrentIndex(idx if idx >= 0 else 2)
            self.spn_silence.setValue(settings.dictation_silence_seconds)
        finally:
            self._loading = False

    # --- évènements ---------------------------------------------------------------
    def _emit(self, **change) -> None:
        if self._loading:
            return
        self.changed.emit(change)

    def _on_scale(self, value: int) -> None:
        self.scale_value.setText(f"{value} %")
        self._emit(scale=round(value / 100.0, 2))

    def _on_opacity(self, value: int) -> None:
        self.opacity_value.setText(f"{value} %")
        self._emit(opacity=round(value / 100.0, 2))

    def _on_language(self, index: int) -> None:
        code = self.cmb_language.itemData(index)
        if code:
            self._emit(language=str(code))

    def _on_model(self, index: int) -> None:
        model = self.cmb_model.itemData(index)
        if model:
            self._emit(dictation_model=str(model))

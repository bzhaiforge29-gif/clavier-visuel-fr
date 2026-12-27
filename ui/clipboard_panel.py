"""Panneau « Presse-papiers » : historique, coller, supprimer, copier/couper/coller."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from clipboard.history import ClipboardEntry


class ClipboardPanel(QWidget):
    """Liste l'historique du presse-papiers et pilote les actions associées."""

    paste_requested = Signal(int)
    delete_requested = Signal(int)
    clear_requested = Signal()
    copy_requested = Signal()
    cut_requested = Signal()
    paste_clipboard_requested = Signal()
    close_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("Presse-papiers", self)
        title.setObjectName("PanelTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.btn_copy = self._button("Copier", "Copier la sélection de l'application active (Ctrl+C)")
        self.btn_cut = self._button("Couper", "Couper la sélection de l'application active (Ctrl+X)")
        self.btn_paste = self._button("Coller", "Coller le presse-papiers système (Ctrl+V)")
        self.btn_back = self._button("← Clavier", "Revenir au clavier")
        header.addWidget(self.btn_copy)
        header.addWidget(self.btn_cut)
        header.addWidget(self.btn_paste)
        header.addWidget(self.btn_back)
        root.addLayout(header)

        self.subtitle = QLabel(
            "Cliquez sur une entrée pour la recoller dans l'application active. "
            "Tout reste en local sur cet ordinateur.", self)
        self.subtitle.setObjectName("PanelSubtitle")
        self.subtitle.setWordWrap(True)
        root.addWidget(self.subtitle)

        self.list = QListWidget(self)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setSelectionMode(QListWidget.NoSelection)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setVisible(False)
        root.addWidget(self.list, 1)

        self.empty_label = QLabel(
            "Aucun texte dans l'historique pour l'instant.\n"
            "Copiez un texte (Ctrl+C) dans n'importe quelle application pour le retrouver ici.",
            self)
        self.empty_label.setObjectName("PanelSubtitle")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)
        root.addWidget(self.empty_label, 1)

        footer = QHBoxLayout()
        self.persistence_label = QLabel("", self)
        self.persistence_label.setObjectName("PanelSubtitle")
        footer.addWidget(self.persistence_label)
        footer.addStretch(1)
        self.btn_clear = self._button("Tout effacer", "Vider l'historique du presse-papiers")
        self.btn_clear.setProperty("danger", "true")
        footer.addWidget(self.btn_clear)
        root.addLayout(footer)

        self.btn_copy.clicked.connect(self.copy_requested.emit)
        self.btn_cut.clicked.connect(self.cut_requested.emit)
        self.btn_paste.clicked.connect(self.paste_clipboard_requested.emit)
        self.btn_back.clicked.connect(self.close_requested.emit)
        self.btn_clear.clicked.connect(self.clear_requested.emit)

    def _button(self, text: str, tip: str = "") -> QPushButton:
        btn = QPushButton(text, self)
        btn.setObjectName("SecondaryButton")
        btn.setFocusPolicy(Qt.NoFocus)
        if tip:
            btn.setToolTip(tip)
        return btn

    # --- contenu ---------------------------------------------------------------
    def refresh(self, entries: list[ClipboardEntry], persist: bool = False) -> None:
        self.list.clear()
        self.persistence_label.setText(
            "Historique conservé sur le disque (%APPDATA%\\ClavierVisuel)."
            if persist else
            "Historique en mémoire uniquement — rien n'est écrit sur le disque."
        )
        has_entries = bool(entries)
        self.list.setVisible(has_entries)
        self.empty_label.setVisible(not has_entries)
        self.btn_clear.setEnabled(has_entries)
        self.btn_paste.setEnabled(True)
        for entry in entries:
            item = QListWidgetItem(self.list)
            widget = self._make_row(entry)
            item.setSizeHint(widget.sizeHint())
            self.list.addItem(item)
            self.list.setItemWidget(item, widget)

    def _make_row(self, entry: ClipboardEntry) -> QWidget:
        row = QWidget(self)
        row.setObjectName("ClipboardItem")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(10, 6, 8, 6)
        lay.setSpacing(8)

        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        preview = QLabel(entry.preview(78), row)
        preview.setObjectName("ClipboardPreview")
        lines = entry.text.count("\n") + 1
        chars = len(entry.text)
        meta_bits = [entry.timestamp_label(), f"{chars} caractère{'s' if chars > 1 else ''}"]
        if lines > 1:
            meta_bits.append(f"{lines} lignes")
        meta = QLabel(" · ".join(meta_bits), row)
        meta.setObjectName("ClipboardMeta")
        text_col.addWidget(preview)
        text_col.addWidget(meta)
        lay.addLayout(text_col, 1)

        paste_btn = QPushButton("Coller", row)
        paste_btn.setObjectName("SecondaryButton")
        paste_btn.setProperty("primary", "true")
        paste_btn.setFocusPolicy(Qt.NoFocus)
        paste_btn.clicked.connect(lambda _c=False, i=entry.id: self.paste_requested.emit(i))
        lay.addWidget(paste_btn)

        del_btn = QPushButton("✕", row)
        del_btn.setObjectName("SecondaryButton")
        del_btn.setProperty("danger", "true")
        del_btn.setFocusPolicy(Qt.NoFocus)
        del_btn.setToolTip("Supprimer cette entrée")
        del_btn.clicked.connect(lambda _c=False, i=entry.id: self.delete_requested.emit(i))
        lay.addWidget(del_btn)
        return row

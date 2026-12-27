"""Barre de suggestions du correcteur (au-dessus du clavier)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from correction.engine import CorrectionEvent


class SuggestionBar(QWidget):
    """Affiche jusqu'à 5 suggestions cliquables + « Ajouter au lexique »."""

    suggestion_chosen = Signal(str)
    add_word_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SuggestionBar")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(8, 4, 8, 4)
        self._layout.setSpacing(6)
        self._hint = QLabel("", self)
        self._hint.setObjectName("SuggestionHint")
        self._layout.addWidget(self._hint)
        self._buttons: list[QPushButton] = []
        self._add_button = QPushButton("＋ Lexique", self)
        self._add_button.setObjectName("SecondaryButton")
        self._add_button.setFocusPolicy(Qt.NoFocus)
        self._add_button.setToolTip("Ajouter ce mot au lexique personnel")
        self._add_button.clicked.connect(self._on_add_clicked)
        self._layout.addWidget(self._add_button, 0, Qt.AlignVCenter)
        self._layout.addStretch(1)
        self._event: CorrectionEvent | None = None
        self.setVisible(False)

    @property
    def event(self) -> CorrectionEvent | None:
        return self._event

    def show_event(self, event: CorrectionEvent) -> None:
        self._clear_buttons()
        self._event = event
        word = event.word
        if event.kind == "autocorrect" and not event.suggestions:
            self._hint.setText(f"« {word} » → {event.autocorrect} ?")
        else:
            self._hint.setText(f"« {word} » inconnu :")
        for idx, suggestion in enumerate(event.suggestions[:5]):
            btn = QPushButton(suggestion, self)
            btn.setObjectName("SuggestionButton")
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setProperty("primary", "true" if idx == 0 else "false")
            btn.clicked.connect(lambda _checked=False, s=suggestion: self._on_suggestion(s))
            self._layout.insertWidget(idx + 1, btn)
            self._buttons.append(btn)
        self._add_button.setVisible(bool(word))
        self.setVisible(True)

    def _clear_buttons(self) -> None:
        for btn in self._buttons:
            self._layout.removeWidget(btn)
            btn.deleteLater()
        self._buttons.clear()

    def clear(self) -> None:
        self._clear_buttons()
        self._event = None
        self.setVisible(False)

    def _on_suggestion(self, suggestion: str) -> None:
        self.suggestion_chosen.emit(suggestion)

    def _on_add_clicked(self) -> None:
        if self._event is not None and self._event.word:
            self.add_word_requested.emit(self._event.word)

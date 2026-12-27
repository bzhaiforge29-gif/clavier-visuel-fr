"""Composants Qt réutilisables : touches du clavier et boutons de barre d'outils."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QSizePolicy, QWidget

from ui.keymap import KeyDef
from ui.theme import COLORS

BASE_KEY_WIDTH = 46
BASE_KEY_HEIGHT = 46
BASE_ACCENT_HEIGHT = 34
REPEAT_DELAY_MS = 480
REPEAT_INTERVAL_MS = 55


class KeyButton(QPushButton):
    """Touche dessinée à la main : légende principale + légendes secondaires.

    * ``pressed`` est émis à chaque frappe (répétition automatique comprise).
    * ``double_clicked`` est émis au double-clic (verrouillage Maj).
    """

    double_clicked = Signal()

    def __init__(self, key: KeyDef, scale: float = 1.0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self._scale = float(scale)
        self._repeat_active = False
        self._flash = False
        self._highlight = False
        self.setObjectName("KeyButton")
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        if key.tooltip:
            self.setToolTip(key.tooltip)

        self._repeat_delay = QTimer(self)
        self._repeat_delay.setSingleShot(True)
        self._repeat_delay.setInterval(REPEAT_DELAY_MS)
        self._repeat_delay.timeout.connect(self._start_repeat)
        self._repeat_timer = QTimer(self)
        self._repeat_timer.setInterval(REPEAT_INTERVAL_MS)
        self._repeat_timer.timeout.connect(self._emit_repeat)

        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.setInterval(120)
        self._flash_timer.timeout.connect(self._end_flash)

    # --- apparence -----------------------------------------------------------
    def set_scale(self, scale: float) -> None:
        self._scale = float(scale)
        self.updateGeometry()
        self.update()

    def set_highlight(self, active: bool) -> None:
        """Met la touche en surbrillance (Maj, Verr. Maj, AltGr actifs)."""
        if active != self._highlight:
            self._highlight = active
            self.update()

    def is_highlighted(self) -> bool:
        return self._highlight

    def flash(self) -> None:
        """Retour visuel bref après injection."""
        self._flash = True
        self._flash_timer.start()
        self.update()

    def _end_flash(self) -> None:
        self._flash = False
        self.update()

    def _is_accent_row(self) -> bool:
        return self.key.kind in ("dead",) and self.key.width < 0.9

    def sizeHint(self) -> QSize:
        height = BASE_ACCENT_HEIGHT if self.key.id.startswith(("acc_",)) else BASE_KEY_HEIGHT
        width = BASE_KEY_WIDTH * self.key.width
        return QSize(int(round(width * self._scale)), int(round(height * self._scale)))

    def minimumSizeHint(self) -> QSize:
        hint = self.sizeHint()
        return QSize(int(hint.width() * 0.55), hint.height())

    # --- évènements -------------------------------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton and self.key.repeat and self.isEnabled():
            self._repeat_delay.start()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._repeat_delay.stop()
        self._repeat_timer.stop()
        self._repeat_active = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._repeat_delay.stop()
            self._repeat_timer.stop()
            self.double_clicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _start_repeat(self) -> None:
        if self.isDown() or self._repeat_delay.isActive():
            self._repeat_active = True
            self._repeat_timer.start()

    def _emit_repeat(self) -> None:
        if not self.isEnabled():
            self._repeat_timer.stop()
            return
        self.flash()
        self.pressed.emit()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._repeat_delay.stop()
        self._repeat_timer.stop()
        super().leaveEvent(event)

    # --- peinture -----------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -1, -1)
        radius = max(4.0, 6.0 * self._scale)

        if not self.isEnabled():
            bg = QColor("#232830")
            fg = QColor("#5b6473")
            border = QColor("#2c323d")
        elif self._flash or self.isDown():
            bg = QColor(COLORS["key_pressed"])
            fg = QColor("#0a1730")
            border = QColor(COLORS["accent"])
        elif self._highlight:
            bg = QColor(COLORS["accent_soft"])
            fg = QColor(COLORS["key_text"])
            border = QColor(COLORS["accent"])
        elif self.underMouse():
            bg = QColor(COLORS["key_hover"])
            fg = QColor(COLORS["key_text"])
            border = QColor(COLORS["border"])
        else:
            bg = QColor(COLORS["key"])
            fg = QColor(COLORS["key_text"])
            border = QColor(COLORS["border"])

        painter.setPen(QPen(border, 1))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        # Légendes secondaires (Maj en haut à gauche, AltGr en haut à droite)
        small = QFont(self.font())
        small.setPixelSize(max(8, int(round(9 * self._scale))))
        small.setBold(False)
        small_fg = QColor("#c9d3e6") if self.isEnabled() else QColor("#5b6473")
        if self._flash or self.isDown():
            small_fg = QColor("#12305e")
        painter.setFont(small)
        painter.setPen(QPen(small_fg))
        top = rect.top() + max(2, int(3 * self._scale))
        pad = max(4, int(6 * self._scale))
        if self.key.altgr_label:
            painter.drawText(
                rect.adjusted(0, top - rect.top(), -pad, 0),
                Qt.AlignRight | Qt.AlignTop,
                self.key.altgr_label,
            )
        if self.key.alt_label:
            painter.drawText(
                rect.adjusted(pad, top - rect.top(), 0, 0),
                Qt.AlignLeft | Qt.AlignTop,
                self.key.alt_label,
            )

        # Légende principale
        main_font = QFont(self.font())
        size = 11.0
        text = self.key.label
        if self.key.kind == "modifier" or self.key.kind == "action" and len(text) > 3:
            size = 9.5
            main_font.setBold(False)
        elif len(text) > 2:
            size = 10.0
            main_font.setBold(False)
        else:
            main_font.setBold(True)
        if self.key.id.startswith("acc_"):
            size = 9.5
        main_font.setPixelSize(max(9, int(round(size * self._scale))))
        painter.setFont(main_font)
        painter.setPen(QPen(fg))
        painter.drawText(rect.adjusted(0, 0, 0, 0), Qt.AlignCenter, text)
        painter.end()


class ToolButton(QPushButton):
    """Bouton compact de la barre d'outils (sans prise de focus)."""

    def __init__(self, text: str, tooltip: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("ToolButton")
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.PointingHandCursor)
        if tooltip:
            self.setToolTip(tooltip)

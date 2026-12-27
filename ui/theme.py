"""Thème visuel (feuille de style Qt) du clavier."""

from __future__ import annotations

COLORS = {
    "bg": "#1e222a",
    "bg_title": "#161a20",
    "key": "#2c323d",
    "key_hover": "#3a4252",
    "key_pressed": "#4f8cff",
    "key_text": "#f2f4f8",
    "key_muted": "#9aa4b5",
    "accent": "#4f8cff",
    "accent_soft": "#2b4a80",
    "danger": "#e5534b",
    "ok": "#3fb950",
    "warn": "#d29922",
    "border": "#3a4150",
}

STYLESHEET = f"""
QWidget {{
    color: {COLORS['key_text']};
    font-family: "Segoe UI", "Inter", "DejaVu Sans", sans-serif;
}}
#MainFrame {{
    background: {COLORS['bg']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
}}
#TitleBar {{
    background: {COLORS['bg_title']};
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}}
#AppTitle {{
    color: {COLORS['key_text']};
    font-size: 13px;
    font-weight: 600;
    padding-left: 6px;
}}
#ToolButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 5px 9px;
    color: {COLORS['key_muted']};
    font-size: 12px;
}}
#ToolButton:hover {{
    background: {COLORS['key']};
    color: {COLORS['key_text']};
}}
#ToolButton:checked {{
    background: {COLORS['accent_soft']};
    border: 1px solid {COLORS['accent']};
    color: {COLORS['key_text']};
}}
#ToolButton[active="true"] {{
    background: {COLORS['accent_soft']};
    border: 1px solid {COLORS['accent']};
    color: {COLORS['key_text']};
}}
#ToolButton[danger="true"]:hover {{
    background: {COLORS['danger']};
    color: white;
}}
#ToolButton[role="dictation"][state="listening"] {{
    background: {COLORS['ok']};
    border: 1px solid {COLORS['ok']};
    color: #08110a;
    font-weight: 600;
}}
#ToolButton[role="dictation"][state="transcribing"] {{
    background: {COLORS['warn']};
    border: 1px solid {COLORS['warn']};
    color: #1a1405;
    font-weight: 600;
}}
#StatusBar {{
    background: {COLORS['bg_title']};
    border-bottom-left-radius: 10px;
    border-bottom-right-radius: 10px;
}}
#StatusLabel {{
    color: {COLORS['key_muted']};
    font-size: 11px;
    padding: 3px 8px;
}}
#StatusLabel[kind="error"] {{ color: {COLORS['danger']}; }}
#StatusLabel[kind="ok"] {{ color: {COLORS['ok']}; }}
#ModifierLabel {{
    color: {COLORS['accent']};
    font-size: 11px;
    font-weight: 600;
    padding: 3px 8px;
}}
#SuggestionBar {{
    background: {COLORS['bg_title']};
    border-top: 1px solid {COLORS['border']};
    border-bottom: 1px solid {COLORS['border']};
}}
#SuggestionHint {{ color: {COLORS['key_muted']}; font-size: 12px; padding: 0 6px; }}
#SuggestionButton {{
    background: {COLORS['key']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 13px;
    font-weight: 600;
}}
#SuggestionButton:hover {{ background: {COLORS['key_hover']}; }}
#SuggestionButton[primary="true"] {{
    border: 1px solid {COLORS['accent']};
    background: {COLORS['accent_soft']};
}}
#PanelTitle {{ font-size: 16px; font-weight: 700; }}
#PanelSubtitle {{ color: {COLORS['key_muted']}; font-size: 12px; }}
#SecondaryButton {{
    background: {COLORS['key']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
}}
#SecondaryButton:hover {{ background: {COLORS['key_hover']}; }}
#SecondaryButton[primary="true"] {{
    background: {COLORS['accent']};
    border: 1px solid {COLORS['accent']};
    color: #06122b;
    font-weight: 600;
}}
#SecondaryButton[danger="true"]:hover {{ background: {COLORS['danger']}; color: white; }}
#ClipboardItem {{
    background: {COLORS['key']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
}}
#ClipboardItem:hover {{ border: 1px solid {COLORS['accent']}; }}
#ClipboardPreview {{ font-size: 13px; }}
#ClipboardMeta {{ color: {COLORS['key_muted']}; font-size: 11px; }}
QListWidget {{
    background: transparent;
    border: none;
}}
QCheckBox {{ font-size: 12px; spacing: 8px; }}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border: 1px solid {COLORS['border']};
    border-radius: 3px;
    background: {COLORS['key']};
}}
QCheckBox::indicator:hover {{ border: 1px solid {COLORS['accent']}; }}
QCheckBox::indicator:checked {{
    background: {COLORS['accent']};
    border: 1px solid {COLORS['accent']};
}}
QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {COLORS['key']};
    border: 1px solid {COLORS['border']};
    border-radius: 5px;
    padding: 3px 6px;
    font-size: 12px;
}}
QComboBox QAbstractItemView {{
    background: {COLORS['bg_title']};
    selection-background-color: {COLORS['accent_soft']};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {COLORS['key']};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {COLORS['accent']};
    width: 14px;
    margin: -6px 0;
    border-radius: 7px;
}}
QSlider::sub-page:horizontal {{ background: {COLORS['accent_soft']}; border-radius: 2px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {COLORS['border']}; border-radius: 4px; min-height: 24px; }}
"""

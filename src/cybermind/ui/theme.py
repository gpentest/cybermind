"""Identité visuelle CyberMind : palette et feuille de style Qt (QSS)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    background: str
    surface: str
    surface_alt: str
    border: str
    primary: str      # bleu électrique
    accent: str       # cyan lumineux
    violet: str       # violet technologique
    text: str
    muted: str
    success: str = "#3DDC97"
    warning: str = "#FFB547"
    danger: str = "#FF5C7A"


THEMES: dict[str, Palette] = {
    "dark": Palette(background="#080B14", surface="#0E1424", surface_alt="#141C31", border="#1F2A45",
                    primary="#087CFF", accent="#00D9FF", violet="#7957FF", text="#F5F7FA", muted="#8B95A7"),
    "midnight": Palette(background="#05070D", surface="#0A0F1C", surface_alt="#10182A", border="#1A2440",
                        primary="#087CFF", accent="#00D9FF", violet="#7957FF", text="#F5F7FA", muted="#8B95A7"),
}

VERDICT_COLORS = {"correct": "#3DDC97", "partial": "#FFB547", "incorrect": "#FF5C7A"}
MONO_FONT = "'JetBrains Mono', 'Ubuntu Mono', 'DejaVu Sans Mono', monospace"


def palette(name: str = "dark") -> Palette:
    return THEMES.get(name, THEMES["dark"])


def stylesheet(name: str = "dark") -> str:
    p = palette(name)
    return f"""
* {{ font-family: 'Inter', 'Ubuntu', 'Cantarell', sans-serif; font-size: 14px; color: {p.text}; }}
QMainWindow, QWidget#Root, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {p.background}; }}
QToolTip {{ background: {p.surface_alt}; color: {p.text}; border: 1px solid {p.border}; padding: 6px; }}

/* Barre latérale */
QFrame#Sidebar {{ background: {p.surface}; border-right: 1px solid {p.border}; }}
QPushButton#NavButton {{ text-align: left; padding: 10px 16px; border: none; border-radius: 10px;
    background: transparent; color: {p.muted}; font-weight: 500; }}
QPushButton#NavButton:hover {{ background: {p.surface_alt}; color: {p.text}; }}
QPushButton#NavButton:checked {{ background: rgba(8,124,255,0.16); color: {p.accent}; font-weight: 600; }}
QLabel#Slogan {{ color: {p.violet}; font-size: 10px; letter-spacing: 2px; font-weight: 600; }}

/* Titres */
QLabel#PageTitle {{ font-size: 26px; font-weight: 700; }}
QLabel#PageSubtitle {{ color: {p.muted}; font-size: 14px; }}
QLabel#SectionTitle {{ font-size: 16px; font-weight: 600; color: {p.text}; }}
QLabel#Muted {{ color: {p.muted}; }}
QLabel#Kicker {{ color: {p.accent}; font-size: 11px; font-weight: 700; letter-spacing: 1.5px; }}

/* Cartes */
QFrame#Card {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 16px; }}
QFrame#CardHighlight {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(8,124,255,0.22),
    stop:1 rgba(121,87,255,0.18)); border: 1px solid rgba(0,217,255,0.35); border-radius: 16px; }}
QLabel#TileValue {{ font-size: 28px; font-weight: 700; }}
QLabel#TileLabel {{ color: {p.muted}; font-size: 12px; }}

/* Boutons */
QPushButton {{ background: {p.surface_alt}; border: 1px solid {p.border}; border-radius: 10px; padding: 8px 16px; }}
QPushButton:hover {{ border-color: {p.primary}; }}
QPushButton:disabled {{ color: {p.muted}; background: {p.surface}; }}
QPushButton#Primary {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {p.primary}, stop:1 {p.violet});
    border: none; color: white; font-weight: 600; padding: 10px 22px; }}
QPushButton#Primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {p.accent}, stop:1 {p.primary}); }}
QPushButton#Primary:disabled {{ background: {p.surface_alt}; color: {p.muted}; }}
QPushButton#Danger {{ border-color: {p.danger}; color: {p.danger}; }}
QPushButton#Chip {{ border-radius: 14px; padding: 6px 14px; }}
QPushButton#Chip:checked {{ background: rgba(0,217,255,0.15); border-color: {p.accent}; color: {p.accent}; }}

/* Saisie */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{ background: {p.surface_alt}; border: 1px solid {p.border};
    border-radius: 10px; padding: 8px; selection-background-color: {p.primary}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {p.accent}; }}
QComboBox QAbstractItemView {{ background: {p.surface_alt}; border: 1px solid {p.border}; selection-background-color: {p.primary}; }}
QPlainTextEdit#Terminal, QLineEdit#TerminalInput {{ font-family: {MONO_FONT}; background: #04060B; color: #C8F7FF;
    border: 1px solid {p.border}; }}
QPlainTextEdit#Code, QLabel#Code {{ font-family: {MONO_FONT}; background: #04060B; color: #C8F7FF;
    border: 1px solid {p.border}; border-radius: 10px; padding: 10px; }}

QRadioButton, QCheckBox {{ spacing: 10px; padding: 4px; border-radius: 10px; }}
QRadioButton:hover, QCheckBox:hover {{ background: {p.surface_alt}; }}
QRadioButton::indicator, QCheckBox::indicator {{ width: 18px; height: 18px; }}
QWidget#ChoiceRow {{ border-radius: 10px; }}
QWidget#ChoiceRow:hover {{ background: {p.surface_alt}; }}
QRadioButton::indicator {{ border-radius: 9px; border: 2px solid {p.muted}; }}
QRadioButton::indicator:disabled, QCheckBox::indicator:disabled {{ border-color: {p.border}; }}
QRadioButton::indicator:checked:disabled {{ border: 5px solid {p.muted}; background: {p.background}; }}
QCheckBox::indicator:checked:disabled {{ background: {p.muted}; border-color: {p.muted}; }}
QRadioButton::indicator:checked {{ border: 5px solid {p.accent}; background: {p.background}; }}
QCheckBox::indicator {{ border-radius: 5px; border: 2px solid {p.muted}; }}
QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; }}

/* Listes et tableaux */
QListWidget, QTableWidget, QTreeWidget {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 12px;
    alternate-background-color: {p.surface_alt}; gridline-color: {p.border}; }}
QListWidget::item {{ padding: 10px; border-radius: 8px; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background: rgba(8,124,255,0.25); color: {p.text}; }}
QHeaderView::section {{ background: {p.surface_alt}; color: {p.muted}; border: none; padding: 8px; font-weight: 600; }}

QProgressBar {{ background: {p.surface_alt}; border: none; border-radius: 5px; height: 10px; text-align: center; font-size: 10px; }}
QProgressBar::chunk {{ border-radius: 5px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {p.primary}, stop:1 {p.accent}); }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p.muted}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar:horizontal {{ height: 0; }}

QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {p.muted}; padding: 8px 16px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p.accent}; border-bottom-color: {p.accent}; }}
QMenu {{ background: {p.surface}; border: 1px solid {p.border}; padding: 6px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: rgba(8,124,255,0.25); }}
"""

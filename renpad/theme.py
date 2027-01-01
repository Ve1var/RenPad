"""Палитра, типографика и общий QSS RenPad."""

from __future__ import annotations

import colorsys
import re

from PyQt5.QtGui import QColor, QFont
from PyQt5.QtGui import QPalette
from PyQt5.QtWidgets import QApplication

from .i18n import load_setting, save_setting


# Бумажная основа и чернила
BG = "#F4F1EA"
BG_DEEP = "#ECE6DA"
SURFACE = "#FFFDF9"
CARD = "#FFFFFF"
INK = "#1F2B26"
INK_SOFT = "#46564F"
MUTED = "#7A877F"
MUTED_LIGHT = "#A2ADA6"
LINE = "#DED7CB"
LINE_SOFT = "#ECE5DA"

# Хвойный акцент
PINE = "#245C4A"
PINE_DARK = "#173F32"
PINE_HOVER = "#1D4D3D"
PINE_DEEP = "#1B2A24"
PINE_PANEL = "#263C32"
GOLD = "#E2BF76"
GOLD_SOFT = "#F1E1BC"

CORAL = "#D2644A"
DANGER = "#B84C3F"
DANGER_SOFT = "#F7E4DF"
SUCCESS = "#2F6E55"

SANS_FAMILY = "Segoe UI"
SERIF_FAMILY = "Georgia"
MONO_FAMILY = "Cascadia Mono"

# Цвета персонажей
CHARACTER_PALETTE: list[tuple[str, str]] = [
    ("Coral", "#CC6447"),
    ("Sea", "#3F7C85"),
    ("Sage", "#6C8F62"),
    ("Lavender", "#7A5EA8"),
    ("Amber", "#B8791F"),
    ("Rose", "#B95474"),
    ("Sky", "#4F7FAE"),
    ("Graphite", "#53636A"),
    ("Terracotta", "#B65B3F"),
    ("Olive", "#7D8A3F"),
    ("Indigo", "#4B5B9A"),
    ("Cherry", "#A63E56"),
]

# Цвета веток
BRANCH_PALETTE: list[tuple[str, str]] = [
    ("Pine", "#2F5D50"),
    ("Sea", "#3F7C85"),
    ("Coral", "#BF5A43"),
    ("Lavender", "#7A5EA8"),
    ("Amber", "#A87427"),
    ("Rose", "#B44F70"),
    ("Sage", "#5E7D4F"),
    ("Indigo", "#4B6FA8"),
    ("Cocoa", "#8A5A44"),
    ("Graphite", "#56636E"),
]


def qcolor(value: str, alpha: int = 255) -> QColor:
    color = QColor(value)
    color.setAlpha(alpha)
    return color


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def mix(color_a: str, color_b: str, amount: float) -> str:
    """Смешать color_a с color_b: amount=0 — только color_a, 1 — color_b."""
    amount = max(0.0, min(1.0, amount))
    ar, ag, ab = _rgb(color_a)
    br, bg, bb = _rgb(color_b)
    r = round(ar + (br - ar) * amount)
    g = round(ag + (bg - ag) * amount)
    b = round(ab + (bb - ab) * amount)
    return f"#{r:02X}{g:02X}{b:02X}"


def tint(color: str, amount: float = 0.88) -> str:
    """Светлый оттенок цвета на бумажной основе."""
    return mix(color, SURFACE, amount)


def shade(color: str, amount: float = 0.16) -> str:
    return mix(color, "#000000", amount)


def _linear_channel(value: int) -> float:
    channel = value / 255.0
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    r, g, b = _rgb(color)
    return 0.2126 * _linear_channel(r) + 0.7152 * _linear_channel(g) + 0.0722 * _linear_channel(b)


def contrast_ratio(color_a: str, color_b: str) -> float:
    first = luminance(color_a)
    second = luminance(color_b)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def contrast_color(background: str) -> str:
    """Белый или тёмный текст, который лучше читается на данном фоне."""
    light = "#FFFDF8"
    dark = INK
    return light if contrast_ratio(background, light) >= contrast_ratio(background, dark) else dark


def readable_on(color: str, background: str, min_contrast: float = 4.5) -> str:
    """Цвет заголовка, читаемый на фоне и остающийся оттенком исходного цвета.

    Если исходный цвет недостаточно контрастен, он постепенно смещается к
    тёмным чернилам (на светлом фоне) или к светлой бумаге (на тёмном).
    """
    if contrast_ratio(color, background) >= min_contrast:
        return color
    target = INK if luminance(background) > 0.5 else "#FFFDF8"
    for step in range(1, 21):
        candidate = mix(color, target, step / 20.0)
        if contrast_ratio(candidate, background) >= min_contrast:
            return candidate
    return target


def make_font(
    size: int,
    weight: int = QFont.Normal,
    *,
    serif: bool = False,
    italic: bool = False,
    letter_spacing: float | None = None,
    pixel: bool = True,
) -> QFont:
    font = QFont(SERIF_FAMILY if serif else SANS_FAMILY)
    if pixel:
        font.setPixelSize(size)
    else:
        font.setPointSize(size)
    font.setWeight(weight)
    font.setItalic(italic)
    if letter_spacing is not None:
        font.setLetterSpacing(QFont.AbsoluteSpacing, letter_spacing)
    return font


APP_QSS = f"""
* {{
    outline: none;
}}
QMainWindow, QWidget#appRoot, QWidget#mainArea {{
    background-color: {BG};
    color: {INK};
}}
QToolTip {{
    background-color: {INK};
    color: #FFFDF8;
    border: 1px solid #3B4A42;
    padding: 6px 9px;
    font-family: "{SANS_FAMILY}";
    font-size: 12px;
}}

/* Скроллбары */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 3px 2px 3px 2px;
}}
QScrollBar::handle:vertical {{
    background-color: #C9C0B2;
    border-radius: 3px;
    min-height: 38px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: #ADA290;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
    background: transparent;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    height: 0px;
}}

/* Тёмная боковая панель */
QFrame#sidebar {{
    background-color: {PINE_DEEP};
    border: none;
}}
QLabel#brandTitle {{
    color: #FFFDF8;
    font-family: "{SERIF_FAMILY}";
    font-size: 25px;
    font-weight: 700;
}}
QLabel#brandSubtitle {{
    color: #9FB2A6;
    font-size: 11px;
}}
QLabel#sideCaption {{
    color: #93A79B;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#sideHint {{
    color: #8FA297;
    font-size: 11px;
}}
QLabel#saveStatus {{
    color: #B4C4B9;
    font-size: 11px;
}}
QLabel#branchesCount {{
    background-color: #2A4035;
    color: #E9D7A9;
    border-radius: 9px;
    padding: 2px 7px;
    font-size: 10px;
    font-weight: 700;
}}
QScrollArea#sidebarScroll {{
    background: transparent;
    border: none;
}}
QScrollArea#sidebarScroll > QWidget > QWidget {{
    background: transparent;
}}
QWidget#branchListContainer {{
    background: transparent;
}}
QScrollArea#sidebarScroll QScrollBar:vertical {{
    width: 6px;
    margin: 2px 0;
    background: transparent;
}}
QScrollArea#sidebarScroll QScrollBar::handle:vertical {{
    background-color: rgba(255, 255, 255, 0.18);
    border-radius: 3px;
    min-height: 30px;
}}
QScrollArea#sidebarScroll QScrollBar::handle:vertical:hover {{
    background-color: rgba(255, 255, 255, 0.32);
}}
QPushButton#branchMenuButton {{
    background: transparent;
    border: none;
    border-radius: 7px;
    padding: 0px;
}}
QPushButton#branchMenuButton:hover {{
    background-color: rgba(255, 255, 255, 0.12);
}}
QPushButton#branchWarningButton {{
    background: transparent;
    border: none;
    border-radius: 7px;
    padding: 0px;
}}
QPushButton#branchWarningButton:hover {{
    background-color: rgba(255, 255, 255, 0.12);
}}
QPushButton#branchWarningButton:focus {{
    border: 1px solid {GOLD};
}}
QPushButton#sidebarCharactersButton {{
    background-color: {PINE_PANEL};
    color: #F8F2E6;
    border: 1px solid #365045;
    border-radius: 12px;
    padding: 10px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#sidebarCharactersButton:hover {{
    background-color: #304A3D;
    border-color: #486557;
}}
QPushButton#sidebarCharactersButton:pressed {{
    background-color: #22372D;
}}
QFrame#sidebarDivider {{
    background-color: rgba(255, 255, 255, 0.09);
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* Шапка */
QWidget#headerBar {{
    background-color: #F7F4ED;
    border-bottom: 1px solid #E2DBCF;
}}
QLabel#eyebrowLabel {{
    color: #7A877F;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#headerMeta {{
    color: #7B877F;
    font-size: 12px;
}}
QPushButton#headerIconButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 6px;
}}
QPushButton#headerIconButton:hover {{
    background-color: #ECE6DB;
    border-color: #DCD3C5;
}}
QPushButton#headerIconButton:pressed {{
    background-color: #E2DACD;
}}
QPushButton#languageButton, QPushButton#themeButton {{
    background: transparent;
    color: {INK_SOFT};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 7px 9px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#languageButton:hover, QPushButton#themeButton:hover {{
    background-color: #ECE6DB;
    border-color: #DCD3C5;
}}
QPushButton#languageButton:pressed, QPushButton#themeButton:pressed {{
    background-color: #E2DACD;
}}
QPushButton#charactersButton {{
    background-color: {SURFACE};
    color: #26352E;
    border: 1px solid #D7CFC1;
    border-radius: 19px;
    padding: 9px 15px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#charactersButton:hover {{
    background-color: #F1ECE2;
    border-color: #BFB3A2;
}}
QPushButton#charactersButton:pressed {{
    background-color: #E9E2D6;
}}
QPushButton#importButton {{
    background-color: {PINE};
    color: #FFFDF8;
    border: 1px solid {PINE};
    border-radius: 19px;
    padding: 9px 16px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#importButton:hover {{
    background-color: {PINE_HOVER};
    border-color: {PINE_HOVER};
}}
QPushButton#importButton:pressed {{
    background-color: {PINE_DARK};
    border-color: {PINE_DARK};
}}

/* Лента */
QScrollArea#chatScroll {{
    background: transparent;
    border: none;
}}
QWidget#chatContent, QWidget#chatColumn {{
    background: transparent;
}}
QLabel#cardAction {{
    background: transparent;
    color: #6C7B73;
    border: none;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QLabel#cardAction:hover {{
    background-color: #F2EEE6;
    color: #26352E;
}}
QPushButton#cardAction {{
    background: transparent;
    color: #687870;
    border: none;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#cardAction:hover {{
    background-color: #F2EEE6;
    color: #26352E;
}}
QPushButton#cardAction:pressed {{
    background-color: #E8E2D8;
}}
QPushButton#cardActionDanger {{
    background: transparent;
    color: {DANGER};
    border: none;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#cardActionDanger:hover {{
    background-color: #FBEDEA;
    color: #8F2F25;
}}
QPushButton#cardActionDanger:pressed {{
    background-color: #F6DDD8;
}}
QPushButton#relationButton {{
    background: transparent;
    border: 1px solid #E8C9C2;
    border-radius: 14px;
    padding: 0;
}}
QPushButton#relationButton:hover {{
    background-color: #FBEDEA;
    border-color: {DANGER};
}}
QPushButton#relationButton:pressed {{
    background-color: #F6DDD8;
}}
QCheckBox#dialogCheck {{
    color: #33443C;
    spacing: 8px;
    font-size: 13px;
}}
QFrame#relationshipPanel {{
    background-color: #F5EFE4;
    border-left: 1px solid #E3D8C7;
}}
QLabel#relationshipCaption {{
    color: #68776E;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#relationshipContext {{
    color: #46564F;
    font-size: 12px;
    font-weight: 600;
}}
QLabel#relationshipPoint {{
    color: #738077;
    font-size: 11px;
}}
QPushButton#relationshipRow {{
    background: transparent;
    color: #26352E;
    border: none;
    border-radius: 8px;
    padding: 0;
}}
QPushButton#relationshipRow:hover, QPushButton#relationshipRow:checked {{
    background-color: #E9DFCE;
}}
QLabel#relationshipHint {{
    color: #8A958F;
    font-size: 10px;
    padding: 0;
}}
QWidget#relationshipDetails {{
    background: transparent;
}}
QLabel#relationshipDetails {{
    color: #46564F;
    font-size: 11px;
    padding: 2px 8px 5px 8px;
}}
QLabel#relationshipFootnote {{
    color: #8A958F;
    font-size: 10px;
}}
QFrame#numberSpin {{
    background-color: #FFFDF8;
    border: 1px solid #D8D0C3;
    border-radius: 8px;
}}
QFrame#numberSpin[focused="true"] {{
    border: 1px solid #467863;
}}
QFrame#numberSpin[invalid="true"] {{
    background-color: {DANGER_SOFT};
    border: 1px solid {DANGER};
}}
QFrame#numberSpin:disabled {{
    background-color: #F4F0E8;
    border-color: #E1D9CC;
}}
QSpinBox#numberSpinInput {{
    background: transparent;
    color: {INK};
    border: none;
    padding: 0px 2px;
    min-height: 28px;
    font-size: 13px;
    font-weight: 600;
}}
QSpinBox#numberSpinInput:disabled {{
    color: #A2ADA6;
}}
QPushButton#spinStepButton {{
    background: transparent;
    border: none;
    border-radius: 4px;
    padding: 0px;
}}
QPushButton#spinStepButton:hover {{
    background-color: #EDE4D4;
}}
QPushButton#spinStepButton:pressed {{
    background-color: #DFD3BF;
}}
QPushButton#messageCommandAdd {{
    background-color: #FFFDF8;
    border: 1px solid #CFC5B5;
    border-radius: 8px;
    padding: 0px;
}}
QPushButton#messageCommandAdd:hover {{
    background-color: #F3ECE0;
    border-color: #467863;
}}
QPushButton#messageCommandAdd:pressed {{
    background-color: #E8DEC9;
}}
QPushButton#messageCommandRemove {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 0px;
}}
QPushButton#messageCommandRemove:hover {{
    background-color: #F4D9D2;
}}
QPushButton#cardActionAccent {{
    background: transparent;
    color: #2C6451;
    border: none;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#cardActionAccent:hover {{
    background-color: #E8F0EA;
    color: #1C493B;
}}
QPushButton#saveEditButton {{
    background-color: {PINE};
    color: #FFFDF8;
    border: 1px solid {PINE};
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#saveEditButton:hover {{
    background-color: {PINE_HOVER};
}}
QPushButton#cancelEditButton {{
    background-color: transparent;
    color: #5B6A62;
    border: 1px solid #D8D0C4;
    border-radius: 8px;
    padding: 5px 11px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#cancelEditButton:hover {{
    background-color: #F3EEE5;
}}
QLabel#inlineHint {{
    color: #89958E;
    font-size: 11px;
}}
QLabel#editError {{
    color: {DANGER};
    font-size: 12px;
}}
QLabel#collapsedHint {{
    color: #7E8B84;
    font-size: 11px;
}}
QTextEdit#inlineEditor {{
    background-color: #FBF8F2;
    color: {INK};
    border: 1px solid #B9C9BF;
    border-radius: 10px;
    padding: 8px 10px;
    font-size: 15px;
    selection-background-color: #CFE0D6;
    selection-color: {INK};
}}
QLabel#branchBarCaption {{
    color: #738078;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#emptyBranchTitle {{
    color: #2C3D35;
    font-size: 15px;
    font-weight: 600;
}}
QLabel#emptyBranchText {{
    color: #77857D;
    font-size: 12px;
}}
QLabel#branchExitEyebrow {{
    color: #68776E;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#branchExitText {{
    color: #46564F;
    font-size: 12px;
}}
QLabel#emptyStateTitle {{
    color: {INK};
    font-size: 29px;
    font-weight: 700;
}}
QLabel#emptyStateText {{
    color: #617067;
    font-size: 14px;
}}
QLabel#emptyStepTitle {{
    color: #2A3B33;
    font-size: 12px;
    font-weight: 700;
}}
QLabel#emptyStepText {{
    color: #78867E;
    font-size: 11px;
}}

/* Композер */
QFrame#composerPanel {{
    background-color: {BG};
    border-top: 1px solid #E4DCD0;
}}
QFrame#composerCard {{
    background-color: {SURFACE};
    border: 1px solid #DCD3C5;
    border-radius: 18px;
}}
QLabel#composerCaption {{
    color: #78867E;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#composerHint {{
    color: #89958E;
    font-size: 11px;
}}
QTextEdit#messageInput {{
    background: transparent;
    color: {INK};
    border: none;
    padding: 1px 0;
    font-size: 15px;
    selection-background-color: #CFE0D6;
    selection-color: {INK};
}}
QPushButton#sendButton {{
    background-color: {PINE};
    color: #FFFDF8;
    border: 1px solid {PINE};
    border-radius: 13px;
    padding: 0px 17px;
    font-size: 14px;
    font-weight: 600;
}}
QPushButton#sendButton:hover {{
    background-color: {PINE_HOVER};
    border-color: {PINE_HOVER};
}}
QPushButton#sendButton:pressed {{
    background-color: {PINE_DARK};
}}
QPushButton#sendButton:disabled {{
    background-color: #C5D1CA;
    border-color: #C5D1CA;
    color: #F8FAF8;
}}
QPushButton#emptyAuthorButton {{
    background: transparent;
    color: {PINE};
    border: none;
    padding: 4px 2px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#emptyAuthorButton:hover {{
    color: {PINE_HOVER};
    text-decoration: underline;
}}
QComboBox#characterCombo {{
    background-color: #F4F0E8;
    color: #22332B;
    border: 1px solid #D9D1C4;
    border-radius: 11px;
    padding: 7px 30px 7px 9px;
    font-size: 13px;
    font-weight: 600;
    min-height: 24px;
}}
QComboBox#characterCombo:hover {{
    border-color: #B9AD9D;
    background-color: #F0EBE2;
}}
QComboBox#characterCombo:focus {{
    border-color: #6B8F7E;
}}
QComboBox#characterCombo:disabled {{
    color: #8E9A93;
    background-color: #F0EDE6;
}}
QComboBox#characterCombo::drop-down {{
    border: none;
    width: 26px;
}}
QComboBox#characterCombo::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}
QComboBox#characterCombo QAbstractItemView {{
    background-color: {SURFACE};
    color: {INK};
    border: 1px solid #D6CEC1;
    border-radius: 10px;
    padding: 6px;
    outline: 0;
    selection-background-color: transparent;
    selection-color: {INK};
}}
QComboBox#characterCombo QAbstractItemView::item {{
    min-height: 54px;
    padding: 0px;
}}

/* Меню */
QMenu {{
    background-color: {SURFACE};
    color: #26352E;
    border: 1px solid #D6CEC1;
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 8px 28px 8px 30px;
    border-radius: 7px;
    font-size: 13px;
}}
QMenu::item:selected {{
    background-color: #E8EFE9;
    color: #183C2F;
}}
QMenu::item:disabled {{
    color: #A6AFA9;
}}
QMenu::icon {{
    padding-left: 9px;
}}
QMenu::separator {{
    height: 1px;
    background-color: #E7E0D4;
    margin: 5px 8px;
}}

/* Кнопки диалогов */
QDialog {{
    background-color: #FAF7F1;
}}
QWidget#dialogRoot, QWidget#characterDialogRoot {{
    background-color: #FAF7F1;
}}
QLabel#dialogTitle {{
    color: {INK};
    font-size: 27px;
    font-weight: 700;
}}
QLabel#dialogSubtitle {{
    color: #738077;
    font-size: 13px;
}}
QLabel#fieldLabel {{
    color: #46564F;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#fieldHint {{
    color: #8A958F;
    font-size: 11px;
}}
QLineEdit#dialogInput {{
    background-color: {SURFACE};
    color: {INK};
    border: 1px solid #D8D0C3;
    border-radius: 11px;
    padding: 10px 12px;
    font-size: 14px;
    selection-background-color: #CFE0D6;
    selection-color: {INK};
}}
QLineEdit#dialogInput:hover {{
    border-color: #BFB3A3;
}}
QLineEdit#dialogInput:focus {{
    border: 2px solid #467863;
    padding: 9px 11px;
}}
QRadioButton#dialogRadio {{
    color: #33443C;
    background: transparent;
    spacing: 8px;
    padding: 3px 0;
    font-size: 13px;
}}
QRadioButton#dialogRadio::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid #C5BCAE;
    border-radius: 8px;
    background-color: #FFFDF8;
}}
QRadioButton#dialogRadio::indicator:hover {{
    border-color: #467863;
}}
QRadioButton#dialogRadio::indicator:checked {{
    border: 1px solid #2F5D50;
    background-color: qradialgradient(
        cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 #FFFFFF, stop:0.34 #FFFFFF,
        stop:0.40 #2F5D50, stop:1 #2F5D50
    );
}}
QLabel#errorLabel {{
    color: {DANGER};
    font-size: 12px;
}}
QLabel#warningLabel {{
    color: #76521A;
    font-size: 12px;
}}
QFrame#unreachableWarning {{
    background-color: #FFF4DF;
    border: none;
    border-top: 1px solid #E6CEA0;
    border-bottom: 1px solid #DCC28E;
}}
QLabel#unreachableWarningText {{
    color: #6E4A12;
    font-size: 12px;
}}
QLabel#dirtyLabel {{
    color: #9B6B24;
    font-size: 12px;
}}
QLabel#savedLabel {{
    color: {SUCCESS};
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#primaryButton {{
    background-color: {PINE};
    color: #FFFDF8;
    border: 1px solid {PINE};
    border-radius: 11px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{
    background-color: {PINE_HOVER};
    border-color: {PINE_HOVER};
}}
QPushButton#primaryButton:pressed {{
    background-color: {PINE_DARK};
}}
QPushButton#primaryButton:disabled {{
    background-color: #C5D1CA;
    border-color: #C5D1CA;
    color: #F8FAF8;
}}
QPushButton#dangerPrimaryButton {{
    background-color: {DANGER};
    color: #FFFDF8;
    border: 1px solid {DANGER};
    border-radius: 11px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#dangerPrimaryButton:hover {{
    background-color: #A23F34;
    border-color: #A23F34;
}}
QPushButton#dangerPrimaryButton:pressed {{
    background-color: #8B352C;
}}
QPushButton#secondaryButton {{
    background-color: {SURFACE};
    color: #26352E;
    border: 1px solid #D7CFC1;
    border-radius: 11px;
    padding: 10px 16px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#secondaryButton:hover {{
    background-color: #F1ECE2;
    border-color: #BEB2A1;
}}
QPushButton#secondaryButton:pressed {{
    background-color: #E9E2D6;
}}
QPushButton#dangerTextButton {{
    background: transparent;
    color: {DANGER};
    border: none;
    border-radius: 8px;
    padding: 7px 8px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#dangerTextButton:hover {{
    background-color: {DANGER_SOFT};
}}
QPushButton#linkButton {{
    background: transparent;
    color: {PINE};
    border: none;
    padding: 4px 2px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#linkButton:hover {{
    color: {PINE_HOVER};
    text-decoration: underline;
}}
QPushButton#customColorButton {{
    background-color: {SURFACE};
    color: #46564F;
    border: 1px solid #D8D0C3;
    border-radius: 9px;
    padding: 7px 11px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#customColorButton:hover {{
    background-color: #F1ECE2;
    border-color: #BFB3A3;
}}
QLabel#colorHexLabel {{
    color: #78867E;
    font-size: 12px;
}}
QLabel#sectionCaption {{
    color: #78867E;
    font-size: 10px;
    font-weight: 700;
}}
QFrame#rpyStatsPanel {{
    background-color: #F3EEE4;
    border: 1px solid #E4DBCE;
    border-radius: 12px;
}}
QLabel#rpyStat {{
    color: #34443C;
    font-size: 12px;
    font-weight: 600;
}}
QLabel#rpyHint {{
    color: #748179;
    font-size: 12px;
}}
QPlainTextEdit#rpyPreview {{
    background-color: #1D2C25;
    color: #E7EFE9;
    border: 1px solid #33473D;
    border-radius: 12px;
    padding: 10px 12px;
    selection-background-color: #3F6B58;
    selection-color: #FFFFFF;
}}
QPushButton#previewTabButton {{
    background-color: #F1EADF;
    color: #46564F;
    border: 1px solid #D8D0C3;
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#previewTabButton:hover {{
    background-color: #E8EFE9;
    border-color: #B8C9BE;
    color: #26352E;
}}
QPushButton#previewTabButton:checked {{
    background-color: {PINE};
    color: #FFFDF8;
    border-color: {PINE};
}}
QLabel#messageEffectBadge {{
    color: {DANGER};
    padding: 0px;
}}
QFrame#rpyErrorPanel {{
    background-color: #FBEDE9;
    border: 1px solid #EBC9C0;
    border-radius: 11px;
}}
QFrame#rpySuccessPanel {{
    background-color: #EAF3ED;
    border: 1px solid #C8DDD0;
    border-radius: 11px;
}}
QLabel#rpySuccessText {{
    color: #245C4A;
    font-size: 12px;
    font-weight: 600;
}}
QLabel#rpySavedPath {{
    color: #4F665B;
    font-size: 11px;
}}

/* Окно персонажей */
QFrame#characterListPane {{
    background-color: #F0EBE1;
    border-right: 1px solid #E0D8CB;
}}
QScrollArea#characterListScroll {{
    background: transparent;
    border: none;
}}
QWidget#characterListContainer {{
    background: transparent;
}}
QLabel#listEmptyLabel {{
    color: #7B8880;
    font-size: 12px;
}}
QFrame#characterPreview {{
    background-color: #F7F2E9;
    border: 1px solid #E5DDCF;
    border-radius: 14px;
}}
QFrame#branchAnchorPreview {{
    background-color: #F7F2E9;
    border: 1px solid #E5DDCF;
    border-radius: 12px;
}}
QLabel#previewCaption {{
    color: #7A877F;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#previewText {{
    color: #34443C;
    font-size: 13px;
}}
QLabel#anchorAuthor {{
    color: #6F7D75;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#anchorText {{
    color: #34443C;
    font-size: 13px;
}}
QPushButton#newCharacterButton {{
    background-color: {PINE};
    color: #FFFDF8;
    border: 1px solid {PINE};
    border-radius: 11px;
    padding: 10px 14px;
    font-size: 13px;
    font-weight: 600;
    text-align: left;
}}
QPushButton#newCharacterButton:hover {{
    background-color: {PINE_HOVER};
}}
QLabel#characterDialogTitle {{
    color: {INK};
    font-size: 29px;
    font-weight: 700;
}}
QLabel#characterCardTitle {{
    color: {INK};
    font-size: 22px;
    font-weight: 700;
}}
QLabel#characterCardSubtitle {{
    color: #7A877F;
    font-size: 12px;
}}
QLabel#formStatus {{
    color: #7B8880;
    font-size: 12px;
}}
QPushButton#dangerOutlineButton {{
    background-color: transparent;
    color: {DANGER};
    border: 1px solid #E1C4BC;
    border-radius: 11px;
    padding: 9px 13px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#dangerOutlineButton:hover {{
    background-color: {DANGER_SOFT};
    border-color: #D3A79B;
}}

/* Всплывающее уведомление */
QFrame#toast {{
    background-color: #21342C;
    border: 1px solid #3B5347;
    border-radius: 14px;
}}
QLabel#toastLabel {{
    color: #FFFDF8;
    font-size: 13px;
    font-weight: 600;
}}
"""


# --------------------------------------------------------------------------- темы
LIGHT_COLORS = {
    "BG": BG,
    "BG_DEEP": BG_DEEP,
    "SURFACE": SURFACE,
    "CARD": CARD,
    "INK": INK,
    "INK_SOFT": INK_SOFT,
    "MUTED": MUTED,
    "MUTED_LIGHT": MUTED_LIGHT,
    "LINE": LINE,
    "LINE_SOFT": LINE_SOFT,
    "PINE": PINE,
    "PINE_DARK": PINE_DARK,
    "PINE_HOVER": PINE_HOVER,
    "PINE_DEEP": PINE_DEEP,
    "PINE_PANEL": PINE_PANEL,
    "GOLD": GOLD,
    "GOLD_SOFT": GOLD_SOFT,
    "CORAL": CORAL,
    "DANGER": DANGER,
    "DANGER_SOFT": DANGER_SOFT,
    "SUCCESS": SUCCESS,
}

DARK_COLORS = {
    "BG": "#111916",
    "BG_DEEP": "#0C1310",
    "SURFACE": "#1A241F",
    "CARD": "#202B25",
    "INK": "#F2ECE1",
    "INK_SOFT": "#C7D2CA",
    "MUTED": "#98AAA0",
    "MUTED_LIGHT": "#74867B",
    "LINE": "#3A4840",
    "LINE_SOFT": "#2B3831",
    "PINE": "#63B99B",
    "PINE_DARK": "#3A806B",
    "PINE_HOVER": "#73C7AA",
    "PINE_DEEP": "#0B130F",
    "PINE_PANEL": "#1A2C24",
    "GOLD": "#E3C27C",
    "GOLD_SOFT": "#3D3423",
    "CORAL": "#E88B74",
    "DANGER": "#E58374",
    "DANGER_SOFT": "#3A2420",
    "SUCCESS": "#77C4A0",
}

_APP_QSS_LIGHT = APP_QSS
_current_theme = "light"

_DARK_BUTTON = "#2F7D64"
_DARK_BUTTON_HOVER = "#3A9277"
_DARK_BUTTON_PRESSED = "#245F4C"

_DARK_FOREGROUND_MAP = {
    LIGHT_COLORS["INK"]: DARK_COLORS["INK"],
    LIGHT_COLORS["INK_SOFT"]: DARK_COLORS["INK_SOFT"],
    LIGHT_COLORS["MUTED"]: DARK_COLORS["MUTED"],
    LIGHT_COLORS["MUTED_LIGHT"]: DARK_COLORS["MUTED_LIGHT"],
    LIGHT_COLORS["PINE"]: DARK_COLORS["PINE"],
    LIGHT_COLORS["PINE_DARK"]: DARK_COLORS["PINE_DARK"],
    LIGHT_COLORS["PINE_HOVER"]: DARK_COLORS["PINE_HOVER"],
    LIGHT_COLORS["GOLD"]: DARK_COLORS["GOLD"],
    LIGHT_COLORS["CORAL"]: DARK_COLORS["CORAL"],
    LIGHT_COLORS["DANGER"]: DARK_COLORS["DANGER"],
    LIGHT_COLORS["SUCCESS"]: DARK_COLORS["SUCCESS"],
}

_DARK_BACKGROUND_MAP = {
    LIGHT_COLORS["BG"]: DARK_COLORS["BG"],
    LIGHT_COLORS["BG_DEEP"]: DARK_COLORS["BG_DEEP"],
    LIGHT_COLORS["SURFACE"]: DARK_COLORS["SURFACE"],
    LIGHT_COLORS["CARD"]: DARK_COLORS["CARD"],
    LIGHT_COLORS["LINE"]: DARK_COLORS["LINE"],
    LIGHT_COLORS["LINE_SOFT"]: DARK_COLORS["LINE_SOFT"],
    LIGHT_COLORS["PINE"]: _DARK_BUTTON,
    LIGHT_COLORS["PINE_HOVER"]: _DARK_BUTTON_HOVER,
    LIGHT_COLORS["PINE_DARK"]: _DARK_BUTTON_PRESSED,
    LIGHT_COLORS["PINE_DEEP"]: DARK_COLORS["PINE_DEEP"],
    LIGHT_COLORS["PINE_PANEL"]: DARK_COLORS["PINE_PANEL"],
    LIGHT_COLORS["GOLD_SOFT"]: DARK_COLORS["GOLD_SOFT"],
    LIGHT_COLORS["DANGER_SOFT"]: DARK_COLORS["DANGER_SOFT"],
    "#F7F4ED": DARK_COLORS["BG"],
    "#F5EFE4": "#131D18",
    "#FAF7F1": DARK_COLORS["BG"],
    "#F0EBE1": "#131D18",
    "#F3EEE4": "#18231E",
    "#F0EBE2": "#1D2822",
    "#F0EDE6": "#18211C",
    "#F3EEE5": "#1A251F",
    "#F1EADF": "#1E2923",
    "#F1ECE2": "#1F2A24",
    "#ECE6DB": "#1C2621",
    "#E9E2D6": "#1D2822",
    "#E2DACD": "#232F28",
    "#F2EEE6": "#1E2923",
    "#F4F0E8": "#1C2721",
    "#F3ECE0": "#1D2822",
    "#F7F2E9": "#1A251F",
    "#E9DFCE": "#28332C",
    "#F8FAF8": "#19231E",
    "#FBF8F2": "#19231E",
    "#CFE0D6": "#2B4136",
    "#C8DDD0": "#263B31",
    "#C5D1CA": "#2B3A32",
    "#E8EFE9": "#22342C",
    "#E8F0EA": "#1F3129",
    "#EAF3ED": "#1E3028",
    "#FBEDEA": "#3A2420",
    "#FBEDE9": "#3A2420",
    "#F6DDD8": "#3A2522",
    "#F4D9D2": "#3A2522",
}

_DARK_BORDER_MAP = {
    LIGHT_COLORS["LINE"]: DARK_COLORS["LINE"],
    LIGHT_COLORS["LINE_SOFT"]: DARK_COLORS["LINE_SOFT"],
    LIGHT_COLORS["PINE"]: DARK_COLORS["PINE"],
    LIGHT_COLORS["PINE_HOVER"]: DARK_COLORS["PINE_HOVER"],
    LIGHT_COLORS["PINE_DARK"]: DARK_COLORS["PINE_DARK"],
    LIGHT_COLORS["DANGER"]: DARK_COLORS["DANGER"],
    LIGHT_COLORS["GOLD"]: DARK_COLORS["GOLD"],
    "#467863": "#6BBFA1",
    "#2F5D50": "#67B69F",
}


def normalize_theme(value) -> str:
    return value if value in ("light", "dark") else "light"


def current_theme() -> str:
    return _current_theme


def load_theme(data_dir) -> str:
    return normalize_theme(load_setting(data_dir, "theme", "light"))


def save_theme(data_dir, value: str) -> None:
    save_setting(data_dir, "theme", normalize_theme(value))


def _hls_remap(value: str, lightness: float, saturation_cap: float) -> str:
    red, green, blue = _rgb(value)
    hue, _old_lightness, saturation = colorsys.rgb_to_hls(
        red / 255.0, green / 255.0, blue / 255.0
    )
    out_r, out_g, out_b = colorsys.hls_to_rgb(
        hue, lightness, min(saturation, saturation_cap)
    )
    return "#{:02X}{:02X}{:02X}".format(
        round(out_r * 255), round(out_g * 255), round(out_b * 255)
    )


def _dark_foreground(value: str) -> str:
    if value in _DARK_FOREGROUND_MAP:
        return _DARK_FOREGROUND_MAP[value]
    relative = luminance(value)
    if relative >= 0.55:
        return value
    target = min(0.93, 0.62 + max(0.0, 0.5 - relative) * 0.38)
    return _hls_remap(value, target, 0.70)


def _dark_background(value: str) -> str:
    if value in _DARK_BACKGROUND_MAP:
        return _DARK_BACKGROUND_MAP[value]
    relative = luminance(value)
    if relative <= 0.16:
        return value
    target = min(0.29, 0.12 + (1.0 - relative) * 0.20)
    return _hls_remap(value, target, 0.35)


def _dark_border(value: str) -> str:
    if value in _DARK_BORDER_MAP:
        return _DARK_BORDER_MAP[value]
    relative = luminance(value)
    if relative <= 0.25:
        return value
    target = min(0.34, 0.18 + (relative - 0.25) * 0.22)
    return _hls_remap(value, target, 0.35)


def _dark_colours_in_line(line: str, kind: str) -> str:
    if kind == "fg":
        transform = _dark_foreground
    elif kind == "bg":
        transform = _dark_background
    else:
        transform = _dark_border
    return re.sub(r"#[0-9A-Fa-f]{6}", lambda match: transform(match.group(0)), line)


def _build_dark_qss(source: str) -> str:
    """Turn the light stylesheet into a coherent dark one by declaration role."""
    result: list[str] = []
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("stop"):
            result.append(line)
            continue
        if stripped.startswith("color:") or stripped.startswith("selection-color:"):
            kind = "fg"
        elif stripped.startswith("background"):
            kind = "bg"
        elif stripped.startswith("selection-background-color:"):
            kind = "bg"
        elif stripped.startswith("border"):
            kind = "border"
        else:
            kind = ""
        result.append(
            _dark_colours_in_line(line, kind) if kind and "#" in line else line
        )
    return "\n".join(result)


_APP_QSS_DARK = _build_dark_qss(_APP_QSS_LIGHT)


def application_palette() -> QPalette:
    """Palette for controls and labels not styled by the global stylesheet."""
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(BG))
    palette.setColor(QPalette.WindowText, QColor(INK))
    palette.setColor(QPalette.Base, QColor(SURFACE))
    palette.setColor(QPalette.AlternateBase, QColor(BG_DEEP))
    palette.setColor(QPalette.Text, QColor(INK))
    palette.setColor(QPalette.Button, QColor(SURFACE))
    palette.setColor(QPalette.ButtonText, QColor(INK))
    palette.setColor(QPalette.BrightText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ToolTipBase, QColor(CARD))
    palette.setColor(QPalette.ToolTipText, QColor(INK))
    palette.setColor(QPalette.Highlight, QColor(PINE))
    palette.setColor(QPalette.HighlightedText, QColor(contrast_color(PINE)))
    palette.setColor(QPalette.Link, QColor(PINE))
    palette.setColor(QPalette.LinkVisited, QColor(PINE_HOVER))
    palette.setColor(QPalette.Light, QColor(LINE))
    palette.setColor(QPalette.Midlight, QColor(LINE_SOFT))
    palette.setColor(QPalette.Dark, QColor(LINE))
    palette.setColor(QPalette.Mid, QColor(LINE_SOFT))
    palette.setColor(QPalette.Shadow, QColor(BG_DEEP))
    if hasattr(QPalette, "PlaceholderText"):
        palette.setColor(QPalette.PlaceholderText, QColor(MUTED))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor(MUTED))
    return palette


def set_theme(value: str) -> str:
    """Switch the active palette and stylesheet; rebuild UI to apply it."""
    global APP_QSS, _current_theme
    _current_theme = normalize_theme(value)
    palette = DARK_COLORS if _current_theme == "dark" else LIGHT_COLORS
    globals().update(palette)
    APP_QSS = _APP_QSS_DARK if _current_theme == "dark" else _APP_QSS_LIGHT
    app = QApplication.instance()
    if app is not None:
        app.setPalette(application_palette())
        app.setStyleSheet(APP_QSS)
    return _current_theme

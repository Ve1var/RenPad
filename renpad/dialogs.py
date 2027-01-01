"""Отдельные окна: персонажи, новая/настроенная ветка и подтверждения."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QColorDialog,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .icons import draw_icon, svg_icon
from .i18n import tr
from .rpy_export import (
    character_define_name,
    condition_requirements_for_character,
)
from .storage import (
    BRANCH_CHOICE,
    BRANCH_END,
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    BRANCH_STORY,
    CHARACTER_NORMAL,
    CHARACTER_PROTAGONIST,
    CHARACTER_STORY,
    GLYPHS,
    GLYPH_LABELS,
    MAX_STORY_TRUST,
    ROOT_BRANCH_ID,
    StoreError,
    normalize_color,
)
from .utils import (
    condition_requirement_text,
    condition_requirements_text,
    shorten,
)
from .widgets import (
    Avatar,
    ElidedLabel,
    FlowLayout,
    NumberSpinBox,
    draw_avatar,
    enable_height_for_width,
)

_DEFAULT = object()


# --------------------------------------------------------------------------- небольшие компоненты
class IconBadge(QWidget):
    def __init__(
        self,
        icon_name: str,
        background: str,
        foreground: str,
        size: int = 46,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.icon_name = icon_name
        self.background = background
        self.foreground = foreground
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self.background))
        painter.drawEllipse(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))
        glyph = self.width() * 0.46
        draw_icon(
            painter,
            self.icon_name,
            QRectF(
                (self.width() - glyph) / 2,
                (self.height() - glyph) / 2,
                glyph,
                glyph,
            ),
            self.foreground,
            stroke_width=1.8,
        )
        painter.end()


class ChoiceDialog(QDialog):
    """Модальное подтверждение в стиле приложения."""

    def __init__(
        self,
        parent: Optional[QWidget],
        title: str,
        text: str,
        *,
        confirm_text: Optional[str] = None,
        cancel_text: object = _DEFAULT,
        icon_name: str = "warning",
        danger: bool = False,
    ):
        super().__init__(parent)
        confirm_text = confirm_text or tr("Continue")
        if cancel_text is _DEFAULT:
            cancel_text = tr("Cancel")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setFixedWidth(470)
        self.setObjectName("choiceDialog")
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 22)
        root.setSpacing(14)

        content = QHBoxLayout()
        content.setSpacing(14)
        if danger:
            badge = IconBadge(icon_name, theme.DANGER_SOFT, theme.DANGER, 44)
        else:
            badge = IconBadge(icon_name, theme.GOLD_SOFT, "#8F6418", 44)
        content.addWidget(badge, 0, Qt.AlignTop)
        text_column = QVBoxLayout()
        text_column.setSpacing(8)
        title_label = QLabel(title)
        title_label.setFont(theme.make_font(21, QFont.Bold, serif=True))
        title_label.setStyleSheet(f"color: {theme.INK}; background: transparent;")
        title_label.setWordWrap(True)
        body_label = QLabel(text)
        body_label.setFont(theme.make_font(13))
        body_label.setStyleSheet(f"color: {theme.INK_SOFT}; background: transparent;")
        body_label.setWordWrap(True)
        body_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        text_column.addWidget(title_label)
        text_column.addWidget(body_label)
        content.addLayout(text_column, 1)
        root.addLayout(content)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        if cancel_text is not None:
            cancel_button = QPushButton(cancel_text)
            cancel_button.setObjectName("secondaryButton")
            cancel_button.setCursor(Qt.PointingHandCursor)
            cancel_button.setMinimumHeight(40)
            cancel_button.setAutoDefault(False)
            cancel_button.clicked.connect(self.reject)
            buttons.addWidget(cancel_button)
        confirm_button = QPushButton(confirm_text)
        confirm_button.setObjectName("dangerPrimaryButton" if danger else "primaryButton")
        confirm_button.setCursor(Qt.PointingHandCursor)
        confirm_button.setMinimumHeight(40)
        confirm_button.setDefault(True)
        confirm_button.clicked.connect(self.accept)
        buttons.addWidget(confirm_button)
        root.addLayout(buttons)
        self.confirm_button = confirm_button
        self.cancel_button = cancel_button if cancel_text is not None else None

    @classmethod
    def ask(cls, parent: Optional[QWidget], title: str, text: str, **kwargs) -> bool:
        dialog = cls(parent, title, text, **kwargs)
        return dialog.exec_() == QDialog.Accepted


class SwatchButton(QPushButton):
    """Круглый образец цвета; выбранный отмечается векторной галочкой."""

    def __init__(
        self,
        color: Optional[str],
        *,
        selected: bool = False,
        custom: bool = False,
        tooltip: str = "",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.color = color
        self._selected = selected
        self._custom = custom
        self._hovered = False
        self.setFixedSize(38, 38)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        if tooltip:
            self.setToolTip(tooltip)
        self.setAccessibleName(tooltip or (color or tr("Custom color")))

    def set_color(self, color: Optional[str]) -> None:
        self.color = color
        self.update()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        outer = QRectF(self.rect()).adjusted(1.2, 1.2, -1.2, -1.2)
        if self._selected:
            painter.setPen(QPen(QColor(theme.INK), 1.8))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(outer.adjusted(0.9, 0.9, -0.9, -0.9))
            inner = outer.adjusted(4.2, 4.2, -4.2, -4.2)
        else:
            inner = outer.adjusted(2.2, 2.2, -2.2, -2.2)
            if self._hovered:
                hover_outline = QColor(theme.INK)
                hover_outline.setAlpha(55)
                painter.setPen(QPen(hover_outline, 1.2))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(outer)
        fill = self.color if self.color else theme.BG_DEEP
        outline = QColor(theme.INK)
        outline.setAlpha(36)
        painter.setPen(QPen(outline, 1.0))
        painter.setBrush(QColor(fill))
        painter.drawEllipse(inner)
        glyph_color = theme.contrast_color(fill)
        if self._selected:
            glyph = outer.width() * 0.36
            draw_icon(
                painter,
                "check",
                QRectF(
                    outer.center().x() - glyph / 2,
                    outer.center().y() - glyph / 2,
                    glyph,
                    glyph,
                ),
                glyph_color,
                stroke_width=2.2,
            )
        elif self._custom:
            glyph = outer.width() * 0.38
            draw_icon(
                painter,
                "palette",
                QRectF(
                    outer.center().x() - glyph / 2,
                    outer.center().y() - glyph / 2,
                    glyph,
                    glyph,
                ),
                glyph_color if self.color else theme.INK_SOFT,
                stroke_width=1.8,
            )
        painter.end()


class GlyphButton(QPushButton):
    """Кнопка выбора векторного значка персонажа."""

    def __init__(self, glyph: str, color: str, selected: bool, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.glyph = glyph
        self.color = color
        self._selected = selected
        self._hovered = False
        self.setFixedSize(48, 46)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        label = tr(GLYPH_LABELS.get(glyph, glyph))
        self.setToolTip(tr("Glyph “{label}”", label=label))
        self.setAccessibleName(
            tr("Glyph {label}", label=label) + (tr(", selected") if selected else "")
        )

    def set_color(self, color: str) -> None:
        self.color = color
        self.update()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._selected:
            painter.setPen(QPen(QColor(self.color), 1.6))
            painter.setBrush(QColor(theme.tint(self.color, 0.84)))
            painter.drawRoundedRect(rect, 12, 12)
        elif self._hovered:
            painter.setPen(QPen(QColor(theme.LINE), 1.0))
            painter.setBrush(QColor(theme.BG_DEEP))
            painter.drawRoundedRect(rect, 12, 12)
        avatar_size = 32
        draw_avatar(
            painter,
            QRectF(
                rect.center().x() - avatar_size / 2,
                rect.center().y() - avatar_size / 2,
                avatar_size,
                avatar_size,
            ),
            self.color,
            self.glyph,
        )
        painter.end()


# --------------------------------------------------------------------------- окно персонажей
class CharacterRow(QWidget):
    selected = pyqtSignal(str)

    def __init__(self, character, selected: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.character = character
        self.character_id = character.id
        self._selected = selected
        self._hovered = False
        self.setObjectName(f"characterRow_{character.id}")
        self.setProperty("characterId", character.id)
        self.setFixedHeight(60)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.TabFocus)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 8, 9, 8)
        layout.setSpacing(10)
        self.avatar = Avatar(character.color, character.glyph, 36, self)
        layout.addWidget(self.avatar, 0, Qt.AlignVCenter)
        column = QVBoxLayout()
        column.setSpacing(0)
        self.name_label = ElidedLabel(
            character.name,
            color=theme.INK,
            font=theme.make_font(13, QFont.DemiBold),
            parent=self,
        )
        self.role_label = ElidedLabel(
            character_define_name(character.role),
            color=theme.MUTED,
            font=theme.make_font(11),
            parent=self,
        )
        column.addWidget(self.name_label)
        column.addWidget(self.role_label)
        layout.addLayout(column, 1)

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.selected.emit(self.character_id)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._selected:
            painter.setPen(QPen(QColor(theme.mix(theme.PINE, theme.SURFACE, 0.55)), 1.0))
            painter.setBrush(QColor(theme.tint(theme.PINE, 0.84)))
            painter.drawRoundedRect(rect, 12, 12)
        elif self._hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(theme.BG_DEEP))
            painter.drawRoundedRect(rect, 12, 12)
        painter.end()


class CharacterDialog(QDialog):
    """Модельное окно управления персонажами (немодальное, отдельное окно)."""

    charactersChanged = pyqtSignal()

    def __init__(self, store, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.store = store
        self._editing_id: Optional[str] = None
        self._is_new = True
        self._dirty = False
        self._loading = True
        self._selected_color = theme.CHARACTER_PALETTE[0][1]
        self._selected_glyph = "spark"
        self._selected_kind = CHARACTER_NORMAL
        self._swatches: list[SwatchButton] = []
        self._glyph_buttons: dict[str, GlyphButton] = {}
        self._rows: dict[str, CharacterRow] = {}

        self.setObjectName("characterDialog")
        self.setWindowTitle(tr("Characters — RenPad"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(False)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.resize(940, 700)
        self.setMinimumSize(840, 690)
        self._build_ui()
        self._loading = False

        self.name_input.textChanged.connect(self._on_fields_changed)
        self.role_input.textChanged.connect(self._on_fields_changed)
        self.normal_type_radio.toggled.connect(self._on_kind_changed)
        self.protagonist_type_radio.toggled.connect(self._on_kind_changed)
        self.story_type_radio.toggled.connect(self._on_kind_changed)
        self.max_trust_spin.valueChanged.connect(self._on_fields_changed)

    # ------------------------------------------------------------------ интерфейс
    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_left_pane())
        root.addWidget(self._build_right_pane(), 1)

    def _build_left_pane(self) -> QWidget:
        pane = QFrame()
        pane.setObjectName("characterListPane")
        pane.setFixedWidth(284)
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(22, 24, 19, 18)
        layout.setSpacing(0)
        caption = QLabel(tr("CHARACTERS"))
        caption.setObjectName("sectionCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        layout.addWidget(caption)
        layout.addSpacing(5)
        heading = QLabel(tr("Who is speaking?"))
        heading.setFont(theme.make_font(29, QFont.Bold, serif=True))
        heading.setStyleSheet(f"color: {theme.INK}; background: transparent;")
        layout.addWidget(heading)
        layout.addSpacing(3)
        subtitle = QLabel(
            tr(
                "Create voices for your story — each one gets a name, a Ren’Py role and a color."
            )
        )
        subtitle.setFont(theme.make_font(12))
        subtitle.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        layout.addSpacing(16)
        self.new_button = QPushButton(tr("New character"))
        self.new_button.setObjectName("newCharacterButton")
        self.new_button.setIcon(svg_icon("plus", "#FFFDF8", 16))
        self.new_button.setIconSize(QSize(16, 16))
        self.new_button.setCursor(Qt.PointingHandCursor)
        self.new_button.setMinimumHeight(42)
        self.new_button.clicked.connect(self._new_clicked)
        layout.addWidget(self.new_button)
        layout.addSpacing(14)

        self.list_scroll = QScrollArea()
        self.list_scroll.setObjectName("characterListScroll")
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setFrameShape(QFrame.NoFrame)
        self.list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.list_scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.list_scroll.viewport().setAutoFillBackground(False)
        self.list_scroll.setStyleSheet(
            "QScrollArea#characterListScroll { background: transparent; border: none; }"
        )
        self.list_container = QWidget()
        self.list_container.setObjectName("characterListContainer")
        self.list_container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 2, 0)
        self.list_layout.setSpacing(6)
        self.list_layout.addStretch(1)
        self.list_scroll.setWidget(self.list_container)
        layout.addWidget(self.list_scroll, 1)
        layout.addSpacing(10)
        footer_hint = QLabel(
            tr(
                "Messages keep the name and color of the author even if the card is "
                "edited or deleted."
            )
        )
        footer_hint.setObjectName("fieldHint")
        footer_hint.setFont(theme.make_font(11))
        footer_hint.setWordWrap(True)
        layout.addWidget(footer_hint)
        return pane

    def _build_right_pane(self) -> QWidget:
        pane = QWidget()
        pane.setObjectName("characterFormPane")
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(30, 23, 30, 19)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(14)
        self.big_avatar = Avatar(self._selected_color, self._selected_glyph, 72, pane)
        header.addWidget(self.big_avatar, 0, Qt.AlignTop)
        heading_column = QVBoxLayout()
        heading_column.setSpacing(0)
        caption = QLabel(tr("CHARACTER CARD"))
        caption.setObjectName("sectionCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        self.form_title = QLabel(tr("New character"))
        self.form_title.setObjectName("characterCardTitle")
        self.form_title.setFont(theme.make_font(22, QFont.Bold))
        self.form_subtitle = QLabel(
            tr("The name, Ren’Py role, color and glyph appear on the card and in messages.")
        )
        self.form_subtitle.setObjectName("characterCardSubtitle")
        self.form_subtitle.setFont(theme.make_font(12))
        self.form_subtitle.setWordWrap(True)
        heading_column.addWidget(caption)
        heading_column.addWidget(self.form_title)
        heading_column.addWidget(self.form_subtitle)
        header.addLayout(heading_column, 1)
        layout.addLayout(header)
        layout.addSpacing(15)

        layout.addWidget(self._field_label(tr("NAME")))
        layout.addSpacing(4)
        self.name_input = QLineEdit()
        self.name_input.setObjectName("dialogInput")
        self.name_input.setMaxLength(32)
        self.name_input.setPlaceholderText(tr("For example, Asya"))
        self.name_input.setMinimumHeight(42)
        self.name_input.setAccessibleName(tr("Character name"))
        layout.addWidget(self.name_input)
        layout.addSpacing(10)

        layout.addWidget(
            self._field_label(tr("ROLE OR CAPTION · BASE OF REN’PY DEFINE"))
        )
        layout.addSpacing(4)
        self.role_input = QLineEdit()
        self.role_input.setObjectName("dialogInput")
        self.role_input.setMaxLength(48)
        self.role_input.setPlaceholderText(tr("iskra, guide, wind…"))
        self.role_input.setMinimumHeight(42)
        self.role_input.setAccessibleName(
            tr("Role or caption — base of the generated Ren’Py define")
        )
        layout.addWidget(self.role_input)
        layout.addSpacing(3)
        role_hint = QLabel(
            tr(
                "Latin letters, digits and “_” only; starts with a letter or “_”. "
                "For example: iskra. The generated define is "
                "renpad_char_iskra. The role must be unique among all characters."
            )
        )
        role_hint.setObjectName("fieldHint")
        role_hint.setFont(theme.make_font(11))
        role_hint.setWordWrap(True)
        layout.addWidget(role_hint)
        layout.addSpacing(8)

        layout.addWidget(self._field_label(tr("CHARACTER TYPE")))
        layout.addSpacing(4)
        kind_row = QHBoxLayout()
        kind_row.setSpacing(14)
        self.normal_type_radio = QRadioButton(tr("Character"), pane)
        self.protagonist_type_radio = QRadioButton(tr("Main hero"), pane)
        self.story_type_radio = QRadioButton(tr("Story character"), pane)
        for radio in (
            self.normal_type_radio,
            self.protagonist_type_radio,
            self.story_type_radio,
        ):
            radio.setObjectName("dialogRadio")
            radio.setCursor(Qt.PointingHandCursor)
            kind_row.addWidget(radio)
        kind_row.addStretch(1)
        layout.addLayout(kind_row)
        layout.addSpacing(3)
        self.type_hint = QLabel("")
        self.type_hint.setObjectName("fieldHint")
        self.type_hint.setFont(theme.make_font(11))
        self.type_hint.setWordWrap(True)
        layout.addWidget(self.type_hint)
        layout.addSpacing(8)

        self.max_trust_row = QWidget(pane)
        max_row = QHBoxLayout(self.max_trust_row)
        max_row.setContentsMargins(0, 0, 0, 0)
        max_row.setSpacing(10)
        max_row.addWidget(self._field_label(tr("MAXIMUM TRUST")))
        self.max_trust_spin = NumberSpinBox(self.max_trust_row)
        self.max_trust_spin.setRange(1, MAX_STORY_TRUST)
        self.max_trust_spin.setValue(7)
        self.max_trust_spin.setFixedWidth(84)
        self.max_trust_spin.setAccessibleName(tr("Maximum trust"))
        max_row.addWidget(self.max_trust_spin)
        max_row.addStretch(1)
        layout.addWidget(self.max_trust_row)
        self.max_trust_warning = QLabel("")
        self.max_trust_warning.setObjectName("errorLabel")
        self.max_trust_warning.setFont(theme.make_font(11))
        self.max_trust_warning.setWordWrap(True)
        self.max_trust_warning.hide()
        layout.addSpacing(4)
        layout.addWidget(self.max_trust_warning)
        layout.addSpacing(8)

        color_header = QHBoxLayout()
        color_header.setContentsMargins(0, 0, 0, 0)
        color_header.addWidget(self._field_label(tr("COLOR")))
        color_header.addStretch(1)
        self.color_hex_label = QLabel("")
        self.color_hex_label.setObjectName("colorHexLabel")
        self.color_hex_label.setFont(theme.make_font(12))
        color_header.addWidget(self.color_hex_label)
        layout.addLayout(color_header)
        layout.addSpacing(5)
        color_container = QWidget(pane)
        color_container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.color_layout = FlowLayout(color_container, h_spacing=6, v_spacing=4)
        for title, color in theme.CHARACTER_PALETTE:
            swatch = SwatchButton(color, tooltip=tr(title), parent=color_container)
            swatch.clicked.connect(lambda checked=False, value=color: self._set_color(value))
            self.color_layout.addWidget(swatch)
            self._swatches.append(swatch)
        self.custom_swatch = SwatchButton(
            None,
            custom=True,
            tooltip=tr("Choose a custom color…"),
            parent=color_container,
        )
        self.custom_swatch.clicked.connect(self._pick_custom_color)
        self.color_layout.addWidget(self.custom_swatch)
        enable_height_for_width(color_container)
        self.color_container = color_container
        layout.addWidget(color_container)
        layout.addSpacing(7)

        layout.addWidget(self._field_label(tr("GLYPH")))
        layout.addSpacing(5)
        glyph_row = QHBoxLayout()
        glyph_row.setSpacing(8)
        for glyph in GLYPHS:
            button = GlyphButton(glyph, self._selected_color, glyph == self._selected_glyph, pane)
            button.clicked.connect(lambda checked=False, value=glyph: self._set_glyph(value))
            glyph_row.addWidget(button)
            self._glyph_buttons[glyph] = button
        glyph_row.addStretch(1)
        layout.addLayout(glyph_row)
        layout.addSpacing(11)

        preview_caption = self._field_label(tr("HOW THE CHARACTER WILL APPEAR IN THE CONVERSATION"))
        layout.addWidget(preview_caption)
        layout.addSpacing(5)
        preview = QFrame()
        preview.setObjectName("characterPreview")
        preview_layout = QHBoxLayout(preview)
        preview_layout.setContentsMargins(12, 9, 12, 9)
        preview_layout.setSpacing(10)
        self.sample_avatar = Avatar(self._selected_color, self._selected_glyph, 34, preview)
        preview_layout.addWidget(self.sample_avatar, 0, Qt.AlignTop)
        sample_column = QVBoxLayout()
        sample_column.setSpacing(0)
        self.preview_name = ElidedLabel(
            tr("Character name"),
            color=theme.INK,
            font=theme.make_font(13, QFont.DemiBold),
            parent=preview,
            tooltip=False,
        )
        self.preview_role = ElidedLabel(
            tr("Ren’Py role"),
            color=theme.MUTED,
            font=theme.make_font(11),
            parent=preview,
            tooltip=False,
        )
        sample_column.addWidget(self.preview_name)
        sample_column.addWidget(self.preview_role)
        self.preview_text = QLabel(tr("“Hi! I’m starting this story.”"))
        self.preview_text.setObjectName("previewText")
        self.preview_text.setFont(theme.make_font(12))
        self.preview_text.setWordWrap(True)
        sample_column.addWidget(self.preview_text)
        preview_layout.addLayout(sample_column, 1)
        layout.addWidget(preview)
        layout.addStretch(1)
        layout.addSpacing(5)

        self.status_label = QLabel("")
        self.status_label.setObjectName("formStatus")
        self.status_label.setFont(theme.make_font(12))
        self.status_label.hide()
        layout.addWidget(self.status_label)
        self.error_label = QLabel("")
        self.error_label.setObjectName("errorLabel")
        self.error_label.setTextFormat(Qt.PlainText)
        self.error_label.setFont(theme.make_font(12))
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(6)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.delete_button = QPushButton(tr("Delete"))
        self.delete_button.setObjectName("dangerOutlineButton")
        self.delete_button.setIcon(svg_icon("trash", theme.DANGER, 14))
        self.delete_button.setIconSize(QSize(14, 14))
        self.delete_button.setCursor(Qt.PointingHandCursor)
        self.delete_button.setMinimumHeight(40)
        self.delete_button.clicked.connect(self._delete_clicked)
        footer.addWidget(self.delete_button)
        footer.addStretch(1)
        self.cancel_button = QPushButton(tr("Cancel"))
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setCursor(Qt.PointingHandCursor)
        self.cancel_button.setMinimumHeight(40)
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self._cancel_clicked)
        footer.addWidget(self.cancel_button)
        self.save_button = QPushButton(tr("Create character"))
        self.save_button.setObjectName("primaryButton")
        self.save_button.setIcon(svg_icon("plus", "#FFFDF8", 16))
        self.save_button.setIconSize(QSize(16, 16))
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.setMinimumHeight(40)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save_clicked)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)
        return pane

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        label.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.0))
        return label

    # ------------------------------------------------------------------ список и загрузка формы
    def _rebuild_list(self) -> None:
        for index in reversed(range(self.list_layout.count())):
            item = self.list_layout.takeAt(index)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._rows.clear()
        if not self.store.characters:
            empty = QLabel(
                tr("Nobody here yet.\nCreate your first character and they will appear here.")
            )
            empty.setObjectName("listEmptyLabel")
            empty.setFont(theme.make_font(12))
            empty.setAlignment(Qt.AlignCenter)
            empty.setWordWrap(True)
            self.list_layout.addSpacing(18)
            self.list_layout.addWidget(empty)
        else:
            for character in self.store.characters:
                row = CharacterRow(character, character.id == self._editing_id, self.list_container)
                row.selected.connect(self._request_select)
                self.list_layout.addWidget(row)
                self._rows[character.id] = row
        self.list_layout.addStretch(1)
        self._refresh_rows_selection()
        QTimer.singleShot(0, self._reveal_selected_row)

    def _reveal_selected_row(self) -> None:
        row = self._rows.get(self._editing_id or "")
        if row is not None:
            self.list_scroll.ensureWidgetVisible(row, 0, 16)

    def _refresh_rows_selection(self) -> None:
        for character_id, row in self._rows.items():
            row.set_selected(character_id == self._editing_id and not self._is_new)

    def _reload_all(self, preferred_id: Optional[str] = None) -> None:
        self._rebuild_list()
        target = self.store.find_character(preferred_id)
        if target is None and self.store.characters:
            target = self.store.characters[0]
        if target is None:
            self._editing_id = None
            self._load_new()
        else:
            self._load_character(target)

    def _load_character(self, character) -> None:
        self._loading = True
        self._editing_id = character.id
        self._is_new = False
        self._selected_color = character.color
        self._selected_glyph = character.glyph
        self._selected_kind = character.kind
        self.name_input.setText(character.name)
        self.role_input.setText(character.role)
        self.normal_type_radio.setChecked(character.kind == CHARACTER_NORMAL)
        self.protagonist_type_radio.setChecked(character.kind == CHARACTER_PROTAGONIST)
        self.story_type_radio.setChecked(character.kind == CHARACTER_STORY)
        self.max_trust_spin.setValue(character.max_trust if character.kind == CHARACTER_STORY else 7)
        self._update_kind_ui()
        self._loading = False
        self._dirty = False
        self.error_label.hide()
        self._clear_status()
        self.form_title.setText(tr("Character card"))
        self.form_subtitle.setText(
            tr("The name, Ren’Py role, color and glyph appear on the card and in messages.")
        )
        self.delete_button.setVisible(True)
        self.save_button.setText(tr("Save changes"))
        self.save_button.setIcon(svg_icon("check", "#FFFDF8", 16))
        self.save_button.setIconSize(QSize(16, 16))
        self._update_color_ui()
        self._update_preview()
        self._update_max_warning()
        self._refresh_rows_selection()
        QTimer.singleShot(0, self._reveal_selected_row)

    def _load_new(self) -> None:
        self._loading = True
        self._editing_id = None
        self._is_new = True
        used = {c.color.upper() for c in self.store.characters}
        default_color = next(
            (color for _, color in theme.CHARACTER_PALETTE if color.upper() not in used),
            theme.CHARACTER_PALETTE[len(self.store.characters) % len(theme.CHARACTER_PALETTE)][1],
        )
        self._selected_color = default_color
        self._selected_glyph = "spark"
        self._selected_kind = CHARACTER_NORMAL
        self.name_input.clear()
        self.role_input.clear()
        self.normal_type_radio.setChecked(True)
        self.max_trust_spin.setValue(7)
        self._update_kind_ui()
        self._loading = False
        self._dirty = False
        self.error_label.hide()
        self._clear_status()
        self.form_title.setText(tr("New character"))
        self.form_subtitle.setText(
            tr("The name, Ren’Py role, color and glyph appear on the card and in messages.")
        )
        self.delete_button.hide()
        self.save_button.setText(tr("Create character"))
        self.save_button.setIcon(svg_icon("plus", "#FFFDF8", 16))
        self.save_button.setIconSize(QSize(16, 16))
        self._update_color_ui()
        self._update_preview()
        self._update_max_warning()
        self._refresh_rows_selection()

    # ------------------------------------------------------------------ поля и предпросмотр
    def _set_color(self, color: str) -> None:
        try:
            color = normalize_color(color)
        except StoreError:
            return
        if color == self._selected_color:
            return
        self._selected_color = color
        self._update_color_ui()
        self._update_preview()
        self._mark_dirty()

    def _set_glyph(self, glyph: str) -> None:
        if glyph not in GLYPHS or glyph == self._selected_glyph:
            return
        self._selected_glyph = glyph
        for name, button in self._glyph_buttons.items():
            button.set_selected(name == glyph)
        self._update_preview()
        self._mark_dirty()

    def _update_color_ui(self) -> None:
        palette_colors = {color.upper() for _, color in theme.CHARACTER_PALETTE}
        for swatch in self._swatches:
            swatch.set_selected((swatch.color or "").upper() == self._selected_color.upper())
        is_custom = self._selected_color.upper() not in palette_colors
        self.custom_swatch.set_selected(is_custom)
        self.custom_swatch.set_color(self._selected_color if is_custom else None)
        self.color_hex_label.setText(self._selected_color.upper())
        for button in self._glyph_buttons.values():
            button.set_color(self._selected_color)
            button.set_selected(button.glyph == self._selected_glyph)
        self.big_avatar.set_character(self._selected_color, self._selected_glyph)

    def _update_preview(self) -> None:
        name = self.name_input.text().strip() or tr("Character name")
        role = self.role_input.text().strip()
        role = character_define_name(role) if role else tr("Ren’Py role")
        self.preview_name.setText(name)
        self.preview_role.setText(role)
        self.sample_avatar.set_character(self._selected_color, self._selected_glyph)

    def _update_max_warning(self, *, focus: bool = False) -> None:
        invalid: list[tuple[object, int]] = []
        if (
            not self._is_new
            and self._editing_id is not None
            and self._current_kind() == CHARACTER_STORY
        ):
            invalid = [
                (branch, minimum)
                for branch, minimum in condition_requirements_for_character(
                    self.store, self._editing_id
                )
                if minimum > self.max_trust_spin.value()
            ]
        self.max_trust_spin.set_invalid(bool(invalid))
        if invalid:
            self.max_trust_warning.setText(
                tr(
                    "The maximum {maximum} is below the branch requirements: "
                    "{branches}. Increase it so the branches can open.",
                    maximum=self.max_trust_spin.value(),
                    branches=condition_requirements_text(invalid),
                )
            )
            self.max_trust_warning.show()
            if focus:
                QTimer.singleShot(0, self._focus_max_trust)
        else:
            self.max_trust_warning.clear()
            self.max_trust_warning.hide()

    def _focus_max_trust(self) -> None:
        self.max_trust_spin.setFocus(Qt.OtherFocusReason)
        self.max_trust_spin.spin.selectAll()

    def focus_condition_limit(self, character_id: str) -> None:
        """Open the character and highlight a maximum below branch requirements."""
        character = self.store.find_character(character_id)
        if character is None or character.kind != CHARACTER_STORY:
            return
        if not (self._editing_id == character_id and not self._is_new):
            self._request_select(character_id)
        if (
            self._editing_id == character_id
            and not self._is_new
            and self._current_kind() == CHARACTER_STORY
        ):
            self._update_max_warning(focus=True)

    def _current_kind(self) -> str:
        if self.protagonist_type_radio.isChecked():
            return CHARACTER_PROTAGONIST
        if self.story_type_radio.isChecked():
            return CHARACTER_STORY
        return CHARACTER_NORMAL

    def _update_kind_ui(self) -> None:
        kind = self._current_kind()
        self.max_trust_row.setVisible(kind == CHARACTER_STORY)
        if kind == CHARACTER_PROTAGONIST:
            self.type_hint.setText(
                tr(
                    "The player's character. This name is only a placeholder for the editor; "
                    "the player enters the real name at the marked message in the game."
                )
            )
        elif kind == CHARACTER_STORY:
            self.type_hint.setText(
                tr(
                    "A story character. Relationship effects and branch conditions can use "
                    "his or her trust level."
                )
            )
        else:
            self.type_hint.setText(
                tr("Narrator, background character or another ordinary speaking role.")
            )

    def _on_kind_changed(self, *args) -> None:
        if self._loading:
            return
        self._selected_kind = self._current_kind()
        self._update_kind_ui()
        self._update_max_warning()
        self._mark_dirty()

    def _on_fields_changed(self, *args) -> None:
        if self._loading:
            return
        self._update_preview()
        self._update_max_warning()
        self._mark_dirty()

    def _pick_custom_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._selected_color), self, tr("Choose a character color")
        )
        if chosen.isValid():
            self._set_color(chosen.name(QColor.HexRgb).upper())

    def _mark_dirty(self) -> None:
        if self._loading:
            return
        self._dirty = True
        if self.error_label.isVisible():
            self.error_label.hide()
        self._set_status(tr("Unsaved changes"), "dirty")

    def _set_status(self, text: str, kind: str) -> None:
        colors = {"dirty": theme.GOLD, "saved": theme.SUCCESS, "muted": theme.MUTED}
        weight = "600" if kind == "saved" else "400"
        self.status_label.setStyleSheet(
            f"color: {colors.get(kind, theme.MUTED)}; font-size: 12px; font-weight: {weight};"
        )
        self.status_label.setText(text)
        self.status_label.show()

    def _clear_status(self) -> None:
        self.status_label.clear()
        self.status_label.hide()

    # ------------------------------------------------------------------ действия
    def _confirm_discard(self, *, closing: bool = False) -> bool:
        if not self._dirty:
            return True
        text = (
            tr("Character card changes are not saved. Close the window without saving?")
            if closing
            else tr("Character card changes are not saved. Continue without them?")
        )
        confirmed = ChoiceDialog.ask(
            self,
            tr("Unsaved changes"),
            text,
            confirm_text=tr("Close") if closing else tr("Continue"),
            cancel_text=tr("Stay"),
            icon_name="warning",
        )
        if confirmed:
            self._dirty = False
        return confirmed

    def _new_clicked(self) -> None:
        if not self._confirm_discard():
            return
        self._load_new()
        QTimer.singleShot(0, lambda: self.name_input.setFocus(Qt.OtherFocusReason))

    def _request_select(self, character_id: str) -> None:
        if character_id == self._editing_id and not self._is_new:
            return
        if not self._confirm_discard():
            self._refresh_rows_selection()
            return
        character = self.store.find_character(character_id)
        if character is None:
            self._refresh_rows_selection()
            return
        self._load_character(character)

    def _cancel_clicked(self) -> None:
        if self._dirty and not self._confirm_discard():
            return
        if self._editing_id is not None:
            character = self.store.find_character(self._editing_id)
            if character is not None:
                self._load_character(character)
                return
        if self.store.characters:
            self._load_character(self.store.characters[0])
        else:
            self._load_new()

    def _save_clicked(self) -> None:
        name = self.name_input.text()
        role = self.role_input.text()
        kind = self._current_kind()
        max_trust = self.max_trust_spin.value() if kind == CHARACTER_STORY else None
        try:
            if self._editing_id is None:
                created = self.store.create_character(
                    name,
                    role,
                    self._selected_color,
                    self._selected_glyph,
                    kind=kind,
                    max_trust=max_trust,
                )
                self._editing_id = created.id
            else:
                self.store.update_character(
                    self._editing_id,
                    name,
                    role,
                    self._selected_color,
                    self._selected_glyph,
                    kind=kind,
                    max_trust=max_trust,
                )
        except StoreError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            self._clear_status()
            if not name.strip():
                self.name_input.setFocus(Qt.OtherFocusReason)
            elif not role.strip():
                self.role_input.setFocus(Qt.OtherFocusReason)
            return
        except OSError:
            self.error_label.setText(
                tr("Could not save data to disk. Check access to the data folder.")
            )
            self.error_label.show()
            self._clear_status()
            return
        saved = self.store.get_character(self._editing_id)
        self._dirty = False
        self.error_label.hide()
        self._rebuild_list()
        self._load_character(saved)
        self._set_status(tr("Saved"), "saved")
        self.charactersChanged.emit()

    def _delete_clicked(self) -> None:
        if self._editing_id is None:
            return
        character = self.store.find_character(self._editing_id)
        if character is None:
            return
        effects, conditions = self.store.character_reference_counts(character.id)
        prompt_count = (
            sum(1 for message in self.store.messages if message.prompt_player_name)
            if character.kind == CHARACTER_PROTAGONIST
            else 0
        )
        warning = ""
        if effects or conditions:
            warning = tr(
                " Relationship effects ({effects}) and branch conditions ({conditions}) that use "
                "this character will be removed.",
                effects=effects,
                conditions=conditions,
            )
        if prompt_count:
            warning += tr(
                " The player-name prompt will be removed from {count} message(s).",
                count=prompt_count,
            )
        confirmed = ChoiceDialog.ask(
            self,
            tr("Delete character?"),
            tr(
                "“{name}” will disappear from the list. Messages will remain in the "
                "conversation with the saved name and color of the author.{warning}",
                name=character.name,
                warning=warning,
            ),
            confirm_text=tr("Delete"),
            cancel_text=tr("Cancel"),
            icon_name="trash",
            danger=True,
        )
        if not confirmed:
            return
        old_index = self.store.characters.index(character)
        try:
            self.store.delete_character(character.id)
        except StoreError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            return
        except OSError:
            self.error_label.setText(tr("Could not save changes to disk."))
            self.error_label.show()
            return
        self._dirty = False
        self._editing_id = None
        remaining = self.store.characters
        preferred = None
        if remaining:
            preferred = remaining[min(old_index, len(remaining) - 1)].id
        self._reload_all(preferred)
        self._set_status(tr("Character deleted"), "muted")
        self.charactersChanged.emit()

    # ------------------------------------------------------------------ события окна
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._dirty:
            preferred = self._editing_id if self.store.find_character(self._editing_id or "") else None
            if preferred is None and self._is_new and self._editing_id is None and not self.store.characters:
                self._load_new()
            else:
                self._reload_all(preferred)

    def reject(self) -> None:
        if self._dirty and not self._confirm_discard(closing=True):
            return
        self._dirty = False
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._dirty and not self._confirm_discard(closing=True):
            event.ignore()
            return
        self._dirty = False
        event.accept()


class MessageOptionsDialog(QDialog):
    """Relationship effects for one message."""

    def __init__(self, store, message_id: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.store = store
        self.message = store.get_message(message_id)
        self._spins: dict[str, NumberSpinBox] = {}
        self.setObjectName("messageOptionsDialog")
        self.setWindowTitle(tr("Relationships — RenPad"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedWidth(520)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(0)
        caption = QLabel(tr("MESSAGE ACTIONS"))
        caption.setObjectName("sectionCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        layout.addWidget(caption)
        layout.addSpacing(4)
        title = QLabel(tr("Relationships"))
        title.setObjectName("dialogTitle")
        title.setFont(theme.make_font(25, QFont.Bold, serif=True))
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addSpacing(3)
        snippet = QLabel(
            tr("Message: “{message}”", message=shorten(self.message.text, 130))
        )
        snippet.setObjectName("dialogSubtitle")
        snippet.setFont(theme.make_font(12))
        snippet.setWordWrap(True)
        layout.addWidget(snippet)
        layout.addSpacing(12)

        stories = self.store.story_characters()
        layout.addWidget(self._field_label(tr("RELATIONSHIP EFFECTS")))
        layout.addSpacing(4)
        if stories:
            hint = QLabel(tr("Add points after this message. 0 means no change."))
            hint.setObjectName("fieldHint")
            hint.setFont(theme.make_font(11))
            hint.setWordWrap(True)
            layout.addWidget(hint)
            layout.addSpacing(7)
            current = {
                effect["character_id"]: effect["amount"] for effect in self.message.effects
            }
            for character in stories:
                row = QHBoxLayout()
                row.setSpacing(8)
                name = QLabel(character.name)
                name.setFont(theme.make_font(13, QFont.DemiBold))
                name.setStyleSheet(f"color: {theme.INK}; background: transparent;")
                row.addWidget(name)
                row.addStretch(1)
                spin = NumberSpinBox()
                spin.setRange(0, character.max_trust)
                spin.setValue(current.get(character.id, 0))
                spin.setFixedWidth(76)
                spin.setAccessibleName(
                    tr("Relationship increase for {name}", name=character.name)
                )
                row.addWidget(spin)
                limit = QLabel(f"/ {character.max_trust}")
                limit.setObjectName("fieldHint")
                limit.setFont(theme.make_font(11))
                row.addWidget(limit)
                layout.addLayout(row)
                layout.addSpacing(4)
                self._spins[character.id] = spin
        else:
            empty = QLabel(tr("No story characters yet. Create one to add relationship effects."))
            empty.setObjectName("fieldHint")
            empty.setFont(theme.make_font(11))
            empty.setWordWrap(True)
            layout.addWidget(empty)
            layout.addSpacing(6)

        layout.addSpacing(10)

        self.error_label = QLabel("")
        self.error_label.setObjectName("errorLabel")
        self.error_label.setTextFormat(Qt.PlainText)
        self.error_label.setFont(theme.make_font(12))
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(8)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        cancel = QPushButton(tr("Cancel"))
        cancel.setObjectName("secondaryButton")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setMinimumHeight(40)
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        save = QPushButton(tr("Save"))
        save.setObjectName("primaryButton")
        save.setCursor(Qt.PointingHandCursor)
        save.setMinimumHeight(40)
        save.setDefault(True)
        save.clicked.connect(self._save)
        footer.addWidget(save)
        layout.addLayout(footer)

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        label.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.0))
        return label

    def _save(self) -> None:
        effects = {
            character_id: spin.value()
            for character_id, spin in self._spins.items()
            if spin.value() > 0
        }
        # The name prompt is a separate message command. Saving relationship
        # effects must not change it.
        prompt = self.message.prompt_player_name
        try:
            self.store.set_message_options(self.message.id, effects, prompt)
        except StoreError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            return
        except OSError:
            self.error_label.setText(
                tr("Could not save data to disk. Check access to the data folder.")
            )
            self.error_label.show()
            return
        self.accept()


# --------------------------------------------------------------------------- окно ветки
class BranchDialog(QDialog):
    """Создание ветки после выбранного сообщения или настройка существующей."""

    def __init__(
        self,
        store,
        *,
        branch_id: Optional[str] = None,
        anchor_message_id: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.store = store
        self.branch_id = branch_id
        self.anchor_message_id = anchor_message_id
        self.result_branch_id: Optional[str] = branch_id
        self.requested_delete = False
        self._swatches: list[SwatchButton] = []
        self._selected_color = theme.BRANCH_PALETTE[0][1]

        if branch_id is not None:
            self.branch = store.get_branch(branch_id)
            self.mode = "edit"
            self.anchor = None
            self._selected_color = self.branch.color
            self._initial_kind = self.branch.kind
            self._initial_ending = self.branch.ending
            default_name = self.branch.name
        else:
            if anchor_message_id is None:
                raise StoreError(tr("No message selected for branching."))
            self.anchor = store.get_message(anchor_message_id)
            self.branch = None
            self.mode = "create"
            default_name = store.suggest_branch_name()
            self._initial_kind = BRANCH_STORY
            self._initial_ending = BRANCH_END
            used = {b.color.upper() for b in store.branches_at(self.anchor.id)}
            self._selected_color = next(
                (color for _, color in theme.BRANCH_PALETTE if color.upper() not in used),
                theme.BRANCH_PALETTE[len(used) % len(theme.BRANCH_PALETTE)][1],
            )

        self.setObjectName("branchDialog")
        self.setWindowTitle(
            tr("New branch — RenPad")
            if self.mode == "create"
            else tr("Branch settings — RenPad")
        )
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedWidth(560)
        self._build_ui(default_name)
        self._update_color_ui()
        QTimer.singleShot(0, self._focus_name)

    def _build_ui(self, default_name: str) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 22)
        layout.setSpacing(0)

        caption = QLabel(
            tr("NEW BRANCH") if self.mode == "create" else tr("BRANCH SETTINGS")
        )
        caption.setObjectName("sectionCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        layout.addWidget(caption)
        layout.addSpacing(5)
        if self.mode == "create":
            title_text = tr("Where will this branch lead?")
            subtitle_text = (
                tr(
                    "The branch will appear under the selected message. You can change "
                    "its name and color at any time."
                )
            )
        else:
            title_text = tr("Configure the branch")
            subtitle_text = (
                tr(
                    "Rename the branch or choose another color. It applies to the button "
                    "under the source message."
                )
            )
        title = QLabel(title_text)
        title.setObjectName("dialogTitle")
        title.setFont(theme.make_font(28, QFont.Bold, serif=True))
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addSpacing(5)
        subtitle = QLabel(subtitle_text)
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setFont(theme.make_font(13))
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        layout.addSpacing(15)

        if self.mode == "create" and self.anchor is not None:
            preview = QFrame()
            preview.setObjectName("branchAnchorPreview")
            preview_layout = QHBoxLayout(preview)
            preview_layout.setContentsMargins(12, 10, 12, 10)
            preview_layout.setSpacing(10)
            author = self.anchor.author
            preview_layout.addWidget(
                Avatar(author.get("color", theme.MUTED), author.get("glyph", "spark"), 32, preview),
                0,
                Qt.AlignTop,
            )
            text_column = QVBoxLayout()
            text_column.setSpacing(1)
            author_label = QLabel(
                tr(
                    "Branching from a message · {author}",
                    author=author.get("name") or tr("Author"),
                )
            )
            author_label.setObjectName("anchorAuthor")
            author_label.setFont(theme.make_font(11, QFont.DemiBold))
            anchor_text = ElidedLabel(
                shorten(self.anchor.text, 130),
                color=theme.INK,
                font=theme.make_font(13),
                parent=preview,
            )
            anchor_text.setObjectName("anchorText")
            anchor_text.setToolTip(self.anchor.text)
            self.anchor_text_label = anchor_text
            text_column.addWidget(author_label)
            text_column.addWidget(anchor_text)
            preview_layout.addLayout(text_column, 1)
            layout.addWidget(preview)
            layout.addSpacing(13)

        layout.addWidget(self._field_label(tr("BRANCH NAME")))
        layout.addSpacing(5)
        self.name_input = QLineEdit(default_name)
        self.name_input.setObjectName("dialogInput")
        self.name_input.setMaxLength(48)
        self.name_input.setPlaceholderText(tr("For example, “Path to the Lighthouse”"))
        self.name_input.setMinimumHeight(42)
        self.name_input.setAccessibleName(tr("Branch name"))
        self.name_input.returnPressed.connect(self._save)
        self.name_input.textChanged.connect(self._clear_error)
        layout.addWidget(self.name_input)
        layout.addSpacing(12)

        color_header = QHBoxLayout()
        color_header.setContentsMargins(0, 0, 0, 0)
        color_header.addWidget(self._field_label(tr("BRANCH COLOR")))
        color_header.addStretch(1)
        self.color_hex_label = QLabel("")
        self.color_hex_label.setObjectName("colorHexLabel")
        self.color_hex_label.setFont(theme.make_font(12))
        color_header.addWidget(self.color_hex_label)
        layout.addLayout(color_header)
        layout.addSpacing(6)
        swatch_container = QWidget(self)
        swatch_container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.swatch_layout = FlowLayout(swatch_container, h_spacing=7, v_spacing=6)
        for title, color in theme.BRANCH_PALETTE:
            swatch = SwatchButton(color, tooltip=tr(title), parent=swatch_container)
            swatch.clicked.connect(lambda checked=False, value=color: self._set_color(value))
            self.swatch_layout.addWidget(swatch)
            self._swatches.append(swatch)
        self.custom_swatch = SwatchButton(
            None, custom=True, tooltip=tr("Choose a custom color…"), parent=swatch_container
        )
        self.custom_swatch.clicked.connect(self._pick_custom_color)
        self.swatch_layout.addWidget(self.custom_swatch)
        swatch_container.setFixedHeight(42)
        layout.addWidget(swatch_container)
        layout.addSpacing(7)

        custom_row = QHBoxLayout()
        custom_row.setSpacing(8)
        self.custom_color_button = QPushButton(tr("Another color…"))
        self.custom_color_button.setObjectName("customColorButton")
        self.custom_color_button.setIcon(svg_icon("palette", theme.INK_SOFT, 15))
        self.custom_color_button.setIconSize(QSize(15, 15))
        self.custom_color_button.setCursor(Qt.PointingHandCursor)
        self.custom_color_button.setAccessibleName(tr("Choose a custom branch color"))
        self.custom_color_button.clicked.connect(self._pick_custom_color)
        custom_row.addWidget(self.custom_color_button)
        custom_hint = QLabel(tr("You can pick any shade"))
        custom_hint.setObjectName("fieldHint")
        custom_hint.setFont(theme.make_font(11))
        custom_row.addWidget(custom_hint)
        custom_row.addStretch(1)
        layout.addLayout(custom_row)
        layout.addSpacing(8)

        if not (self.mode == "edit" and self.branch_id == ROOT_BRANCH_ID):
            self._build_branch_mode_ui(layout)
            self._build_conditions_ui(layout)

        self.error_label = QLabel("")
        self.error_label.setObjectName("errorLabel")
        self.error_label.setTextFormat(Qt.PlainText)
        self.error_label.setFont(theme.make_font(12))
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(8)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        if self.mode == "edit" and self.branch_id != ROOT_BRANCH_ID:
            self.delete_button = QPushButton(tr("Delete branch"))
            self.delete_button.setObjectName("dangerTextButton")
            self.delete_button.setIcon(svg_icon("trash", theme.DANGER, 14))
            self.delete_button.setIconSize(QSize(14, 14))
            self.delete_button.setCursor(Qt.PointingHandCursor)
            self.delete_button.clicked.connect(self._request_delete)
            footer.addWidget(self.delete_button)
        elif self.mode == "edit":
            root_hint = QLabel(tr("The root branch cannot be deleted"))
            root_hint.setObjectName("fieldHint")
            root_hint.setFont(theme.make_font(11))
            footer.addWidget(root_hint)
        footer.addStretch(1)
        self.cancel_button = QPushButton(tr("Cancel"))
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setCursor(Qt.PointingHandCursor)
        self.cancel_button.setMinimumHeight(40)
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.save_button = QPushButton(
            tr("Create branch") if self.mode == "create" else tr("Save")
        )
        self.save_button.setObjectName("primaryButton")
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.setMinimumHeight(40)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

    def _build_branch_mode_ui(self, layout: QVBoxLayout) -> None:
        """Type and ending controls for everything except the root branch."""
        layout.addWidget(self._field_label(tr("BRANCH TYPE")))
        layout.addSpacing(5)
        self.story_type_radio = QRadioButton(tr("Story branch"))
        self.optional_type_radio = QRadioButton(tr("Optional scene"))
        for radio in (self.story_type_radio, self.optional_type_radio):
            radio.setObjectName("dialogRadio")
            radio.setCursor(Qt.PointingHandCursor)
            layout.addWidget(radio)

        self.type_hint = QLabel("")
        self.type_hint.setObjectName("fieldHint")
        self.type_hint.setFont(theme.make_font(11))
        self.type_hint.setWordWrap(True)
        layout.addSpacing(4)
        layout.addWidget(self.type_hint)
        layout.addSpacing(11)

        layout.addWidget(self._field_label(tr("AFTER THE BRANCH ENDS")))
        layout.addSpacing(5)
        self.story_ending_panel = QWidget(self)
        story_layout = QVBoxLayout(self.story_ending_panel)
        story_layout.setContentsMargins(0, 0, 0, 0)
        story_layout.setSpacing(4)
        self.story_join_radio = QRadioButton(tr("Continue the common story"))
        self.story_end_radio = QRadioButton(tr("End the story"))
        for radio in (self.story_join_radio, self.story_end_radio):
            radio.setObjectName("dialogRadio")
            radio.setCursor(Qt.PointingHandCursor)
            story_layout.addWidget(radio)
        layout.addWidget(self.story_ending_panel)

        self.optional_ending_panel = QWidget(self)
        optional_layout = QVBoxLayout(self.optional_ending_panel)
        optional_layout.setContentsMargins(0, 0, 0, 0)
        optional_layout.setSpacing(4)
        self.optional_choice_radio = QRadioButton(tr("Return to this choice"))
        self.optional_join_radio = QRadioButton(tr("Continue the story after the choice"))
        for radio in (self.optional_choice_radio, self.optional_join_radio):
            radio.setObjectName("dialogRadio")
            radio.setCursor(Qt.PointingHandCursor)
            optional_layout.addWidget(radio)
        layout.addWidget(self.optional_ending_panel)
        layout.addSpacing(6)

        if self._initial_kind == BRANCH_OPTIONAL:
            self.optional_type_radio.setChecked(True)
        else:
            self.story_type_radio.setChecked(True)
        if self._initial_kind == BRANCH_OPTIONAL:
            if self._initial_ending == BRANCH_JOIN:
                self.optional_join_radio.setChecked(True)
            else:
                self.optional_choice_radio.setChecked(True)
            self.story_end_radio.setChecked(True)
        elif self._initial_ending == BRANCH_JOIN:
            self.story_join_radio.setChecked(True)
            self.optional_choice_radio.setChecked(True)
        else:
            self.story_end_radio.setChecked(True)
            self.optional_choice_radio.setChecked(True)

        self.story_type_radio.toggled.connect(self._update_branch_mode_ui)
        self.optional_type_radio.toggled.connect(self._update_branch_mode_ui)
        self._update_branch_mode_ui()

    def _update_branch_mode_ui(self, *args) -> None:
        is_optional = self.optional_type_radio.isChecked()
        self.story_ending_panel.setVisible(not is_optional)
        self.optional_ending_panel.setVisible(is_optional)
        self.type_hint.setText(
            tr(
                "A side scene that can be skipped. If every branch at a choice is "
                "optional, the export adds a “Continue” option."
            )
            if is_optional
            else tr("Part of the plot. It continues the common story or ends the story.")
        )

    def _selected_branch_mode(self) -> tuple[str, str]:
        if self.optional_type_radio.isChecked():
            ending = BRANCH_JOIN if self.optional_join_radio.isChecked() else BRANCH_CHOICE
            return BRANCH_OPTIONAL, ending
        ending = BRANCH_JOIN if self.story_join_radio.isChecked() else BRANCH_END
        return BRANCH_STORY, ending

    def _build_conditions_ui(self, layout: QVBoxLayout) -> None:
        stories = self.store.story_characters()
        layout.addWidget(self._field_label(tr("BRANCH AVAILABILITY")))
        layout.addSpacing(4)
        hint = QLabel(
            tr("The branch is available only when all checked requirements are met.")
        )
        hint.setObjectName("fieldHint")
        hint.setFont(theme.make_font(11))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addSpacing(5)
        if not stories:
            empty = QLabel(tr("Add story characters to set relationship requirements."))
            empty.setObjectName("fieldHint")
            empty.setFont(theme.make_font(11))
            empty.setWordWrap(True)
            layout.addWidget(empty)
            layout.addSpacing(6)
            return
        selected = {
            condition["character_id"]: condition["min_trust"]
            for condition in (self.branch.conditions if self.branch is not None else [])
        }
        scroll = QScrollArea(self)
        scroll.setObjectName("branchConditionsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        scroll.viewport().setAutoFillBackground(False)
        scroll.setFixedHeight(100)
        scroll.setStyleSheet(
            "QScrollArea#branchConditionsScroll { background: transparent; border: none; }"
            "QScrollArea#branchConditionsScroll > QWidget > QWidget { background: transparent; }"
        )
        container = QWidget()
        container.setAttribute(Qt.WA_TranslucentBackground, True)
        container.setAutoFillBackground(False)
        rows = QVBoxLayout(container)
        rows.setContentsMargins(0, 0, 2, 0)
        rows.setSpacing(4)
        self.condition_rows: list[tuple[object, QCheckBox, NumberSpinBox]] = []
        for character in stories:
            row = QHBoxLayout()
            row.setSpacing(7)
            checkbox = QCheckBox(character.name)
            checkbox.setObjectName("dialogCheck")
            checkbox.setCursor(Qt.PointingHandCursor)
            spin = NumberSpinBox()
            spin.setRange(1, MAX_STORY_TRUST)
            spin.setValue(max(1, selected.get(character.id, 1)))
            spin.setFixedWidth(72)
            spin.setEnabled(character.id in selected)
            checkbox.setChecked(character.id in selected)
            checkbox.toggled.connect(spin.setEnabled)
            row.addWidget(checkbox)
            row.addStretch(1)
            row.addWidget(QLabel(tr("at least")))
            row.addWidget(spin)
            rows.addLayout(row)
            self.condition_rows.append((character, checkbox, spin))
        rows.addStretch(1)
        scroll.setWidget(container)
        layout.addWidget(scroll)
        self.condition_warning_label = QLabel("")
        self.condition_warning_label.setObjectName("warningLabel")
        self.condition_warning_label.setFont(theme.make_font(11))
        self.condition_warning_label.setWordWrap(True)
        self.condition_warning_label.hide()
        layout.addSpacing(4)
        layout.addWidget(self.condition_warning_label)
        for _character, checkbox, spin in self.condition_rows:
            checkbox.toggled.connect(self._update_condition_warnings)
            spin.valueChanged.connect(self._update_condition_warnings)
        self._update_condition_warnings()
        layout.addSpacing(6)

    def _update_condition_warnings(self, *args) -> None:
        rows = getattr(self, "condition_rows", [])
        invalid: list[tuple[object, int]] = []
        for character, checkbox, spin in rows:
            is_invalid = (
                checkbox.isChecked() and spin.value() > character.max_trust
            )
            spin.set_invalid(is_invalid)
            if is_invalid:
                invalid.append((character, spin.value()))
        label = getattr(self, "condition_warning_label", None)
        if label is None:
            return
        if invalid:
            label.setText(
                tr(
                    "The requirements are above the character maximum: "
                    "{details}. The branch cannot be selected in a new playthrough.",
                    details="; ".join(
                        condition_requirement_text(character, minimum)
                        for character, minimum in invalid
                    ),
                )
            )
            label.show()
        else:
            label.clear()
            label.hide()

    def _selected_conditions(self) -> dict[str, int]:
        conditions: dict[str, int] = {}
        for character, checkbox, spin in getattr(self, "condition_rows", []):
            if checkbox.isChecked():
                conditions[character.id] = spin.value()
        return conditions

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        label.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.0))
        return label

    def _focus_name(self) -> None:
        self.name_input.setFocus(Qt.OtherFocusReason)
        self.name_input.selectAll()

    def _clear_error(self, *args) -> None:
        if self.error_label.isVisible():
            self.error_label.hide()

    def _set_color(self, color: str) -> None:
        try:
            color = normalize_color(color)
        except StoreError:
            return
        self._selected_color = color
        self._update_color_ui()

    def _update_color_ui(self) -> None:
        palette_colors = {color.upper() for _, color in theme.BRANCH_PALETTE}
        for swatch in self._swatches:
            swatch.set_selected((swatch.color or "").upper() == self._selected_color.upper())
        is_custom = self._selected_color.upper() not in palette_colors
        self.custom_swatch.set_color(self._selected_color if is_custom else None)
        self.custom_swatch.set_selected(is_custom)
        self.color_hex_label.setText(self._selected_color.upper())

    def _pick_custom_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._selected_color), self, tr("Choose a branch color")
        )
        if chosen.isValid():
            self._set_color(chosen.name(QColor.HexRgb).upper())
        self._update_color_ui()

    def _request_delete(self) -> None:
        self.requested_delete = True
        self.accept()

    def _save(self) -> None:
        try:
            if self.mode == "create":
                kind, ending = self._selected_branch_mode()
                branch = self.store.create_branch(
                    self.anchor.id,
                    self.name_input.text(),
                    self._selected_color,
                    kind=kind,
                    ending=ending,
                    conditions=self._selected_conditions(),
                )
            else:
                assert self.branch_id is not None
                if self.branch_id == ROOT_BRANCH_ID:
                    branch = self.store.update_branch(
                        self.branch_id, name=self.name_input.text(), color=self._selected_color
                    )
                else:
                    kind, ending = self._selected_branch_mode()
                    branch = self.store.update_branch(
                        self.branch_id,
                        name=self.name_input.text(),
                        color=self._selected_color,
                        kind=kind,
                        ending=ending,
                        conditions=self._selected_conditions(),
                    )
            self.result_branch_id = branch.id
        except StoreError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            if not self.name_input.text().strip():
                self.name_input.setFocus(Qt.OtherFocusReason)
            return
        except OSError:
            self.error_label.setText(
                tr("Could not save the branch to disk. Check access to the data folder.")
            )
            self.error_label.show()
            return
        self.accept()

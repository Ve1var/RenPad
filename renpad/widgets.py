"""Векторные и составные виджеты: аватары, карточки сообщений, кнопки веток."""

from __future__ import annotations

import html
from typing import Iterable, Optional

from PyQt5.QtCore import (
    QEvent,
    QPoint,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTextCursor,
)
from PyQt5.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QStyledItemDelegate,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .icons import draw_icon, svg_icon
from .i18n import tr


# --------------------------------------------------------------------------- векторные примитивы
def draw_avatar(
    painter: QPainter,
    rect: QRectF,
    color: str,
    glyph: str,
    *,
    stroke_width: float = 1.9,
) -> None:
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(rect)
    # Тонкий световой ободок придаёт аватару объём, оставаясь векторным.
    pen = QPen(QColor(255, 255, 255, 48), max(1.0, rect.width() * 0.022))
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    inset = rect.width() * 0.035
    painter.drawEllipse(rect.adjusted(inset, inset, -inset, -inset))
    glyph_size = rect.width() * 0.54
    glyph_rect = QRectF(
        rect.center().x() - glyph_size / 2,
        rect.center().y() - glyph_size / 2,
        glyph_size,
        glyph_size,
    )
    draw_icon(painter, glyph, glyph_rect, theme.contrast_color(color), stroke_width=stroke_width)
    painter.restore()


def avatar_pixmap(
    color: str, glyph: str, size: int = 28, device_pixel_ratio: float = 2.0
) -> QPixmap:
    physical = max(1, round(size * device_pixel_ratio))
    pixmap = QPixmap(physical, physical)
    pixmap.fill(Qt.transparent)
    pixmap.setDevicePixelRatio(device_pixel_ratio)
    painter = QPainter(pixmap)
    draw_avatar(painter, QRectF(0, 0, size, size), color, glyph)
    painter.end()
    return pixmap


class Avatar(QWidget):
    def __init__(self, color: str, glyph: str, size: int = 38, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._color = color
        self._glyph = glyph
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_character(self, color: str, glyph: str) -> None:
        if color != self._color or glyph != self._glyph:
            self._color = color
            self._glyph = glyph
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        draw_avatar(painter, QRectF(self.rect()), self._color, self._glyph)
        painter.end()


class ColorDot(QWidget):
    def __init__(
        self,
        color: str,
        size: int = 10,
        *,
        ring: bool = False,
        ring_color: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._color = color
        self._ring = ring
        self._ring_color = ring_color
        self._dot_size = size
        self.setFixedSize(size + (8 if ring else 0), size + (8 if ring else 0))
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._ring:
            painter.setPen(QPen(QColor(self._ring_color or self._color), 1.6))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(rect.adjusted(0.8, 0.8, -0.8, -0.8))
            inner = rect.adjusted(4, 4, -4, -4)
        else:
            inner = rect
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self._color))
        painter.drawEllipse(inner)
        painter.end()


class NumberSpinBox(QFrame):
    """Compact numeric field with explicit vector up/down buttons.

    Native spin-box subcontrols depend on the platform style and can become
    invisible under the app stylesheet. This composite keeps a real
    ``QSpinBox`` for editing and keyboard input, but draws its own two arrow
    buttons so they look the same on every system.
    """

    valueChanged = pyqtSignal(int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("numberSpin")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setFixedHeight(36)
        self.setMinimumWidth(72)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 3, 2)
        layout.setSpacing(2)

        self.spin = QSpinBox(self)
        self.spin.setObjectName("numberSpinInput")
        self.spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.spin.setAlignment(Qt.AlignCenter)
        self.spin.setFixedHeight(30)
        self.spin.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(self.spin, 1)
        self.setFocusProxy(self.spin)

        buttons = QVBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(1)
        self.up_button = self._step_button("chevron-up", tr("Increase value"), 1)
        self.down_button = self._step_button(
            "chevron-down", tr("Decrease value"), -1
        )
        buttons.addWidget(self.up_button)
        buttons.addWidget(self.down_button)
        layout.addLayout(buttons)

        self.spin.valueChanged.connect(self._on_value_changed)
        self.spin.installEventFilter(self)
        self._sync_buttons()

    def _step_button(self, icon_name: str, label: str, step: int) -> QPushButton:
        button = QPushButton(self)
        button.setObjectName("spinStepButton")
        button.setFixedSize(22, 15)
        button.setIcon(svg_icon(icon_name, theme.INK_SOFT, 12))
        button.setIconSize(QSize(12, 12))
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.TabFocus)
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.clicked.connect(
            lambda _checked=False, amount=step: self.spin.stepBy(amount)
        )
        return button

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.spin and event.type() in (
            QEvent.FocusIn,
            QEvent.FocusOut,
        ):
            self.setProperty("focused", event.type() == QEvent.FocusIn)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()
        return super().eventFilter(watched, event)

    def _on_value_changed(self, value: int) -> None:
        self._sync_buttons()
        self.valueChanged.emit(value)

    def _sync_buttons(self) -> None:
        self.up_button.setEnabled(self.spin.value() < self.spin.maximum())
        self.down_button.setEnabled(self.spin.value() > self.spin.minimum())

    def set_invalid(self, invalid: bool) -> None:
        """Highlight the field without disabling or blocking editing."""
        self.setProperty("invalid", bool(invalid))
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def value(self) -> int:
        return self.spin.value()

    def setValue(self, value: int) -> None:  # noqa: N802
        self.spin.setValue(value)

    def minimum(self) -> int:
        return self.spin.minimum()

    def maximum(self) -> int:
        return self.spin.maximum()

    def setRange(self, minimum: int, maximum: int) -> None:  # noqa: N802
        self.spin.setRange(minimum, maximum)
        self._sync_buttons()

    def setAccessibleName(self, name: str) -> None:  # noqa: N802
        super().setAccessibleName(name)
        self.spin.setAccessibleName(name)

    def stepBy(self, steps: int) -> None:  # noqa: N802
        self.spin.stepBy(steps)


class VectorIcon(QWidget):
    def __init__(
        self,
        name: str,
        color: str = theme.INK,
        size: int = 18,
        *,
        stroke_width: float | None = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._name = name
        self._color = color
        self._stroke_width = stroke_width
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_icon(self, name: str, color: Optional[str] = None) -> None:
        self._name = name
        if color is not None:
            self._color = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        draw_icon(
            painter,
            self._name,
            QRectF(0, 0, self.width(), self.height()),
            self._color,
            stroke_width=self._stroke_width,
        )
        painter.end()


class LogoMark(QWidget):
    def __init__(self, size: int = 44, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 13, 13)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0.0, QColor("#355748"))
        gradient.setColorAt(1.0, QColor("#1B3028"))
        painter.fillPath(path, QBrush(gradient))
        painter.setPen(QPen(QColor(226, 191, 118, 95), 1.0))
        painter.drawPath(path)
        glyph = self.width() * 0.58
        draw_icon(
            painter,
            "branch",
            QRectF((self.width() - glyph) / 2, (self.height() - glyph) / 2, glyph, glyph),
            theme.GOLD,
            stroke_width=1.7,
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#E2BF76"))
        painter.drawEllipse(QRectF(self.width() - 10.5, 8.5, 4.2, 4.2))
        painter.end()


class ElidedLabel(QWidget):
    """Однострочный текст с многоточием; не раздвигает контейнер длинным названием."""

    def __init__(
        self,
        text: str = "",
        *,
        color: str = theme.INK,
        font: Optional[QFont] = None,
        mode: Qt.TextElideMode = Qt.ElideRight,
        parent: Optional[QWidget] = None,
        tooltip: bool = True,
    ):
        super().__init__(parent)
        self._text = text
        self._color = QColor(color)
        self._mode = mode
        self._tooltip = tooltip
        self.setFont(font or theme.make_font(14))
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._sync_height()
        if tooltip:
            self.setToolTip(text)
        self.setAccessibleName(text)

    def _sync_height(self) -> None:
        self.setFixedHeight(self.fontMetrics().height() + 2)

    def text(self) -> str:
        return self._text

    def setText(self, text: str) -> None:  # noqa: N802
        self._text = text or ""
        self.setAccessibleName(self._text)
        if self._tooltip:
            self.setToolTip(self._text)
        self.update()

    def setTextColor(self, color: str) -> None:  # noqa: N802
        self._color = QColor(color)
        self.update()

    def set_font(self, font: QFont) -> None:
        self.setFont(font)
        self._sync_height()

    def sizeHint(self) -> QSize:  # noqa: N802
        metrics = QFontMetrics(self.font())
        return QSize(min(metrics.horizontalAdvance(self._text) + 4, 360), metrics.height() + 2)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(0, self.fontMetrics().height() + 2)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setFont(self.font())
        painter.setPen(self._color)
        available = max(0, self.width() - 2)
        elided = self.fontMetrics().elidedText(self._text, self._mode, available)
        painter.drawText(
            self.rect().adjusted(0, 0, 0, 0),
            int(Qt.AlignLeft | Qt.AlignVCenter),
            elided,
        )
        painter.end()


def make_icon_button(
    icon_name: str,
    icon_color: str = theme.INK_SOFT,
    *,
    tooltip: str = "",
    accessible_name: str = "",
    object_name: str = "headerIconButton",
    size: int = 34,
    icon_size: int = 17,
    parent: Optional[QWidget] = None,
) -> QPushButton:
    button = QPushButton(parent)
    button.setObjectName(object_name)
    button.setFixedSize(size, size)
    button.setIcon(svg_icon(icon_name, icon_color, icon_size))
    button.setIconSize(QSize(icon_size, icon_size))
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.TabFocus)
    if tooltip:
        button.setToolTip(tooltip)
    button.setAccessibleName(accessible_name or tooltip or icon_name)
    return button


# --------------------------------------------------------------------------- потоковая раскладка
class FlowLayout(QLayout):
    """Горизонтальная раскладка с переносом — для палитр и длинных рядов кнопок."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        h_spacing: int = 8,
        v_spacing: int = 8,
    ):
        super().__init__(parent)
        self._items: list = []
        self._h_spacing = h_spacing
        self._v_spacing = v_spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientations()

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        effective = rect.adjusted(
            margins.left(), margins.top(), -margins.right(), -margins.bottom()
        )
        x = effective.x()
        y = effective.y()
        line_height = 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._h_spacing
            if next_x - self._h_spacing > effective.right() + 1 and line_height > 0:
                x = effective.x()
                y = y + line_height + self._v_spacing
                next_x = x + hint.width() + self._h_spacing
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - effective.y()


def enable_height_for_width(widget: QWidget) -> None:
    policy = widget.sizePolicy()
    policy.setHeightForWidth(True)
    widget.setSizePolicy(policy)


# --------------------------------------------------------------------------- карточка сообщения
def _card_action(
    text: str,
    icon_name: str,
    icon_color: str,
    *,
    object_name: str = "cardAction",
    parent: Optional[QWidget] = None,
) -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(object_name)
    button.setIcon(svg_icon(icon_name, icon_color, 14))
    button.setIconSize(QSize(14, 14))
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.TabFocus)
    button.setAccessibleName(text)
    button.setFont(theme.make_font(12, QFont.DemiBold))
    return button


class InlineMessageEdit(QTextEdit):
    commitRequested = pyqtSignal()
    cancelRequested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("inlineEditor")
        self.setAcceptRichText(False)
        self.setTabChangesFocus(True)
        self.setMinimumHeight(84)
        self.setMaximumHeight(210)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.document().documentLayout().documentSizeChanged.connect(self._adjust_height)

    def set_message_text(self, text: str) -> None:
        self.setPlainText(text)
        self.moveCursor(QTextCursor.End)
        self._adjust_height()
        QTimer.singleShot(0, self._adjust_height)

    def _adjust_height(self, *args) -> None:
        height = int(self.document().size().height()) + 26
        self.setFixedHeight(max(84, min(210, height)))

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and event.modifiers() & Qt.ControlModifier:
            self.commitRequested.emit()
            event.accept()
            return
        if event.key() == Qt.Key_Escape:
            self.cancelRequested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class MessageCard(QFrame):
    """Сообщение с векторным аватаром, действиями и встроенным редактором."""

    copied = pyqtSignal(str)
    editRequested = pyqtSignal(str)
    saveEditRequested = pyqtSignal(str, str)
    branchRequested = pyqtSignal(str)
    deleteRequested = pyqtSignal(str)
    selectionRequested = pyqtSignal(str)
    relationshipRequested = pyqtSignal(str)
    collapseRequested = pyqtSignal(str)

    def __init__(
        self,
        message,
        *,
        collapsible: bool = False,
        selected: bool = False,
        relationship_available: bool = False,
        effect_summaries: Iterable[tuple[str, int, str]] = (),
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.message = message
        self.message_id = message.id
        self.collapsible = collapsible
        self._selected = selected
        self._relationship_available = relationship_available
        self.effect_summaries = tuple(effect_summaries)
        self._editing = False
        self._hovered = False
        self._press_pos: Optional[QPoint] = None
        self._press_obj: Optional[QWidget] = None
        self.author_color = message.author.get("color", theme.PINE)
        self.setObjectName(f"messageCard_{message.id}")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setMouseTracking(True)

        self._build_ui()
        self._install_click_watch()

    def _build_ui(self) -> None:
        author = self.message.author
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(22, 15, 13, 10)
        self.root_layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(10)
        header.setContentsMargins(0, 0, 0, 0)
        self.avatar = Avatar(author.get("color", theme.MUTED), author.get("glyph", "spark"), 40)
        header.addWidget(self.avatar, 0, Qt.AlignTop)

        name_column = QVBoxLayout()
        name_column.setSpacing(0)
        name_column.setContentsMargins(0, 1, 0, 0)
        self.name_label = QLabel(author.get("name") or tr("Unnamed"))
        self.name_label.setFont(theme.make_font(15, QFont.DemiBold))
        self.name_label.setStyleSheet(f"color: {theme.INK}; background: transparent;")
        self.role_label = QLabel(author.get("role") or tr("Participant"))
        self.role_label.setFont(theme.make_font(12))
        self.role_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
        name_column.addWidget(self.name_label)
        name_column.addWidget(self.role_label)
        header.addLayout(name_column)
        header.addStretch(1)

        self.time_label = QLabel()
        from .utils import format_message_time

        self.time_label.setText(format_message_time(self.message.created_at))
        self.time_label.setFont(theme.make_font(11))
        self.time_label.setStyleSheet(f"color: {theme.MUTED_LIGHT}; background: transparent;")
        self.time_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        right_column = QVBoxLayout()
        right_column.setSpacing(2)
        right_column.setContentsMargins(0, 1, 0, 0)
        right_column.addWidget(self.time_label, 0, Qt.AlignRight)
        self.effect_label = QLabel("", self)
        self.effect_label.setObjectName("messageEffectBadge")
        self.effect_label.setFont(theme.make_font(11, QFont.DemiBold))
        self.effect_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.effect_label.setTextFormat(Qt.RichText)
        self.effect_label.setStyleSheet(
            f"color: {theme.DANGER}; background: transparent;"
        )
        self.effect_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        if self.effect_summaries:
            plain = " · ".join(
                f"{name} +{amount}" for name, amount, _color in self.effect_summaries
            )
            colored_parts = []
            for name, amount, color in self.effect_summaries:
                readable = theme.mix(color, theme.INK, 0.25)
                colored_parts.append(
                    f'<span style="color:{readable};">'
                    f"{html.escape(name)} +{amount}</span>"
                )
            self.effect_label.setText(" · ".join(colored_parts))
            description = tr("Relationship changes: {effects}", effects=plain)
            self.effect_label.setToolTip(description)
            self.effect_label.setAccessibleName(description)
        right_column.addWidget(self.effect_label, 0, Qt.AlignRight)
        self.effect_label.setVisible(bool(self.effect_summaries))
        header.addLayout(right_column)
        self.root_layout.addLayout(header)

        self.text_label = QLabel(self.message.text)
        self.text_label.setObjectName("messageText")
        self.text_label.setTextFormat(Qt.PlainText)
        self.text_label.setWordWrap(True)
        self.text_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )
        self.text_label.setFont(theme.make_font(15))
        self.text_label.setStyleSheet(f"color: {theme.INK}; background: transparent;")
        self.text_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.text_label.setMinimumWidth(0)
        self.text_label.setCursor(Qt.IBeamCursor)
        self.root_layout.addWidget(self.text_label)

        self.editor = InlineMessageEdit(self)
        self.editor.hide()
        self.editor.commitRequested.connect(self._commit_edit)
        self.editor.cancelRequested.connect(self._cancel_edit)
        self.root_layout.addWidget(self.editor)

        self.error_label = QLabel("")
        self.error_label.setObjectName("editError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        self.root_layout.addWidget(self.error_label)

        footer = QHBoxLayout()
        footer.setSpacing(2)
        footer.setContentsMargins(0, 0, 0, 0)
        self.collapse_hint = QLabel(
            tr("Click the message to hide its branches"), self
        )
        self.collapse_hint.setObjectName("collapsedHint")
        self.collapse_hint.setFont(theme.make_font(11))
        footer.addWidget(self.collapse_hint)
        self.collapse_hint.setVisible(self.collapsible)
        footer.addStretch(1)

        self.normal_actions = QWidget(self)
        self.normal_actions.setAttribute(Qt.WA_TranslucentBackground, True)
        normal_layout = QHBoxLayout(self.normal_actions)
        normal_layout.setContentsMargins(0, 0, 0, 0)
        normal_layout.setSpacing(1)
        self.copy_button = _card_action(tr("Copy"), "copy", theme.INK_SOFT, parent=self.normal_actions)
        self.copy_button.setObjectName("cardAction")
        self.edit_button = _card_action(tr("Edit"), "edit", theme.INK_SOFT, parent=self.normal_actions)
        self.relationship_button = QPushButton(self.normal_actions)
        self.relationship_button.setObjectName("relationButton")
        self.relationship_button.setIcon(svg_icon("heart", theme.DANGER, 15))
        self.relationship_button.setIconSize(QSize(15, 15))
        self.relationship_button.setFixedSize(30, 28)
        self.relationship_button.setCursor(Qt.PointingHandCursor)
        self.relationship_button.setToolTip(tr("Relationships"))
        self.relationship_button.setAccessibleName(tr("Relationships"))
        self.relationship_button.setVisible(False)
        self.delete_button = _card_action(
            tr("Delete"),
            "trash",
            theme.DANGER,
            object_name="cardActionDanger",
            parent=self.normal_actions,
        )
        self.branch_button = _card_action(
            tr("Branch"), "branch", theme.PINE, object_name="cardActionAccent", parent=self.normal_actions
        )
        self.copy_button.clicked.connect(self._copy_text)
        self.edit_button.clicked.connect(self._begin_edit)
        self.relationship_button.clicked.connect(
            lambda: self.relationshipRequested.emit(self.message_id)
        )
        self.delete_button.clicked.connect(self._request_delete)
        self.branch_button.clicked.connect(lambda: self.branchRequested.emit(self.message_id))
        normal_layout.addWidget(self.copy_button)
        normal_layout.addWidget(self.edit_button)
        normal_layout.addWidget(self.relationship_button)
        normal_layout.addWidget(self.delete_button)
        normal_layout.addWidget(self.branch_button)
        footer.addWidget(self.normal_actions)

        self.edit_actions = QWidget(self)
        self.edit_actions.setAttribute(Qt.WA_TranslucentBackground, True)
        edit_layout = QHBoxLayout(self.edit_actions)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        edit_layout.setSpacing(6)
        self.inline_hint = QLabel(tr("Ctrl+Enter — save · Esc — cancel"))
        self.inline_hint.setObjectName("inlineHint")
        self.inline_hint.setFont(theme.make_font(11))
        self.save_edit_button = QPushButton(tr("Save"), self.edit_actions)
        self.save_edit_button.setObjectName("saveEditButton")
        self.save_edit_button.setCursor(Qt.PointingHandCursor)
        self.save_edit_button.clicked.connect(self._commit_edit)
        self.cancel_edit_button = QPushButton(tr("Cancel"), self.edit_actions)
        self.cancel_edit_button.setObjectName("cancelEditButton")
        self.cancel_edit_button.setCursor(Qt.PointingHandCursor)
        self.cancel_edit_button.clicked.connect(self._cancel_edit)
        edit_layout.addWidget(self.inline_hint)
        edit_layout.addWidget(self.cancel_edit_button)
        edit_layout.addWidget(self.save_edit_button)
        self.edit_actions.hide()
        footer.addWidget(self.edit_actions)
        self.root_layout.addLayout(footer)

        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.timeout.connect(self._reset_copy_button)
        self.relationship_button.setVisible(
            self._selected and self._relationship_available
        )

    def _install_click_watch(self) -> None:
        for widget in (
            self,
            self.avatar,
            self.name_label,
            self.role_label,
            self.time_label,
            self.text_label,
            self.collapse_hint,
        ):
            widget.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if self._editing:
            return super().eventFilter(watched, event)
        event_type = event.type()
        if event_type == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            self._press_pos = event.pos()
            self._press_obj = watched
        elif event_type == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            if self._press_pos is not None and watched is self._press_obj:
                if (event.pos() - self._press_pos).manhattanLength() <= 5:
                    QTimer.singleShot(0, self._handle_card_click)
            self._press_pos = None
            self._press_obj = None
        return super().eventFilter(watched, event)

    def _handle_card_click(self) -> None:
        if self._editing:
            return
        if self.text_label.selectedText():
            return
        self.selectionRequested.emit(self.message_id)
        if self.collapsible:
            self.collapseRequested.emit(self.message_id)

    def set_selected(self, selected: bool) -> None:
        self._selected = bool(selected)
        self.relationship_button.setVisible(
            self._selected and self._relationship_available
        )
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
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)

        # Мягкая тень без растровых эффектов
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(rect.translated(0, 2.0), 16, 16)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(31, 43, 38, 14))
        painter.drawPath(shadow_path)

        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0.0, QColor(theme.CARD))
        gradient.setColorAt(1.0, QColor(theme.SURFACE))
        painter.fillPath(path, QBrush(gradient))

        painter.save()
        painter.setClipPath(path)
        painter.fillRect(QRectF(rect.left(), rect.top(), 4.0, rect.height()), QColor(self.author_color))
        painter.restore()

        border = QColor(self.author_color)
        if self._selected:
            border.setAlpha(190)
        elif self.collapsible:
            border.setAlpha(120 if self._hovered else 55)
        else:
            border.setAlpha(34)
        painter.setPen(QPen(border, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()

    def _copy_text(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.message.text)
        self.copy_button.setText(tr("Copied"))
        self.copy_button.setIcon(svg_icon("check", theme.SUCCESS, 14))
        self.copy_button.setIconSize(QSize(14, 14))
        self.copy_button.setToolTip(tr("Message text copied to the clipboard"))
        self._copy_timer.start(1700)
        self.copied.emit(self.message_id)

    def _request_delete(self) -> None:
        self.deleteRequested.emit(self.message_id)

    def _reset_copy_button(self) -> None:
        self.copy_button.setText(tr("Copy"))
        self.copy_button.setIcon(svg_icon("copy", theme.INK_SOFT, 14))
        self.copy_button.setIconSize(QSize(14, 14))
        self.copy_button.setToolTip("")

    def _begin_edit(self) -> None:
        if self._editing:
            return
        self._editing = True
        self._press_pos = None
        self.text_label.hide()
        self.error_label.hide()
        self.collapse_hint.hide()
        self.normal_actions.hide()
        self.edit_actions.show()
        self.editor.set_message_text(self.message.text)
        self.editor.show()
        self.editor.setFocus(Qt.OtherFocusReason)
        self.editRequested.emit(self.message_id)

    def _cancel_edit(self) -> None:
        if not self._editing:
            return
        self._editing = False
        self.error_label.hide()
        self.editor.hide()
        self.text_label.show()
        self.edit_actions.hide()
        self.normal_actions.show()
        self.collapse_hint.setVisible(self.collapsible)

    def _commit_edit(self) -> None:
        if not self._editing:
            return
        text = self.editor.toPlainText().strip()
        if not text:
            self.error_label.setText(tr("Message text cannot be empty."))
            self.error_label.show()
            self.editor.setFocus(Qt.OtherFocusReason)
            return
        if text == self.message.text:
            self._cancel_edit()
            return
        self.saveEditRequested.emit(self.message_id, text)


# --------------------------------------------------------------------------- кнопки веток
def _chip_width(text: str, font: QFont) -> int:
    max_text = 250
    elided = QFontMetrics(font).elidedText(text, Qt.ElideRight, max_text)
    return max(104, QFontMetrics(font).horizontalAdvance(elided) + 52)


class BranchBar(QWidget):
    """Ряд кнопок-веток под сообщением-развилкой.

    Кнопок ровно столько, сколько веток создано после этого сообщения.
    Раскрытая ветка подсвечена заливкой своего цвета и сворачивается
    повторным нажатием; остальные — светлым оттенком. При нехватке ширины
    кнопки переносятся на следующую строку.
    """

    branchClicked = pyqtSignal(str)

    CAPTION_HEIGHT = 22
    CAPTION_GAP = 8
    CHIP_HEIGHT = 34
    H_SPACE = 8
    V_SPACE = 8
    LEFT_PAD = 26

    def __init__(
        self,
        anchor_message_id: str,
        branches: Iterable,
        active_child_id: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.anchor_id = anchor_message_id
        self.branches = list(branches)
        self.active_child_id = active_child_id
        self.chips: list[QPushButton] = []
        self._chip_widths: list[int] = []
        self.setObjectName("branchBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        policy = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self._build_chips()
        self.setFixedHeight(max(1, self.heightForWidth(620)))

    def _build_chips(self) -> None:
        font = theme.make_font(13, QFont.DemiBold)
        for branch in self.branches:
            active = branch.id == self.active_child_id
            fg = theme.contrast_color(branch.color) if active else theme.INK
            text = QFontMetrics(font).elidedText(branch.name, Qt.ElideRight, 250)
            button = QPushButton(text, self)
            button.setObjectName("branchChip")
            button.setProperty("branchId", branch.id)
            button.setFont(font)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.TabFocus)
            button.setToolTip(
                tr(
                    "The “{name}” branch is open. Click the button to hide it.",
                    name=branch.name,
                )
                if active
                else tr("Open the “{name}” branch", name=branch.name)
            )
            button.setAccessibleName(
                tr("Branch {name}", name=branch.name) + (tr(", open") if active else "")
            )
            button.setIcon(
                svg_icon("chevron-up" if active else "chevron-down", fg, 14)
            )
            button.setIconSize(QSize(14, 14))
            if active:
                hover = theme.shade(branch.color, 0.12)
                button.setStyleSheet(
                    f"""
                    QPushButton {{
                        background-color: {branch.color};
                        color: {fg};
                        border: 1px solid {branch.color};
                        border-radius: 17px;
                        padding: 0px 13px;
                        font-weight: 600;
                    }}
                    QPushButton:hover {{
                        background-color: {hover};
                        border-color: {hover};
                    }}
                    QPushButton:focus {{
                        border: 2px solid {theme.GOLD};
                    }}
                    """
                )
            else:
                hover = theme.tint(branch.color, 0.80)
                border = theme.mix(branch.color, theme.SURFACE, 0.42)
                button.setStyleSheet(
                    f"""
                    QPushButton {{
                        background-color: {theme.tint(branch.color, 0.90)};
                        color: {theme.INK};
                        border: 1px solid {border};
                        border-radius: 17px;
                        padding: 0px 13px;
                        font-weight: 600;
                    }}
                    QPushButton:hover {{
                        background-color: {hover};
                        border-color: {branch.color};
                    }}
                    QPushButton:focus {{
                        border: 2px solid {branch.color};
                    }}
                    """
                )
            width = _chip_width(branch.name, font)
            button.setFixedSize(width, self.CHIP_HEIGHT)
            button.clicked.connect(
                lambda checked=False, branch_id=branch.id: self.branchClicked.emit(branch_id)
            )
            self.chips.append(button)
            self._chip_widths.append(width)

    def _row_count(self, width: int) -> int:
        if not self._chip_widths:
            return 0
        available = max(120, width - self.LEFT_PAD - 4)
        rows = 1
        used = 0
        for index, chip_width in enumerate(self._chip_widths):
            needed = chip_width if used == 0 else used + self.H_SPACE + chip_width
            if needed > available and used > 0:
                rows += 1
                used = chip_width
            else:
                used = needed
        return rows

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        rows = self._row_count(width)
        if rows == 0:
            return 0
        return (
            self.CAPTION_HEIGHT
            + self.CAPTION_GAP
            + rows * self.CHIP_HEIGHT
            + (rows - 1) * self.V_SPACE
        )

    def sizeHint(self) -> QSize:  # noqa: N802
        width = 620
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        max_chip = max(self._chip_widths) if self._chip_widths else 100
        return QSize(self.LEFT_PAD + max_chip + 4, self.heightForWidth(self.LEFT_PAD + max_chip + 4))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._reflow()

    def _reflow(self) -> None:
        width = max(160, self.width())
        available = max(120, width - self.LEFT_PAD - 4)
        x = self.LEFT_PAD
        y = self.CAPTION_HEIGHT + self.CAPTION_GAP
        used = 0
        for button, chip_width in zip(self.chips, self._chip_widths):
            needed = chip_width if used == 0 else used + self.H_SPACE + chip_width
            if needed > available and used > 0:
                x = self.LEFT_PAD
                y += self.CHIP_HEIGHT + self.V_SPACE
                used = 0
            button.setGeometry(QRect(x, y, chip_width, self.CHIP_HEIGHT))
            x += chip_width + self.H_SPACE
            used += chip_width + (self.H_SPACE if used > 0 else 0)
        target = self.heightForWidth(width)
        if self.minimumHeight() != target or self.maximumHeight() != target:
            self.setFixedHeight(max(1, target))

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        # Тонкая ветвь-проводник слева, визуально связывающая сообщение с продолжениями.
        guide_color = QColor(theme.INK)
        guide_color.setAlpha(26)
        pen = QPen(guide_color, 1.0)
        painter.setPen(pen)
        painter.drawLine(12, 0, 12, max(0, self.height() - 1))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.mix(theme.PINE, theme.SURFACE, 0.65)))
        painter.drawEllipse(QRectF(8.5, 6.5, 7, 7))
        icon_y = (self.CAPTION_HEIGHT - 14) / 2
        draw_icon(
            painter,
            "branch",
            QRectF(self.LEFT_PAD, icon_y, 14, 14),
            theme.PINE,
            stroke_width=1.8,
        )
        painter.setFont(theme.make_font(10, QFont.Bold, letter_spacing=0.75))
        painter.setPen(QColor(theme.MUTED))
        painter.drawText(
            QRectF(self.LEFT_PAD + 21, 0, self.width() - self.LEFT_PAD - 24, self.CAPTION_HEIGHT),
            int(Qt.AlignLeft | Qt.AlignVCenter),
            tr("CONTINUE IN A BRANCH"),
        )
        painter.end()


# --------------------------------------------------------------------------- выбор персонажа
class CharacterDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(300, 56)

    def paint(self, painter: QPainter, option, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        character = index.data(Qt.UserRole)
        rect = QRectF(option.rect).adjusted(4, 3, -4, -3)
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        if selected or hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(
                QColor(
                    theme.mix(theme.PINE, theme.SURFACE, 0.82)
                    if selected
                    else theme.BG_DEEP
                )
            )
            painter.drawRoundedRect(rect, 9, 9)
        if character is None:
            painter.setFont(theme.make_font(13))
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(rect.adjusted(12, 0, -12, 0), int(Qt.AlignLeft | Qt.AlignVCenter), tr("No characters"))
            painter.restore()
            return
        avatar_size = 34
        avatar_rect = QRectF(
            rect.left() + 10, rect.center().y() - avatar_size / 2, avatar_size, avatar_size
        )
        draw_avatar(painter, avatar_rect, character.color, character.glyph)
        text_left = avatar_rect.right() + 11
        text_width = rect.right() - text_left - (30 if selected else 10)
        painter.setFont(theme.make_font(13, QFont.DemiBold))
        painter.setPen(QColor(theme.INK))
        name_rect = QRectF(text_left, rect.top() + 7, text_width, 20)
        painter.drawText(name_rect, int(Qt.AlignLeft | Qt.AlignVCenter), character.name)
        painter.setFont(theme.make_font(11))
        painter.setPen(QColor(theme.MUTED))
        role_rect = QRectF(text_left, rect.top() + 27, text_width, 18)
        painter.drawText(role_rect, int(Qt.AlignLeft | Qt.AlignVCenter), character.role)
        if selected:
            draw_icon(
                painter,
                "check",
                QRectF(rect.right() - 27, rect.center().y() - 8, 16, 16),
                theme.PINE,
                stroke_width=2.0,
            )
        painter.restore()


class CharacterCombo(QComboBox):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("characterCombo")
        self.setCursor(Qt.PointingHandCursor)
        self.setMaxVisibleItems(7)
        self.setIconSize(QSize(28, 28))
        self.setMinimumWidth(216)
        self.setMaximumWidth(286)
        self.setMinimumHeight(42)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(10)
        self.setItemDelegate(CharacterDelegate(self))
        self.view().setMouseTracking(True)
        self.view().setMinimumWidth(300)
        self._chevron = VectorIcon("chevron-down", theme.MUTED, 16, parent=self)
        self._chevron.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_characters(self, characters: Iterable, selected_id: Optional[str]) -> Optional[str]:
        characters = list(characters)
        self.blockSignals(True)
        self.clear()
        selected_index = -1
        for index, character in enumerate(characters):
            icon = QIcon(avatar_pixmap(character.color, character.glyph, 28))
            self.addItem(icon, character.name, character)
            if character.id == selected_id:
                selected_index = index
        if characters:
            self.setPlaceholderText("")
            if selected_index < 0:
                selected_index = 0
            self.setCurrentIndex(selected_index)
            self.setEnabled(True)
        else:
            self.setPlaceholderText("")
            self.addItem(tr("No characters"))
            self.setCurrentIndex(0)
        self.blockSignals(False)
        self._position_chevron()
        if not characters:
            return None
        selected = self.currentData(Qt.UserRole)
        return selected.id if selected is not None else None

    def current_character_id(self) -> Optional[str]:
        character = self.currentData(Qt.UserRole)
        return character.id if character is not None else None

    def _position_chevron(self) -> None:
        self._chevron.move(self.width() - 25, (self.height() - self._chevron.height()) // 2)
        self._chevron.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._position_chevron()

    def showPopup(self) -> None:  # noqa: N802
        self.view().setMinimumWidth(max(self.width(), 300))
        super().showPopup()

    def wheelEvent(self, event) -> None:  # noqa: N802
        # Колесо мыши не должно случайно менять автора сообщения.
        event.ignore()


# --------------------------------------------------------------------------- уведомление
class Toast(QFrame):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 16, 10)
        layout.setSpacing(8)
        self.icon = VectorIcon("check-circle", theme.GOLD, 18)
        self.label = QLabel("")
        self.label.setObjectName("toastLabel")
        self.label.setFont(theme.make_font(13, QFont.DemiBold))
        layout.addWidget(self.icon, 0, Qt.AlignVCenter)
        layout.addWidget(self.label, 0, Qt.AlignVCenter)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 7)
        shadow.setColor(QColor(0, 0, 0, 70))
        self.setGraphicsEffect(shadow)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(
        self,
        text: str,
        *,
        icon_name: str = "check-circle",
        icon_color: Optional[str] = None,
        duration_ms: int = 2400,
    ) -> None:
        if icon_name == "warning":
            color = icon_color or "#F0A090"
        else:
            color = icon_color or theme.GOLD
        self.icon.set_icon(icon_name, color)
        self.label.setText(text)
        self.adjustSize()
        self.show()
        self.raise_()
        self._timer.start(duration_ms)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.raise_()


__all__ = [
    "Avatar",
    "BranchBar",
    "CharacterCombo",
    "ColorDot",
    "ElidedLabel",
    "FlowLayout",
    "InlineMessageEdit",
    "LogoMark",
    "MessageCard",
    "NumberSpinBox",
    "Toast",
    "VectorIcon",
    "avatar_pixmap",
    "draw_avatar",
    "enable_height_for_width",
    "make_icon_button",
]

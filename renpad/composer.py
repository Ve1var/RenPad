"""Нижняя панель ввода: выбор персонажа, текст, отправка и контекст ветки."""

from __future__ import annotations

from typing import Iterable, Optional

from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .icons import svg_icon
from .i18n import tr
from .widgets import CharacterCombo, ColorDot, ElidedLabel


class ComposerInput(QTextEdit):
    sendRequested = pyqtSignal()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & Qt.ShiftModifier:
                super().keyPressEvent(event)
                return
            self.sendRequested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class ComposerPanel(QFrame):
    sendRequested = pyqtSignal()
    charactersRequested = pyqtSignal()
    authorChanged = pyqtSignal(str)

    MIN_INPUT_HEIGHT = 54
    MAX_INPUT_HEIGHT = 128

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("composerPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build_ui()
        self.input.sendRequested.connect(self.sendRequested.emit)

    def _build_ui(self) -> None:
        panel_layout = QVBoxLayout(self)
        panel_layout.setContentsMargins(32, 12, 32, 18)
        panel_layout.setSpacing(0)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addStretch(1)

        self.card = QFrame(self)
        self.card.setObjectName("composerCard")
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        self.card.setMaximumWidth(900)
        self.card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 9)
        shadow.setColor(QColor(31, 43, 38, 30))
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(18, 12, 14, 12)
        card_layout.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(8)
        caption = QLabel(tr("FROM"))
        caption.setObjectName("composerCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.0))
        top.addWidget(caption, 0, Qt.AlignVCenter)

        self.combo = CharacterCombo(self.card)
        self.combo.setToolTip(tr("Choose which character sends the message"))
        self.combo.currentIndexChanged.connect(self._on_author_changed)
        top.addWidget(self.combo, 0, Qt.AlignVCenter)

        self.empty_author_button = QPushButton(tr("Create character"), self.card)
        self.empty_author_button.setObjectName("emptyAuthorButton")
        self.empty_author_button.setIcon(svg_icon("plus", theme.PINE, 13))
        self.empty_author_button.setIconSize(QSize(13, 13))
        self.empty_author_button.setCursor(Qt.PointingHandCursor)
        self.empty_author_button.setFocusPolicy(Qt.TabFocus)
        self.empty_author_button.clicked.connect(self.charactersRequested.emit)
        self.empty_author_button.hide()
        top.addWidget(self.empty_author_button, 0, Qt.AlignVCenter)
        top.addStretch(1)

        self.context_frame = QFrame(self.card)
        self.context_frame.setObjectName("branchContext")
        self.context_frame.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.context_frame.setMaximumWidth(330)
        context_layout = QHBoxLayout(self.context_frame)
        context_layout.setContentsMargins(10, 5, 11, 5)
        context_layout.setSpacing(7)
        self.context_dot = ColorDot(theme.PINE, 8, parent=self.context_frame)
        self.context_label = ElidedLabel(
            tr("Main branch"),
            color=theme.INK_SOFT,
            font=theme.make_font(12, QFont.DemiBold),
            parent=self.context_frame,
            tooltip=True,
        )
        self.context_label.setObjectName("composerBranchLabel")
        context_layout.addWidget(self.context_dot, 0, Qt.AlignVCenter)
        context_layout.addWidget(self.context_label, 1, Qt.AlignVCenter)
        top.addWidget(self.context_frame, 0, Qt.AlignVCenter)
        card_layout.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setSpacing(11)
        input_column = QVBoxLayout()
        input_column.setSpacing(2)
        self.input = ComposerInput(self.card)
        self.input.setObjectName("messageInput")
        self.input.setAcceptRichText(False)
        self.input.setTabChangesFocus(True)
        self.input.setPlaceholderText(tr("Write a message…"))
        self.input.setFont(theme.make_font(15))
        self.input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.input.setFixedHeight(self.MIN_INPUT_HEIGHT)
        self.input.document().documentLayout().documentSizeChanged.connect(
            self._adjust_input_height
        )
        input_column.addWidget(self.input)
        self.hint = QLabel(tr("Enter — send  ·  Shift+Enter — new line"))
        self.hint.setObjectName("composerHint")
        self.hint.setFont(theme.make_font(11))
        input_column.addWidget(self.hint)
        bottom.addLayout(input_column, 1)

        self.send_button = QPushButton(tr("Send"), self.card)
        self.send_button.setObjectName("sendButton")
        self.send_button.setIcon(svg_icon("send", "#FFFDF8", 18))
        self.send_button.setIconSize(QSize(18, 18))
        self.send_button.setCursor(Qt.PointingHandCursor)
        self.send_button.setMinimumHeight(48)
        self.send_button.setMinimumWidth(138)
        self.send_button.setFocusPolicy(Qt.TabFocus)
        self.send_button.setToolTip(
            tr("Send the message and save it immediately (Enter)")
        )
        self.send_button.clicked.connect(self.sendRequested.emit)
        bottom.addWidget(self.send_button, 0, Qt.AlignBottom)
        card_layout.addLayout(bottom)

        row.addWidget(self.card, 0, Qt.AlignHCenter)
        row.addStretch(1)
        panel_layout.addLayout(row)
        QTimer.singleShot(0, self._update_card_width)

    def _update_card_width(self) -> None:
        available = max(300, self.width() - 64)
        target = min(900, available)
        if self.card.width() != target or self.card.minimumWidth() != target:
            self.card.setFixedWidth(target)
            self.card.layout().activate()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_card_width()

    def _adjust_input_height(self, *args) -> None:
        document_height = int(self.input.document().size().height()) + 17
        height = max(self.MIN_INPUT_HEIGHT, min(self.MAX_INPUT_HEIGHT, document_height))
        if self.input.height() != height:
            self.input.setFixedHeight(height)

    def _on_author_changed(self, index: int) -> None:
        author_id = self.current_author_id()
        if author_id:
            self.authorChanged.emit(author_id)

    def set_context(self, branch, characters: Iterable, selected_author_id: Optional[str]) -> Optional[str]:
        characters = list(characters)
        selected_id = self.combo.set_characters(characters, selected_author_id)
        has_characters = bool(characters)
        self.combo.setEnabled(has_characters)
        self.empty_author_button.setVisible(not has_characters)
        self.send_button.setEnabled(has_characters)
        self.context_frame.setVisible(has_characters)
        if not has_characters:
            self.send_button.setToolTip(
                tr("Create a character first — you will write on their behalf")
            )
        else:
            self.send_button.setToolTip(
                tr("Send the message and save it immediately (Enter)")
            )

        background = theme.tint(branch.color, 0.90)
        border = theme.mix(branch.color, theme.SURFACE, 0.55)
        self.context_frame.setStyleSheet(
            f"""
            QFrame#branchContext {{
                background-color: {background};
                border: 1px solid {border};
                border-radius: 12px;
            }}
            """
        )
        self.context_dot.set_color(branch.color)
        self.context_label.setText(tr("Branch “{name}”", name=branch.name))
        self.context_frame.setToolTip(
            tr("The new message will be added to the “{name}” branch", name=branch.name)
        )
        QTimer.singleShot(0, self._update_context_width)
        return selected_id

    def _update_context_width(self) -> None:
        # Ширина плашки зависит от длины названия, но не разрастается бесконечно.
        hint_width = self.context_label.sizeHint().width() + 40
        self.context_frame.setFixedWidth(max(158, min(330, hint_width)))

    def text(self) -> str:
        return self.input.toPlainText().strip()

    def set_text(self, text: str) -> None:
        self.input.setPlainText(text)
        self._adjust_input_height()

    def clear(self) -> None:
        self.input.clear()
        self.input.setFixedHeight(self.MIN_INPUT_HEIGHT)

    def current_author_id(self) -> Optional[str]:
        return self.combo.current_character_id()

    def focus_input(self) -> None:
        self.input.setFocus(Qt.OtherFocusReason)

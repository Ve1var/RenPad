"""Лента сообщений: карточки, кнопки веток, пустые состояния и скролл."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import (
    QEvent,
    QPoint,
    QPointF,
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
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .icons import draw_icon, svg_icon
from .i18n import tr
from .storage import (
    BRANCH_CHOICE,
    BRANCH_END,
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    ROOT_BRANCH_ID,
    ROUTE_MESSAGES,
)
from .widgets import (
    BranchBar,
    ElidedLabel,
    MessageCard,
    VectorIcon,
    enable_height_for_width,
    make_icon_button,
)


class ChatContent(QWidget):
    """Контейнер ленты с точной высотой по ширине.

    Обычный QVBoxLayout завышает минимальную высоту из-за переноса текста в
    QLabel: в результате под последним сообщением появляется пустое поле.
    Здесь высота считается через heightForWidth, поэтому прокрутка заканчивается
    ровно там, где заканчивается содержимое.
    """

    def __init__(self, chat_view: "ChatView"):
        super().__init__()
        self._chat_view = chat_view
        self.setObjectName("chatContent")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def _accurate_height(self) -> int:
        width = max(320, self.width())
        height = self._chat_view.content_layout.heightForWidth(width)
        if height < 0:
            height = self._chat_view.content_layout.sizeHint().height()
        return max(1, height)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.width(), self._accurate_height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(0, self._accurate_height())


class NumberBadge(QWidget):
    def __init__(self, number: int, color: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.number = number
        self.color = color
        self.setFixedSize(28, 28)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.tint(self.color, 0.84)))
        painter.drawEllipse(QRectF(0.5, 0.5, 27, 27))
        painter.setFont(theme.make_font(12, QFont.Bold))
        painter.setPen(QColor(self.color))
        painter.drawText(self.rect(), int(Qt.AlignCenter), str(self.number))
        painter.end()


class EmptyIllustration(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedSize(90, 90)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.GOLD_SOFT))
        painter.drawEllipse(QRectF(3, 3, 84, 84))
        painter.setBrush(QColor(theme.mix(theme.PINE, theme.SURFACE, 0.86)))
        painter.drawEllipse(QRectF(13, 13, 64, 64))
        draw_icon(
            painter,
            "branch",
            QRectF(27, 27, 38, 38),
            theme.PINE,
            stroke_width=1.65,
        )
        painter.setPen(QPen(QColor(theme.CORAL), 1.5))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(66, 13, 8, 8))
        draw_icon(
            painter,
            "leaf",
            QRectF(9, 62, 19, 19),
            theme.mix(theme.PINE, theme.GOLD, 0.55),
            stroke_width=1.8,
        )
        painter.end()


class StepBlock(QWidget):
    def __init__(self, number: int, title: str, text: str, color: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(NumberBadge(number, color), 0, Qt.AlignVCenter)
        title_label = QLabel(title)
        title_label.setObjectName("emptyStepTitle")
        title_label.setFont(theme.make_font(12, QFont.Bold))
        title_label.setWordWrap(True)
        top.addWidget(title_label, 1, Qt.AlignVCenter)
        layout.addLayout(top)
        text_label = QLabel(text)
        text_label.setObjectName("emptyStepText")
        text_label.setFont(theme.make_font(11))
        text_label.setWordWrap(True)
        text_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(text_label)
        layout.addStretch(1)


class EmptyState(QWidget):
    charactersRequested = pyqtSignal()
    composeRequested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("emptyState")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(38, 28, 38, 30)
        layout.setSpacing(9)
        layout.addWidget(EmptyIllustration(), 0, Qt.AlignHCenter)
        layout.addSpacing(2)
        title = QLabel(tr("Your story starts here"))
        title.setObjectName("emptyStateTitle")
        title.setFont(theme.make_font(29, QFont.Bold, serif=True))
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        layout.addWidget(title)
        subtitle = QLabel(
            tr(
                "Write the first message, create characters, and keep the conversation "
                "going in new branches — each with its own name and color."
            )
        )
        subtitle.setObjectName("emptyStateText")
        subtitle.setFont(theme.make_font(14))
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle, 0, Qt.AlignHCenter)
        layout.addSpacing(10)

        steps = QHBoxLayout()
        steps.setSpacing(22)
        steps.addWidget(
            StepBlock(
                1,
                tr("Choose a voice"),
                tr("Create a character or pick a ready one."),
                theme.PINE,
            ),
            1,
        )
        steps.addWidget(
            StepBlock(
                2,
                tr("Write a message"),
                tr("It is saved as soon as you send it."),
                "#A87427",
            ),
            1,
        )
        steps.addWidget(
            StepBlock(
                3,
                tr("Branch the story"),
                tr("Click “Branch” under any message."),
                "#A95A4B",
            ),
            1,
        )
        layout.addLayout(steps)
        layout.addSpacing(10)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addStretch(1)
        self.characters_button = QPushButton(tr("Create character"))
        self.characters_button.setObjectName("primaryButton")
        self.characters_button.setIcon(svg_icon("users", "#FFFDF8", 17))
        self.characters_button.setIconSize(QSize(17, 17))
        self.characters_button.setCursor(Qt.PointingHandCursor)
        self.characters_button.setMinimumHeight(42)
        self.characters_button.clicked.connect(self.charactersRequested.emit)
        self.compose_button = QPushButton(tr("Write a message"))
        self.compose_button.setObjectName("secondaryButton")
        self.compose_button.setIcon(svg_icon("message", theme.INK_SOFT, 17))
        self.compose_button.setIconSize(QSize(17, 17))
        self.compose_button.setCursor(Qt.PointingHandCursor)
        self.compose_button.setMinimumHeight(42)
        self.compose_button.clicked.connect(self.composeRequested.emit)
        actions.addWidget(self.characters_button)
        actions.addWidget(self.compose_button)
        actions.addStretch(1)
        layout.addLayout(actions)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -3)
        path = QPainterPath()
        path.addRoundedRect(rect, 22, 22)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(31, 43, 38, 14))
        painter.drawPath(path.translated(0, 2))
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0.0, QColor(theme.SURFACE))
        gradient.setColorAt(1.0, QColor(theme.mix(theme.SURFACE, theme.BG, 0.35)))
        painter.fillPath(path, QBrush(gradient))
        painter.setPen(QPen(QColor(theme.LINE), 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()


class LeafBadge(QWidget):
    def __init__(self, color: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.color = color
        self.setFixedSize(42, 42)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.tint(self.color, 0.82)))
        painter.drawEllipse(QRectF(0.5, 0.5, 41, 41))
        draw_icon(
            painter,
            "leaf",
            QRectF(11, 11, 20, 20),
            theme.mix(self.color, theme.INK, 0.25),
            stroke_width=1.8,
        )
        painter.end()


class EmptyBranchHint(QWidget):
    def __init__(self, branch, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.branch = branch
        self.setObjectName("emptyBranchHint")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(12)

        layout.addWidget(LeafBadge(branch.color, self), 0, Qt.AlignVCenter)

        text_column = QVBoxLayout()
        text_column.setSpacing(2)
        title = ElidedLabel(
            tr("The “{name}” branch is empty for now", name=branch.name),
            color=theme.INK,
            font=theme.make_font(15, QFont.DemiBold),
            parent=self,
        )
        title.setObjectName("emptyBranchTitleWidget")
        title.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.title_label = title
        body = QLabel(tr("Write the first message in the field below — it will start this branch."))
        body.setObjectName("emptyBranchText")
        body.setFont(theme.make_font(12))
        body.setWordWrap(True)
        text_column.addWidget(title)
        text_column.addWidget(body)
        layout.addLayout(text_column, 1)

        arrow = VectorIcon("arrow-down", theme.mix(branch.color, theme.INK, 0.25), 18)
        layout.addWidget(arrow, 0, Qt.AlignVCenter)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.fillPath(path, QColor(theme.tint(self.branch.color, 0.93)))
        pen = QPen(QColor(theme.mix(self.branch.color, "#FFFFFF", 0.38)), 1.2, Qt.DashLine)
        pen.setDashPattern([4.0, 3.0])
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()


class BranchExitHint(QWidget):
    """Non-editable note explaining where the current branch leads."""

    def __init__(self, branch, parent_branch, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.branch = branch
        self.parent_branch = parent_branch
        self.setObjectName("branchExitHint")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 11, 18, 11)
        layout.setSpacing(12)
        layout.addWidget(
            VectorIcon("branch", theme.mix(branch.color, theme.INK, 0.25), 18),
            0,
            Qt.AlignVCenter,
        )

        text_column = QVBoxLayout()
        text_column.setSpacing(1)
        heading = QLabel(
            tr("OPTIONAL SCENE") if branch.kind == BRANCH_OPTIONAL else tr("STORY BRANCH")
        )
        heading.setObjectName("branchExitEyebrow")
        text_column.addWidget(heading)
        if branch.ending == BRANCH_END:
            text = tr("The story ends here.")
        elif branch.ending == BRANCH_CHOICE:
            text = tr(
                "The story returns to the choice in “{name}”.",
                name=parent_branch.name,
            )
        elif branch.ending == BRANCH_JOIN:
            text = tr(
                "The story continues in “{name}” after the choice.",
                name=parent_branch.name,
            )
        else:  # pragma: no cover - rejected by the storage layer
            text = ""
        body = QLabel(text)
        body.setObjectName("branchExitText")
        body.setWordWrap(True)
        text_column.addWidget(body)
        layout.addLayout(text_column, 1)
        self.setAccessibleName(f"{heading.text()}. {text}")

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.fillPath(path, QColor(theme.tint(self.branch.color, 0.94)))
        painter.setPen(QPen(QColor(theme.mix(self.branch.color, "#FFFFFF", 0.5)), 1.1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()


class RouteFrame(QFrame):
    """A coloured frame around one continuous piece of a branch."""

    def __init__(self, branch, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.branch = branch
        self.setObjectName("routeFrame")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.NoFrame)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setAccessibleName(branch.name)
        self.body_layout = QVBoxLayout(self)
        self.body_layout.setContentsMargins(12, 10, 12, 12)
        self.body_layout.setSpacing(8)

        background = theme.tint(branch.color, 0.94)
        foreground = theme.readable_on(branch.color, background)
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
        header.setSpacing(7)
        header.addWidget(
            VectorIcon("branch", foreground, 14),
            0,
            Qt.AlignVCenter,
        )
        self.title_label = QLabel(branch.name)
        self.title_label.setObjectName("routeFrameTitle")
        self.title_label.setFont(theme.make_font(10, QFont.Bold, letter_spacing=0.7))
        self.title_label.setStyleSheet(
            f"color: {foreground}; background: transparent;"
        )
        self.title_label.setWordWrap(True)
        header.addWidget(self.title_label)
        header.addStretch(1)
        self.body_layout.addLayout(header)
        enable_height_for_width(self)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        painter.fillPath(path, QColor(theme.tint(self.branch.color, 0.94)))
        border = QColor(theme.mix(self.branch.color, theme.INK, 0.08))
        painter.setPen(QPen(border, 1.8))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()


class MessageCommandCard(QFrame):
    """Visual command placed after its message in the feed."""

    removeRequested = pyqtSignal()

    def __init__(self, message, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.message_id = message.id
        self.setObjectName("messageCommandCard")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.NoFrame)
        self.setMinimumHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 5, 7, 5)
        layout.setSpacing(8)
        layout.addWidget(VectorIcon("user", theme.DANGER, 16), 0, Qt.AlignVCenter)
        self.label = QLabel(tr("Player name input"))
        self.label.setObjectName("messageCommandLabel")
        self.label.setFont(theme.make_font(12, QFont.DemiBold))
        self.label.setStyleSheet(
            f"color: {theme.DANGER}; background: transparent;"
        )
        layout.addWidget(self.label, 1, Qt.AlignVCenter)
        self.remove_button = make_icon_button(
            "x",
            theme.DANGER,
            tooltip=tr("Remove command"),
            accessible_name=tr("Remove command"),
            object_name="messageCommandRemove",
            size=26,
            icon_size=13,
            parent=self,
        )
        self.remove_button.clicked.connect(self.removeRequested.emit)
        layout.addWidget(self.remove_button, 0, Qt.AlignVCenter)
        self.setAccessibleName(
            tr("Command: {command}", command=tr("Player name input"))
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.4, 1.4, -1.4, -2.4)
        path = QPainterPath()
        radius = max(8.0, rect.height() / 2.0)
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QColor(theme.DANGER_SOFT))
        border = QColor(theme.DANGER)
        border.setAlpha(135)
        painter.setPen(QPen(border, 1.4))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.end()


class ChatView(QWidget):
    branchChipRequested = pyqtSignal(str)
    collapseRequested = pyqtSignal(str)
    branchRequested = pyqtSignal(str)
    saveEditRequested = pyqtSignal(str, str)
    deleteRequested = pyqtSignal(str)
    selectionRequested = pyqtSignal(str)
    relationshipRequested = pyqtSignal(str)
    commandMenuRequested = pyqtSignal(str, QPoint)
    playerNamePromptToggled = pyqtSignal(str, bool)
    copied = pyqtSignal(str)
    charactersRequested = pyqtSignal()
    composeRequested = pyqtSignal()

    CONTENT_MAX_WIDTH = 900
    H_MARGIN_MIN = 30
    V_MARGIN = 26

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("chatCanvas")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.cards: dict[str, MessageCard] = {}
        self.bars: dict[str, BranchBar] = {}
        self.route_frames: list[RouteFrame] = []
        self.command_cards: dict[str, MessageCommandCard] = {}
        self.command_add_buttons: dict[str, QPushButton] = {}
        self._command_insert_rows: dict[str, QWidget] = {}
        self.exit_hints: list[BranchExitHint] = []
        self.visible_ids: list[str] = []
        self.empty_state: Optional[EmptyState] = None
        self.empty_branch_hint: Optional[EmptyBranchHint] = None
        self.exit_hint: Optional[BranchExitHint] = None
        self._pending_scroll: Optional[tuple[str, int, Optional[str]]] = None
        self._build_ui()

    def _build_ui(self) -> None:
        base = QVBoxLayout(self)
        base.setContentsMargins(0, 0, 0, 0)
        base.setSpacing(0)

        self.scroll = QScrollArea(self)
        self.scroll.setObjectName("chatScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet(
            "QScrollArea#chatScroll { background: transparent; border: none; }"
        )

        self.content = ChatContent(self)
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(
            self.H_MARGIN_MIN, self.V_MARGIN, self.H_MARGIN_MIN, self.V_MARGIN
        )
        self.content_layout.setSpacing(10)
        self.content_layout.setSizeConstraint(QLayout.SetNoConstraint)
        self.scroll.setWidget(self.content)
        base.addWidget(self.scroll)
        self.scroll.viewport().installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.scroll.viewport() and event.type() == QEvent.Resize:
            QTimer.singleShot(0, self._update_content_margins)
        return super().eventFilter(watched, event)

    def _update_content_margins(self) -> None:
        viewport_width = self.scroll.viewport().width()
        side = max(self.H_MARGIN_MIN, (viewport_width - self.CONTENT_MAX_WIDTH) // 2)
        margins = self.content_layout.contentsMargins()
        if margins.left() != side or margins.right() != side:
            self.content_layout.setContentsMargins(side, self.V_MARGIN, side, self.V_MARGIN)
            self.content.updateGeometry()

    def _clear(self) -> None:
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.cards.clear()
        self.bars.clear()
        self.route_frames.clear()
        self.command_cards.clear()
        self.command_add_buttons.clear()
        self._command_insert_rows.clear()
        self.exit_hints.clear()
        self.visible_ids.clear()
        self.empty_state = None
        self.empty_branch_hint = None
        self.exit_hint = None

    def render(
        self,
        store,
        current_branch_id: str,
        *,
        scroll: str = "bottom",
        anchor_id: Optional[str] = None,
        selected_message_id: Optional[str] = None,
        relationship_available: bool = False,
        open_branch_ids: Optional[set[str]] = None,
    ) -> None:
        old_value = self.scroll.verticalScrollBar().value()
        self._clear()
        blocks, active_children = store.visible_route(
            current_branch_id, open_branch_ids
        )
        route_has_messages = any(
            block.kind == ROUTE_MESSAGES and block.messages for block in blocks
        )

        if not route_has_messages:
            state = EmptyState()
            state.charactersRequested.connect(self.charactersRequested.emit)
            state.composeRequested.connect(self.composeRequested.emit)
            self.empty_state = state
            self.content_layout.addWidget(state)

        for block in blocks:
            if block.kind == ROUTE_MESSAGES:
                if not block.messages:
                    continue
                frame = RouteFrame(block.branch)
                self.route_frames.append(frame)
                self.content_layout.addWidget(frame)
                for message in block.messages:
                    self._add_message_to_frame(
                        frame,
                        message,
                        store,
                        active_children,
                        selected_message_id,
                        relationship_available,
                    )
                continue

            if (
                block.branch.id != ROOT_BRANCH_ID
                and store.message_count(block.branch.id) == 0
            ):
                hint = EmptyBranchHint(block.branch)
                self.empty_branch_hint = hint
                self.content_layout.addWidget(hint)
            exit_hint = BranchExitHint(block.branch, block.parent_branch)
            self.exit_hint = exit_hint
            self.exit_hints.append(exit_hint)
            self.content_layout.addWidget(exit_hint)

        self.content_layout.addStretch(1)
        self.content.updateGeometry()
        self._update_content_margins()
        self._pending_scroll = (scroll, old_value, anchor_id)
        QTimer.singleShot(0, self._apply_scroll)
        QTimer.singleShot(40, self._apply_scroll)

    def _add_message_to_frame(
        self,
        frame: RouteFrame,
        message,
        store,
        active_children: dict[str, str],
        selected_message_id: Optional[str],
        relationship_available: bool,
    ) -> None:
        self.visible_ids.append(message.id)
        children = store.branches_at(message.id)
        open_child = active_children.get(message.id)
        effect_summaries = []
        for effect in message.effects:
            character = store.find_character(effect["character_id"])
            if character is not None:
                effect_summaries.append(
                    (character.name, effect["amount"], character.color)
                )
        card = MessageCard(
            message,
            collapsible=open_child is not None,
            selected=message.id == selected_message_id,
            relationship_available=relationship_available,
            effect_summaries=effect_summaries,
        )
        card.collapseRequested.connect(self.collapseRequested.emit)
        card.branchRequested.connect(self.branchRequested.emit)
        card.saveEditRequested.connect(self.saveEditRequested.emit)
        card.deleteRequested.connect(self.deleteRequested.emit)
        card.selectionRequested.connect(self.selectionRequested.emit)
        card.relationshipRequested.connect(self.relationshipRequested.emit)
        card.copied.connect(self.copied.emit)
        frame.body_layout.addWidget(card)
        self.cards[message.id] = card

        if message.prompt_player_name:
            command = MessageCommandCard(message, frame)
            command.removeRequested.connect(
                lambda message_id=message.id: self.playerNamePromptToggled.emit(
                    message_id, False
                )
            )
            frame.body_layout.addWidget(command)
            self.command_cards[message.id] = command

        self._add_command_insert_row(frame, message, selected_message_id)

        if children:
            bar = BranchBar(message.id, children, open_child)
            bar.branchClicked.connect(self.branchChipRequested.emit)
            frame.body_layout.addWidget(bar)
            self.bars[message.id] = bar

    def _add_command_insert_row(
        self,
        frame: RouteFrame,
        message,
        selected_message_id: Optional[str],
    ) -> None:
        row_widget = QWidget(frame)
        row_widget.setAttribute(Qt.WA_TranslucentBackground, True)
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(22, 0, 0, 0)
        row.setSpacing(0)
        button = make_icon_button(
            "plus",
            theme.INK_SOFT,
            tooltip=tr("Add a command after this message"),
            accessible_name=tr("Add a command after this message"),
            object_name="messageCommandAdd",
            size=28,
            icon_size=15,
            parent=row_widget,
        )
        button.clicked.connect(
            lambda _checked=False, message_id=message.id, anchor=button: self.commandMenuRequested.emit(
                message_id, anchor.mapToGlobal(QPoint(0, anchor.height()))
            )
        )
        row.addWidget(button, 0, Qt.AlignLeft | Qt.AlignVCenter)
        row.addStretch(1)
        row_widget.setVisible(message.id == selected_message_id)
        frame.body_layout.addWidget(row_widget)
        self.command_add_buttons[message.id] = button
        self._command_insert_rows[message.id] = row_widget

    def set_selected_message(self, selected_message_id: Optional[str]) -> None:
        for message_id, card in self.cards.items():
            card.set_selected(message_id == selected_message_id)
        for message_id, row in self._command_insert_rows.items():
            row.setVisible(message_id == selected_message_id)
        self.content_layout.invalidate()
        self.content.updateGeometry()

    def _apply_scroll(self) -> None:
        if self._pending_scroll is None:
            return
        mode, old_value, anchor_id = self._pending_scroll
        bar = self.scroll.verticalScrollBar()
        if mode == "top":
            bar.setValue(0)
        elif mode == "bottom":
            bar.setValue(bar.maximum())
        elif mode == "anchor" and anchor_id in self.cards:
            card = self.cards[anchor_id]
            self.content_layout.activate()
            top = card.mapTo(self.content, QPoint(0, 0)).y()
            bar.setValue(max(0, min(bar.maximum(), top - 18)))
        else:
            bar.setValue(min(old_value, bar.maximum()))

    def scroll_to_bottom(self) -> None:
        self._pending_scroll = ("bottom", 0, None)
        QTimer.singleShot(0, self._apply_scroll)

    def scroll_to_message(self, message_id: str) -> bool:
        """Scroll to an already rendered message without rebuilding the feed."""
        if message_id not in self.cards:
            return False
        self._pending_scroll = ("anchor", 0, message_id)
        self._apply_scroll()
        QTimer.singleShot(0, self._apply_scroll)
        QTimer.singleShot(35, self._apply_scroll)
        return True

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(theme.BG))

        width, height = self.width(), self.height()
        # Мягкие цветовые пятна на бумажном фоне — тоже векторная графика.
        top_halo = QRadialGradient(QPointF(width - 50, 10), 320)
        top_halo.setColorAt(0.0, QColor(226, 191, 118, 30))
        top_halo.setColorAt(1.0, QColor(226, 191, 118, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(top_halo))
        painter.drawEllipse(QPointF(width - 50, 10), 320, 320)

        bottom_halo = QRadialGradient(QPointF(30, height - 30), 300)
        bottom_halo.setColorAt(0.0, QColor(47, 93, 80, 18))
        bottom_halo.setColorAt(1.0, QColor(47, 93, 80, 0))
        painter.setBrush(QBrush(bottom_halo))
        painter.drawEllipse(QPointF(30, height - 30), 300, 300)

        # Едва заметная сетка из точек.
        painter.setBrush(QColor(31, 43, 38, 20))
        step = 30
        for y in range(18, height, step):
            for x in range(18, width, step):
                painter.drawEllipse(QPointF(x, y), 1.1, 1.1)
        painter.end()

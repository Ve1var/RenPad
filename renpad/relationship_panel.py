"""Right-hand relationship panel for the currently displayed route."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QFont, QFontMetrics
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .i18n import tr
from .icons import svg_icon
from .relationships import RelationshipState, TrustSource, relationship_states
from .utils import shorten
from .widgets import Avatar, VectorIcon


class RelationshipPanel(QFrame):
    """Shows relationship values along the route displayed in the editor."""

    messageRequested = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._expanded: set[str] = set()
        self.setObjectName("relationshipPanel")
        self.setFixedWidth(304)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 20, 14, 16)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(VectorIcon("heart", theme.DANGER, 18), 0, Qt.AlignVCenter)
        caption = QLabel(tr("RELATIONSHIPS"))
        caption.setObjectName("relationshipCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        header.addWidget(caption)
        header.addStretch(1)
        layout.addLayout(header)
        layout.addSpacing(5)
        title = QLabel(tr("Open path"))
        title.setObjectName("relationshipTitle")
        title.setStyleSheet(f"color: {theme.INK}; font-size: 22px; font-weight: 700;")
        layout.addWidget(title)
        layout.addSpacing(3)
        self.context_label = QLabel("")
        self.context_label.setObjectName("relationshipContext")
        self.context_label.setWordWrap(True)
        layout.addWidget(self.context_label)
        layout.addSpacing(3)
        self.point_label = QLabel("")
        self.point_label.setObjectName("relationshipPoint")
        self.point_label.setWordWrap(True)
        layout.addWidget(self.point_label)
        layout.addSpacing(10)

        self.scroll = QScrollArea(self)
        self.scroll.setObjectName("relationshipScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet(
            "QScrollArea#relationshipScroll { background: transparent; border: none; }"
            "QScrollArea#relationshipScroll > QWidget > QWidget { background: transparent; }"
        )
        self.rows_container = QWidget()
        self.rows_container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 2, 0)
        self.rows_layout.setSpacing(5)
        self.rows_layout.addStretch(1)
        self.scroll.setWidget(self.rows_container)
        layout.addWidget(self.scroll, 1)
        layout.addSpacing(6)
        self.footnote = QLabel(
            tr("Values are counted along the open branches in the editor.")
        )
        self.footnote.setObjectName("relationshipFootnote")
        self.footnote.setFont(theme.make_font(10))
        self.footnote.setWordWrap(True)
        layout.addWidget(self.footnote)

    def set_state(
        self,
        store,
        branch_id: str,
        selected_message_id: Optional[str] = None,
        open_branch_ids: Optional[set[str]] = None,
    ) -> None:
        branch = store.get_branch(branch_id)
        visible = store.visible_route_messages(branch_id, open_branch_ids)
        selected = next((m for m in visible if m.id == selected_message_id), None)
        if selected is not None:
            self.point_label.setText(
                tr(
                    "Selected message: “{message}”",
                    message=shorten(selected.text, 70),
                )
            )
        elif visible:
            self.point_label.setText(
                tr(
                    "End of the open path: “{message}”",
                    message=shorten(visible[-1].text, 70),
                )
            )
        else:
            self.point_label.setText(tr("The open path has no messages yet."))
        self.context_label.setText(tr("Open path: {branch}", branch=branch.name))

        self._clear_rows()
        states = relationship_states(
            store, branch_id, selected_message_id, open_branch_ids
        )
        self._expanded &= {state.character.id for state in states}
        if not states:
            empty = QLabel(
                tr(
                    "No story characters yet. Mark characters as story characters "
                    "to track relationships."
                )
            )
            empty.setObjectName("relationshipHint")
            empty.setWordWrap(True)
            self.rows_layout.addWidget(empty)
        else:
            for state in states:
                self.rows_layout.addWidget(self._build_row(state))
        self.rows_layout.addStretch(1)

    def _clear_rows(self) -> None:
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _build_row(self, state: RelationshipState) -> QWidget:
        character = state.character
        expanded = character.id in self._expanded
        row = QWidget(self.rows_container)
        row.setAttribute(Qt.WA_TranslucentBackground, True)
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        button = QPushButton(row)
        button.setObjectName("relationshipRow")
        button.setProperty("characterId", character.id)
        button.setCheckable(True)
        button.setChecked(expanded)
        button.setCursor(Qt.PointingHandCursor)
        button.setMinimumHeight(58)
        button.setToolTip(tr("Show where these relationship points come from"))
        button.setAccessibleName(
            tr(
                "{name}: {value} of {maximum} relationship points",
                name=character.name,
                value=state.value,
                maximum=character.max_trust,
            )
        )
        button_layout = QVBoxLayout(button)
        button_layout.setContentsMargins(8, 6, 7, 7)
        button_layout.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(8)
        avatar = Avatar(character.color, character.glyph, 32, button)
        avatar.setObjectName("relationshipAvatar")
        top.addWidget(avatar, 0, Qt.AlignVCenter)
        name = QLabel(character.name)
        name.setObjectName("relationshipName")
        name.setFont(theme.make_font(13, QFont.DemiBold))
        name.setStyleSheet(f"color: {theme.INK}; background: transparent;")
        name.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        top.addWidget(name, 1, Qt.AlignVCenter)
        value = QLabel(f"{state.value} / {character.max_trust}")
        value.setObjectName("relationshipValue")
        value.setFont(theme.make_font(12, QFont.DemiBold))
        value.setStyleSheet(
            f"color: {theme.mix(character.color, theme.INK, 0.25)}; "
            "background: transparent;"
        )
        value.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        top.addWidget(value, 0, Qt.AlignVCenter)
        chevron = VectorIcon(
            "chevron-up" if expanded else "chevron-down", theme.MUTED, 14, parent=button
        )
        top.addWidget(chevron, 0, Qt.AlignVCenter)
        button_layout.addLayout(top)

        bar = QProgressBar(button)
        bar.setObjectName("relationshipBar")
        bar.setRange(0, character.max_trust)
        bar.setValue(state.value)
        bar.setTextVisible(False)
        bar.setFormat("")
        bar.setFixedHeight(6)
        bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        bar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        bar.setAccessibleName(
            tr(
                "Relationship level for {name}: {value} of {maximum}",
                name=character.name,
                value=state.value,
                maximum=character.max_trust,
            )
        )
        bar.setStyleSheet(
            f"""
            QProgressBar#relationshipBar {{
                background-color: {theme.tint(character.color, 0.82)};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar#relationshipBar::chunk {{
                background-color: {character.color};
                border-radius: 3px;
            }}
            """
        )
        button_layout.addWidget(bar)
        layout.addWidget(button)

        details = QWidget(row)
        details.setObjectName("relationshipDetails")
        details.setAttribute(Qt.WA_TranslucentBackground, True)
        details_layout = QVBoxLayout(details)
        details_layout.setContentsMargins(12, 2, 8, 6)
        details_layout.setSpacing(4)
        if state.counted_sources:
            for source in state.counted_sources:
                details_layout.addWidget(self._source_chip(source, outside=False))
        else:
            empty = QLabel(tr("No points on this path yet."))
            empty.setObjectName("relationshipHint")
            empty.setFont(theme.make_font(10))
            details_layout.addWidget(empty)
        if state.other_sources:
            caption = QLabel(tr("Outside the open path:"))
            caption.setObjectName("relationshipHint")
            caption.setFont(theme.make_font(10))
            details_layout.addWidget(caption)
            for source in state.other_sources:
                details_layout.addWidget(self._source_chip(source, outside=True))
        details.setVisible(expanded)
        button.toggled.connect(
            lambda checked, character_id=character.id, panel=details, icon=chevron: self._toggle_details(
                character_id, checked, panel, icon
            )
        )
        layout.addWidget(details)
        return row

    def _toggle_details(
        self,
        character_id: str,
        checked: bool,
        details: QWidget,
        chevron: VectorIcon,
    ) -> None:
        if checked:
            self._expanded.add(character_id)
        else:
            self._expanded.discard(character_id)
        details.setVisible(checked)
        chevron.set_icon("chevron-up" if checked else "chevron-down", theme.MUTED)

    def _source_chip(self, source: TrustSource, *, outside: bool) -> QPushButton:
        branch = source.branch
        background = theme.tint(branch.color, 0.86)
        hover = theme.tint(branch.color, 0.78)
        border = theme.mix(branch.color, theme.SURFACE, 0.42)
        foreground = theme.readable_on(branch.color, background)
        font = theme.make_font(11, QFont.DemiBold)
        full_label = (
            f"+{source.amount} · {branch.name} · "
            f"«{shorten(source.message.text, 60)}»"
        )
        button = QPushButton(
            QFontMetrics(font).elidedText(full_label, Qt.ElideRight, 206),
            self.rows_container,
        )
        button.setObjectName("relationshipSourceChip")
        button.setProperty("messageId", source.message.id)
        button.setProperty("branchColor", branch.color)
        button.setProperty("outside", outside)
        button.setFont(font)
        button.setIcon(svg_icon("branch", foreground, 12))
        button.setIconSize(QSize(12, 12))
        button.setFixedHeight(28)
        button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.TabFocus)
        tooltip = tr(
            "Open the message “{message}” in branch “{branch}”",
            message=shorten(source.message.text, 160),
            branch=branch.name,
        )
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setStyleSheet(
            f"""
            QPushButton#relationshipSourceChip {{
                background-color: {background};
                color: {theme.INK};
                border: 1px solid {border};
                border-radius: 12px;
                padding: 4px 9px;
                text-align: left;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton#relationshipSourceChip:hover {{
                background-color: {hover};
                border-color: {branch.color};
            }}
            QPushButton#relationshipSourceChip:pressed {{
                background-color: {theme.tint(branch.color, 0.72)};
            }}
            """
        )
        button.clicked.connect(
            lambda _checked=False, message_id=source.message.id: self.messageRequested.emit(
                message_id
            )
        )
        button.pressed.connect(QToolTip.hideText)
        return button

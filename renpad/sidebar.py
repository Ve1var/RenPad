"""Тёмная боковая панель со всеми ветками и шапка текущей ветки."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QPoint, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .icons import svg_icon
from .i18n import (
    get_language,
    language_name,
    plural_text,
    tr,
)
from .rpy_export import condition_limit_issues, unreachable_by_branch
from .utils import condition_requirement_text, unreachable_issue_text
from .widgets import (
    ColorDot,
    ElidedLabel,
    LogoMark,
    VectorIcon,
    make_icon_button,
)


class BranchItem(QWidget):
    selected = pyqtSignal(str)
    menuRequested = pyqtSignal(str, QPoint)
    warningRequested = pyqtSignal(str, str)

    def __init__(
        self,
        branch,
        depth: int,
        active: bool,
        message_count: int,
        *,
        has_children: bool = False,
        warning_target: Optional[tuple[str, str]] = None,
        warning_tooltip: str = "",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.branch = branch
        self.branch_id = branch.id
        self.depth = min(depth, 4)
        self.full_depth = depth
        self.active = active
        self._hovered = False
        self.setObjectName(f"branchItem_{branch.id}")
        self.setProperty("branchId", branch.id)
        self.setFixedHeight(48)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.warning_target = warning_target
        self.setToolTip(
            branch.name
            + (
                tr(" · root branch")
                if self.full_depth == 0
                else tr(" · depth {depth}", depth=self.full_depth)
            )
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20 + self.depth * 12, 0, 7, 0)
        layout.setSpacing(7)
        self.dot = ColorDot(branch.color, 10, ring=active, ring_color=branch.color, parent=self)
        layout.addWidget(self.dot, 0, Qt.AlignVCenter)
        title_background = "#2C4539" if active else theme.PINE_DEEP
        title_color = theme.readable_on(branch.color, title_background, 4.5)
        self.title_label = ElidedLabel(
            branch.name,
            color=title_color,
            font=theme.make_font(13, QFont.DemiBold if active else QFont.Medium),
            parent=self,
            tooltip=False,
        )
        layout.addWidget(self.title_label, 1, Qt.AlignVCenter)
        self.warning_button: Optional[QPushButton] = None
        if warning_target is not None:
            self.warning_button = QPushButton(self)
            self.warning_button.setObjectName("branchWarningButton")
            self.warning_button.setFixedSize(24, 24)
            self.warning_button.setIcon(svg_icon("warning", theme.GOLD, 15))
            self.warning_button.setIconSize(QSize(15, 15))
            self.warning_button.setCursor(Qt.PointingHandCursor)
            self.warning_button.setFocusPolicy(Qt.TabFocus)
            self.warning_button.setToolTip(warning_tooltip)
            self.warning_button.setAccessibleName(warning_tooltip)
            self.warning_button.clicked.connect(
                lambda _checked=False, target=warning_target: (
                    self.warningRequested.emit(*target)
                )
            )
            layout.addWidget(self.warning_button, 0, Qt.AlignVCenter)
        self.count_label = QLabel(str(message_count), self)
        self.count_label.setFont(theme.make_font(11, QFont.DemiBold if active else QFont.Normal))
        self.count_label.setStyleSheet(
            f"color: {'#EAD9AE' if active else '#8FA499'}; background: transparent;"
        )
        self.count_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.count_label.setMinimumWidth(18)
        self.count_label.setToolTip(
            tr(
                "{messages} in this branch",
                messages=plural_text(message_count, "message"),
            )
        )
        layout.addWidget(self.count_label, 0, Qt.AlignVCenter)

        self.menu_button = make_icon_button(
            "more",
            "#B8C9BE" if active else "#91A69A",
            tooltip=tr("Configure branch: name, color or deletion"),
            accessible_name=tr("Actions for branch {name}", name=branch.name),
            object_name="branchMenuButton",
            size=28,
            icon_size=16,
            parent=self,
        )
        self.menu_button.clicked.connect(self._open_menu)
        layout.addWidget(self.menu_button, 0, Qt.AlignVCenter)
        self.setAccessibleName(
            tr("Branch {name}", name=branch.name) + (tr(", current") if active else "")
        )

    def _open_menu(self) -> None:
        position = self.menu_button.mapToGlobal(QPoint(0, self.menu_button.height() + 3))
        self.menuRequested.emit(self.branch.id, position)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            QToolTip.hideText()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            QToolTip.hideText()
            self.selected.emit(self.branch.id)
            event.accept()
            return
        super().mouseReleaseEvent(event)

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
        rect = QRectF(self.rect()).adjusted(0.5, 1.0, -1.0, -1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        if self.active:
            painter.fillPath(path, QColor("#2C4539"))
        elif self._hovered:
            painter.fillPath(path, QColor("#263C32"))

        # Тонкие линии-проводники показывают вложенность веток в дереве.
        if self.depth > 0:
            guide = QPen(QColor(255, 255, 255, 28), 1.0)
            painter.setPen(guide)
            middle = self.height() / 2
            for level in range(self.depth):
                x = 10 + level * 12 + 3.5
                painter.drawLine(int(x), 0, int(x), self.height())
                if level == self.depth - 1:
                    painter.drawLine(int(x), int(middle), int(x + 10), int(middle))

        if self.active:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.branch.color))
            painter.drawRoundedRect(QRectF(1.5, 12, 3.2, self.height() - 24), 1.6, 1.6)
        painter.end()


class SidebarPanel(QFrame):
    branchSelected = pyqtSignal(str)
    branchMenuRequested = pyqtSignal(str, QPoint)
    warningRequested = pyqtSignal(str, str)
    charactersRequested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(306)
        self.items: dict[str, BranchItem] = {}
        self.active_branch_id: Optional[str] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 18, 18)
        layout.setSpacing(0)

        brand = QHBoxLayout()
        brand.setSpacing(11)
        brand.addWidget(LogoMark(44), 0, Qt.AlignVCenter)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        title = QLabel("RenPad")
        title.setObjectName("brandTitle")
        title.setFont(theme.make_font(26, QFont.Bold, serif=True))
        subtitle = QLabel(tr("stories that continue"))
        subtitle.setObjectName("brandSubtitle")
        subtitle.setFont(theme.make_font(11))
        brand_text.addWidget(title)
        brand_text.addWidget(subtitle)
        brand.addLayout(brand_text)
        brand.addStretch(1)
        layout.addLayout(brand)
        layout.addSpacing(20)

        divider = QFrame()
        divider.setObjectName("sidebarDivider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        layout.addSpacing(18)

        section = QHBoxLayout()
        section.setSpacing(8)
        section_title = QLabel(tr("ALL BRANCHES"))
        section_title.setObjectName("sideCaption")
        section_title.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        self.total_label = QLabel("0")
        self.total_label.setObjectName("branchesCount")
        self.total_label.setFont(theme.make_font(10, QFont.Bold))
        self.total_label.setAlignment(Qt.AlignCenter)
        self.total_label.setMinimumWidth(24)
        self.total_label.setToolTip(tr("How many branches are in the tree"))
        section.addWidget(section_title)
        section.addStretch(1)
        section.addWidget(self.total_label)
        layout.addLayout(section)
        layout.addSpacing(9)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("sidebarScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet("QScrollArea#sidebarScroll { background: transparent; border: none; }")

        self.list_container = QWidget()
        self.list_container.setObjectName("branchListContainer")
        self.list_container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 3, 0)
        self.list_layout.setSpacing(3)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.list_container)
        layout.addWidget(self.scroll, 1)

        layout.addSpacing(7)
        hint_row = QHBoxLayout()
        hint_row.setSpacing(7)
        hint_icon = VectorIcon("branch-plus", "#8FA398", 14)
        hint_label = QLabel(tr("A new branch starts from a message"))
        hint_label.setObjectName("sideHint")
        hint_label.setFont(theme.make_font(11))
        hint_label.setWordWrap(True)
        hint_label.setToolTip(
            tr(
                "Click “Branch” under the desired message, set a name and a color — "
                "the branch button will appear right under that message."
            )
        )
        hint_row.addWidget(hint_icon, 0, Qt.AlignTop)
        hint_row.addWidget(hint_label, 1)
        layout.addLayout(hint_row)
        layout.addSpacing(13)

        divider_two = QFrame()
        divider_two.setObjectName("sidebarDivider")
        divider_two.setFixedHeight(1)
        layout.addWidget(divider_two)
        layout.addSpacing(13)

        self.characters_button = QPushButton(tr("Characters"))
        self.characters_button.setObjectName("sidebarCharactersButton")
        self.characters_button.setIcon(svg_icon("users", "#F8F2E6", 18))
        self.characters_button.setIconSize(QSize(18, 18))
        self.characters_button.setCursor(Qt.PointingHandCursor)
        self.characters_button.setMinimumHeight(44)
        self.characters_button.setFocusPolicy(Qt.TabFocus)
        self.characters_button.clicked.connect(self.charactersRequested.emit)
        layout.addWidget(self.characters_button)
        layout.addSpacing(10)

        status_row = QHBoxLayout()
        status_row.setSpacing(7)
        self.status_icon = VectorIcon("shield-check", "#E2BF76", 14)
        self.status_label = QLabel(tr("Autosave is on"))
        self.status_label.setObjectName("saveStatus")
        self.status_label.setFont(theme.make_font(11))
        self.status_label.setToolTip(
            tr(
                "Every change is written to data.json immediately. "
                "Sent messages keep their text, author and color."
            )
        )
        status_row.addWidget(self.status_icon, 0, Qt.AlignVCenter)
        status_row.addWidget(self.status_label, 1, Qt.AlignVCenter)
        layout.addLayout(status_row)

    def set_state(self, store, active_branch_id: str) -> None:
        self.active_branch_id = active_branch_id
        for index in reversed(range(self.list_layout.count())):
            item = self.list_layout.takeAt(index)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.items.clear()

        unreachable = {
            issue.branch.id: issue for issue in unreachable_by_branch(store)
        }
        conditions_by_branch: dict[str, list[tuple[object, int]]] = {}
        for issue in condition_limit_issues(store):
            for branch, minimum in issue.requirements:
                conditions_by_branch.setdefault(branch.id, []).append(
                    (issue.character, minimum)
                )

        for branch, depth in store.branch_tree():
            active = branch.id == active_branch_id
            hidden_issue = unreachable.get(branch.id)
            condition_rows = conditions_by_branch.get(branch.id, [])
            warning_parts: list[str] = []
            warning_target: Optional[tuple[str, str]] = None
            if hidden_issue is not None:
                warning_target = ("message", hidden_issue.messages[0].id)
                warning_parts.append(unreachable_issue_text(hidden_issue))
            if condition_rows:
                if warning_target is None:
                    warning_target = ("character", condition_rows[0][0].id)
                warning_parts.extend(
                    condition_requirement_text(character, minimum)
                    for character, minimum in condition_rows
                )
            item = BranchItem(
                branch,
                depth,
                active,
                store.message_count(branch.id),
                has_children=bool(store.child_branches(branch.id)),
                warning_target=warning_target,
                warning_tooltip="\n".join(warning_parts),
                parent=self.list_container,
            )
            item.selected.connect(self.branchSelected.emit)
            item.menuRequested.connect(self.branchMenuRequested.emit)
            item.warningRequested.connect(self.warningRequested.emit)
            self.list_layout.addWidget(item)
            self.items[branch.id] = item
        self.list_layout.addStretch(1)
        self.total_label.setText(str(len(store.branches)))
        self.total_label.setToolTip(plural_text(len(store.branches), "branch"))
        QTimer.singleShot(0, self._reveal_active)

    def _reveal_active(self) -> None:
        item = self.items.get(self.active_branch_id or "")
        if item is not None:
            self.scroll.ensureWidgetVisible(item, 0, 18)

    def set_characters_count(self, count: int) -> None:
        self.characters_button.setText(f"{tr('Characters')}   ·   {count}")
        self.characters_button.setAccessibleName(
            tr(
                "Open characters, {characters}",
                characters=plural_text(count, "character"),
            )
        )

    def set_data_path(self, path: str) -> None:
        self.status_label.setToolTip(
            tr("Autosave is on. Data file:\n{path}", path=path)
        )


class HeaderBar(QWidget):
    editRequested = pyqtSignal(str)
    charactersRequested = pyqtSignal()
    importRequested = pyqtSignal()
    languageRequested = pyqtSignal(str)
    themeRequested = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("headerBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(100)
        self.branch_id: Optional[str] = None
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(32, 14, 32, 13)
        outer.setSpacing(10)

        left = QVBoxLayout()
        left.setSpacing(0)

        eyebrow_row = QHBoxLayout()
        eyebrow_row.setSpacing(2)
        self.dot = ColorDot(theme.PINE, 8, ring=True, ring_color=theme.PINE)
        self.eyebrow = QLabel(tr("CURRENT BRANCH"))
        self.eyebrow.setObjectName("eyebrowLabel")
        self.eyebrow.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        eyebrow_row.addWidget(self.dot, 0, Qt.AlignVCenter)
        eyebrow_row.addWidget(self.eyebrow, 0, Qt.AlignVCenter)
        eyebrow_row.addStretch(1)
        left.addLayout(eyebrow_row)

        title_row = QHBoxLayout()
        title_row.setSpacing(4)
        self.title_label = ElidedLabel(
            tr("Main branch"),
            color=theme.INK,
            font=theme.make_font(28, QFont.Bold, serif=True),
            parent=self,
        )
        self.title_label.setObjectName("headerTitle")
        self.edit_button = make_icon_button(
            "edit",
            theme.INK_SOFT,
            tooltip=tr("Configure branch: name and color"),
            accessible_name=tr("Configure current branch"),
            size=34,
            icon_size=16,
            parent=self,
        )
        self.edit_button.setObjectName("headerEditButton")
        # QSS для кнопки с id headerEditButton повторяет стиль headerIconButton.
        self.edit_button.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 9px;
                padding: 6px;
            }}
            QPushButton:hover {{
                background-color: {theme.LINE_SOFT};
                border-color: {theme.LINE};
            }}
            QPushButton:pressed {{
                background-color: {theme.BG_DEEP};
            }}
            """
        )
        self.edit_button.clicked.connect(self._emit_edit)
        title_row.addWidget(self.title_label, 1, Qt.AlignVCenter)
        title_row.addWidget(self.edit_button, 0, Qt.AlignVCenter)
        title_row.addStretch(0)
        left.addLayout(title_row)

        self.meta_label = QLabel(tr("No messages yet"))
        self.meta_label.setObjectName("headerMeta")
        self.meta_label.setFont(theme.make_font(12))
        left.addWidget(self.meta_label)
        outer.addLayout(left, 1)

        dark = theme.current_theme() == "dark"
        self.theme_button = QPushButton()
        self.theme_button.setObjectName("themeButton")
        self.theme_button.setIcon(
            svg_icon("sun" if dark else "moon", theme.INK_SOFT, 16)
        )
        self.theme_button.setIconSize(QSize(16, 16))
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.setMinimumHeight(36)
        self.theme_button.setFocusPolicy(Qt.TabFocus)
        self.theme_button.setToolTip(
            tr("Switch to light theme") if dark else tr("Switch to dark theme")
        )
        self.theme_button.setAccessibleName(self.theme_button.toolTip())
        self.theme_button.clicked.connect(self._toggle_theme)

        self.language_button = QPushButton(get_language().upper())
        self.language_button.setObjectName("languageButton")
        self.language_button.setIcon(svg_icon("globe", theme.INK_SOFT, 16))
        self.language_button.setIconSize(QSize(16, 16))
        self.language_button.setCursor(Qt.PointingHandCursor)
        self.language_button.setMinimumHeight(36)
        self.language_button.setFocusPolicy(Qt.TabFocus)
        self.language_button.setToolTip(
            tr(
                "Language: {language}. Click to switch to {other}.",
                language=language_name(),
                other=language_name("ru" if get_language() == "en" else "en"),
            )
        )
        self.language_button.setAccessibleName(
            tr(
                "Change language. Current language: {language}",
                language=language_name(),
            )
        )
        self.language_button.clicked.connect(self._toggle_language)

        self.characters_button = QPushButton(tr("Characters"))
        self.characters_button.setObjectName("charactersButton")
        self.characters_button.setIcon(svg_icon("users", theme.INK_SOFT, 17))
        self.characters_button.setIconSize(QSize(17, 17))
        self.characters_button.setCursor(Qt.PointingHandCursor)
        self.characters_button.setMinimumHeight(38)
        self.characters_button.setFocusPolicy(Qt.TabFocus)
        self.characters_button.setToolTip(
            tr("Open the character creation and editing window")
        )
        self.characters_button.clicked.connect(self.charactersRequested.emit)

        self.import_button = QPushButton(tr("Import into Ren’Py"))
        self.import_button.setObjectName("importButton")
        self.import_button.setIcon(svg_icon("file-code", "#FFFDF8", 17))
        self.import_button.setIconSize(QSize(17, 17))
        self.import_button.setCursor(Qt.PointingHandCursor)
        self.import_button.setMinimumHeight(38)
        self.import_button.setFocusPolicy(Qt.TabFocus)
        self.import_button.setToolTip(
            tr("Generate a .rpy for Ren’Py: characters, text and working branches")
        )
        self.import_button.setAccessibleName(tr("Import the story into Ren’Py"))
        self.import_button.clicked.connect(self.importRequested.emit)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(self.theme_button, 0, Qt.AlignVCenter)
        actions.addWidget(self.language_button, 0, Qt.AlignVCenter)
        actions.addWidget(self.characters_button, 0, Qt.AlignVCenter)
        actions.addWidget(self.import_button, 0, Qt.AlignVCenter)
        outer.addLayout(actions)

    def set_branch(self, branch, message_count: int, branch_count: int) -> None:
        self.branch_id = branch.id
        self.dot.set_color(branch.color)
        self.title_label.setText(branch.name)
        self.title_label.setTextColor(theme.readable_on(branch.color, theme.BG, 5.0))
        messages = plural_text(message_count, "message")
        branches = plural_text(branch_count, "branch")
        self.meta_label.setText(
            tr("{messages}  ·  {branches} in the tree", messages=messages, branches=branches)
        )

    def _toggle_language(self) -> None:
        other = "ru" if get_language() == "en" else "en"
        self.languageRequested.emit(other)

    def _toggle_theme(self) -> None:
        target = "light" if theme.current_theme() == "dark" else "dark"
        self.themeRequested.emit(target)

    def _emit_edit(self) -> None:
        if self.branch_id:
            self.editRequested.emit(self.branch_id)

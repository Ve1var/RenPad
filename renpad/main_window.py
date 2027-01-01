"""Главное окно RenPad и связывание всех компонентов."""

from __future__ import annotations

import html
from typing import Optional

from PyQt5.QtCore import QPoint, Qt, QTimer
from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .chat import ChatView
from .composer import ComposerPanel
from .dialogs import BranchDialog, CharacterDialog, ChoiceDialog, MessageOptionsDialog
from .icons import app_icon, svg_icon
from .i18n import (
    get_language,
    language_name,
    plural_text,
    save_language,
    set_language,
    tr,
)
from .rpy_dialog import RpyExportDialog
from .rpy_export import condition_limit_issues, unreachable_by_branch
from .relationship_panel import RelationshipPanel
from .sidebar import HeaderBar, SidebarPanel
from .storage import ROOT_BRANCH_ID, StoreError
from .utils import condition_issue_text, shorten, unreachable_issue_text
from .widgets import Toast


class MainWindow(QMainWindow):
    def __init__(self, store, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.store = store
        self.current_branch_id: str = ROOT_BRANCH_ID
        self.current_author_id: Optional[str] = (
            store.characters[0].id if store.characters else None
        )
        self.selected_message_id: Optional[str] = None
        self.open_branch_ids: set[str] = set()
        self._characters_dialog: Optional[CharacterDialog] = None

        self.setWindowTitle(tr("RenPad — branching dialogues"))
        self.setWindowIcon(app_icon())
        self.resize(1440, 920)
        self.setMinimumSize(1120, 720)
        self._build_ui()
        self._connect_signals()
        self.refresh(scroll="bottom")
        QTimer.singleShot(0, self._initial_focus)

    # ------------------------------------------------------------------ сборка
    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("appRoot")
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = SidebarPanel(central)
        root_layout.addWidget(self.sidebar)

        self.main_area = QWidget(central)
        self.main_area.setObjectName("mainArea")
        main_layout = QVBoxLayout(self.main_area)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.header = HeaderBar(self.main_area)
        main_layout.addWidget(self.header)
        self.unreachable_banner = QFrame(self.main_area)
        self.unreachable_banner.setObjectName("unreachableWarning")
        banner_layout = QHBoxLayout(self.unreachable_banner)
        banner_layout.setContentsMargins(22, 9, 22, 9)
        banner_layout.setSpacing(10)
        warning_icon = QLabel(self.unreachable_banner)
        warning_icon.setObjectName("unreachableWarningIcon")
        warning_color = theme.mix(theme.GOLD, theme.INK, 0.48)
        warning_icon.setPixmap(svg_icon("warning", warning_color, 18).pixmap(18, 18))
        warning_icon.setFixedSize(18, 18)
        banner_layout.addWidget(warning_icon, 0, Qt.AlignTop)
        self.unreachable_text = QLabel(self.unreachable_banner)
        self.unreachable_text.setObjectName("unreachableWarningText")
        self.unreachable_text.setFont(theme.make_font(12))
        self.unreachable_text.setTextFormat(Qt.RichText)
        self.unreachable_text.setOpenExternalLinks(False)
        self.unreachable_text.setTextInteractionFlags(
            Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard
        )
        self.unreachable_text.setFocusPolicy(Qt.StrongFocus)
        self.unreachable_text.setWordWrap(True)
        self.unreachable_text.linkActivated.connect(self.open_warning_link)
        banner_layout.addWidget(self.unreachable_text, 1)
        self.unreachable_banner.hide()
        main_layout.addWidget(self.unreachable_banner)
        self.chat = ChatView(self.main_area)
        main_layout.addWidget(self.chat, 1)
        self.composer = ComposerPanel(self.main_area)
        main_layout.addWidget(self.composer)
        root_layout.addWidget(self.main_area, 1)
        self.relationship_panel = RelationshipPanel(central)
        self.relationship_panel.hide()
        root_layout.addWidget(self.relationship_panel)

        self.setCentralWidget(central)
        self.toast = Toast(central)
        self.sidebar.set_data_path(str(self.store.path))

    def _connect_signals(self) -> None:
        self.sidebar.branchSelected.connect(self.reveal_branch)
        self.sidebar.branchMenuRequested.connect(self.show_branch_menu)
        self.sidebar.warningRequested.connect(self.open_warning_target)
        self.sidebar.charactersRequested.connect(self.open_characters)
        self.header.editRequested.connect(self.edit_branch)
        self.header.charactersRequested.connect(self.open_characters)
        self.header.importRequested.connect(self.open_rpy_export)
        self.header.languageRequested.connect(self._on_language_requested)
        self.header.themeRequested.connect(self._on_theme_requested)

        self.chat.branchChipRequested.connect(self.activate_branch_chip)
        self.chat.collapseRequested.connect(self.collapse_at_message)
        self.chat.branchRequested.connect(self.create_branch_from)
        self.chat.saveEditRequested.connect(self.save_message_edit)
        self.chat.deleteRequested.connect(self.delete_message_with_confirmation)
        self.chat.selectionRequested.connect(self.select_message)
        self.chat.relationshipRequested.connect(self.edit_message_options)
        self.chat.commandMenuRequested.connect(self.show_message_commands)
        self.chat.playerNamePromptToggled.connect(self._set_player_name_prompt)
        self.relationship_panel.messageRequested.connect(self.open_message_from_panel)
        self.chat.copied.connect(
            lambda _message_id: self.show_toast(
                tr("Message text copied"), icon_name="copy"
            )
        )
        self.chat.charactersRequested.connect(self.open_characters)
        self.chat.composeRequested.connect(self.composer.focus_input)

        self.composer.sendRequested.connect(self.send_message)
        self.composer.charactersRequested.connect(self.open_characters)
        self.composer.authorChanged.connect(self._remember_author)

    # ------------------------------------------------------------------ обновление
    def refresh(self, *, scroll: str = "keep", anchor_id: Optional[str] = None) -> None:
        try:
            branch = self.store.get_branch(self.current_branch_id)
        except StoreError:
            self.current_branch_id = ROOT_BRANCH_ID
            branch = self.store.get_branch(ROOT_BRANCH_ID)
        self._normalize_open_branches()

        if self.store.find_character(self.current_author_id) is None:
            self.current_author_id = self.store.characters[0].id if self.store.characters else None

        selected_author = self.composer.set_context(
            branch, self.store.characters, self.current_author_id
        )
        self.current_author_id = selected_author

        self.header.set_branch(branch, self.store.message_count(branch.id), len(self.store.branches))
        unreachable_issues = unreachable_by_branch(self.store)
        condition_issues = condition_limit_issues(self.store)
        if unreachable_issues or condition_issues:
            self.unreachable_text.setText(
                self._warning_banner_html(unreachable_issues, condition_issues)
            )
            self.unreachable_banner.show()
        else:
            self.unreachable_banner.hide()
        self.sidebar.set_state(self.store, self.current_branch_id)
        self.sidebar.set_characters_count(len(self.store.characters))
        self.sidebar.set_data_path(str(self.store.path))
        visible = self.store.visible_route_messages(
            self.current_branch_id, self.open_branch_ids
        )
        if self.selected_message_id is not None and self.selected_message_id not in {
            message.id for message in visible
        }:
            self.selected_message_id = None
        relation_available = bool(self.store.story_characters())
        self.chat.render(
            self.store,
            self.current_branch_id,
            scroll=scroll,
            anchor_id=anchor_id,
            selected_message_id=self.selected_message_id,
            relationship_available=relation_available,
            open_branch_ids=self.open_branch_ids,
        )
        has_relationships = bool(self.store.story_characters())
        self.relationship_panel.setVisible(has_relationships)
        if has_relationships:
            self.relationship_panel.set_state(
                self.store,
                self.current_branch_id,
                self.selected_message_id,
                self.open_branch_ids,
            )
        if self.toast.isVisible():
            self._position_toast()

    def _warning_link(self, kind: str, target_id: str, text: str) -> str:
        url = html.escape(f"{kind}:{target_id}", quote=True)
        return (
            f'<a href="{url}" style="color:{theme.PINE}; '
            f'text-decoration:underline;">{html.escape(text)} →</a>'
        )

    def _warning_banner_html(self, unreachable_issues, condition_issues) -> str:
        sections: list[str] = []
        if unreachable_issues:
            sections.append(
                "<div><b>"
                + html.escape(
                    tr(
                        "Some messages in your story are never shown. "
                        "Review the branch endings."
                    )
                )
                + "</b></div>"
            )
            for issue in unreachable_issues:
                sections.append(
                    "<div>"
                    + self._warning_link(
                        "message",
                        issue.messages[0].id,
                        unreachable_issue_text(issue),
                    )
                    + "</div>"
                )
        if condition_issues:
            if sections:
                sections.append("<br>")
            sections.append(
                "<div><b>"
                + html.escape(
                    tr(
                        "Some branches require more trust than the character "
                        "maximum."
                    )
                )
                + "</b></div>"
            )
            for issue in condition_issues:
                sections.append(
                    "<div>"
                    + self._warning_link(
                        "character",
                        issue.character.id,
                        condition_issue_text(issue),
                    )
                    + "</div>"
                )
        return "".join(sections)

    def _initial_focus(self) -> None:
        if self.store.characters:
            self.composer.focus_input()

    def _remember_author(self, author_id: str) -> None:
        if self.store.find_character(author_id) is not None:
            self.current_author_id = author_id

    # ------------------------------------------------------------------ навигация по веткам
    def _branch_landing_message(self, branch) -> Optional[str]:
        if branch.anchor_message_id is not None:
            return branch.anchor_message_id
        messages = self.store.branch_messages(branch.id)
        return messages[0].id if messages else None

    def _branch_path_ids(self, branch_id: str) -> set[str]:
        return {
            branch.id
            for branch in self.store.branch_path(branch_id)
            if branch.id != ROOT_BRANCH_ID
        }

    def _normalize_open_branches(self) -> None:
        try:
            self.store.get_branch(self.current_branch_id)
        except StoreError:
            return
        required = self._branch_path_ids(self.current_branch_id)
        self.open_branch_ids = self.store.normalize_open_branches(
            self.open_branch_ids, required
        )

    def select_branch(self, branch_id: str) -> None:
        try:
            branch = self.store.get_branch(branch_id)
        except StoreError:
            return
        if branch_id == ROOT_BRANCH_ID:
            self.open_branch_ids = set()
        else:
            self.open_branch_ids = self.store.normalize_open_branches(
                self.open_branch_ids, self._branch_path_ids(branch_id)
            )
        self.current_branch_id = branch_id
        self.selected_message_id = None
        landing_message_id = self._branch_landing_message(branch)
        self.refresh(
            scroll="anchor" if landing_message_id else "top",
            anchor_id=landing_message_id,
        )
        if self.store.characters:
            self.composer.focus_input()

    def reveal_branch(self, branch_id: str) -> None:
        """Scroll to a branch location without changing which branches are open."""
        QToolTip.hideText()
        try:
            branch = self.store.get_branch(branch_id)
        except StoreError:
            return
        visible = set(self.chat.visible_ids)
        cursor = branch
        target: Optional[str] = None
        while cursor is not None:
            if cursor.anchor_message_id in visible:
                target = cursor.anchor_message_id
                break
            cursor = (
                self.store.get_branch(cursor.parent_branch_id)
                if cursor.parent_branch_id
                else None
            )
        if target is None:
            for message in self.store.branch_messages(branch.id):
                if message.id in visible:
                    target = message.id
                    break
        if target is None:
            for message in self.store.branch_messages(ROOT_BRANCH_ID):
                if message.id in visible:
                    target = message.id
                    break
        if target is not None:
            self.chat.scroll_to_message(target)

    def open_warning_link(self, url: str) -> None:
        kind, separator, target_id = url.partition(":")
        if not separator:
            return
        self.open_warning_target(kind, target_id)

    def open_warning_target(self, kind: str, target_id: str) -> None:
        if kind == "message":
            self.reveal_unreachable_message(target_id)
        elif kind == "character":
            self.open_character_issue(target_id)

    def reveal_unreachable_message(self, message_id: str) -> None:
        """Explicitly open the hidden message's branch and select that message."""
        QToolTip.hideText()
        try:
            message = self.store.get_message(message_id)
        except StoreError:
            return
        self.open_branch_ids = self.store.normalize_open_branches(
            set(), self._branch_path_ids(message.branch_id)
        )
        self.current_branch_id = message.branch_id
        self.selected_message_id = message.id
        self.refresh(scroll="anchor", anchor_id=message.id)

    def open_character_issue(self, character_id: str) -> None:
        QToolTip.hideText()
        if self.store.find_character(character_id) is None:
            return
        self.open_characters()
        dialog = self._characters_dialog
        if dialog is not None:
            dialog.focus_condition_limit(character_id)
            dialog.raise_()
            dialog.activateWindow()

    def activate_branch_chip(self, branch_id: str) -> None:
        """Open a branch from its button, or collapse it when already open."""
        try:
            branch = self.store.get_branch(branch_id)
        except StoreError:
            return
        _blocks, active_children = self.store.visible_route(
            self.current_branch_id, self.open_branch_ids
        )
        if (
            branch.anchor_message_id is not None
            and active_children.get(branch.anchor_message_id) == branch_id
        ):
            self.collapse_at_message(branch.anchor_message_id)
        else:
            self.select_branch(branch_id)

    def select_message(self, message_id: str) -> None:
        try:
            self.store.get_message(message_id)
        except StoreError:
            return
        if self.selected_message_id == message_id:
            return
        self.selected_message_id = message_id
        self.chat.set_selected_message(message_id)
        if self.relationship_panel.isVisible():
            self.relationship_panel.set_state(
                self.store,
                self.current_branch_id,
                self.selected_message_id,
                self.open_branch_ids,
            )

    def open_message_from_panel(self, message_id: str) -> None:
        QToolTip.hideText()
        try:
            message = self.store.get_message(message_id)
        except StoreError:
            return
        self.current_branch_id = message.branch_id
        self.open_branch_ids = self.store.normalize_open_branches(
            self.open_branch_ids, self._branch_path_ids(message.branch_id)
        )
        self.selected_message_id = message.id
        self.refresh(scroll="anchor", anchor_id=message.id)

    def edit_message_options(self, message_id: str) -> None:
        try:
            self.store.get_message(message_id)
            dialog = MessageOptionsDialog(self.store, message_id, self)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        if dialog.exec_() != QDialog.Accepted:
            return
        self.selected_message_id = message_id
        self.refresh(scroll="keep")

    def show_message_commands(self, message_id: str, global_position: QPoint) -> None:
        """Open the command picker for the selected message."""
        try:
            message = self.store.get_message(message_id)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        action = menu.addAction(
            svg_icon("user", theme.DANGER, 15),
            tr("Ask for the player's name after this message"),
        )
        action.setCheckable(True)
        action.setChecked(message.prompt_player_name)
        if self.store.protagonist() is None:
            action.setEnabled(False)
            action.setToolTip(
                tr("Create a main character before asking for the player’s name.")
            )
        chosen = menu.exec_(global_position)
        if chosen is action:
            self._set_player_name_prompt(message_id, action.isChecked())

    def _set_player_name_prompt(self, message_id: str, enabled: bool) -> None:
        """Add or remove the player-name command without touching effects."""
        try:
            message = self.store.get_message(message_id)
            effects = {
                effect["character_id"]: effect["amount"]
                for effect in message.effects
            }
            self.store.set_message_options(message_id, effects, bool(enabled))
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        except OSError:
            self.show_toast(
                tr("Could not save data to disk. Check access to the data folder."),
                icon_name="warning",
            )
            return
        self.selected_message_id = message_id
        self.refresh(scroll="keep")
        self.show_toast(tr("Changes saved"))

    def collapse_at_message(self, message_id: str) -> None:
        """Collapse the open branch attached to the clicked message anchor."""
        try:
            message = self.store.get_message(message_id)
        except StoreError:
            return
        _blocks, active_children = self.store.visible_route(
            self.current_branch_id, self.open_branch_ids
        )
        branch_id = active_children.get(message_id)
        if branch_id is None:
            return
        self.collapse_branch(branch_id)
        self.refresh(scroll="anchor", anchor_id=message_id)
        if self.store.characters:
            self.composer.focus_input()

    def collapse_branch(self, branch_id: str) -> None:
        """Remove a branch and its open descendants, leaving other branches open."""
        try:
            branch = self.store.get_branch(branch_id)
        except StoreError:
            return
        if branch.id == ROOT_BRANCH_ID:
            return
        subtree = self._subtree_ids(branch.id)
        self.open_branch_ids = {
            item for item in self.open_branch_ids if item not in subtree
        }
        if self.current_branch_id in subtree:
            self.current_branch_id = branch.parent_branch_id or ROOT_BRANCH_ID

    # ------------------------------------------------------------------ отправка и редактирование
    def send_message(self) -> None:
        text = self.composer.text()
        if not text:
            self.composer.focus_input()
            return
        if self.current_author_id is None or self.store.find_character(self.current_author_id) is None:
            self.show_toast(tr("Create a character first"), icon_name="info")
            self.open_characters()
            return
        try:
            self.store.add_message(self.current_branch_id, self.current_author_id, text)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            self.composer.focus_input()
            return
        except OSError:
            self.show_toast(
                tr(
                    "Could not save the message to disk. Check access to the data folder."
                ),
                icon_name="warning",
            )
            return
        self.composer.clear()
        self.refresh(scroll="bottom")
        self.composer.focus_input()
        self.show_toast(tr("Message sent and saved"))

    def save_message_edit(self, message_id: str, new_text: str) -> None:
        try:
            self.store.edit_message(message_id, new_text)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        except OSError:
            self.show_toast(
                tr("Could not save the edit to disk. Check access to the data folder."),
                icon_name="warning",
            )
            return
        self.refresh(scroll="keep")
        self.show_toast(tr("Changes saved"))

    def delete_message_with_confirmation(self, message_id: str) -> None:
        try:
            message = self.store.get_message(message_id)
            branch_count, message_count = self.store.message_deletion_stats(message_id)
        except StoreError:
            return
        snippet = shorten(message.text, 90)
        if branch_count:
            body = tr(
                "The message “{message}” and the branches attached to it will be deleted: "
                "{branches}, {messages} in total. This action cannot be undone.",
                message=snippet,
                branches=plural_text(branch_count, "branch"),
                messages=plural_text(message_count, "message"),
            )
        else:
            body = tr(
                "The message “{message}” will be deleted. This action cannot be undone.",
                message=snippet,
            )
        confirmed = ChoiceDialog.ask(
            self,
            tr("Delete message?"),
            body,
            confirm_text=tr("Delete message"),
            cancel_text=tr("Cancel"),
            icon_name="trash",
            danger=True,
        )
        if not confirmed:
            return
        try:
            removed_branches, removed_messages = self.store.delete_message(message_id)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        except OSError:
            self.show_toast(
                tr("Could not delete the message: data could not be written to disk."),
                icon_name="warning",
            )
            return
        scroll = "keep"
        try:
            self.store.get_branch(self.current_branch_id)
        except StoreError:
            self.current_branch_id = message.branch_id
            scroll = "bottom"
        self.refresh(scroll=scroll)
        if removed_branches:
            self.show_toast(
                tr(
                    "Deleted: {branches}, {messages}",
                    branches=plural_text(removed_branches, "branch"),
                    messages=plural_text(removed_messages, "message"),
                )
            )
        else:
            self.show_toast(tr("Message deleted"))

    # ------------------------------------------------------------------ ветки
    def create_branch_from(self, message_id: str) -> None:
        try:
            dialog = BranchDialog(self.store, anchor_message_id=message_id, parent=self)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        if dialog.exec_() != QDialog.Accepted or not dialog.result_branch_id:
            return
        self.current_branch_id = dialog.result_branch_id
        self.open_branch_ids = self.store.normalize_open_branches(
            self.open_branch_ids,
            self._branch_path_ids(dialog.result_branch_id),
        )
        self.selected_message_id = None
        self.refresh(scroll="bottom")
        self.show_toast(tr("Branch created and saved"))
        if self.store.characters:
            self.composer.focus_input()

    def edit_branch(self, branch_id: str) -> None:
        try:
            self.store.get_branch(branch_id)
            dialog = BranchDialog(self.store, branch_id=branch_id, parent=self)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        if dialog.exec_() != QDialog.Accepted:
            return
        if dialog.requested_delete:
            self._delete_branch_with_confirmation(branch_id)
            return
        self.refresh(scroll="keep")
        self.show_toast(tr("Branch saved"))

    def show_branch_menu(self, branch_id: str, global_position: QPoint) -> None:
        try:
            branch = self.store.get_branch(branch_id)
        except StoreError:
            return
        menu = QMenu(self)
        edit_action = menu.addAction(
            svg_icon("edit", theme.INK_SOFT, 15), tr("Configure branch…")
        )
        delete_action = None
        if branch.id != ROOT_BRANCH_ID:
            menu.addSeparator()
            delete_action = menu.addAction(
                svg_icon("trash", theme.DANGER, 15), tr("Delete branch")
            )
        chosen = menu.exec_(global_position)
        if chosen is edit_action:
            self.edit_branch(branch_id)
        elif delete_action is not None and chosen is delete_action:
            self._delete_branch_with_confirmation(branch_id)

    def _subtree_ids(self, branch_id: str) -> set[str]:
        result: set[str] = set()
        stack = [branch_id]
        while stack:
            current = stack.pop()
            if current in result:
                continue
            result.add(current)
            stack.extend(b.id for b in self.store.branches if b.parent_branch_id == current)
        return result

    def _delete_branch_with_confirmation(self, branch_id: str) -> None:
        try:
            branch = self.store.get_branch(branch_id)
        except StoreError:
            return
        if branch.id == ROOT_BRANCH_ID:
            self.show_toast(tr("The root branch cannot be deleted"), icon_name="info")
            return
        branch_count, message_count = self.store.deletion_stats(branch_id)
        messages_text = plural_text(message_count, "message")
        if branch_count > 1:
            text = (
                tr(
                    "The branch “{name}” and its nested branches ({count} in total) will "
                    "be deleted together with messages: {messages}. This action cannot "
                    "be undone.",
                    name=branch.name,
                    count=branch_count,
                    messages=messages_text,
                )
            )
        else:
            text = (
                tr(
                    "The branch “{name}” will be deleted together with messages: "
                    "{messages}. This action cannot be undone.",
                    name=branch.name,
                    messages=messages_text,
                )
            )
        confirmed = ChoiceDialog.ask(
            self,
            tr("Delete branch?"),
            text,
            confirm_text=tr("Delete branch"),
            cancel_text=tr("Cancel"),
            icon_name="trash",
            danger=True,
        )
        if not confirmed:
            return
        subtree = self._subtree_ids(branch_id)
        parent_id = branch.parent_branch_id or ROOT_BRANCH_ID
        was_inside = self.current_branch_id in subtree
        try:
            removed_branches, removed_messages = self.store.delete_branch(branch_id)
        except StoreError as exc:
            self.show_toast(str(exc), icon_name="warning")
            return
        except OSError:
            self.show_toast(
                tr("Could not delete the branch: data could not be written to disk."),
                icon_name="warning",
            )
            return
        if was_inside:
            self.current_branch_id = parent_id
        self.refresh(scroll="bottom" if was_inside else "keep")
        self.show_toast(
            tr(
                "Deleted: {branches}, {messages}",
                branches=plural_text(removed_branches, "branch"),
                messages=plural_text(removed_messages, "message"),
            )
        )

    # ------------------------------------------------------------------ персонажи
    def open_characters(self) -> None:
        if self._characters_dialog is None:
            dialog = CharacterDialog(self.store, self)
            dialog.charactersChanged.connect(self._on_characters_changed)
            self._characters_dialog = dialog
        self._characters_dialog.show()
        self._characters_dialog.raise_()
        self._characters_dialog.activateWindow()

    def open_rpy_export(self) -> None:
        dialog = RpyExportDialog(self.store, self)
        dialog.exec_()
        if dialog.exported_path:
            self.show_toast(tr("Ren’Py script saved"))
        if dialog.characters_requested:
            QTimer.singleShot(0, self.open_characters)

    # ------------------------------------------------------------------ язык интерфейса
    def _on_language_requested(self, language: str) -> None:
        if language == get_language():
            return
        if not self._language_change_allowed():
            return
        QTimer.singleShot(0, lambda: self._apply_language(language))

    def _language_change_allowed(self) -> bool:
        dialog = self._characters_dialog
        if dialog is not None and dialog.isVisible():
            self.show_toast(
                tr("Close the Characters window before changing the language."),
                icon_name="info",
            )
            return False
        return True

    def _apply_language(self, language: str) -> None:
        """Rebuild the interface in another language, keeping the draft and position."""
        if language == get_language() or not self._language_change_allowed():
            return
        draft = self.composer.text()
        save_failed = False
        set_language(language)
        try:
            save_language(self.store.data_dir, language)
        except OSError:
            save_failed = True
        if self._characters_dialog is not None:
            self._characters_dialog._dirty = False
            self._characters_dialog.close()
            self._characters_dialog.deleteLater()
            self._characters_dialog = None
        old_central = self.takeCentralWidget()
        if old_central is not None:
            old_central.hide()
            old_central.deleteLater()
        self.setWindowTitle(tr("RenPad — branching dialogues"))
        self._build_ui()
        self._connect_signals()
        self.refresh(scroll="bottom")
        if draft:
            self.composer.set_text(draft)
        self._initial_focus()
        if save_failed:
            self.show_toast(
                tr("Language changed, but the preference could not be saved."),
                icon_name="warning",
            )
        else:
            self.show_toast(
                tr(
                    "Language changed to {language}.",
                    language=language_name(language),
                )
            )

    # ------------------------------------------------------------------ тема интерфейса
    def _on_theme_requested(self, theme_name: str) -> None:
        if theme_name == theme.current_theme():
            return
        if not self._theme_change_allowed():
            return
        QTimer.singleShot(0, lambda: self._apply_theme(theme_name))

    def _theme_change_allowed(self) -> bool:
        dialog = self._characters_dialog
        if dialog is not None and dialog.isVisible():
            self.show_toast(
                tr("Close the Characters window before changing the theme."),
                icon_name="info",
            )
            return False
        return True

    def _apply_theme(self, theme_name: str) -> None:
        """Switch the palette and rebuild the window, keeping draft and position."""
        if theme_name == theme.current_theme() or not self._theme_change_allowed():
            return
        draft = self.composer.text()
        scroll_value = self.chat.scroll.verticalScrollBar().value()
        save_failed = False
        theme.set_theme(theme_name)
        try:
            theme.save_theme(self.store.data_dir, theme_name)
        except OSError:
            save_failed = True
        if self._characters_dialog is not None:
            self._characters_dialog._dirty = False
            self._characters_dialog.close()
            self._characters_dialog.deleteLater()
            self._characters_dialog = None
        old_central = self.takeCentralWidget()
        if old_central is not None:
            old_central.hide()
            old_central.deleteLater()
        self.setWindowTitle(tr("RenPad — branching dialogues"))
        self._build_ui()
        self._connect_signals()
        self.refresh(scroll="keep")
        if draft:
            self.composer.set_text(draft)
        QTimer.singleShot(
            60,
            lambda value=scroll_value: self.chat.scroll.verticalScrollBar().setValue(
                min(value, self.chat.scroll.verticalScrollBar().maximum())
            ),
        )
        self._initial_focus()
        if save_failed:
            self.show_toast(
                tr("Theme changed, but the preference could not be saved."),
                icon_name="warning",
            )
        else:
            self.show_toast(
                tr("Dark theme enabled")
                if theme.current_theme() == "dark"
                else tr("Light theme enabled")
            )

    def _on_characters_changed(self) -> None:
        if self.store.find_character(self.current_author_id) is None:
            self.current_author_id = self.store.characters[0].id if self.store.characters else None
        self.refresh(scroll="keep")

    # ------------------------------------------------------------------ уведомления и окно
    def show_toast(self, text: str, *, icon_name: str = "check-circle") -> None:
        self.toast.show_message(text, icon_name=icon_name)
        self.toast.adjustSize()
        self._position_toast()
        QTimer.singleShot(50, self._position_toast)

    def _position_toast(self) -> None:
        if not self.toast.isVisible():
            return
        central = self.centralWidget()
        self.toast.adjustSize()
        composer_top = self.composer.mapTo(central, QPoint(0, 0)).y()
        x = (central.width() - self.toast.width()) // 2
        y = composer_top - self.toast.height() - 14
        self.toast.move(max(16, x), max(16, y))
        self.toast.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.toast.isVisible():
            self._position_toast()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._characters_dialog is not None and self._characters_dialog.isVisible():
            if not self._characters_dialog.close():
                event.ignore()
                return
        super().closeEvent(event)

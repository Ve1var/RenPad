"""Окно импорта истории RenPad в сценарий Ren'Py (.rpy)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QRectF, QSize, QStandardPaths, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPainter, QPen
from PyQt5.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .icons import draw_icon, svg_icon
from .i18n import plural_text, tr
from .rpy_export import (
    RpyExportError,
    build_relationships_rpy,
    build_rpy,
    condition_limit_issues,
    export_stats,
    relationships_path_for,
    story_uses_relationships,
    unreachable_messages,
    validate_export,
    write_relationships_rpy,
    write_rpy,
)
from .utils import condition_issue_text, format_unreachable_warning
from .widgets import VectorIcon


def _mono_font() -> QFont:
    available = set(QFontDatabase().families())
    for family in ("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Liberation Mono", "Courier New"):
        if family in available:
            font = QFont(family)
            font.setPixelSize(12)
            font.setStyleHint(QFont.Monospace)
            return font
    font = QFont(theme.MONO_FAMILY)
    font.setStyleHint(QFont.Monospace)
    font.setPixelSize(12)
    return font


class VectorCheckBox(QWidget):
    """Флажок с векторной галочкой: без растровых изображений в QSS."""

    toggled = pyqtSignal(bool)

    def __init__(self, text: str, checked: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._text = text
        self._checked = checked
        self._hovered = False
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(28)
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance(text) + 40)
        self.setAccessibleName(text)
        self.setToolTip(text)

    def isChecked(self) -> bool:  # noqa: N802
        return self._checked

    def setChecked(self, checked: bool) -> None:  # noqa: N802
        checked = bool(checked)
        if checked == self._checked:
            return
        self._checked = checked
        self.update()
        self.toggled.emit(checked)

    def toggle(self) -> None:
        self.setChecked(not self._checked)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.setFocus(Qt.MouseFocusReason)
            self.toggle()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Space, Qt.Key_Select):
            self.toggle()
            event.accept()
            return
        super().keyPressEvent(event)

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
        box = QRectF(1, (self.height() - 20) / 2, 20, 20)
        if self._checked:
            painter.setPen(QPen(QColor(theme.PINE), 1.2))
            painter.setBrush(QColor(theme.PINE))
            painter.drawRoundedRect(box, 6, 6)
            draw_icon(
                painter,
                "check",
                QRectF(box.left() + 3.5, box.top() + 3.5, 13, 13),
                "#FFFDF8",
                stroke_width=2.2,
            )
        else:
            border = QColor(
                theme.PINE
                if self.isEnabled() and (self._hovered or self.hasFocus())
                else theme.LINE
            )
            painter.setPen(QPen(border, 1.4))
            painter.setBrush(QColor(theme.SURFACE))
            painter.drawRoundedRect(box, 6, 6)
        if self.hasFocus():
            painter.setPen(QPen(QColor(70, 120, 99, 120), 1.0, Qt.DotLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(box.adjusted(-2.5, -2.5, 2.5, 2.5), 8, 8)
        painter.setFont(theme.make_font(13))
        painter.setPen(
            QColor(theme.INK_SOFT if self.isEnabled() else theme.MUTED_LIGHT)
        )
        painter.drawText(
            QRectF(32, 0, max(0, self.width() - 34), self.height()),
            int(Qt.AlignLeft | Qt.AlignVCenter),
            self._text,
        )
        painter.end()


class PreviewTabs(QFrame):
    """Two rounded preview tabs built from ordinary checkable buttons."""

    currentChanged = pyqtSignal(int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("rpyPreviewTabs")
        self.setFixedHeight(246)
        self._current_index = -1
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self._tab_row = QHBoxLayout()
        self._tab_row.setContentsMargins(0, 0, 0, 0)
        self._tab_row.setSpacing(6)
        self._tab_row.addStretch(1)
        self.buttons: list[QPushButton] = []
        self.stack = QStackedWidget(self)
        self.stack.setObjectName("rpyPreviewStack")
        layout.addLayout(self._tab_row)
        layout.addWidget(self.stack, 1)

    def addTab(self, widget: QWidget, label: str) -> int:  # noqa: N802
        index = self.stack.addWidget(widget)
        button = QPushButton(label, self)
        button.setObjectName("previewTabButton")
        button.setCheckable(True)
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.TabFocus)
        button.setAutoDefault(False)
        button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        button.clicked.connect(
            lambda _checked=False, tab_index=index: self.setCurrentIndex(tab_index)
        )
        self.buttons.append(button)
        self._tab_row.insertWidget(self._tab_row.count() - 1, button)
        if index == 0:
            self.setCurrentIndex(0)
        return index

    def count(self) -> int:
        return self.stack.count()

    def currentIndex(self) -> int:  # noqa: N802
        return self._current_index

    def currentWidget(self):  # noqa: N802
        return self.stack.currentWidget()

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        if index < 0 or index >= self.stack.count():
            return
        changed = index != self._current_index
        self._current_index = index
        self.stack.setCurrentIndex(index)
        for button_index, button in enumerate(self.buttons):
            button.setChecked(button_index == index)
        if changed:
            self.currentChanged.emit(index)


class RpyExportDialog(QDialog):
    """Предпросмотр и сохранение сценария Ren'Py."""

    exported = pyqtSignal(str)
    charactersRequested = pyqtSignal()

    def __init__(self, store, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.store = store
        self.exported_path: Optional[str] = None
        self.characters_requested = False
        self._issues: list[str] = []

        self.setObjectName("rpyExportDialog")
        self.setWindowTitle(tr("Import into Ren’Py"))
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setModal(True)
        self.setFixedWidth(660)
        self._build_ui()
        self._refresh()

    def _fit_height(self) -> None:
        """Подобрать высоту окна под переносы текста в подсказках и ошибках.

        QDialog для верхнеуровневой раскладки не всегда учитывает heightForWidth
        у QLabel с переносом, из-за чего подсказка могла наезжать на предпросмотр.
        """
        layout = self.layout()
        if layout is None:
            return
        width = self.width() or 660
        height = layout.heightForWidth(width)
        if height < 0:
            height = layout.sizeHint().height()
        target = max(360, int(height))
        if self.minimumHeight() != target or self.maximumHeight() != target:
            self.setFixedHeight(target)

    def _schedule_fit_height(self) -> None:
        self._fit_height()
        QTimer.singleShot(0, self._fit_height)

    # ------------------------------------------------------------------ интерфейс
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 20)
        layout.setSpacing(0)

        caption = QLabel(tr("IMPORT INTO REN’PY"))
        caption.setObjectName("sectionCaption")
        caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.1))
        layout.addWidget(caption)
        layout.addSpacing(4)
        title = QLabel(tr("Story and relationships — into .rpy"))
        title.setObjectName("dialogTitle")
        title.setFont(theme.make_font(28, QFont.Bold, serif=True))
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addSpacing(4)
        subtitle = QLabel(
            tr(
                "Characters, relationships, dialogue and choices are transferred. "
                "Backgrounds, images and sound are not added to the script."
            )
        )
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setFont(theme.make_font(13))
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        layout.addSpacing(13)

        stats_panel = QFrame()
        stats_panel.setObjectName("rpyStatsPanel")
        stats_layout = QHBoxLayout(stats_panel)
        stats_layout.setContentsMargins(14, 9, 14, 9)
        stats_layout.setSpacing(7)
        self.characters_stat = self._add_stat(stats_layout, "users", "0")
        stats_layout.addStretch(1)
        self.branches_stat = self._add_stat(stats_layout, "branch", "0")
        stats_layout.addStretch(1)
        self.messages_stat = self._add_stat(stats_layout, "message", "0")
        layout.addWidget(stats_panel)
        layout.addSpacing(10)

        files_caption = QLabel(tr("FILES TO EXPORT"))
        files_caption.setObjectName("fieldLabel")
        files_caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.0))
        layout.addWidget(files_caption)
        layout.addSpacing(3)
        self.story_checkbox = VectorCheckBox(
            tr("Story (dialogue, branches, conditions)"), True, self
        )
        self.story_checkbox.toggled.connect(self._on_option_changed)
        layout.addWidget(self.story_checkbox)
        self.relationships_checkbox = VectorCheckBox(
            tr("Characters and relationships (trust variables)"),
            bool(self.store.story_characters()),
            self,
        )
        self.relationships_checkbox.toggled.connect(self._on_option_changed)
        layout.addWidget(self.relationships_checkbox)
        self.file_warning_label = QLabel("")
        self.file_warning_label.setObjectName("warningLabel")
        self.file_warning_label.setFont(theme.make_font(11))
        self.file_warning_label.setWordWrap(True)
        self.file_warning_label.hide()
        layout.addWidget(self.file_warning_label)
        self.unreachable_warning_label = QLabel("")
        self.unreachable_warning_label.setObjectName("warningLabel")
        self.unreachable_warning_label.setFont(theme.make_font(11))
        self.unreachable_warning_label.setWordWrap(True)
        self.unreachable_warning_label.setContentsMargins(0, 4, 0, 0)
        self.unreachable_warning_label.hide()
        layout.addWidget(self.unreachable_warning_label)
        self.condition_warning_label = QLabel("")
        self.condition_warning_label.setObjectName("warningLabel")
        self.condition_warning_label.setFont(theme.make_font(11))
        self.condition_warning_label.setWordWrap(True)
        self.condition_warning_label.setContentsMargins(0, 4, 0, 0)
        self.condition_warning_label.hide()
        layout.addWidget(self.condition_warning_label)
        layout.addSpacing(6)

        self.start_checkbox = VectorCheckBox(
            tr("Add label start (for a new project)"), True, self
        )
        self.start_checkbox.toggled.connect(self._on_option_changed)
        layout.addWidget(self.start_checkbox)
        layout.addSpacing(9)

        preview_header = QHBoxLayout()
        preview_header.setContentsMargins(0, 0, 0, 0)
        preview_caption = QLabel(tr("PREVIEW .RPY"))
        preview_caption.setObjectName("fieldLabel")
        preview_caption.setFont(theme.make_font(10, QFont.Bold, letter_spacing=1.0))
        preview_note = QLabel(tr("story · characters · relationships"))
        preview_note.setObjectName("fieldHint")
        preview_note.setFont(theme.make_font(11))
        preview_header.addWidget(preview_caption)
        preview_header.addStretch(1)
        preview_header.addWidget(preview_note)
        layout.addLayout(preview_header)
        layout.addSpacing(5)

        self.preview_tabs = PreviewTabs()
        self.story_preview = QPlainTextEdit()
        self.relationships_preview = QPlainTextEdit()
        for editor, accessible_name in (
            (self.story_preview, tr("Ren’Py story script preview")),
            (self.relationships_preview, tr("Ren’Py relationships script preview")),
        ):
            editor.setObjectName("rpyPreview")
            editor.setReadOnly(True)
            editor.setLineWrapMode(QPlainTextEdit.NoWrap)
            editor.setFont(_mono_font())
            editor.setAccessibleName(accessible_name)
            editor.setToolTip(
                tr("The full text of the future .rpy. You can select and copy it.")
            )
        self.preview = self.story_preview
        self.preview_tabs.addTab(self.story_preview, tr("Story"))
        self.preview_tabs.addTab(
            self.relationships_preview, tr("Characters and relationships")
        )
        layout.addWidget(self.preview_tabs)
        layout.addSpacing(8)

        self.error_panel = QFrame()
        self.error_panel.setObjectName("rpyErrorPanel")
        error_layout = QVBoxLayout(self.error_panel)
        error_layout.setContentsMargins(12, 9, 12, 9)
        error_layout.setSpacing(7)
        self.error_label = QLabel("")
        self.error_label.setObjectName("errorLabel")
        self.error_label.setTextFormat(Qt.PlainText)
        self.error_label.setFont(theme.make_font(12))
        self.error_label.setWordWrap(True)
        self.error_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        error_layout.addWidget(self.error_label)
        self.fix_button = QPushButton(tr("Fix characters"))
        self.fix_button.setObjectName("secondaryButton")
        self.fix_button.setIcon(svg_icon("users", theme.INK_SOFT, 15))
        self.fix_button.setIconSize(QSize(15, 15))
        self.fix_button.setCursor(Qt.PointingHandCursor)
        self.fix_button.setAutoDefault(False)
        self.fix_button.setMinimumHeight(34)
        self.fix_button.clicked.connect(self._request_characters)
        error_layout.addWidget(self.fix_button, 0, Qt.AlignLeft)
        self.error_panel.hide()
        layout.addWidget(self.error_panel)

        self.success_panel = QFrame()
        self.success_panel.setObjectName("rpySuccessPanel")
        success_layout = QHBoxLayout(self.success_panel)
        success_layout.setContentsMargins(12, 9, 12, 9)
        success_layout.setSpacing(9)
        success_layout.addWidget(VectorIcon("check-circle", theme.SUCCESS, 19), 0, Qt.AlignTop)
        success_text = QVBoxLayout()
        success_text.setSpacing(2)
        self.success_label = QLabel(tr("Script saved"))
        self.success_label.setObjectName("rpySuccessText")
        self.success_label.setFont(theme.make_font(12, QFont.DemiBold))
        self.success_path = QLabel("")
        self.success_path.setObjectName("rpySavedPath")
        self.success_path.setFont(theme.make_font(11))
        self.success_path.setWordWrap(True)
        self.success_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        success_text.addWidget(self.success_label)
        success_text.addWidget(self.success_path)
        success_layout.addLayout(success_text, 1)
        self.success_panel.hide()
        layout.addWidget(self.success_panel)

        self.io_error_label = QLabel("")
        self.io_error_label.setObjectName("errorLabel")
        self.io_error_label.setFont(theme.make_font(12))
        self.io_error_label.setWordWrap(True)
        self.io_error_label.hide()
        layout.addWidget(self.io_error_label)

        self.hint_label = QLabel("")
        self.hint_label.setObjectName("rpyHint")
        self.hint_label.setFont(theme.make_font(12))
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)
        self.import_note_label = QLabel(
            tr(
                "When re-importing changed scripts, first delete the old "
                "RenPad-imported story and relationships .rpy files from the "
                "project. This applies only to RenPad imports, not to other "
                "project files."
            )
        )
        self.import_note_label.setObjectName("fieldHint")
        self.import_note_label.setFont(theme.make_font(11))
        self.import_note_label.setWordWrap(True)
        layout.addWidget(self.import_note_label)
        layout.addSpacing(12)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.cancel_button = QPushButton(tr("Cancel"))
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setCursor(Qt.PointingHandCursor)
        self.cancel_button.setMinimumHeight(40)
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.save_button = QPushButton(tr("Save .rpy…"))
        self.save_button.setObjectName("primaryButton")
        self.save_button.setIcon(svg_icon("file-code", "#FFFDF8", 16))
        self.save_button.setIconSize(QSize(16, 16))
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.setMinimumHeight(40)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._choose_and_export)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

    def _add_stat(self, layout: QHBoxLayout, icon_name: str, initial: str) -> QLabel:
        layout.addWidget(VectorIcon(icon_name, theme.PINE, 16), 0, Qt.AlignVCenter)
        label = QLabel(initial)
        label.setObjectName("rpyStat")
        label.setFont(theme.make_font(12, QFont.DemiBold))
        layout.addWidget(label, 0, Qt.AlignVCenter)
        return label

    # ------------------------------------------------------------------ состояние
    def _refresh(self) -> None:
        stats = export_stats(self.store)
        self.characters_stat.setText(
            plural_text(stats.characters, "character")
        )
        self.branches_stat.setText(
            plural_text(stats.branches, "branch")
        )
        self.messages_stat.setText(
            plural_text(stats.messages, "message")
        )
        has_relationships = bool(self.store.story_characters())
        uses_relationships = story_uses_relationships(self.store)
        story_checked = self.story_checkbox.isChecked()
        relationships_required = (
            story_checked and uses_relationships and has_relationships
        )
        self.relationships_checkbox.blockSignals(True)
        if not has_relationships:
            self.relationships_checkbox.setChecked(False)
        elif relationships_required:
            self.relationships_checkbox.setChecked(True)
        self.relationships_checkbox.setEnabled(
            has_relationships and not relationships_required
        )
        self.relationships_checkbox.blockSignals(False)
        relationships_checked = self.relationships_checkbox.isChecked()
        self._issues = validate_export(self.store)
        self.io_error_label.hide()
        if self._issues:
            first_issue = f"• {self._issues[0]}"
            remaining = len(self._issues) - 1
            if remaining:
                first_issue += (
                    "\n"
                    + tr(
                        "…and {problems} more. The full list is in the preview above.",
                        problems=plural_text(remaining, "problem"),
                    )
                )
            self.error_label.setText(
                tr(
                    "The script cannot be built yet. Fix the character roles — "
                    "the generator builds renpad_char_<role> define names from them:"
                )
                + "\n"
                + first_issue
            )
            self.error_panel.show()
            self.save_button.setEnabled(False)
            preview_lines = [
                tr("# Export is not possible yet."),
                tr("# Fix the character roles:"),
            ]
            preview_lines.extend(f"# • {issue}" for issue in self._issues)
            preview_text = "\n".join(preview_lines) + "\n"
            self.story_preview.setPlainText(preview_text)
            self.relationships_preview.setPlainText(preview_text)
        else:
            self.error_panel.hide()
            self.save_button.setEnabled(story_checked or relationships_checked)
            story_text = (
                tr("# Story export is disabled.")
                if not story_checked
                else ""
            )
            relationships_text = (
                tr("# Characters and relationships export is disabled.")
                if not relationships_checked
                else ""
            )
            if not has_relationships and not relationships_checked:
                relationships_text = tr("# No story characters.")
            try:
                if story_checked:
                    story_text = build_rpy(
                        self.store, include_start=self.start_checkbox.isChecked()
                    )
                if has_relationships and relationships_checked:
                    relationships_text = build_relationships_rpy(self.store)
            except RpyExportError as exc:
                error_text = tr("# Export is not possible yet.") + "\n" + "\n".join(
                    f"# {line}" for line in str(exc).splitlines()
                )
                if story_checked:
                    story_text = error_text
                if relationships_checked:
                    relationships_text = error_text
                self.save_button.setEnabled(False)
                self.error_label.setText(str(exc))
                self.error_label.show()
                self.error_panel.show()
            self.story_preview.setPlainText(story_text)
            self.story_preview.moveCursor(self.story_preview.textCursor().Start)
            self.relationships_preview.setPlainText(relationships_text)
            self.relationships_preview.moveCursor(
                self.relationships_preview.textCursor().Start
            )

        if relationships_required:
            self.file_warning_label.setText(
                tr(
                    "The story uses relationship effects or conditions, so the "
                    "characters and relationships file is required. Both .rpy files "
                    "are exported together: import both into the project's game/ folder."
                )
            )
            self.file_warning_label.show()
        else:
            self.file_warning_label.hide()
        unreachable = unreachable_messages(self.store)
        if unreachable:
            self.unreachable_warning_label.setText(
                format_unreachable_warning(self.store, unreachable)
            )
            self.unreachable_warning_label.show()
        else:
            self.unreachable_warning_label.hide()
        condition_issues = condition_limit_issues(self.store)
        if condition_issues:
            self.condition_warning_label.setText(
                tr(
                    "Some branches require more trust than the character maximum."
                )
                + "\n"
                + "\n".join(
                    condition_issue_text(issue) for issue in condition_issues
                )
            )
            self.condition_warning_label.show()
        else:
            self.condition_warning_label.hide()

        if story_checked and not relationships_checked:
            self.preview_tabs.setCurrentIndex(0)
        elif relationships_checked and not story_checked:
            self.preview_tabs.setCurrentIndex(1)

        if self.start_checkbox.isChecked():
            self.hint_label.setText(
                tr(
                    "You can put the file into the game/ folder of a new Ren’Py project "
                    "and run it. Labels are prefixed with renpad_ so they do not clash "
                    "with your script."
                )
            )
        else:
            self.hint_label.setText(
                tr(
                    "label start is not added. To run the story from an existing project, "
                    "use jump renpad_root or call renpad_root."
                )
            )
        self._schedule_fit_height()

    def _reset_saved_state(self) -> None:
        self.exported_path = None
        self.success_panel.hide()
        self.cancel_button.setText(tr("Cancel"))
        self.save_button.setText(tr("Save .rpy…"))

    def _on_option_changed(self, checked: bool) -> None:
        if self.exported_path is not None:
            self._reset_saved_state()
        self._refresh()

    def _request_characters(self) -> None:
        self.characters_requested = True
        self.charactersRequested.emit()
        self.reject()

    def _default_export_path(self) -> Path:
        documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        base = Path(documents) if documents else Path.home()
        if self.story_checkbox.isChecked():
            return base / "renpad_story.rpy"
        return base / "renpad_relationships.rpy"

    def _ask_export_target(self, title: str, default_path: Path) -> Optional[Path]:
        filename, _selected_filter = QFileDialog.getSaveFileName(
            self,
            title,
            str(default_path),
            tr("Ren’Py script (*.rpy)"),
        )
        if not filename:
            return None
        target = Path(filename)
        if target.suffix.lower() != ".rpy":
            target = target.with_suffix(".rpy")
        return target

    def _choose_and_export(self) -> None:
        if self._issues:
            return
        story_checked = self.story_checkbox.isChecked()
        relationships_checked = self.relationships_checkbox.isChecked()
        if story_checked and story_uses_relationships(self.store):
            # The story cannot run without its trust variables. Even if the
            # checkbox was changed programmatically, export both files.
            relationships_checked = True
        if not (story_checked or relationships_checked):
            return
        story_path: Optional[Path] = None
        relationships_path: Optional[Path] = None
        if story_checked:
            story_path = self._ask_export_target(
                tr("Save Ren’Py script"), self._default_export_path()
            )
            if story_path is None:
                return
        if relationships_checked:
            if story_path is not None:
                default_relationships = relationships_path_for(story_path)
            else:
                default_relationships = self._default_export_path()
            relationships_path = self._ask_export_target(
                tr("Save the relationships file"), default_relationships
            )
            if relationships_path is None:
                return
            if (
                story_path is not None
                and relationships_path.resolve() == story_path.resolve()
            ):
                self.io_error_label.setText(
                    tr("Choose a different file for the relationships.")
                )
                self.io_error_label.show()
                self.success_panel.hide()
                self._schedule_fit_height()
                return
        written: list[Path] = []
        result = None
        try:
            if story_path is not None:
                result = write_rpy(
                    self.store,
                    story_path,
                    include_start=self.start_checkbox.isChecked(),
                )
                written.append(result.path)
            if relationships_path is not None:
                written.append(write_relationships_rpy(self.store, relationships_path))
        except (RpyExportError, OSError) as exc:
            self.io_error_label.setText(
                tr("Could not save .rpy: {error}", error=exc)
            )
            self.io_error_label.show()
            self.success_panel.hide()
            self._schedule_fit_height()
            return
        self.io_error_label.hide()
        self.exported_path = str(written[0])
        if result is not None:
            self.story_preview.setPlainText(result.text)
            self.story_preview.moveCursor(self.story_preview.textCursor().Start)
        if relationships_path is not None:
            self.relationships_preview.setPlainText(build_relationships_rpy(self.store))
            self.relationships_preview.moveCursor(
                self.relationships_preview.textCursor().Start
            )
        summary_lines = [str(path) for path in written]
        if result is not None:
            summary_lines.append(
                f"define: {result.defines} · "
                f"{plural_text(result.branches, 'branch')} · "
                f"{plural_text(result.messages, 'message')}"
            )
        if relationships_path is not None:
            summary_lines.append(
                tr(
                    "relationship variables: {count}",
                    count=len(self.store.story_characters()),
                )
            )
        self.success_label.setText(
            tr("Files saved") if len(written) > 1 else tr("Script saved")
        )
        self.success_path.setText("\n".join(summary_lines))
        self.success_panel.show()
        self.cancel_button.setText(tr("Close"))
        self.save_button.setText(tr("Save again"))
        self.exported.emit(str(written[0]))
        self._schedule_fit_height()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._schedule_fit_height()

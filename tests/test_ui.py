from __future__ import annotations

import json
import os
import shutil
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    )

from PyQt5.QtCore import Qt, QTimer  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402
from PyQt5.QtWidgets import QApplication, QDialog, QLabel  # noqa: E402

from renpad.app import create_application  # noqa: E402
from renpad.demo import populate_demo  # noqa: E402
from renpad.dialogs import BranchDialog, CharacterDialog  # noqa: E402
from renpad.i18n import (  # noqa: E402
    get_language,
    load_language,
    missing_translations,
    reset_missing_translations,
    set_language,
)
from renpad.main_window import MainWindow  # noqa: E402
from renpad.rpy_dialog import RpyExportDialog  # noqa: E402
from renpad.storage import (  # noqa: E402
    BRANCH_CHOICE,
    BRANCH_END,
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    BRANCH_STORY,
    ROOT_BRANCH_ID,
    Store,
)


APP: QApplication = create_application()


class UITestCase(unittest.TestCase):
    language = "ru"

    def setUp(self) -> None:
        temp_root = ROOT / ".test-tmp"
        temp_root.mkdir(exist_ok=True)
        self.data_dir = temp_root / f"renpad-ui-{uuid.uuid4().hex[:10]}"
        self.data_dir.mkdir()
        set_language(self.language)
        reset_missing_translations()
        self.store = Store(self.data_dir, seed_if_new=True)
        self.alice, self.bob = self.store.characters
        self.widgets: list = []

    def tearDown(self) -> None:
        for widget in reversed(self.widgets):
            try:
                if hasattr(widget, "_dirty"):
                    widget._dirty = False
                widget.close()
                widget.deleteLater()
            except RuntimeError:
                pass
        QTest.qWait(25)
        missing = missing_translations()
        if missing:
            self.fail("Missing Russian translations: " + "; ".join(missing))
        shutil.rmtree(self.data_dir, ignore_errors=True)

    # -------------------------------------------------------------- помощники
    def show_window(self, width: int = 1280, height: int = 840) -> MainWindow:
        window = MainWindow(self.store)
        self.widgets.append(window)
        window.resize(width, height)
        window.show()
        QTest.qWait(90)
        return window

    def wait(self, milliseconds: int = 70) -> None:
        QTest.qWait(milliseconds)

    def raw(self) -> dict:
        return json.loads((self.data_dir / "data.json").read_text(encoding="utf-8"))

    def add_three_branches(self):
        self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Первый корневой тезис.")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Второй корневой тезис.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка истории.")
        b1 = self.store.create_branch(anchor.id, "Тропа к маяку", "#3F7C85")
        b2 = self.store.create_branch(anchor.id, "Лесная тропа", "#5E7D4F")
        b3 = self.store.create_branch(anchor.id, "Тропа вдоль реки", "#BF5A43")
        m1 = self.store.add_message(b1.id, self.bob.id, "Сообщение первой ветки.")
        m2 = self.store.add_message(b2.id, self.alice.id, "Сообщение второй ветки.")
        m3 = self.store.add_message(b3.id, self.bob.id, "Сообщение третьей ветки.")
        return anchor, (b1, b2, b3), (m1, m2, m3)


class MainWindowTests(UITestCase):
    def test_empty_state_and_initial_controls(self) -> None:
        window = self.show_window()
        self.assertEqual(len(self.store.messages), 0)
        self.assertIsNotNone(window.chat.empty_state)
        self.assertEqual(window.chat.visible_ids, [])
        self.assertEqual(len(window.sidebar.items), 1)
        self.assertEqual(window.composer.combo.count(), 2)
        self.assertTrue(window.composer.combo.isEnabled())
        self.assertTrue(window.composer.send_button.isEnabled())
        self.assertIn("Основная ветка", window.header.title_label.text())
        self.assertIn("Основная ветка", window.sidebar.items[ROOT_BRANCH_ID].title_label.text())

    def test_composer_send_persists_message_author_and_color(self) -> None:
        window = self.show_window()
        window.composer.combo.setCurrentIndex(1)
        self.wait(20)
        self.assertEqual(window.current_author_id, self.bob.id)
        window.composer.set_text("Привет, RenPad!\nВторая строка.")
        self.wait(20)
        self.assertEqual(window.composer.text(), "Привет, RenPad!\nВторая строка.")
        window.composer.send_button.click()
        self.wait()

        self.assertEqual(len(self.store.messages), 1)
        message = self.store.messages[0]
        self.assertEqual(message.text, "Привет, RenPad!\nВторая строка.")
        self.assertEqual(message.author_id, self.bob.id)
        self.assertEqual(message.author["name"], "Маяк")
        self.assertEqual(message.author["color"], self.bob.color)
        self.assertEqual(message.author["glyph"], "moon")
        self.assertEqual(window.composer.text(), "")
        self.assertIn(message.id, window.chat.cards)
        self.assertIn(message.id, window.chat.visible_ids)
        self.assertTrue(window.toast.isVisible())

        saved = self.raw()["messages"][0]
        self.assertEqual(saved["text"], "Привет, RenPad!\nВторая строка.")
        self.assertEqual(saved["author"]["name"], "Маяк")
        self.assertEqual(saved["author"]["color"], self.bob.color)
        self.assertEqual(saved["branch_id"], ROOT_BRANCH_ID)
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.messages[0].text, "Привет, RenPad!\nВторая строка.")
        self.assertEqual(reloaded.messages[0].author, self.store.messages[0].author)

    def test_enter_sends_and_shift_enter_adds_newline(self) -> None:
        window = self.show_window()
        window.composer.input.setFocus()
        QTest.keyClicks(window.composer.input, "First line")
        QTest.keyClick(window.composer.input, Qt.Key_Return, Qt.ShiftModifier)
        QTest.keyClicks(window.composer.input, "Second line")
        self.wait(15)
        self.assertEqual(window.composer.text(), "First line\nSecond line")
        QTest.keyClick(window.composer.input, Qt.Key_Return)
        self.wait()
        self.assertEqual(len(self.store.messages), 1)
        self.assertEqual(self.store.messages[0].text, "First line\nSecond line")

    def test_copy_and_edit_message_with_autosave(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Исходный текст для копирования.")
        window = self.show_window()
        window.refresh(scroll="bottom")
        self.wait()
        card = window.chat.cards[message.id]
        card.copy_button.click()
        self.wait(20)
        self.assertEqual(QApplication.clipboard().text(), "Исходный текст для копирования.")
        self.assertEqual(card.copy_button.text(), "Скопировано")

        card.edit_button.click()
        self.wait(20)
        self.assertTrue(card.editor.isVisible())
        self.assertFalse(card.normal_actions.isVisible())
        card.editor.setPlainText("Отредактированный текст.")
        card.save_edit_button.click()
        self.wait()

        saved = self.store.get_message(message.id)
        self.assertEqual(saved.text, "Отредактированный текст.")
        self.assertIsNotNone(saved.edited_at)
        self.assertEqual(self.raw()["messages"][0]["text"], "Отредактированный текст.")
        self.assertIsNotNone(self.raw()["messages"][0]["edited_at"])
        updated_card = window.chat.cards[message.id]
        self.assertEqual(updated_card.text_label.text(), "Отредактированный текст.")
        self.assertEqual(QApplication.clipboard().text(), "Исходный текст для копирования.")

        # Пустой текст не сохраняется, редактор остаётся открытым с подсказкой.
        updated_card.edit_button.click()
        self.wait(20)
        updated_card.editor.setPlainText("   \n ")
        updated_card.save_edit_button.click()
        self.wait(20)
        self.assertEqual(self.store.get_message(message.id).text, "Отредактированный текст.")
        self.assertTrue(updated_card.error_label.isVisible())
        self.assertTrue(updated_card._editing)
        self.assertEqual(self.raw()["messages"][0]["text"], "Отредактированный текст.")

        # Отмена возвращает исходный текст без записи на диск.
        updated_card.cancel_edit_button.click()
        self.wait(20)
        self.assertFalse(updated_card._editing)
        self.assertTrue(updated_card.text_label.isVisible())
        self.assertEqual(updated_card.text_label.text(), "Отредактированный текст.")

    def test_three_branch_buttons_switch_branches_and_sidebar_updates(self) -> None:
        anchor, (b1, b2, b3), (m1, m2, m3) = self.add_three_branches()
        window = self.show_window()
        window.refresh(scroll="bottom")
        self.wait()

        bar = window.chat.bars[anchor.id]
        self.assertEqual(len(bar.chips), 3)
        self.assertEqual({c.text() for c in bar.chips}, {b1.name, b2.name, b3.name})
        self.assertIsNone(bar.active_child_id)
        self.assertEqual(len(window.sidebar.items), 4)
        for branch in (b1, b2, b3):
            self.assertIn(branch.id, window.sidebar.items)
        self.assertEqual(window.sidebar.total_label.text(), "4")
        self.assertNotIn(m1.id, window.chat.visible_ids)
        self.assertNotIn(m2.id, window.chat.visible_ids)
        self.assertNotIn(m3.id, window.chat.visible_ids)

        def chip(branch_id: str):
            current_bar = window.chat.bars[anchor.id]
            return next(c for c in current_bar.chips if c.property("branchId") == branch_id)

        chip(b1.id).click()
        self.wait()
        self.assertEqual(window.current_branch_id, b1.id)
        self.assertIn(m1.id, window.chat.visible_ids)
        self.assertNotIn(m2.id, window.chat.visible_ids)
        self.assertEqual(window.chat.bars[anchor.id].active_child_id, b1.id)
        self.assertTrue(window.sidebar.items[b1.id].active)
        self.assertIn("Тропа к маяку", window.header.title_label.text())
        self.assertEqual(window.header.meta_label.text().split("  ·  ")[0], "1 сообщение")

        # Другая кнопка закрывает прежнюю ветку и открывает новую.
        chip(b2.id).click()
        self.wait()
        self.assertEqual(window.current_branch_id, b2.id)
        self.assertIn(m2.id, window.chat.visible_ids)
        self.assertNotIn(m1.id, window.chat.visible_ids)
        self.assertNotIn(m1.id, window.chat.cards)
        self.assertEqual(window.chat.bars[anchor.id].active_child_id, b2.id)
        self.assertTrue(window.sidebar.items[b2.id].active)
        self.assertFalse(window.sidebar.items[b1.id].active)

        # Боковой список — быстрый переход к любой ветке.
        item = window.sidebar.items[b3.id]
        QTest.mouseClick(item, Qt.LeftButton, pos=item.rect().center())
        self.wait()
        self.assertEqual(window.current_branch_id, b3.id)
        self.assertIn(m3.id, window.chat.visible_ids)
        self.assertNotIn(m2.id, window.chat.visible_ids)
        self.assertTrue(window.sidebar.items[b3.id].active)
        self.assertEqual(window.chat.bars[anchor.id].active_child_id, b3.id)

        # Новые ветки появляются в сайдбаре и под своим сообщением.
        window.select_branch(ROOT_BRANCH_ID)
        self.wait()
        extra = self.store.create_branch(anchor.id, "Четвёртая ветка", "#7A5EA8")
        extra_msg = self.store.add_message(extra.id, self.alice.id, "Новая ветка на лету.")
        window.refresh(scroll="bottom")
        self.wait()
        self.assertIn(extra.id, window.sidebar.items)
        self.assertEqual(len(window.chat.bars[anchor.id].chips), 4)
        window.select_branch(extra.id)
        self.wait()
        self.assertIn(extra_msg.id, window.chat.visible_ids)
        self.assertTrue(window.sidebar.items[extra.id].active)

    def test_sidebar_places_nested_branches_directly_under_parent(self) -> None:
        root_message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Главная развилка.")
        cafe = self.store.create_branch(root_message.id, "Кафе", "#8A5A44")
        walk = self.store.create_branch(root_message.id, "Пешком", "#2F5D50")
        bus = self.store.create_branch(root_message.id, "На автобусе", "#8A5A44")
        cafe_message = self.store.add_message(cafe.id, self.alice.id, "Что закажем?")
        tea = self.store.create_branch(cafe_message.id, "Чай", "#A87427")
        coffee = self.store.create_branch(cafe_message.id, "Кофе", "#4B5B9A")

        window = self.show_window()
        self.wait(120)
        items = window.sidebar.items
        self.assertEqual(
            list(items),
            [ROOT_BRANCH_ID, cafe.id, tea.id, coffee.id, walk.id, bus.id],
        )
        self.assertEqual(items[tea.id].full_depth, 2)
        self.assertEqual(items[coffee.id].full_depth, 2)
        self.assertLess(items[cafe.id].y(), items[tea.id].y())
        self.assertLess(items[tea.id].y(), items[coffee.id].y())
        self.assertLess(items[coffee.id].y(), items[walk.id].y())
        self.assertLess(items[walk.id].y(), items[bus.id].y())

    def test_click_anchor_message_hides_open_branches(self) -> None:
        anchor, (b1, b2, _b3), (_m1, m2, _m3) = self.add_three_branches()
        nested = self.store.create_branch(m2.id, "Голос за дверью", "#B44F70")
        nested_message = self.store.add_message(nested.id, self.alice.id, "Ответ из глубины.")
        window = self.show_window()
        window.refresh(scroll="bottom")
        self.wait()

        # Открываем вложенную ветку кликом по её кнопке.
        bar = window.chat.bars[anchor.id]
        next(c for c in bar.chips if c.property("branchId") == b2.id).click()
        self.wait()
        nested_bar = window.chat.bars[m2.id]
        self.assertEqual(len(nested_bar.chips), 1)
        nested_bar.chips[0].click()
        self.wait()
        self.assertEqual(window.current_branch_id, nested.id)
        self.assertIn(nested_message.id, window.chat.visible_ids)
        self.assertTrue(window.chat.cards[m2.id].collapsible)
        self.assertIsNotNone(window.chat.cards[m2.id].collapse_hint.parent())

        # Клик по сообщению-развилке скрывает раскрытые под ним ветки.
        card = window.chat.cards[m2.id]
        QTest.mouseClick(card.text_label, Qt.LeftButton)
        self.wait(100)
        self.assertEqual(window.current_branch_id, b2.id)
        self.assertNotIn(nested_message.id, window.chat.visible_ids)
        self.assertIn(m2.id, window.chat.visible_ids)
        self.assertEqual(len(window.chat.bars[m2.id].chips), 1)
        self.assertIsNone(window.chat.bars[m2.id].active_child_id)
        self.assertFalse(window.chat.cards[m2.id].collapsible)
        self.assertTrue(window.sidebar.items[b2.id].active)

        # Аналогично для верхней развилки: клик по её тексту закрывает b2.
        self.assertTrue(window.chat.cards[anchor.id].collapsible)
        QTest.mouseClick(window.chat.cards[anchor.id].text_label, Qt.LeftButton)
        self.wait(100)
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertNotIn(m2.id, window.chat.visible_ids)
        self.assertEqual(len(window.chat.bars[anchor.id].chips), 3)
        self.assertIsNone(window.chat.bars[anchor.id].active_child_id)
        self.assertTrue(window.sidebar.items[ROOT_BRANCH_ID].active)

    def test_create_branch_from_message_end_to_end_and_first_message(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Отсюда начнётся новая ветка.")
        window = self.show_window()
        window.refresh(scroll="bottom")
        self.wait()

        def fill_dialog() -> None:
            dialog = QApplication.activeModalWidget()
            if isinstance(dialog, BranchDialog):
                dialog.name_input.setText("Ветка мечты")
                dialog._set_color("#7A5EA8")
                dialog.save_button.click()

        def abort_dialog() -> None:
            dialog = QApplication.activeModalWidget()
            if isinstance(dialog, QDialog):
                dialog.reject()

        QTimer.singleShot(90, fill_dialog)
        QTimer.singleShot(1800, abort_dialog)
        window.create_branch_from(anchor.id)
        self.wait(100)

        created = next((b for b in self.store.branches if b.name == "Ветка мечты"), None)
        self.assertIsNotNone(created)
        self.assertEqual(created.color, "#7A5EA8")
        self.assertEqual(window.current_branch_id, created.id)
        bar = window.chat.bars[anchor.id]
        self.assertEqual(len(bar.chips), 1)
        self.assertEqual(bar.chips[0].text(), "Ветка мечты")
        self.assertEqual(bar.active_child_id, created.id)
        self.assertIsNotNone(window.chat.empty_branch_hint)
        self.assertEqual(window.header.meta_label.text().split("  ·  ")[0], "0 сообщений")
        self.assertTrue(window.sidebar.items[created.id].active)
        self.assertEqual(self.raw()["branches"][-1]["name"], "Ветка мечты")

        # Первое сообщение превращает пустую ветку в полноценное продолжение.
        window.composer.set_text("Первое сообщение новой ветки.")
        window.composer.send_button.click()
        self.wait(90)
        first_message = self.store.branch_messages(created.id)[0]
        self.assertEqual(first_message.parent_id, anchor.id)
        self.assertEqual(first_message.text, "Первое сообщение новой ветки.")
        self.assertIn(first_message.id, window.chat.visible_ids)
        self.assertIsNone(window.chat.empty_branch_hint)
        current_bar = window.chat.bars[anchor.id]
        self.assertEqual(current_bar.active_child_id, created.id)
        self.assertEqual(current_bar.chips[0].property("branchId"), created.id)
        saved = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(saved.branch_messages(created.id)[0].parent_id, anchor.id)

    def test_scroll_has_no_blank_tail_and_composer_fills_column(self) -> None:
        populate_demo(self.store)
        window = self.show_window(1440, 960)
        lighthouse = next(b for b in self.store.branches if self.store.branch_depth(b.id) == 1)
        window.select_branch(lighthouse.id)
        self.wait(120)

        chat = window.chat
        bottom = max(
            [card.geometry().bottom() for card in chat.cards.values()]
            + [bar.geometry().bottom() for bar in chat.bars.values()]
            + ([chat.exit_hint.geometry().bottom()] if chat.exit_hint is not None else [])
        )
        self.assertLessEqual(abs(chat.content.height() - (bottom + chat.V_MARGIN)), 6)
        scrollbar = chat.scroll.verticalScrollBar()
        self.assertGreater(scrollbar.maximum(), 0)
        self.assertGreater(scrollbar.value(), 0)
        self.assertEqual(window.composer.card.width(), 900)
        self.assertGreater(window.composer.card.width(), window.composer.width() * 0.7)

        # При сужении окна карточки, поле ввода и прокрутка пересчитываются.
        window.resize(1120, 760)
        self.wait(160)
        self.assertEqual(window.composer.card.width(), window.composer.width() - 64)
        bottom = max(
            [card.geometry().bottom() for card in chat.cards.values()]
            + [bar.geometry().bottom() for bar in chat.bars.values()]
            + ([chat.exit_hint.geometry().bottom()] if chat.exit_hint is not None else [])
        )
        self.assertLessEqual(abs(chat.content.height() - (bottom + chat.V_MARGIN)), 6)
        for card in chat.cards.values():
            self.assertGreaterEqual(card.width(), 500)
            self.assertLessEqual(card.geometry().right(), chat.content.width())
        self.assertLessEqual(chat.content.width(), chat.scroll.viewport().width())

    def test_branch_exit_hint_reflects_type_and_target(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        story = self.store.create_branch(
            anchor.id,
            "Сюжетная сцена",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
        )
        self.store.add_message(story.id, self.alice.id, "Текст сюжетной сцены.")
        optional = self.store.create_branch(
            anchor.id,
            "Побочная сцена",
            "#B44F70",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_CHOICE,
        )
        self.store.add_message(optional.id, self.alice.id, "Текст побочной сцены.")
        window = self.show_window()
        window.select_branch(story.id)
        self.wait()
        self.assertIsNotNone(window.chat.exit_hint)
        story_hint = window.chat.exit_hint.accessibleName().casefold()
        self.assertIn("сюжетная ветка", story_hint)
        self.assertIn("основная ветка", story_hint)
        self.assertIn("после выбора", story_hint)

        window.select_branch(optional.id)
        self.wait()
        optional_hint = window.chat.exit_hint.accessibleName().casefold()
        self.assertIn("необязательная сцена", optional_hint)
        self.assertIn("к выбору", optional_hint)
        self.assertIn("основная ветка", optional_hint)

        window.select_branch(ROOT_BRANCH_ID)
        self.wait()
        self.assertIsNone(window.chat.exit_hint)

    def test_empty_characters_disable_sending_and_offer_creation(self) -> None:
        for character in list(self.store.characters):
            self.store.delete_character(character.id)
        window = self.show_window()
        self.wait()
        self.assertIsNone(window.current_author_id)
        self.assertFalse(window.composer.combo.isEnabled())
        self.assertFalse(window.composer.send_button.isEnabled())
        self.assertTrue(window.composer.empty_author_button.isVisible())
        self.assertFalse(window.composer.context_frame.isVisible())
        self.assertTrue(window.chat.empty_state.characters_button.isVisible())
        window.composer.set_text("Не должно отправиться")
        window.composer.send_button.click()
        self.wait(30)
        self.assertEqual(self.store.messages, [])
        # Текст не теряется, пока пользователь создаёт персонажа.
        self.assertEqual(window.composer.text(), "Не должно отправиться")

    def test_open_characters_window_refreshes_composer(self) -> None:
        window = self.show_window()
        window.open_characters()
        self.wait()
        dialog = window._characters_dialog
        self.assertIsNotNone(dialog)
        self.widgets.append(dialog)
        self.assertTrue(dialog.isVisible())
        self.assertFalse(dialog.isModal())
        self.assertIs(dialog.parent(), window)
        self.assertTrue(window.isVisible())

        dialog.new_button.click()
        self.wait(30)
        dialog.name_input.setText("Новый голос")
        dialog.role_input.setText("observer")
        dialog._set_color("#4B5B9A")
        dialog._set_glyph("star")
        dialog.save_button.click()
        self.wait(80)
        new_character = next(c for c in self.store.characters if c.name == "Новый голос")
        labels = [window.composer.combo.itemText(i) for i in range(window.composer.combo.count())]
        self.assertIn("Новый голос", labels)
        self.assertEqual(len(window.sidebar.characters_button.text().split("·")), 2)
        self.assertIn("3", window.sidebar.characters_button.text())

        dialog._dirty = False
        dialog.close()
        self.wait(30)
        self.assertFalse(dialog.isVisible())
        self.assertTrue(window.isVisible())
        self.assertEqual(self.store.get_character(new_character.id).role, "observer")

    def test_header_import_button_exports_rpy_and_keeps_dialog_flow(self) -> None:
        anchor, branches, _messages = self.add_three_branches()
        window = self.show_window()
        window.refresh(scroll="bottom")
        self.wait()
        target_without_suffix = self.data_dir / "game" / "story"
        seen: dict = {}

        def drive_dialog() -> None:
            dialog = QApplication.activeModalWidget()
            if isinstance(dialog, RpyExportDialog):
                seen["dialog"] = dialog
                with patch(
                    "renpad.rpy_dialog.QFileDialog.getSaveFileName",
                    return_value=(
                        str(target_without_suffix),
                        "Сценарий Ren’Py (*.rpy)",
                    ),
                ):
                    dialog.save_button.click()
                seen["exported_path"] = dialog.exported_path
                dialog.accept()

        def abort_dialog() -> None:
            dialog = QApplication.activeModalWidget()
            if isinstance(dialog, QDialog):
                dialog.reject()

        QTimer.singleShot(90, drive_dialog)
        QTimer.singleShot(1800, abort_dialog)
        QTest.mouseClick(window.header.import_button, Qt.LeftButton)
        self.wait(100)

        target = target_without_suffix.with_suffix(".rpy")
        self.assertTrue(target.exists())
        self.assertIn("dialog", seen)
        self.assertEqual(seen["exported_path"], str(target))
        self.assertFalse(seen["dialog"].isVisible())
        text = target.read_text(encoding="utf-8")
        self.assertIn('define iskra = Character("Искра", who_color="#CC6447")', text)
        self.assertIn('define mayak = Character("Маяк", who_color="#3F7C85")', text)
        self.assertIn("    menu:", text)
        self.assertIn('        "Тропа к маяку":\n            jump renpad_branch_1', text)
        self.assertIn('    mayak "Сообщение первой ветки."', text)
        self.assertIn("label start:\n    jump renpad_root", text)
        self.assertTrue(window.toast.isVisible())
        self.assertIn("Ren’Py", window.toast.label.text())

    def test_delete_current_branch_with_confirmation_switches_to_parent(self) -> None:
        anchor, (b1, b2, b3), (m1, _m2, _m3) = self.add_three_branches()
        nested = self.store.create_branch(m1.id, "Вложенная", "#B44F70")
        self.store.add_message(nested.id, self.alice.id, "Вложенное сообщение.")
        window = self.show_window()
        window.select_branch(nested.id)
        self.wait()
        self.assertEqual(window.current_branch_id, nested.id)
        with patch("renpad.main_window.ChoiceDialog.ask", return_value=True):
            window._delete_branch_with_confirmation(b1.id)
        self.wait(90)
        self.assertNotIn(b1.id, window.sidebar.items)
        self.assertNotIn(nested.id, window.sidebar.items)
        self.assertEqual({b.id for b in self.store.branches}, {ROOT_BRANCH_ID, b2.id, b3.id})
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertTrue(window.sidebar.items[ROOT_BRANCH_ID].active)
        self.assertEqual(len(window.chat.bars[anchor.id].chips), 2)
        self.assertEqual(self.raw()["messages"][0]["text"], "Первый корневой тезис.")
        self.assertNotIn("Вложенное сообщение.", [m["text"] for m in self.raw()["messages"]])

        # Отказ в подтверждении ничего не удаляет.
        with patch("renpad.main_window.ChoiceDialog.ask", return_value=False):
            window._delete_branch_with_confirmation(b2.id)
        self.wait(30)
        self.assertIn(b2.id, window.sidebar.items)

    def test_delete_message_from_card_reconnects_chain_and_saves(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Первое сообщение.")
        middle = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Среднее сообщение.")
        last = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Последнее сообщение.")
        window = self.show_window()
        self.wait()
        with patch("renpad.main_window.ChoiceDialog.ask", return_value=True) as ask:
            window.chat.cards[middle.id].delete_button.click()
            self.wait(100)
        self.assertTrue(ask.called)
        self.assertIn("Среднее сообщение", ask.call_args[0][2])
        self.assertEqual([m.id for m in self.store.messages], [first.id, last.id])
        self.assertEqual(self.store.get_message(last.id).parent_id, first.id)
        self.assertNotIn(middle.id, window.chat.cards)
        self.assertIn(last.id, window.chat.visible_ids)
        self.assertIn("Сообщение удалено", window.toast.label.text())
        saved = self.raw()
        self.assertEqual([m["id"] for m in saved["messages"]], [first.id, last.id])
        self.assertEqual(saved["messages"][1]["parent_id"], first.id)

    def test_delete_message_with_branches_cascades_and_switches_to_parent(self) -> None:
        root_message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Удалить это сообщение.")
        root_tail = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Хвост основной ветки.")
        branch = self.store.create_branch(anchor.id, "Ветка", "#3F7C85")
        branch_message = self.store.add_message(branch.id, self.bob.id, "Сообщение ветки.")
        nested = self.store.create_branch(branch_message.id, "Вложенная", "#B44F70")
        self.store.add_message(nested.id, self.alice.id, "Вложенное сообщение.")
        sibling = self.store.create_branch(root_message.id, "Соседняя", "#5E7D4F")
        self.store.add_message(sibling.id, self.alice.id, "Соседнее сообщение.")
        window = self.show_window()
        window.select_branch(nested.id)
        self.wait(120)
        self.assertIn(anchor.id, window.chat.cards)

        with patch("renpad.main_window.ChoiceDialog.ask", return_value=True) as ask:
            window.chat.cards[anchor.id].delete_button.click()
            self.wait(120)
        self.assertIn("2 ветки", ask.call_args[0][2])
        self.assertIn("3 сообщения", ask.call_args[0][2])
        self.assertEqual({b.id for b in self.store.branches}, {ROOT_BRANCH_ID, sibling.id})
        self.assertNotIn(branch.id, window.sidebar.items)
        self.assertNotIn(nested.id, window.sidebar.items)
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertTrue(window.sidebar.items[ROOT_BRANCH_ID].active)
        self.assertNotIn(anchor.id, window.chat.cards)
        self.assertIn(root_tail.id, window.chat.visible_ids)
        self.assertEqual(self.store.get_message(root_tail.id).parent_id, root_message.id)
        self.assertIn("Удалено:", window.toast.label.text())


class CharacterDialogTests(UITestCase):
    def _dialog(self) -> CharacterDialog:
        dialog = CharacterDialog(self.store)
        self.widgets.append(dialog)
        dialog.show()
        self.wait(80)
        return dialog

    def test_create_validate_update_and_delete_character(self) -> None:
        dialog = self._dialog()
        self.assertEqual(dialog._editing_id, self.alice.id)
        self.assertEqual(set(dialog._rows), {self.alice.id, self.bob.id})
        self.assertEqual(dialog.preview_name.text(), "Искра")
        self.assertEqual(dialog.preview_role.text(), "iskra")

        dialog.new_button.click()
        self.wait(30)
        self.assertTrue(dialog._is_new)
        self.assertIsNone(dialog._editing_id)
        self.assertFalse(dialog.delete_button.isVisible())
        self.assertEqual(dialog.save_button.text(), "Создать персонажа")

        dialog.name_input.setText("Новый Герой")
        dialog.role_input.setText("guide")
        dialog._set_color("#4B5B9A")
        dialog._set_glyph("star")
        self.wait(20)
        self.assertEqual(dialog.preview_name.text(), "Новый Герой")
        self.assertEqual(dialog.preview_role.text(), "guide")
        self.assertTrue(dialog._dirty)
        self.assertIn("несохранённые", dialog.status_label.text().lower())

        changes: list[int] = []
        dialog.charactersChanged.connect(lambda: changes.append(1))
        dialog.save_button.click()
        self.wait(70)
        created = next(c for c in self.store.characters if c.name == "Новый Герой")
        self.assertEqual(created.role, "guide")
        self.assertEqual(created.color, "#4B5B9A")
        self.assertEqual(created.glyph, "star")
        self.assertFalse(dialog._dirty)
        self.assertEqual(dialog.error_label.text(), "")
        self.assertIn("Сохранено", dialog.status_label.text())
        self.assertEqual(len(changes), 1)
        self.assertIn(created.id, dialog._rows)
        self.assertEqual(dialog._editing_id, created.id)
        self.assertTrue(dialog.delete_button.isVisible())
        raw_character = next(c for c in self.raw()["characters"] if c["id"] == created.id)
        self.assertEqual(raw_character["glyph"], "star")
        self.assertEqual(raw_character["color"], "#4B5B9A")

        # Дубликат имени отклоняется, форма остаётся в режиме создания.
        dialog.new_button.click()
        self.wait(20)
        dialog.name_input.setText("искра")
        dialog.role_input.setText("second_role")
        dialog.save_button.click()
        self.wait(40)
        self.assertTrue(dialog.error_label.isVisible())
        self.assertIn("уже существует", dialog.error_label.text())
        self.assertEqual(len(self.store.characters), 3)
        self.assertIsNone(dialog._editing_id)
        dialog.name_input.setText("Второй Герой")
        dialog.role_input.setText("observer")
        dialog.save_button.click()
        self.wait(60)
        second = next(c for c in self.store.characters if c.name == "Второй Герой")

        # Редактирование обновляет и карточку, и снимок автора в сообщении.
        message = self.store.add_message(ROOT_BRANCH_ID, created.id, "Я говорю этим голосом.")
        dialog._request_select(created.id)
        self.wait(30)
        self.assertEqual(dialog._editing_id, created.id)
        self.assertEqual(dialog.name_input.text(), "Новый Герой")
        dialog.name_input.setText("Обновлённый Герой")
        dialog.role_input.setText("keeper")
        dialog._set_color("#B65B3F")
        dialog._set_glyph("leaf")
        dialog.save_button.click()
        self.wait(70)
        updated = self.store.get_character(created.id)
        self.assertEqual(updated.name, "Обновлённый Герой")
        self.assertEqual(updated.color, "#B65B3F")
        self.assertEqual(updated.glyph, "leaf")
        self.assertEqual(self.store.get_message(message.id).author["name"], "Обновлённый Герой")
        self.assertEqual(self.store.get_message(message.id).author["color"], "#B65B3F")
        saved_message = self.raw()["messages"][0]
        self.assertEqual(saved_message["author"]["name"], "Обновлённый Герой")
        self.assertEqual(saved_message["author"]["glyph"], "leaf")
        self.assertIn(updated.id, dialog._rows)
        self.assertEqual(dialog._rows[updated.id].name_label.text(), "Обновлённый Герой")
        self.assertNotIn("Новый Герой", [row.name_label.text() for row in dialog._rows.values()])
        self.assertEqual(len(changes), 3)

        # Удаление персонажа не удаляет сообщения.
        with patch("renpad.dialogs.ChoiceDialog.ask", return_value=True) as ask_mock:
            dialog.delete_button.click()
        self.wait(80)
        self.assertTrue(ask_mock.called)
        self.assertIsNone(self.store.find_character(created.id))
        self.assertIsNotNone(self.store.find_character(second.id))
        self.assertEqual(len(self.store.messages), 1)
        self.assertEqual(self.store.get_message(message.id).author["name"], "Обновлённый Герой")
        self.assertNotIn(created.id, dialog._rows)
        self.assertEqual(len(changes), 4)
        self.assertIn("удалён", dialog.status_label.text())

    def test_cancel_restores_fields_and_new_character_status(self) -> None:
        dialog = self._dialog()
        original_name = dialog.name_input.text()
        dialog.name_input.setText("Временное имя")
        self.wait(20)
        self.assertTrue(dialog._dirty)
        self.assertEqual(dialog.preview_name.text(), "Временное имя")
        with patch("renpad.dialogs.ChoiceDialog.ask", return_value=True) as ask_mock:
            dialog.cancel_button.click()
        self.wait(40)
        self.assertTrue(ask_mock.called)
        self.assertFalse(dialog._dirty)
        self.assertEqual(dialog.name_input.text(), original_name)
        self.assertEqual(dialog.preview_name.text(), original_name)
        self.assertFalse(dialog.status_label.isVisible())

        dialog.new_button.click()
        self.wait(30)
        self.assertTrue(dialog._is_new)
        self.assertEqual(dialog.name_input.text(), "")
        self.assertEqual(dialog.form_title.text(), "Новый персонаж")
        self.assertFalse(dialog._dirty)

    def test_role_field_rejects_non_latin_duplicates_and_reserved_names(self) -> None:
        dialog = self._dialog()
        dialog.new_button.click()
        self.wait(30)
        dialog.name_input.setText("Новый персонаж")

        invalid_cases = [
            ("гид", "латинские"),
            ("1guide", "латинские"),
            ("my-role", "латинские"),
            ("my role", "латинские"),
            ("", "Укажите роль"),
            ("iskra", "уже используется"),
            ("ISKRA", "уже используется"),
            ("class", "служебным словом"),
            ("menu", "служебным словом"),
        ]
        for value, expected in invalid_cases:
            with self.subTest(role=value):
                dialog.role_input.setText(value)
                self.wait(10)
                dialog.save_button.click()
                self.wait(25)
                self.assertTrue(dialog.error_label.isVisible())
                self.assertIn(expected, dialog.error_label.text())
                self.assertIsNone(dialog._editing_id)
                self.assertEqual(len(self.store.characters), 2)
                self.assertEqual(dialog.preview_role.text(), value.strip() or "Роль для Ren’Py")

        dialog.role_input.setText("guide")
        self.wait(15)
        dialog.save_button.click()
        self.wait(70)
        created = next(c for c in self.store.characters if c.name == "Новый персонаж")
        self.assertEqual(created.role, "guide")
        self.assertFalse(dialog.error_label.isVisible())
        self.assertIn("guide", dialog.preview_role.text())


class RpyExportDialogTests(UITestCase):
    def _dialog(self) -> RpyExportDialog:
        dialog = RpyExportDialog(self.store)
        self.widgets.append(dialog)
        dialog.show()
        self.wait(90)
        return dialog

    def test_preview_option_save_and_reset_after_save(self) -> None:
        self.add_three_branches()
        dialog = self._dialog()
        self.assertIsNone(dialog.exported_path)
        self.assertTrue(dialog.start_checkbox.isChecked())
        self.assertTrue(dialog.start_checkbox.isEnabled())
        self.assertEqual(dialog.characters_stat.text(), "2 персонажа")
        self.assertEqual(dialog.branches_stat.text(), "4 ветки")
        self.assertEqual(dialog.messages_stat.text(), "6 сообщений")
        self.assertFalse(dialog.error_panel.isVisible())
        self.assertTrue(dialog.save_button.isEnabled())
        preview = dialog.preview.toPlainText()
        self.assertIn('define iskra = Character("Искра", who_color="#CC6447")', preview)
        self.assertIn("label start:\n    jump renpad_root", preview)
        self.assertIn("    menu:", preview)
        self.assertIn("label renpad_branch_1:", preview)
        self.assertIn("game/", dialog.hint_label.text())

        signal_paths: list[str] = []
        dialog.exported.connect(signal_paths.append)
        dialog.start_checkbox.setChecked(False)
        self.wait(30)
        preview_without_start = dialog.preview.toPlainText()
        self.assertNotIn("label start:", preview_without_start)
        self.assertIn("call renpad_root", dialog.hint_label.text())
        self.assertIn("label renpad_root:", preview_without_start)

        target = self.data_dir / "exports" / "my_story"  # без суффикса
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            return_value=(str(target), "Сценарий Ren’Py (*.rpy)"),
        ) as save_mock:
            dialog.save_button.click()
        self.wait(60)
        self.assertTrue(save_mock.called)
        saved_path = target.with_suffix(".rpy")
        self.assertTrue(saved_path.exists())
        self.assertEqual(dialog.exported_path, str(saved_path))
        self.assertEqual(signal_paths, [str(saved_path)])
        self.assertEqual(saved_path.read_text(encoding="utf-8"), preview_without_start)
        self.assertEqual(dialog.preview.toPlainText(), preview_without_start)
        self.assertTrue(dialog.success_panel.isVisible())
        self.assertIn(str(saved_path), dialog.success_path.text())
        self.assertIn("define: 2", dialog.success_path.text())
        self.assertEqual(dialog.cancel_button.text(), "Закрыть")
        self.assertEqual(dialog.save_button.text(), "Сохранить ещё раз")
        self.assertEqual(list(saved_path.parent.glob("*.tmp")), [])

        # После сохранения можно изменить настройку и собрать другой вариант.
        dialog.start_checkbox.setChecked(True)
        self.wait(30)
        self.assertIsNone(dialog.exported_path)
        self.assertFalse(dialog.success_panel.isVisible())
        self.assertEqual(dialog.cancel_button.text(), "Отмена")
        self.assertEqual(dialog.save_button.text(), "Сохранить .rpy…")
        self.assertIn("label start:", dialog.preview.toPlainText())

    def test_invalid_roles_disable_save_and_open_characters(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Текст от персонажа.")
        self.store.characters[0].role = "рассказчица"
        dialog = self._dialog()
        self.assertTrue(dialog.error_panel.isVisible())
        self.assertFalse(dialog.save_button.isEnabled())
        self.assertTrue(dialog.error_label.isVisible())
        self.assertIn("рассказчица", dialog.error_label.text())
        self.assertIn("латинские", dialog.error_label.text())
        self.assertIn("# Экспорт пока невозможен.", dialog.preview.toPlainText())
        self.assertIn("рассказчица", dialog.preview.toPlainText())

        requested: list[bool] = []
        dialog.charactersRequested.connect(lambda: requested.append(True))
        dialog.fix_button.click()
        self.wait(40)
        self.assertTrue(dialog.characters_requested)
        self.assertEqual(requested, [True])
        self.assertFalse(dialog.isVisible())
        self.assertEqual(dialog.result(), QDialog.Rejected)
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            return_value=(str(self.data_dir / "must_not_exist.rpy"), "*.rpy"),
        ) as save_mock:
            dialog._choose_and_export()
        self.assertFalse(save_mock.called)
        self.assertFalse((self.data_dir / "must_not_exist.rpy").exists())

    def test_write_error_is_shown_without_success_panel(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Текст.")
        dialog = self._dialog()
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            return_value=(str(self.data_dir / "story.rpy"), "*.rpy"),
        ), patch("renpad.rpy_dialog.write_rpy", side_effect=OSError("диск недоступен")):
            dialog.save_button.click()
        self.wait(30)
        self.assertIsNone(dialog.exported_path)
        self.assertTrue(dialog.io_error_label.isVisible())
        self.assertIn("диск недоступен", dialog.io_error_label.text())
        self.assertFalse(dialog.success_panel.isVisible())
        self.assertEqual(dialog.save_button.text(), "Сохранить .rpy…")


class EnglishAndLanguageSwitchTests(UITestCase):
    language = "en"

    def test_english_interface_and_actions(self) -> None:
        window = self.show_window()
        self.assertEqual(get_language(), "en")
        self.assertEqual(window.windowTitle(), "RenPad — branching dialogues")
        self.assertEqual(window.header.title_label.text(), "Main branch")
        self.assertEqual(window.header.eyebrow.text(), "CURRENT BRANCH")
        self.assertEqual(window.header.meta_label.text(), "0 messages  ·  1 branch in the tree")
        self.assertEqual(window.header.characters_button.text(), "Characters")
        self.assertEqual(window.header.import_button.text(), "Import into Ren’Py")
        self.assertEqual(window.header.language_button.text(), "EN")
        self.assertIn("Language: English", window.header.language_button.toolTip())
        sidebar_texts = [label.text() for label in window.sidebar.findChildren(QLabel)]
        self.assertIn("RenPad", sidebar_texts)
        self.assertIn("ALL BRANCHES", sidebar_texts)
        self.assertIn("Autosave is on", sidebar_texts)
        self.assertEqual(window.composer.send_button.text(), "Send")
        self.assertEqual(window.composer.input.placeholderText(), "Write a message…")
        self.assertEqual(window.composer.empty_author_button.text(), "Create character")
        self.assertIsNotNone(window.chat.empty_state)
        empty_texts = [label.text() for label in window.chat.empty_state.findChildren(QLabel)]
        self.assertIn("Your story starts here", empty_texts)
        self.assertIn("Choose a voice", empty_texts)
        self.assertEqual([c.name for c in self.store.characters], ["Spark", "Beacon"])
        self.assertEqual([c.role for c in self.store.characters], ["spark", "beacon"])
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).name, "Main branch")

        window.composer.set_text("Hello, RenPad!")
        window.composer.send_button.click()
        self.wait()
        message = self.store.messages[0]
        card = window.chat.cards[message.id]
        self.assertEqual(window.composer.text(), "")
        self.assertEqual(window.toast.label.text(), "Message sent and saved")
        self.assertEqual(window.header.meta_label.text(), "1 message  ·  1 branch in the tree")
        self.assertEqual(card.copy_button.text(), "Copy")
        self.assertEqual(card.edit_button.text(), "Edit")
        self.assertEqual(card.branch_button.text(), "Branch")
        card.copy_button.click()
        self.wait(20)
        self.assertEqual(QApplication.clipboard().text(), "Hello, RenPad!")
        self.assertEqual(card.copy_button.text(), "Copied")
        self.assertEqual(window.toast.label.text(), "Message text copied")

        # An English export dialog uses English labels and an English preview.
        export_dialog = RpyExportDialog(self.store)
        self.widgets.append(export_dialog)
        export_dialog.show()
        self.wait(100)
        self.assertEqual(export_dialog.windowTitle(), "Import into Ren’Py")
        self.assertIn("define spark = Character(\"Spark\", who_color=\"#CC6447\")", export_dialog.preview.toPlainText())
        self.assertIn("# Generated by RenPad.", export_dialog.preview.toPlainText())
        self.assertEqual(export_dialog.save_button.text(), "Save .rpy…")
        self.assertEqual(export_dialog.cancel_button.text(), "Cancel")
        self.assertEqual(export_dialog.characters_stat.text(), "2 characters")
        self.assertEqual(export_dialog.branches_stat.text(), "1 branch")
        self.assertEqual(export_dialog.messages_stat.text(), "1 message")

    def test_language_switch_keeps_draft_branch_and_author_and_persists(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "First message.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "The fork.")
        branch = self.store.create_branch(anchor.id, "Side path", "#3F7C85")
        self.store.add_message(branch.id, self.alice.id, "On the side path.")
        window = self.show_window()
        window.select_branch(branch.id)
        self.wait()
        window.composer.combo.setCurrentIndex(1)
        self.wait(20)
        selected_author = window.current_author_id
        window.composer.set_text("Draft that must survive the switch")
        self.wait(20)

        QTest.mouseClick(window.header.language_button, Qt.LeftButton)
        self.wait(180)

        self.assertEqual(get_language(), "ru")
        self.assertEqual(window.current_branch_id, branch.id)
        self.assertEqual(window.current_author_id, selected_author)
        self.assertEqual(window.composer.text(), "Draft that must survive the switch")
        self.assertEqual(window.windowTitle(), "RenPad — ветвящиеся диалоги")
        self.assertEqual(window.header.eyebrow.text(), "ТЕКУЩАЯ ВЕТКА")
        self.assertEqual(window.header.title_label.text(), "Side path")
        self.assertEqual(window.header.characters_button.text(), "Персонажи")
        self.assertEqual(window.header.import_button.text(), "Импорт в Ren’Py")
        self.assertEqual(window.header.language_button.text(), "RU")
        self.assertEqual(window.composer.send_button.text(), "Отправить")
        self.assertEqual(window.composer.input.placeholderText(), "Напишите сообщение…")
        sidebar_texts = [label.text() for label in window.sidebar.findChildren(QLabel)]
        self.assertIn("ВСЕ ВЕТКИ", sidebar_texts)
        self.assertIn("Автосохранение включено", sidebar_texts)
        self.assertEqual(json.loads((self.data_dir / "settings.json").read_text(encoding="utf-8"))["language"], "ru")
        self.assertEqual(load_language(self.data_dir), "ru")
        self.assertIn("Русский", window.toast.label.text())

        # Switch back to English: the same draft and branch are preserved.
        window.header.languageRequested.emit("en")
        self.wait(180)
        self.assertEqual(get_language(), "en")
        self.assertEqual(window.current_branch_id, branch.id)
        self.assertEqual(window.composer.text(), "Draft that must survive the switch")
        self.assertEqual(window.header.eyebrow.text(), "CURRENT BRANCH")
        self.assertEqual(window.header.language_button.text(), "EN")
        self.assertEqual(window.composer.send_button.text(), "Send")
        self.assertEqual(json.loads((self.data_dir / "settings.json").read_text(encoding="utf-8"))["language"], "en")
        self.assertIn("English", window.toast.label.text())

    def test_language_switch_is_blocked_while_characters_window_is_open(self) -> None:
        window = self.show_window()
        window.open_characters()
        self.wait()
        dialog = window._characters_dialog
        self.assertIsNotNone(dialog)
        self.widgets.append(dialog)
        self.assertEqual(dialog.windowTitle(), "Characters — RenPad")
        self.assertEqual(dialog.new_button.text(), "New character")

        window.header.languageRequested.emit("ru")
        self.wait(100)
        self.assertEqual(get_language(), "en")
        self.assertEqual(window.header.language_button.text(), "EN")
        self.assertTrue(dialog.isVisible())
        self.assertIn("Close the Characters window", window.toast.label.text())

        dialog._dirty = False
        dialog.close()
        self.wait(40)
        window.header.languageRequested.emit("ru")
        self.wait(180)
        self.assertEqual(get_language(), "ru")
        self.assertEqual(window.header.language_button.text(), "RU")
        self.assertIsNone(window._characters_dialog)

        window.open_characters()
        self.wait(100)
        new_dialog = window._characters_dialog
        self.assertIsNotNone(new_dialog)
        self.widgets.append(new_dialog)
        self.assertIsNot(new_dialog, dialog)
        self.assertEqual(new_dialog.windowTitle(), "Персонажи — RenPad")
        self.assertEqual(new_dialog.new_button.text(), "Новый персонаж")
        new_dialog._dirty = False
        new_dialog.close()


class BranchDialogTests(UITestCase):
    def _dialog(self, **kwargs) -> BranchDialog:
        dialog = BranchDialog(self.store, **kwargs)
        self.widgets.append(dialog)
        dialog.show()
        self.wait(70)
        return dialog

    def test_create_branch_with_custom_name_and_color(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Отсюда начнём новую тропу.")
        dialog = self._dialog(anchor_message_id=anchor.id)
        self.assertEqual(dialog.mode, "create")
        self.assertEqual(dialog.name_input.text(), "Ветка 1")
        self.assertEqual(dialog.anchor_text_label.toolTip(), anchor.text)
        self.assertFalse(hasattr(dialog, "delete_button"))
        dialog.name_input.setText("  Новая тропа  ")
        dialog._set_color("#5E7D4F")
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        self.assertIsNotNone(dialog.result_branch_id)
        branch = self.store.get_branch(dialog.result_branch_id)
        self.assertEqual(branch.name, "Новая тропа")
        self.assertEqual(branch.color, "#5E7D4F")
        self.assertEqual(branch.anchor_message_id, anchor.id)
        self.assertEqual(branch.parent_branch_id, ROOT_BRANCH_ID)
        self.assertEqual((branch.kind, branch.ending), (BRANCH_STORY, BRANCH_END))
        self.assertTrue(dialog.story_type_radio.isChecked())
        self.assertTrue(dialog.story_end_radio.isChecked())
        self.assertEqual(self.raw()["branches"][-1]["name"], "Новая тропа")
        self.assertEqual(self.raw()["branches"][-1]["color"], "#5E7D4F")
        self.assertEqual(self.raw()["branches"][-1]["kind"], BRANCH_STORY)
        self.assertEqual(self.raw()["branches"][-1]["ending"], BRANCH_END)
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.get_branch(branch.id).name, "Новая тропа")

    def test_create_optional_scene_returning_to_choice(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        dialog = self._dialog(anchor_message_id=anchor.id)
        self.assertTrue(dialog.story_type_radio.isChecked())
        self.assertTrue(dialog.story_end_radio.isChecked())
        dialog.optional_type_radio.click()
        self.wait(40)
        self.assertTrue(dialog.optional_type_radio.isChecked())
        self.assertTrue(dialog.optional_choice_radio.isChecked())
        self.assertTrue(dialog.optional_ending_panel.isVisible())
        self.assertFalse(dialog.story_ending_panel.isVisible())
        dialog.name_input.setText("Кафе")
        dialog._set_color("#B44F70")
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        branch = self.store.get_branch(dialog.result_branch_id)
        self.assertEqual((branch.kind, branch.ending), (BRANCH_OPTIONAL, BRANCH_CHOICE))
        saved = self.raw()["branches"][-1]
        self.assertEqual((saved["kind"], saved["ending"]), (BRANCH_OPTIONAL, BRANCH_CHOICE))

    def test_create_optional_scene_continuing_after_the_choice(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        dialog = self._dialog(anchor_message_id=anchor.id)
        dialog.optional_type_radio.click()
        dialog.optional_join_radio.click()
        self.wait(30)
        dialog.name_input.setText("Кафе")
        dialog._set_color("#A87427")
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        branch = self.store.get_branch(dialog.result_branch_id)
        self.assertEqual((branch.kind, branch.ending), (BRANCH_OPTIONAL, BRANCH_JOIN))

    def test_edit_branch_type_and_ending(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        branch = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#B44F70",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_CHOICE,
        )
        dialog = self._dialog(branch_id=branch.id)
        self.assertTrue(dialog.optional_type_radio.isChecked())
        self.assertTrue(dialog.optional_choice_radio.isChecked())
        dialog.story_type_radio.click()
        self.wait(30)
        self.assertTrue(dialog.story_ending_panel.isVisible())
        self.assertFalse(dialog.optional_ending_panel.isVisible())
        self.assertTrue(dialog.story_end_radio.isChecked())
        dialog.story_join_radio.click()
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        updated = self.store.get_branch(branch.id)
        self.assertEqual((updated.kind, updated.ending), (BRANCH_STORY, BRANCH_JOIN))
        saved = self.raw()["branches"][-1]
        self.assertEqual((saved["kind"], saved["ending"]), (BRANCH_STORY, BRANCH_JOIN))

    def test_duplicate_or_empty_branch_name_shows_error(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        self.store.create_branch(anchor.id, "Занятое имя", "#3F7C85")
        dialog = self._dialog(anchor_message_id=anchor.id)
        dialog.name_input.setText("  занятое   имя ")
        dialog.save_button.click()
        self.wait(40)
        self.assertTrue(dialog.error_label.isVisible())
        self.assertIn("уже существует", dialog.error_label.text())
        self.assertNotEqual(dialog.result(), QDialog.Accepted)
        self.assertEqual(len(self.store.branches), 2)
        dialog.name_input.setText("   ")
        dialog.save_button.click()
        self.wait(30)
        self.assertTrue(dialog.error_label.isVisible())
        self.assertIn("Заполните", dialog.error_label.text())
        self.assertEqual(len(self.store.branches), 2)

    def test_edit_root_and_regular_branch_and_request_delete(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        branch = self.store.create_branch(anchor.id, "Старое имя", "#3F7C85")
        dialog = self._dialog(branch_id=branch.id)
        self.assertEqual(dialog.mode, "edit")
        self.assertEqual(dialog.name_input.text(), "Старое имя")
        self.assertFalse(dialog.delete_button.isHidden())
        dialog.name_input.setText("Новое имя")
        dialog._set_color("#B44F70")
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        updated = self.store.get_branch(branch.id)
        self.assertEqual(updated.name, "Новое имя")
        self.assertEqual(updated.color, "#B44F70")
        self.assertEqual(self.raw()["branches"][-1]["name"], "Новое имя")

        delete_dialog = self._dialog(branch_id=branch.id)
        delete_dialog.delete_button.click()
        self.wait(30)
        self.assertTrue(delete_dialog.requested_delete)
        self.assertEqual(delete_dialog.result(), QDialog.Accepted)
        self.assertEqual(self.store.get_branch(branch.id).name, "Новое имя")

        root_dialog = self._dialog(branch_id=ROOT_BRANCH_ID)
        self.assertEqual(root_dialog.name_input.text(), "Основная ветка")
        self.assertFalse(hasattr(root_dialog, "delete_button"))
        self.assertFalse(hasattr(root_dialog, "optional_type_radio"))
        root_dialog.name_input.setText("У костра")
        root_dialog._set_color("#2F5D50")
        root_dialog.save_button.click()
        self.wait(60)
        self.assertEqual(root_dialog.result(), QDialog.Accepted)
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).name, "У костра")


if __name__ == "__main__":
    unittest.main()

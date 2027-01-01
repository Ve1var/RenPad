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

from PyQt5.QtCore import QEvent, QObject, QPoint, Qt, QTimer  # noqa: E402
from PyQt5.QtGui import QPalette  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402
from PyQt5.QtWidgets import (  # noqa: E402
    QApplication,
    QDialog,
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QWidget,
)

from renpad.app import create_application  # noqa: E402
from renpad import theme  # noqa: E402
from renpad.demo import populate_demo  # noqa: E402
from renpad.dialogs import BranchDialog, CharacterDialog, MessageOptionsDialog  # noqa: E402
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
    CHARACTER_NORMAL,
    CHARACTER_PROTAGONIST,
    CHARACTER_STORY,
    ROOT_BRANCH_ID,
    Store,
)
from renpad.widgets import Avatar  # noqa: E402


APP: QApplication = create_application()


class UITestCase(unittest.TestCase):
    language = "ru"

    def setUp(self) -> None:
        temp_root = ROOT / ".test-tmp"
        temp_root.mkdir(exist_ok=True)
        self.data_dir = temp_root / f"renpad-ui-{uuid.uuid4().hex[:10]}"
        self.data_dir.mkdir()
        theme.set_theme("light")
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

        # Боковой список только прокручивает к ветке и не закрывает открытые.
        item = window.sidebar.items[b3.id]
        QTest.mouseClick(item, Qt.LeftButton, pos=item.rect().center())
        self.wait()
        self.assertEqual(window.current_branch_id, b2.id)
        self.assertIn(m2.id, window.chat.visible_ids)
        self.assertNotIn(m3.id, window.chat.visible_ids)
        self.assertTrue(window.sidebar.items[b2.id].active)
        self.assertEqual(window.chat.bars[anchor.id].active_child_id, b2.id)
        # Открыть ветку можно кнопкой под сообщением.
        chip(b3.id).click()
        self.wait()
        self.assertEqual(window.current_branch_id, b3.id)
        self.assertIn(m3.id, window.chat.visible_ids)
        self.assertTrue(window.sidebar.items[b3.id].active)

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

    def test_active_branch_chip_collapses_and_reopens_branch(self) -> None:
        anchor, (b1, b2, _b3), (m1, m2, _m3) = self.add_three_branches()
        window = self.show_window()
        window.refresh(scroll="bottom")
        self.wait()

        def chip(branch_id: str):
            current_bar = window.chat.bars[anchor.id]
            return next(
                button
                for button in current_bar.chips
                if button.property("branchId") == branch_id
            )

        chip(b1.id).click()
        self.wait()
        self.assertEqual(window.current_branch_id, b1.id)
        self.assertEqual(window.chat.bars[anchor.id].active_child_id, b1.id)
        self.assertIn("Нажмите на кнопку, чтобы свернуть", chip(b1.id).toolTip())

        # A second click on the active branch button folds the branch away.
        chip(b1.id).click()
        self.wait(80)
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertNotIn(m1.id, window.chat.visible_ids)
        self.assertIsNone(window.chat.bars[anchor.id].active_child_id)
        self.assertFalse(window.sidebar.items[b1.id].active)
        self.assertEqual(chip(b2.id).toolTip(), "Открыть ветку «Лесная тропа»")

        # The same button expands it again; switching to another branch and
        # clicking that active button collapses the new branch as well.
        chip(b1.id).click()
        self.wait()
        self.assertEqual(window.current_branch_id, b1.id)
        chip(b2.id).click()
        self.wait()
        self.assertEqual(window.current_branch_id, b2.id)
        self.assertEqual(window.chat.bars[anchor.id].active_child_id, b2.id)
        self.assertIn(m2.id, window.chat.visible_ids)
        self.assertNotIn(m1.id, window.chat.visible_ids)
        chip(b2.id).click()
        self.wait(80)
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertNotIn(m2.id, window.chat.visible_ids)
        self.assertIsNone(window.chat.bars[anchor.id].active_child_id)

    def test_open_branches_at_different_anchors_stay_open(self) -> None:
        anchor1 = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Первый выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Между выборами.")
        anchor2 = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Второй выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "После выборов.")
        bus = self.store.create_branch(
            anchor1.id,
            "На автобусе",
            "#8A5A44",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
        )
        bus_message = self.store.add_message(bus.id, self.bob.id, "Едем на автобусе.")
        refused = self.store.create_branch(
            anchor2.id,
            "Отказалась",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
        )
        refused_message = self.store.add_message(refused.id, self.bob.id, "Я против.")
        agreed = self.store.create_branch(
            anchor2.id,
            "Согласилась",
            "#2F5D50",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
        )
        agreed_message = self.store.add_message(agreed.id, self.bob.id, "Хорошо.")
        window = self.show_window()
        self.wait(110)

        def chip(anchor_id: str, branch_id: str):
            current_bar = window.chat.bars[anchor_id]
            return next(
                button
                for button in current_bar.chips
                if button.property("branchId") == branch_id
            )

        chip(anchor1.id, bus.id).click()
        self.wait(120)
        self.assertEqual(window.current_branch_id, bus.id)
        self.assertIn(bus_message.id, window.chat.visible_ids)
        self.assertEqual(window.chat.bars[anchor1.id].active_child_id, bus.id)

        # A branch at a later anchor is reachable because "bus" joins the main
        # line, so both branches remain open.
        chip(anchor2.id, refused.id).click()
        self.wait(120)
        self.assertEqual(window.current_branch_id, refused.id)
        self.assertEqual(window.open_branch_ids, {bus.id, refused.id})
        self.assertIn(bus_message.id, window.chat.visible_ids)
        self.assertIn(refused_message.id, window.chat.visible_ids)
        self.assertEqual(window.chat.bars[anchor1.id].active_child_id, bus.id)
        self.assertEqual(window.chat.bars[anchor2.id].active_child_id, refused.id)
        self.assertEqual(
            [frame.branch.name for frame in window.chat.route_frames],
            [
                "Основная ветка",
                "На автобусе",
                "Основная ветка",
                "Отказалась",
                "Основная ветка",
            ],
        )

        # Collapsing the current branch leaves the earlier reachable branch open.
        chip(anchor2.id, refused.id).click()
        self.wait(100)
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertEqual(window.open_branch_ids, {bus.id})
        self.assertIn(bus_message.id, window.chat.visible_ids)
        self.assertNotIn(refused_message.id, window.chat.visible_ids)

        # Reopen it, then replace only the sibling at the same anchor.
        chip(anchor2.id, refused.id).click()
        self.wait(100)
        self.assertEqual(window.open_branch_ids, {bus.id, refused.id})
        chip(anchor2.id, agreed.id).click()
        self.wait(110)
        self.assertEqual(window.current_branch_id, agreed.id)
        self.assertEqual(window.open_branch_ids, {bus.id, agreed.id})
        self.assertIn(bus_message.id, window.chat.visible_ids)
        self.assertIn(agreed_message.id, window.chat.visible_ids)
        self.assertNotIn(refused_message.id, window.chat.visible_ids)

        # Collapsing the non-current earlier branch keeps the later one open.
        chip(anchor1.id, bus.id).click()
        self.wait(100)
        self.assertEqual(window.current_branch_id, agreed.id)
        self.assertEqual(window.open_branch_ids, {agreed.id})
        self.assertNotIn(bus_message.id, window.chat.visible_ids)
        self.assertIn(agreed_message.id, window.chat.visible_ids)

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

    def test_relationship_panel_follows_open_path_and_selected_message(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=3
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Кафе?")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "После кафе.")
        cafe = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        tea = self.store.add_message(cafe.id, yuki.id, "Чай!")
        coffee = self.store.add_message(cafe.id, kit.id, "Кофе!")
        self.store.set_message_options(tea.id, {yuki.id: 2, kit.id: 1}, False)
        self.store.set_message_options(coffee.id, {yuki.id: 2}, False)
        window = self.show_window()
        self.wait(110)
        panel = window.relationship_panel
        self.assertTrue(panel.isVisible())

        def rows() -> list[str]:
            result = []
            for button in panel.findChildren(QPushButton, "relationshipRow"):
                name = button.findChild(QLabel, "relationshipName").text()
                value = button.findChild(QLabel, "relationshipValue").text()
                result.append(f"{name}    {value}")
            return result

        self.assertEqual(rows(), ["Юки    0 / 3", "Кит    0 / 5"])
        yuki_row = next(
            button
            for button in panel.findChildren(QPushButton, "relationshipRow")
            if button.findChild(QLabel, "relationshipName").text() == "Юки"
        )
        self.assertEqual(yuki_row.findChild(QLabel, "relationshipValue").text(), "0 / 3")
        yuki_bar = yuki_row.findChild(QProgressBar, "relationshipBar")
        self.assertEqual((yuki_bar.minimum(), yuki_bar.maximum(), yuki_bar.value()), (0, 3, 0))
        yuki_avatar = yuki_row.findChild(Avatar, "relationshipAvatar")
        self.assertEqual(yuki_avatar._color, "#B95474")
        self.assertEqual(yuki_avatar._glyph, "leaf")
        self.assertEqual(
            [
                chip.property("messageId")
                for chip in panel.findChildren(QPushButton, "relationshipSourceChip")
                if chip.isVisible()
            ],
            [],
        )
        self.assertFalse(window.chat.cards[first.id].relationship_button.isVisible())
        window.select_message(first.id)
        self.wait(50)
        self.assertTrue(window.chat.cards[first.id].relationship_button.isVisible())

        # Открыли кафе: панель считает эффекты открытого пути.
        window.select_branch(cafe.id)
        self.wait(130)
        self.assertIsNone(window.selected_message_id)
        self.assertEqual(rows(), ["Юки    3 / 3", "Кит    1 / 5"])
        window.select_message(tea.id)
        self.wait(60)
        self.assertEqual(rows(), ["Юки    2 / 3", "Кит    1 / 5"])
        self.assertIn("Чай!", panel.point_label.text())
        yuki_row = next(
            button
            for button in panel.findChildren(QPushButton, "relationshipRow")
            if button.findChild(QLabel, "relationshipName").text() == "Юки"
        )
        self.assertEqual(
            yuki_row.findChild(QProgressBar, "relationshipBar").value(), 2
        )
        self.assertEqual(
            yuki_row.findChild(QProgressBar, "relationshipBar").maximum(), 3
        )

        self.assertFalse(
            any(
                chip.isVisible()
                for chip in panel.findChildren(QPushButton, "relationshipSourceChip")
            )
        )
        yuki_row.click()
        self.wait(30)
        tea_chip = next(
            chip
            for chip in panel.findChildren(QPushButton, "relationshipSourceChip")
            if chip.property("messageId") == tea.id
            and not chip.property("outside")
            and chip.isVisible()
        )
        self.assertIn("+2", tea_chip.text())
        self.assertIn("Кафе", tea_chip.text())
        self.assertEqual(tea_chip.property("branchColor"), "#8A5A44")
        tea_chip.click()
        self.wait(70)
        self.assertEqual(window.selected_message_id, tea.id)

        # Закрыли кафе: его эффекты уходят из суммы, но остаются серой подсказкой.
        window.select_branch(ROOT_BRANCH_ID)
        self.wait(120)
        self.assertEqual(rows(), ["Юки    0 / 3", "Кит    0 / 5"])
        hints = " ".join(
            label.text() for label in panel.findChildren(QLabel, "relationshipHint")
        )
        self.assertIn("Вне открытого пути", hints)
        outside_chips = [
            chip
            for chip in panel.findChildren(QPushButton, "relationshipSourceChip")
            if chip.property("outside") and chip.isVisible()
        ]
        self.assertTrue(outside_chips)
        self.assertIn("Кафе", " ".join(chip.text() for chip in outside_chips))
        self.assertTrue(
            all(chip.property("branchColor") == "#8A5A44" for chip in outside_chips)
        )

    def test_open_route_frames_join_tails_in_chronological_order(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Кафе?")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "После кафе.")
        cafe = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        c1 = self.store.add_message(cafe.id, self.alice.id, "Я буду чай.")
        c2 = self.store.add_message(cafe.id, self.bob.id, "А я кофе.")
        c3 = self.store.add_message(cafe.id, self.alice.id, "Ещё посидим.")
        tea = self.store.create_branch(
            c2.id,
            "Чай",
            "#D9A441",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        t1 = self.store.add_message(tea.id, self.bob.id, "Чай с бергамотом.")

        window = self.show_window()
        self.wait(100)
        window.select_branch(tea.id)
        self.wait(120)

        self.assertEqual(
            [frame.branch.name for frame in window.chat.route_frames],
            ["Основная ветка", "Кафе", "Чай", "Кафе", "Основная ветка"],
        )
        self.assertEqual(
            [frame.branch.color for frame in window.chat.route_frames],
            ["#2F5D50", "#8A5A44", "#D9A441", "#8A5A44", "#2F5D50"],
        )
        self.assertEqual(
            window.chat.visible_ids,
            [first.id, anchor.id, c1.id, c2.id, t1.id, c3.id, tail.id],
        )
        self.assertEqual(
            [
                (hint.branch.name, hint.parent_branch.name)
                for hint in window.chat.exit_hints
            ],
            [("Чай", "Кафе"), ("Кафе", "Основная ветка")],
        )

        window.select_branch(ROOT_BRANCH_ID)
        self.wait(100)
        self.assertEqual(
            [frame.branch.name for frame in window.chat.route_frames],
            ["Основная ветка"],
        )
        self.assertEqual(window.chat.visible_ids, [first.id, anchor.id, tail.id])
        self.assertEqual(window.chat.exit_hints, [])

    def test_message_command_menu_adds_and_removes_player_name_prompt(self) -> None:
        hero = self.store.create_character(
            "ГГ", "hero", "#A63E56", kind=CHARACTER_PROTAGONIST
        )
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        first = self.store.add_message(ROOT_BRANCH_ID, hero.id, "Как тебя зовут?")
        self.store.add_message(ROOT_BRANCH_ID, hero.id, "Привет, я герой.")
        self.store.set_message_options(first.id, {yuki.id: 2}, False)
        window = self.show_window()
        self.wait(100)

        self.assertFalse(window.chat.command_add_buttons[first.id].isVisible())
        window.select_message(first.id)
        self.wait(60)
        add_button = window.chat.command_add_buttons[first.id]
        self.assertTrue(add_button.isVisible())
        self.assertEqual((add_button.width(), add_button.height()), (28, 28))
        self.assertNotIn(first.id, window.chat.command_cards)

        def choose(menu, *_args):
            action = next(
                item
                for item in menu.actions()
                if item.isEnabled() and item.isCheckable()
            )
            self.assertEqual(
                action.text(), "Запросить имя игрока после этого сообщения"
            )
            self.assertFalse(action.isChecked())
            action.trigger()
            return action

        with patch.object(QMenu, "exec_", choose):
            add_button.click()
        self.wait(100)

        saved = self.store.get_message(first.id)
        self.assertTrue(saved.prompt_player_name)
        self.assertEqual(saved.effects, [{"character_id": yuki.id, "amount": 2}])
        self.assertEqual(window.selected_message_id, first.id)
        command = window.chat.command_cards[first.id]
        self.assertTrue(command.isVisible())
        self.assertEqual(command.label.text(), "Выбор имени игрока")
        self.assertTrue(window.chat.command_add_buttons[first.id].isVisible())

        command.remove_button.click()
        self.wait(90)
        saved = self.store.get_message(first.id)
        self.assertFalse(saved.prompt_player_name)
        self.assertEqual(saved.effects, [{"character_id": yuki.id, "amount": 2}])
        self.assertNotIn(first.id, window.chat.command_cards)

    def test_message_card_shows_relationship_effect_badge(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Я буду чай.")
        plain = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Без эффекта.")
        self.store.set_message_options(message.id, {yuki.id: 1, kit.id: 2}, False)
        window = self.show_window()
        self.wait(90)
        card = window.chat.cards[message.id]
        self.assertTrue(card.effect_label.isVisible())
        self.assertEqual(
            card.effect_label.accessibleName(),
            "Изменения отношений: Юки +1 · Кит +2",
        )
        self.assertIn("Юки +1", card.effect_label.text())
        self.assertIn("Кит +2", card.effect_label.text())
        self.assertGreater(
            card.effect_label.mapTo(card, QPoint(0, 0)).x(), card.width() / 2
        )
        self.assertFalse(window.chat.cards[plain.id].effect_label.isVisible())

    def test_sidebar_branch_click_scrolls_to_its_anchor(self) -> None:
        for index in range(12):
            self.store.add_message(
                ROOT_BRANCH_ID, self.alice.id, f"Длинное сообщение {index + 1}."
            )
        anchor = self.store.branch_messages(ROOT_BRANCH_ID)[-1]
        parent = self.store.create_branch(
            anchor.id,
            "Длинная ветка",
            "#8A5A44",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        parent_messages = [
            self.store.add_message(
                parent.id, self.bob.id, f"Сообщение ветки {index + 1}."
            )
            for index in range(10)
        ]
        child = self.store.create_branch(
            parent_messages[0].id,
            "Вложенная",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
        )
        child_message = self.store.add_message(
            child.id, self.alice.id, "Реплика вложенной ветки."
        )
        window = self.show_window()
        self.wait(110)
        window.select_branch(child.id)
        self.wait(120)
        self.assertEqual(window.current_branch_id, child.id)
        visible_before = list(window.chat.visible_ids)
        self.assertIn(parent_messages[0].id, visible_before)
        self.assertIn(child_message.id, visible_before)
        self.assertEqual(
            [frame.branch.id for frame in window.chat.route_frames].count(child.id),
            1,
        )

        # Sidebar navigation only scrolls: both open branches stay open.
        item = window.sidebar.items[parent.id]
        window.sidebar.scroll.ensureWidgetVisible(item, 0, 18)
        self.wait(60)
        QTest.mouseClick(item, Qt.LeftButton)
        self.wait(190)
        self.assertEqual(window.current_branch_id, child.id)
        self.assertEqual(window.chat.visible_ids, visible_before)
        self.assertTrue(window.sidebar.items[child.id].active)
        self.assertIn(child.id, [frame.branch.id for frame in window.chat.route_frames])

        scrollbar = window.chat.scroll.verticalScrollBar()
        self.assertGreater(scrollbar.maximum(), 0)
        top = window.chat.cards[anchor.id].mapTo(
            window.chat.scroll.viewport(), QPoint(0, 0)
        ).y()
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(top, 80)
        self.assertLess(scrollbar.value(), scrollbar.maximum())

    def test_heart_action_is_only_for_relationships(self) -> None:
        hero = self.store.create_character(
            "ГГ", "hero", "#A63E56", kind=CHARACTER_PROTAGONIST
        )
        message = self.store.add_message(ROOT_BRANCH_ID, hero.id, "Привет.")
        window = self.show_window()
        self.wait(90)
        window.select_message(message.id)
        self.wait(50)
        self.assertFalse(window.relationship_panel.isVisible())
        self.assertFalse(
            window.chat.cards[message.id].relationship_button.isVisible()
        )
        self.assertTrue(window.chat.command_add_buttons[message.id].isVisible())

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
        self.assertIn('define renpad_char_iskra = Character("Искра", who_color="#CC6447")', text)
        self.assertIn('define renpad_char_mayak = Character("Маяк", who_color="#3F7C85")', text)
        self.assertIn("    menu:", text)
        self.assertIn('        "Тропа к маяку":\n            jump renpad_branch_1', text)
        self.assertIn('    renpad_char_mayak "Сообщение первой ветки."', text)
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

    def test_unreachable_messages_banner_follows_branch_endings(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Продолжение.")
        first = self.store.create_branch(
            anchor.id,
            "Первая",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        second = self.store.create_branch(
            anchor.id,
            "Вторая",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        self.store.add_message(first.id, self.alice.id, "Первая реплика.")
        self.store.add_message(second.id, self.bob.id, "Вторая реплика.")
        window = self.show_window()
        self.assertTrue(window.unreachable_banner.isVisible())
        warning = window.unreachable_text.text()
        self.assertIn("не показываются", warning)
        self.assertIn("условия конца веток", warning)
        self.assertIn("Продолжение.", warning)
        self.assertIn("Основная ветка", warning)

        self.store.update_branch(first.id, ending=BRANCH_JOIN)
        window.refresh()
        self.wait(30)
        self.assertFalse(window.unreachable_banner.isVisible())

    def test_unreachable_warning_link_reveals_the_hidden_message(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Выбор.")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Продолжение.")
        first = self.store.create_branch(
            anchor.id,
            "Первая",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        second = self.store.create_branch(
            anchor.id,
            "Вторая",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        self.store.add_message(first.id, self.alice.id, "Первая реплика.")
        self.store.add_message(second.id, self.bob.id, "Вторая реплика.")
        window = self.show_window()
        window.select_branch(first.id)
        self.wait(60)
        self.assertEqual(window.open_branch_ids, {first.id})
        self.assertNotIn(tail.id, window.chat.visible_ids)
        self.assertIn(f"message:{tail.id}", window.unreachable_text.text())

        window.unreachable_text.linkActivated.emit(f"message:{tail.id}")
        self.wait(100)
        self.assertEqual(window.current_branch_id, ROOT_BRANCH_ID)
        self.assertEqual(window.open_branch_ids, set())
        self.assertEqual(window.selected_message_id, tail.id)
        self.assertIn(tail.id, window.chat.visible_ids)

    def test_condition_warning_link_opens_character_and_highlights_maximum(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Продолжение.")
        branch = self.store.create_branch(
            anchor.id,
            "Согласилась",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
            conditions={yuki.id: 2},
        )
        self.store.add_message(branch.id, self.bob.id, "Хорошо.")
        self.store.update_character(
            yuki.id,
            yuki.name,
            yuki.role,
            yuki.color,
            yuki.glyph,
            kind=CHARACTER_STORY,
            max_trust=1,
        )
        window = self.show_window()
        warning = window.unreachable_text.text()
        self.assertIn("максимум 1", warning)
        self.assertIn("Юки", warning)
        self.assertIn(f"character:{yuki.id}", warning)

        window.unreachable_text.linkActivated.emit(f"character:{yuki.id}")
        self.wait(150)
        dialog = window._characters_dialog
        self.assertIsNotNone(dialog)
        self.widgets.append(dialog)
        self.assertEqual(dialog._editing_id, yuki.id)
        self.assertEqual(dialog.max_trust_spin.value(), 1)
        self.assertTrue(dialog.max_trust_warning.isVisible())
        self.assertIn("максимум 1", dialog.max_trust_warning.text().lower())
        self.assertIn("Согласилась", dialog.max_trust_warning.text())
        self.assertTrue(dialog.max_trust_spin.property("invalid"))

        dialog.max_trust_spin.setValue(2)
        self.wait(50)
        self.assertFalse(dialog.max_trust_warning.isVisible())
        self.assertFalse(dialog.max_trust_spin.property("invalid"))
        dialog.save_button.click()
        self.wait(100)
        self.assertFalse(window.unreachable_banner.isVisible())

    def test_sidebar_warning_badges_open_hidden_message_and_condition_issue(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Выбор.")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Продолжение.")
        first = self.store.create_branch(
            anchor.id,
            "Первая",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        second = self.store.create_branch(
            anchor.id,
            "Вторая",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        self.store.add_message(first.id, self.alice.id, "Первая реплика.")
        self.store.add_message(second.id, self.bob.id, "Вторая реплика.")
        window = self.show_window()
        root_item = window.sidebar.items[ROOT_BRANCH_ID]
        self.assertIsNotNone(root_item.warning_button)
        self.assertTrue(root_item.warning_button.isVisible())
        self.assertIn("Продолжение.", root_item.warning_button.toolTip())
        self.assertIsNone(window.sidebar.items[first.id].warning_button)
        root_item.warning_button.click()
        self.wait(100)
        self.assertIn(tail.id, window.chat.visible_ids)
        self.assertEqual(window.selected_message_id, tail.id)
        self.assertEqual(window.open_branch_ids, set())
        window.close()
        self.wait(40)

        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        yuki_branch = self.store.create_branch(
            anchor.id,
            "Согласилась",
            "#2F5D50",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
            conditions={yuki.id: 2},
        )
        self.store.update_character(
            yuki.id,
            yuki.name,
            yuki.role,
            yuki.color,
            yuki.glyph,
            kind=CHARACTER_STORY,
            max_trust=1,
        )
        window = self.show_window()
        branch_item = window.sidebar.items[yuki_branch.id]
        self.assertIsNotNone(branch_item.warning_button)
        self.assertIn("Юки", branch_item.warning_button.toolTip())
        branch_item.warning_button.click()
        self.wait(150)
        dialog = window._characters_dialog
        self.assertIsNotNone(dialog)
        self.widgets.append(dialog)
        self.assertEqual(dialog._editing_id, yuki.id)
        self.assertTrue(dialog.max_trust_warning.isVisible())

    def test_refresh_does_not_show_card_labels_as_top_level_windows(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало.")
        self.store.set_message_options(first.id, {yuki.id: 1}, False)
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Выбор.")
        branch = self.store.create_branch(
            anchor.id, "Ветка", "#3F7C85", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        inside = self.store.add_message(branch.id, self.alice.id, "Внутри ветки.")
        self.store.set_message_options(inside.id, {yuki.id: 1}, False)
        window = self.show_window()
        seen: list[str] = []

        class ShowFilter(QObject):
            def eventFilter(self, watched, event):  # noqa: N802
                if (
                    event.type() == QEvent.Show
                    and isinstance(watched, QWidget)
                    and watched.isWindow()
                    and watched.objectName()
                    in {"messageEffectBadge", "collapsedHint"}
                ):
                    seen.append(watched.objectName())
                return False

        show_filter = ShowFilter()
        APP.installEventFilter(show_filter)
        try:
            window.activate_branch_chip(branch.id)
            self.wait(100)
            window.open_message_from_panel(first.id)
            self.wait(100)
        finally:
            APP.removeEventFilter(show_filter)
        self.assertEqual(seen, [])
        self.assertIs(
            window.chat.cards[first.id].effect_label.parent(),
            window.chat.cards[first.id],
        )
        self.assertIs(
            window.chat.cards[anchor.id].collapse_hint.parent(),
            window.chat.cards[anchor.id],
        )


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
        self.assertEqual(dialog.preview_role.text(), "renpad_char_iskra")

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
        self.assertEqual(dialog.preview_role.text(), "renpad_char_guide")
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
                expected_role = (
                    f"renpad_char_{value.strip()}"
                    if value.strip()
                    else "Роль для Ren’Py"
                )
                self.assertEqual(dialog.preview_role.text(), expected_role)

        dialog.role_input.setText("guide")
        self.wait(15)
        dialog.save_button.click()
        self.wait(70)
        created = next(c for c in self.store.characters if c.name == "Новый персонаж")
        self.assertEqual(created.role, "guide")
        self.assertFalse(dialog.error_label.isVisible())
        self.assertIn("guide", dialog.preview_role.text())

    def test_create_protagonist_and_story_character_from_dialog(self) -> None:
        dialog = self._dialog()
        dialog.new_button.click()
        self.wait(20)
        dialog.name_input.setText("ГГ")
        dialog.role_input.setText("hero")
        dialog.protagonist_type_radio.click()
        self.wait(30)
        self.assertFalse(dialog.max_trust_row.isVisible())
        self.assertIn("заглушка", dialog.type_hint.text())
        dialog.save_button.click()
        self.wait(70)
        hero = next(c for c in self.store.characters if c.name == "ГГ")
        self.assertEqual((hero.kind, hero.max_trust), (CHARACTER_PROTAGONIST, 0))

        dialog.new_button.click()
        self.wait(20)
        dialog.name_input.setText("Юки")
        dialog.role_input.setText("yuki")
        dialog.story_type_radio.click()
        self.wait(30)
        self.assertTrue(dialog.max_trust_row.isVisible())
        self.assertTrue(dialog.max_trust_spin.up_button.isVisible())
        self.assertTrue(dialog.max_trust_spin.down_button.isVisible())
        dialog.max_trust_spin.up_button.click()
        self.wait(20)
        self.assertEqual(dialog.max_trust_spin.value(), 8)
        dialog.max_trust_spin.down_button.click()
        self.wait(20)
        self.assertEqual(dialog.max_trust_spin.value(), 7)
        dialog.max_trust_spin.setValue(7)
        dialog.save_button.click()
        self.wait(70)
        yuki = next(c for c in self.store.characters if c.name == "Юки")
        self.assertEqual((yuki.kind, yuki.max_trust), (CHARACTER_STORY, 7))
        saved = next(c for c in self.raw()["characters"] if c["id"] == yuki.id)
        self.assertEqual((saved["kind"], saved["max_trust"]), (CHARACTER_STORY, 7))

    def test_edit_character_type_and_maximum_trust(self) -> None:
        story = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        dialog = self._dialog()
        dialog._reload_all(story.id)
        self.wait(40)
        self.assertTrue(dialog.story_type_radio.isChecked())
        self.assertEqual(dialog.max_trust_spin.value(), 7)
        dialog.max_trust_spin.setValue(4)
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(self.store.get_character(story.id).max_trust, 4)
        dialog.protagonist_type_radio.click()
        self.wait(20)
        self.assertFalse(dialog.max_trust_row.isVisible())
        dialog.save_button.click()
        self.wait(60)
        self.assertEqual(self.store.get_character(story.id).kind, CHARACTER_PROTAGONIST)


class MessageOptionsDialogTests(UITestCase):
    def test_save_relationship_effects_and_keep_player_name_prompt(self) -> None:
        hero = self.store.create_character(
            "ГГ", "hero", "#A63E56", kind=CHARACTER_PROTAGONIST
        )
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        message = self.store.add_message(ROOT_BRANCH_ID, hero.id, "Привет")
        self.store.set_message_options(message.id, {}, True)
        dialog = MessageOptionsDialog(self.store, message.id)
        self.widgets.append(dialog)
        dialog.show()
        self.wait(70)
        self.assertEqual(dialog._spins[yuki.id].maximum(), 7)
        self.assertTrue(dialog._spins[yuki.id].up_button.isVisible())
        self.assertFalse(dialog._spins[yuki.id].up_button.icon().isNull())
        self.assertFalse(hasattr(dialog, "prompt_checkbox"))
        self.assertEqual(dialog.windowTitle(), "Отношения — RenPad")
        dialog._spins[yuki.id].setValue(2)
        dialog._spins[kit.id].setValue(1)
        dialog._save()
        self.wait(40)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        saved = self.store.get_message(message.id)
        self.assertEqual(
            saved.effects,
            [
                {"character_id": yuki.id, "amount": 2},
                {"character_id": kit.id, "amount": 1},
            ],
        )
        self.assertTrue(saved.prompt_player_name)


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
        self.assertIn('define renpad_char_iskra = Character("Искра", who_color="#CC6447")', preview)
        self.assertIn("label start:\n    jump renpad_root", preview)
        self.assertIn("    menu:", preview)
        self.assertIn("label renpad_branch_1:", preview)
        self.assertIn("game/", dialog.hint_label.text())
        self.assertIn("Перед повторным импортом", dialog.import_note_label.text())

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
        self.assertIn("renpad_char_<role>", dialog.error_label.text())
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

    def test_relationships_export_is_disabled_without_story_characters(self) -> None:
        dialog = self._dialog()
        self.assertTrue(dialog.story_checkbox.isChecked())
        self.assertTrue(dialog.story_checkbox.isEnabled())
        self.assertFalse(dialog.relationships_checkbox.isEnabled())
        self.assertFalse(dialog.relationships_checkbox.isChecked())
        self.assertTrue(dialog.save_button.isEnabled())
        self.assertIn("# Сюжетных персонажей нет.", dialog.relationships_preview.toPlainText())

    def test_export_both_story_and_relationship_files(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Ты молодец.")
        self.store.set_message_options(message.id, {yuki.id: 2}, False)
        dialog = self._dialog()
        self.assertFalse(dialog.relationships_checkbox.isEnabled())
        self.assertTrue(dialog.relationships_checkbox.isChecked())
        self.assertTrue(dialog.file_warning_label.isVisible())
        self.assertIn("обязателен", dialog.file_warning_label.text())
        self.assertIn(
            "default renpad_trust_yuki = 0",
            dialog.relationships_preview.toPlainText(),
        )
        target = self.data_dir / "exports" / "renpad_story.rpy"
        relationships = target.with_name("renpad_relationships.rpy")
        calls: list[tuple[str, str]] = []

        def choose_path(parent, title, directory, file_filter):
            calls.append((title, directory))
            return (str(target) if len(calls) == 1 else str(relationships)), "*.rpy"

        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            side_effect=choose_path,
        ):
            dialog.save_button.click()
        self.wait(80)
        self.assertTrue(target.exists())
        self.assertTrue(relationships.exists())
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], "Сохранить сценарий Ren’Py")
        self.assertEqual(calls[1][0], "Куда сохранять отношения")
        self.assertEqual(Path(calls[1][1]), relationships)
        story_text = target.read_text(encoding="utf-8")
        relationships_text = relationships.read_text(encoding="utf-8")
        self.assertIn(
            "$ renpad_trust_yuki = min(renpad_trust_yuki_max, "
            "renpad_trust_yuki + 2)",
            story_text,
        )
        self.assertNotIn("min(7,", story_text)
        self.assertIn("Нужен соответствующий файл отношений", story_text)
        self.assertIn("default renpad_trust_yuki = 0", relationships_text)
        self.assertNotIn("default renpad_trust_yuki = 0", story_text)
        self.assertEqual(dialog.exported_path, str(target))
        self.assertIn(str(target), dialog.success_path.text())
        self.assertIn(str(relationships), dialog.success_path.text())
        self.assertEqual(dialog.success_label.text(), "Файлы сохранены")
        self.assertEqual(list(target.parent.glob("*.tmp")), [])

    def test_relationship_export_can_use_another_folder_and_name(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Ты молодец.")
        self.store.set_message_options(message.id, {yuki.id: 2}, False)
        dialog = self._dialog()
        story_path = self.data_dir / "story" / "my_story.rpy"
        relationships_path = self.data_dir / "relations" / "custom_trust.rpy"
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            side_effect=[
                (str(story_path), "*.rpy"),
                (str(relationships_path), "*.rpy"),
            ],
        ):
            dialog.save_button.click()
        self.wait(80)
        self.assertTrue(story_path.exists())
        self.assertTrue(relationships_path.exists())
        self.assertFalse(story_path.with_name("my_relationships.rpy").exists())
        self.assertIn("default renpad_trust_yuki = 0", relationships_path.read_text(encoding="utf-8"))
        self.assertIn(str(story_path), dialog.success_path.text())
        self.assertIn(str(relationships_path), dialog.success_path.text())
        self.assertEqual(dialog.exported_path, str(story_path))

    def test_cancelling_the_relationship_dialog_does_not_write_any_file(self) -> None:
        self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        dialog = self._dialog()
        story_path = self.data_dir / "exports" / "story.rpy"
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            side_effect=[(str(story_path), "*.rpy"), ("", "")],
        ):
            dialog.save_button.click()
        self.wait(60)
        self.assertFalse(story_path.exists())
        self.assertFalse(story_path.with_name("story_relationships.rpy").exists())
        self.assertIsNone(dialog.exported_path)
        self.assertFalse(dialog.success_panel.isVisible())
        self.assertFalse(dialog.io_error_label.isVisible())

    def test_relationship_file_must_have_a_different_path_than_the_story(self) -> None:
        self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        dialog = self._dialog()
        story_path = self.data_dir / "exports" / "same.rpy"
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            side_effect=[(str(story_path), "*.rpy"), (str(story_path), "*.rpy")],
        ):
            dialog.save_button.click()
        self.wait(60)
        self.assertFalse(story_path.exists())
        self.assertIsNone(dialog.exported_path)
        self.assertTrue(dialog.io_error_label.isVisible())
        self.assertIn("другой файл", dialog.io_error_label.text())
        self.assertFalse(dialog.success_panel.isVisible())

    def test_story_with_relationships_exports_both_files_when_unchecked(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Ты молодец.")
        self.store.set_message_options(message.id, {yuki.id: 1}, False)
        dialog = self._dialog()
        dialog.relationships_checkbox.setChecked(False)
        self.wait(50)
        self.assertTrue(dialog.relationships_checkbox.isChecked())
        self.assertFalse(dialog.relationships_checkbox.isEnabled())
        self.assertTrue(dialog.file_warning_label.isVisible())
        self.assertIn("обязателен", dialog.file_warning_label.text())
        story = self.data_dir / "exports" / "renpad_story.rpy"
        relationships = story.with_name("renpad_relationships.rpy")
        calls: list[tuple[str, str]] = []

        def choose_path(parent, title, directory, file_filter):
            calls.append((title, directory))
            return (
                str(story) if len(calls) == 1 else str(relationships),
                "*.rpy",
            )

        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            side_effect=choose_path,
        ) as save_mock:
            dialog.save_button.click()
        self.wait(80)
        self.assertEqual(save_mock.call_count, 2)
        self.assertTrue(story.exists())
        self.assertTrue(relationships.exists())
        self.assertIn("renpad_trust_yuki_max", story.read_text(encoding="utf-8"))
        self.assertIn("обязателен", dialog.file_warning_label.text())

    def test_unreachable_messages_warning_is_shown_without_blocking_export(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Продолжение.")
        first = self.store.create_branch(
            anchor.id,
            "Первая",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        second = self.store.create_branch(
            anchor.id,
            "Вторая",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        self.store.add_message(first.id, self.alice.id, "Первая реплика.")
        self.store.add_message(second.id, self.bob.id, "Вторая реплика.")
        dialog = self._dialog()
        self.assertTrue(dialog.unreachable_warning_label.isVisible())
        warning = dialog.unreachable_warning_label.text()
        self.assertIn("не показываются", warning)
        self.assertIn("условия конца веток", warning)
        self.assertIn("Продолжение.", warning)
        self.assertTrue(dialog.save_button.isEnabled())

        target = self.data_dir / "exports" / "unreachable_story.rpy"
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            return_value=(str(target), "*.rpy"),
        ):
            dialog.save_button.click()
        self.wait(70)
        self.assertTrue(target.exists())
        self.assertIsNotNone(dialog.exported_path)

    def test_condition_above_maximum_is_warned_in_export_dialog_without_blocking(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Продолжение.")
        branch = self.store.create_branch(
            anchor.id,
            "Согласилась",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_JOIN,
            conditions={yuki.id: 2},
        )
        self.store.add_message(branch.id, self.bob.id, "Хорошо.")
        self.store.update_character(
            yuki.id,
            yuki.name,
            yuki.role,
            yuki.color,
            yuki.glyph,
            kind=CHARACTER_STORY,
            max_trust=1,
        )
        dialog = self._dialog()
        self.assertTrue(dialog.condition_warning_label.isVisible())
        warning = dialog.condition_warning_label.text()
        self.assertIn("максимум 1", warning)
        self.assertIn("Согласилась", warning)
        self.assertTrue(dialog.save_button.isEnabled())

        target = self.data_dir / "exports" / "condition_story.rpy"
        relationships = target.with_name("condition_story_relationships.rpy")
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            side_effect=[
                (str(target), "*.rpy"),
                (str(relationships), "*.rpy"),
            ],
        ):
            dialog.save_button.click()
        self.wait(70)
        self.assertTrue(target.exists())
        self.assertTrue(relationships.exists())
        self.assertIsNotNone(dialog.exported_path)

    def test_relationships_only_export_writes_one_file(self) -> None:
        self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        dialog = self._dialog()
        dialog.story_checkbox.setChecked(False)
        self.wait(50)
        self.assertTrue(dialog.relationships_checkbox.isChecked())
        self.assertEqual(dialog.preview_tabs.currentIndex(), 1)
        self.assertEqual(
            [button.text() for button in dialog.preview_tabs.buttons],
            ["История", "Персонажи и отношения"],
        )
        self.assertEqual(
            [button.isChecked() for button in dialog.preview_tabs.buttons],
            [False, True],
        )
        dialog.preview_tabs.buttons[0].click()
        self.wait(30)
        self.assertEqual(dialog.preview_tabs.currentIndex(), 0)
        self.assertEqual(
            [button.isChecked() for button in dialog.preview_tabs.buttons],
            [True, False],
        )
        dialog.preview_tabs.buttons[1].click()
        self.wait(30)
        self.assertEqual(dialog.preview_tabs.currentIndex(), 1)
        target = self.data_dir / "exports" / "renpad_relationships.rpy"
        with patch(
            "renpad.rpy_dialog.QFileDialog.getSaveFileName",
            return_value=(str(target), "*.rpy"),
        ):
            dialog.save_button.click()
        self.wait(70)
        self.assertTrue(target.exists())
        self.assertFalse(target.with_name("renpad_story.rpy").exists())
        self.assertIn("default renpad_trust_yuki = 0", target.read_text(encoding="utf-8"))
        self.assertEqual(dialog.exported_path, str(target))
        self.assertEqual(dialog.success_label.text(), "Сценарий сохранён")


class ThemeTests(UITestCase):
    def tearDown(self) -> None:
        theme.set_theme("light")
        super().tearDown()

    def test_theme_button_switches_dark_and_persists_choice(self) -> None:
        window = self.show_window()
        self.wait(100)
        self.assertEqual(theme.current_theme(), "light")
        self.assertEqual(
            window.header.theme_button.toolTip(), "Переключить на тёмную тему"
        )
        window.composer.set_text("Черновик, который нужно сохранить")
        self.wait(20)

        window.header.theme_button.click()
        self.wait(220)

        self.assertEqual(theme.current_theme(), "dark")
        self.assertEqual(theme.INK, theme.DARK_COLORS["INK"])
        self.assertEqual(theme.BG, theme.DARK_COLORS["BG"])
        self.assertEqual(
            QApplication.instance().palette().color(QPalette.Window).name().upper(),
            theme.DARK_COLORS["BG"],
        )
        self.assertEqual(
            window.header.theme_button.toolTip(), "Переключить на светлую тему"
        )
        self.assertFalse(window.header.theme_button.icon().isNull())
        self.assertEqual(window.composer.text(), "Черновик, который нужно сохранить")
        self.assertEqual(window.toast.label.text(), "Включена тёмная тема")
        settings = json.loads((self.data_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(theme.load_theme(self.data_dir), "dark")

        window.header.theme_button.click()
        self.wait(220)
        self.assertEqual(theme.current_theme(), "light")
        self.assertEqual(
            QApplication.instance().palette().color(QPalette.Window).name().upper(),
            theme.LIGHT_COLORS["BG"],
        )
        self.assertEqual(
            window.header.theme_button.toolTip(), "Переключить на тёмную тему"
        )
        settings = json.loads((self.data_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["theme"], "light")
        self.assertEqual(window.composer.text(), "Черновик, который нужно сохранить")

    def test_theme_switch_is_blocked_while_characters_window_is_open(self) -> None:
        window = self.show_window()
        self.wait(90)
        window.open_characters()
        self.wait(140)
        dialog = window._characters_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.isVisible())

        window.header.theme_button.click()
        self.wait(120)
        self.assertEqual(theme.current_theme(), "light")
        self.assertIn("Закройте окно «Персонажи»", window.toast.label.text())
        dialog._dirty = False
        dialog.close()
        self.wait(50)
        window.header.theme_button.click()
        self.wait(220)
        self.assertEqual(theme.current_theme(), "dark")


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
        self.assertIn("define renpad_char_spark = Character(\"Spark\", who_color=\"#CC6447\")", export_dialog.preview.toPlainText())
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

    def test_branch_relationship_conditions_are_saved(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        dialog = self._dialog(anchor_message_id=anchor.id)
        rows = {character.id: (checkbox, spin) for character, checkbox, spin in dialog.condition_rows}
        rows[yuki.id][0].click()
        self.wait(20)
        yuki_spin = rows[yuki.id][1]
        self.assertTrue(yuki_spin.up_button.isVisible())
        self.assertFalse(yuki_spin.up_button.icon().isNull())
        self.assertTrue(yuki_spin.up_button.isEnabled())
        yuki_spin.up_button.click()
        self.wait(20)
        self.assertEqual(yuki_spin.value(), 2)
        yuki_spin.setValue(4)
        rows[kit.id][0].click()
        rows[kit.id][1].setValue(2)
        dialog.name_input.setText("Кафе")
        dialog.save_button.click()
        self.wait(70)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        branch = self.store.get_branch(dialog.result_branch_id)
        self.assertEqual(
            branch.conditions,
            [
                {"character_id": yuki.id, "min_trust": 4},
                {"character_id": kit.id, "min_trust": 2},
            ],
        )

    def test_condition_above_maximum_warns_but_still_saves(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка.")
        dialog = self._dialog(anchor_message_id=anchor.id)
        rows = {
            character.id: (checkbox, spin)
            for character, checkbox, spin in dialog.condition_rows
        }
        checkbox, spin = rows[yuki.id]
        checkbox.click()
        spin.setValue(8)
        self.wait(30)
        self.assertEqual(spin.value(), 8)
        self.assertTrue(spin.property("invalid"))
        self.assertTrue(dialog.condition_warning_label.isVisible())
        warning = dialog.condition_warning_label.text()
        self.assertIn("максимума персонажа", warning)
        self.assertIn("8", warning)
        self.assertIn("7", warning)
        self.assertTrue(dialog.save_button.isEnabled())

        dialog.save_button.click()
        self.wait(70)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        branch = self.store.get_branch(dialog.result_branch_id)
        self.assertEqual(branch.conditions, [{"character_id": yuki.id, "min_trust": 8}])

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

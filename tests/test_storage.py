from __future__ import annotations

import json
import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from renpad.storage import (
    BRANCH_CHOICE,
    BRANCH_END,
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    BRANCH_STORY,
    CHARACTER_NORMAL,
    CHARACTER_PROTAGONIST,
    CHARACTER_STORY,
    ROOT_BRANCH_ID,
    ROUTE_EXIT,
    ROUTE_MESSAGES,
    CorruptDataError,
    Store,
    StoreError,
    ValidationError,
)
from renpad.i18n import set_language


class StorageTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_root = ROOT / ".test-tmp"
        temp_root.mkdir(exist_ok=True)
        self.data_dir = temp_root / f"renpad-storage-{uuid.uuid4().hex[:10]}"
        self.data_dir.mkdir()
        set_language("ru")
        self.store = Store(self.data_dir, seed_if_new=True)
        self.alice, self.bob = self.store.characters

    def tearDown(self) -> None:
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def _raw(self) -> dict:
        return json.loads((self.data_dir / "data.json").read_text(encoding="utf-8"))

    def _chain(self, branch_id: str, count: int = 1) -> list:
        result = []
        for index in range(count):
            result.append(
                self.store.add_message(branch_id, self.alice.id, f"Сообщение {index + 1}")
            )
        return result

    # -------------------------------------------------------------- основа
    def test_new_store_seeds_characters_root_and_file(self) -> None:
        self.assertTrue((self.data_dir / "data.json").exists())
        self.assertEqual([b.id for b in self.store.branches], [ROOT_BRANCH_ID])
        self.assertEqual(len(self.store.characters), 2)
        self.assertEqual(self.store.messages, [])
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).parent_branch_id, None)
        raw = self._raw()
        self.assertEqual(raw["version"], 3)
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).kind, BRANCH_STORY)
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).ending, BRANCH_END)
        self.assertEqual(len(raw["characters"]), 2)
        self.assertEqual(raw["messages"], [])
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_existing_empty_store_is_not_reseeded(self) -> None:
        for character in list(self.store.characters):
            self.store.delete_character(character.id)
        reloaded = Store(self.data_dir, seed_if_new=True)
        self.assertEqual(reloaded.characters, [])

    # -------------------------------------------------------------- сообщения
    def test_add_message_autosaves_text_character_color_and_position(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "  Привет,\nмир!  ")
        self.assertEqual(message.text, "Привет,\nмир!")
        self.assertEqual(message.author["name"], "Маяк")
        self.assertEqual(message.author["color"], self.bob.color)
        self.assertEqual(message.author["glyph"], self.bob.glyph)
        self.assertIsNone(message.parent_id)

        raw = self._raw()
        saved = raw["messages"][0]
        self.assertEqual(saved["text"], "Привет,\nмир!")
        self.assertEqual(saved["author_id"], self.bob.id)
        self.assertEqual(saved["author"]["name"], "Маяк")
        self.assertEqual(saved["author"]["color"], self.bob.color)
        self.assertEqual(saved["author"]["role"], self.bob.role)
        self.assertEqual(saved["branch_id"], ROOT_BRANCH_ID)
        self.assertEqual(saved["created_at"], message.created_at)

        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(len(reloaded.messages), 1)
        self.assertEqual(reloaded.messages[0].to_dict(), message.to_dict())
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_message_parent_chain_is_linear_inside_branch(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Раз")
        second = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Два")
        third = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Три")
        self.assertIsNone(first.parent_id)
        self.assertEqual(second.parent_id, first.id)
        self.assertEqual(third.parent_id, second.id)
        branch = self.store.create_branch(second.id, "После второго", "#3F7C85")
        child_first = self.store.add_message(branch.id, self.bob.id, "Ветка")
        self.assertEqual(child_first.parent_id, second.id)
        self.assertEqual(branch.parent_branch_id, ROOT_BRANCH_ID)
        self.assertEqual(branch.anchor_message_id, second.id)

    def test_delete_middle_message_reconnects_chain_and_saves(self) -> None:
        first, second, third = self._chain(ROOT_BRANCH_ID, 3)
        self.assertEqual(self.store.message_deletion_stats(second.id), (0, 1))

        removed = self.store.delete_message(second.id)
        self.assertEqual(removed, (0, 1))
        self.assertEqual([m.id for m in self.store.messages], [first.id, third.id])
        self.assertEqual(self.store.get_message(third.id).parent_id, first.id)
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual([m.id for m in reloaded.messages], [first.id, third.id])
        self.assertEqual(reloaded.get_message(third.id).parent_id, first.id)
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_delete_message_with_attached_branches_cascades(self) -> None:
        root_message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "Удаляемое сообщение")
        root_tail = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Хвост основной ветки")
        branch = self.store.create_branch(anchor.id, "Ветка", "#3F7C85")
        branch_message = self.store.add_message(branch.id, self.bob.id, "Сообщение ветки")
        nested = self.store.create_branch(branch_message.id, "Вложенная", "#B44F70")
        nested_message = self.store.add_message(nested.id, self.alice.id, "Сообщение вложенной")
        sibling = self.store.create_branch(root_message.id, "Соседняя", "#5E7D4F")
        sibling_message = self.store.add_message(sibling.id, self.alice.id, "Сообщение соседней")

        self.assertEqual(self.store.message_deletion_stats(anchor.id), (2, 3))
        removed = self.store.delete_message(anchor.id)
        self.assertEqual(removed, (2, 3))
        self.assertEqual(
            {branch.id for branch in self.store.branches},
            {ROOT_BRANCH_ID, sibling.id},
        )
        self.assertEqual(
            {message.id for message in self.store.messages},
            {root_message.id, root_tail.id, sibling_message.id},
        )
        self.assertEqual(self.store.get_message(root_tail.id).parent_id, root_message.id)
        self.assertNotIn(nested_message.id, {m.id for m in self.store.messages})
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(
            {message.id for message in reloaded.messages},
            {root_message.id, root_tail.id, sibling_message.id},
        )

    def test_delete_first_message_of_branch_reconnects_to_anchor(self) -> None:
        root_anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало")
        branch = self.store.create_branch(root_anchor.id, "Ветка", "#3F7C85")
        first = self.store.add_message(branch.id, self.bob.id, "Первый")
        second = self.store.add_message(branch.id, self.alice.id, "Второй")

        removed = self.store.delete_message(first.id)
        self.assertEqual(removed, (0, 1))
        self.assertEqual(self.store.get_message(second.id).parent_id, branch.anchor_message_id)
        self.assertEqual(self.store.get_branch(branch.id).id, branch.id)
        self.assertEqual([m.id for m in self.store.branch_messages(branch.id)], [second.id])
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.get_message(second.id).parent_id, root_anchor.id)

    def test_edit_message_saves_marks_edited_and_rejects_empty(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Черновик")
        self.assertIsNone(message.edited_at)
        edited = self.store.edit_message(message.id, "  Исправленный текст  ")
        self.assertEqual(edited.text, "Исправленный текст")
        self.assertIsNotNone(edited.edited_at)
        self.assertEqual(self._raw()["messages"][0]["text"], "Исправленный текст")
        self.assertIsNotNone(self._raw()["messages"][0]["edited_at"])

        with self.assertRaises(ValidationError):
            self.store.edit_message(message.id, "   \n ")
        self.assertEqual(self.store.get_message(message.id).text, "Исправленный текст")

    def test_editing_does_not_change_author_or_created_time(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Текст")
        before = (message.author.copy(), message.created_at, message.parent_id)
        self.store.edit_message(message.id, "Новый текст")
        after = self.store.get_message(message.id)
        self.assertEqual((after.author, after.created_at, after.parent_id), before)

    # -------------------------------------------------------------- ветки
    def test_three_branches_after_message_and_visible_chain_switches(self) -> None:
        self._chain(ROOT_BRANCH_ID, 2)
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branches = [
            self.store.create_branch(anchor.id, name, color)
            for name, color in (
                ("Тропа к маяку", "#3F7C85"),
                ("Лесная тропа", "#5E7D4F"),
                ("Тропа вдоль реки", "#BF5A43"),
            )
        ]
        self.assertEqual(len(self.store.branches_at(anchor.id)), 3)
        self.assertEqual(self.store.child_branches(ROOT_BRANCH_ID), branches)
        contents = {}
        for index, branch in enumerate(branches):
            contents[branch.id] = self.store.add_message(branch.id, self.alice.id, f"Ветка {index}")

        for branch in branches:
            visible, active = self.store.visible_chain(branch.id)
            ids = [m.id for m in visible]
            self.assertEqual(ids[:3], [m.id for m in self.store.branch_messages(ROOT_BRANCH_ID)])
            self.assertEqual(ids[3:], [contents[branch.id].id])
            for other in branches:
                if other.id != branch.id:
                    self.assertNotIn(contents[other.id].id, ids)
            self.assertEqual(active, {anchor.id: branch.id})

    def test_nested_branch_chain_stops_parent_at_anchor(self) -> None:
        root_msg = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Корень")
        branch = self.store.create_branch(root_msg.id, "Первая", "#3F7C85")
        first = self.store.add_message(branch.id, self.bob.id, "Раз")
        anchor = self.store.add_message(branch.id, self.alice.id, "Два — развилка")
        hidden_tail = self.store.add_message(branch.id, self.bob.id, "Хвост первой")
        nested = self.store.create_branch(anchor.id, "Вложенная", "#B44F70")
        nested_message = self.store.add_message(nested.id, self.alice.id, "Внутри")

        visible, active = self.store.visible_chain(nested.id)
        ids = [m.id for m in visible]
        self.assertEqual(ids, [root_msg.id, first.id, anchor.id, nested_message.id])
        self.assertNotIn(hidden_tail.id, ids)
        self.assertEqual(active, {root_msg.id: branch.id, anchor.id: nested.id})
        self.assertEqual(self.store.branch_path(nested.id), [self.store.get_branch("root"), branch, nested])
        self.assertEqual(self.store.branch_depth(nested.id), 2)
        self.assertEqual(
            self.store.branch_segment(branch.id, anchor.id),
            [first, anchor],
        )

    def test_visible_route_adds_join_tails_as_separate_coloured_sections(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Кафе?")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "После кафе")
        cafe = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        c1 = self.store.add_message(cafe.id, self.alice.id, "Чай")
        c2 = self.store.add_message(cafe.id, self.bob.id, "Кофе")
        c3 = self.store.add_message(cafe.id, self.alice.id, "Ещё посидим")
        tea = self.store.create_branch(
            c2.id,
            "Чай",
            "#D9A441",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        t1 = self.store.add_message(tea.id, self.bob.id, "Бергамот")

        blocks, active = self.store.visible_route(tea.id)
        self.assertEqual(
            [
                (block.kind, block.branch.name, [message.id for message in block.messages])
                for block in blocks
            ],
            [
                (ROUTE_MESSAGES, "Основная ветка", [first.id, anchor.id]),
                (ROUTE_MESSAGES, "Кафе", [c1.id, c2.id]),
                (ROUTE_MESSAGES, "Чай", [t1.id]),
                (ROUTE_EXIT, "Чай", []),
                (ROUTE_MESSAGES, "Кафе", [c3.id]),
                (ROUTE_EXIT, "Кафе", []),
                (ROUTE_MESSAGES, "Основная ветка", [tail.id]),
            ],
        )
        self.assertEqual(active, {anchor.id: cafe.id, c2.id: tea.id})
        self.assertEqual(
            [message.id for message in self.store.visible_route_messages(tea.id)],
            [first.id, anchor.id, c1.id, c2.id, t1.id, c3.id, tail.id],
        )

    def test_visible_route_stops_when_a_branch_ends_or_returns_to_choice(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "После развилки")
        parent = self.store.create_branch(
            anchor.id, "Сцена", "#3F7C85", kind=BRANCH_STORY, ending=BRANCH_END
        )
        p1 = self.store.add_message(parent.id, self.alice.id, "В сцене")
        p2 = self.store.add_message(parent.id, self.bob.id, "Продолжение сцены")
        child = self.store.create_branch(
            p1.id, "Реплика", "#B44F70", kind=BRANCH_OPTIONAL, ending=BRANCH_JOIN
        )
        c1 = self.store.add_message(child.id, self.alice.id, "Внутри")

        blocks, _active = self.store.visible_route(child.id)
        self.assertEqual(
            [message.id for message in self.store.visible_route_messages(child.id)],
            [first.id, anchor.id, p1.id, c1.id, p2.id],
        )
        self.assertEqual(
            [(block.kind, block.branch.name) for block in blocks],
            [
                (ROUTE_MESSAGES, "Основная ветка"),
                (ROUTE_MESSAGES, "Сцена"),
                (ROUTE_MESSAGES, "Реплика"),
                (ROUTE_EXIT, "Реплика"),
                (ROUTE_MESSAGES, "Сцена"),
                (ROUTE_EXIT, "Сцена"),
            ],
        )
        self.assertNotIn(tail.id, [message.id for message in self.store.visible_route_messages(child.id)])

        self.store.update_branch(
            parent.id, kind=BRANCH_OPTIONAL, ending=BRANCH_CHOICE
        )
        blocks, _active = self.store.visible_route(child.id)
        self.assertEqual(
            [message.id for message in self.store.visible_route_messages(child.id)],
            [first.id, anchor.id, p1.id, c1.id, p2.id],
        )
        self.assertEqual(blocks[-1].kind, ROUTE_EXIT)
        self.assertEqual(blocks[-1].branch.name, "Сцена")

    def test_open_route_keeps_reachable_branches_at_different_anchors(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Начало")
        anchor1 = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Первый выбор")
        middle = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Между выборами")
        anchor2 = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Второй выбор")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.bob.id, "После выбора")
        bus = self.store.create_branch(
            anchor1.id, "На автобусе", "#8A5A44", ending=BRANCH_JOIN
        )
        bus_message = self.store.add_message(bus.id, self.alice.id, "Едем на автобусе.")
        refused = self.store.create_branch(
            anchor2.id, "Отказалась", "#B44F70", ending=BRANCH_JOIN
        )
        refused_message = self.store.add_message(refused.id, self.bob.id, "Я против.")

        blocks, active = self.store.visible_route(
            refused.id, {bus.id, refused.id}
        )
        self.assertEqual(
            [
                (block.kind, block.branch.name, [message.id for message in block.messages])
                for block in blocks
            ],
            [
                (ROUTE_MESSAGES, "Основная ветка", [first.id, anchor1.id]),
                (ROUTE_MESSAGES, "На автобусе", [bus_message.id]),
                (ROUTE_EXIT, "На автобусе", []),
                (ROUTE_MESSAGES, "Основная ветка", [middle.id, anchor2.id]),
                (ROUTE_MESSAGES, "Отказалась", [refused_message.id]),
                (ROUTE_EXIT, "Отказалась", []),
                (ROUTE_MESSAGES, "Основная ветка", [tail.id]),
            ],
        )
        self.assertEqual(active, {anchor1.id: bus.id, anchor2.id: refused.id})
        self.assertEqual(
            self.store.normalize_open_branches(
                {bus.id, refused.id},
                {branch.id for branch in self.store.branch_path(refused.id)},
            ),
            {bus.id, refused.id},
        )

    def test_open_route_replaces_same_anchor_and_drops_unreachable_branches(self) -> None:
        anchor1 = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Первый выбор")
        self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Между выборами")
        anchor2 = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Второй выбор")
        bus = self.store.create_branch(
            anchor1.id, "На автобусе", "#8A5A44", ending=BRANCH_JOIN
        )
        bus_message = self.store.add_message(bus.id, self.alice.id, "Едем на автобусе.")
        tea = self.store.create_branch(
            bus_message.id, "Чай в дороге", "#B44F70", ending=BRANCH_JOIN
        )
        tea_message = self.store.add_message(tea.id, self.bob.id, "Чай.")
        refused = self.store.create_branch(
            anchor2.id, "Отказалась", "#B44F70", ending=BRANCH_JOIN
        )
        self.store.add_message(refused.id, self.bob.id, "Я против.")
        agreed = self.store.create_branch(
            anchor2.id, "Согласилась", "#2F5D50", ending=BRANCH_JOIN
        )
        self.store.add_message(agreed.id, self.alice.id, "Хорошо.")
        final = self.store.create_branch(
            anchor1.id, "Финал", "#A87427", ending=BRANCH_END
        )
        self.store.add_message(final.id, self.alice.id, "Конец.")

        open_before = {bus.id, tea.id, refused.id}
        agreed_path = {
            branch.id for branch in self.store.branch_path(agreed.id)
        }
        self.assertEqual(
            self.store.normalize_open_branches(open_before, agreed_path),
            {bus.id, tea.id, agreed.id},
        )
        self.assertEqual(
            self.store.normalize_open_branches(
                {bus.id, tea.id, refused.id, agreed.id}, agreed_path
            ),
            {bus.id, tea.id, agreed.id},
        )

        # A branch ending the story at an earlier anchor makes later choices
        # unreachable; they are closed when it is opened.
        final_path = {branch.id for branch in self.store.branch_path(final.id)}
        self.assertEqual(
            self.store.normalize_open_branches(
                {bus.id, tea.id, refused.id}, final_path
            ),
            {final.id},
        )
        _blocks, active = self.store.visible_route(agreed.id, {bus.id, tea.id, agreed.id})
        self.assertEqual(active[bus_message.id], tea.id)

    def test_branch_tree_keeps_children_under_parent_regardless_of_creation_order(self) -> None:
        root_message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Корень")
        first = self.store.create_branch(root_message.id, "Первая", "#3F7C85")
        first_message = self.store.add_message(first.id, self.bob.id, "Сообщение первой")
        second = self.store.create_branch(root_message.id, "Вторая", "#B44F70")
        third = self.store.create_branch(root_message.id, "Третья", "#BF5A43")
        nested = self.store.create_branch(first_message.id, "Вложенная", "#7A5EA8")
        nested_message = self.store.add_message(nested.id, self.alice.id, "Сообщение вложенной")
        deep = self.store.create_branch(nested_message.id, "Глубокая", "#A87427")

        tree = self.store.branch_tree()
        self.assertEqual(
            [(branch.id, depth) for branch, depth in tree],
            [
                (ROOT_BRANCH_ID, 0),
                (first.id, 1),
                (nested.id, 2),
                (deep.id, 3),
                (second.id, 1),
                (third.id, 1),
            ],
        )

    def test_branch_name_rename_and_color_are_saved(self) -> None:
        root_msg = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branch = self.store.create_branch(root_msg.id, "Ветка 1", "#3F7C85")
        updated = self.store.update_branch(branch.id, name="  Тропа   к маяку ", color="#b44f70")
        self.assertEqual(updated.name, "Тропа к маяку")
        self.assertEqual(updated.color, "#B44F70")
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.get_branch(branch.id).name, "Тропа к маяку")
        self.assertEqual(reloaded.get_branch(branch.id).color, "#B44F70")
        self.assertEqual(self.store.suggest_branch_name(), "Ветка 1")
        self.store.create_branch(root_msg.id, "Ветка 1", "#7A5EA8")
        self.assertEqual(self.store.suggest_branch_name(), "Ветка 2")

    def test_branch_kind_and_ending_combinations_are_saved_and_validated(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        story = self.store.create_branch(
            anchor.id, "Сюжет", "#3F7C85", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        optional = self.store.create_branch(
            anchor.id, "Сцена", "#B44F70", kind=BRANCH_OPTIONAL
        )
        self.assertEqual(story.kind, BRANCH_STORY)
        self.assertEqual(story.ending, BRANCH_JOIN)
        self.assertEqual(optional.kind, BRANCH_OPTIONAL)
        self.assertEqual(optional.ending, BRANCH_CHOICE)

        saved = self._raw()["branches"][-2:]
        self.assertEqual([item["kind"] for item in saved], [BRANCH_STORY, BRANCH_OPTIONAL])
        self.assertEqual([item["ending"] for item in saved], [BRANCH_JOIN, BRANCH_CHOICE])
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.get_branch(story.id).ending, BRANCH_JOIN)
        self.assertEqual(reloaded.get_branch(optional.id).kind, BRANCH_OPTIONAL)

        updated = self.store.update_branch(
            optional.id, kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        self.assertEqual((updated.kind, updated.ending), (BRANCH_STORY, BRANCH_JOIN))
        # Changing only the type adjusts an ending that is no longer valid.
        self.store.update_branch(optional.id, ending=BRANCH_END)
        changed = self.store.update_branch(optional.id, kind=BRANCH_OPTIONAL)
        self.assertEqual((changed.kind, changed.ending), (BRANCH_OPTIONAL, BRANCH_CHOICE))

        for kind, ending in (
            (BRANCH_STORY, BRANCH_CHOICE),
            (BRANCH_OPTIONAL, BRANCH_END),
            ("unknown", BRANCH_END),
            (BRANCH_STORY, "unknown"),
        ):
            with self.subTest(kind=kind, ending=ending), self.assertRaises(ValidationError):
                self.store.create_branch(
                    anchor.id, f"Некорректная {kind} {ending}", "#5E7D4F", kind=kind, ending=ending
                )

        with self.assertRaises(ValidationError):
            self.store.update_branch(ROOT_BRANCH_ID, kind=BRANCH_OPTIONAL)
        with self.assertRaises(ValidationError):
            self.store.update_branch(ROOT_BRANCH_ID, ending=BRANCH_JOIN)
        root = self.store.get_branch(ROOT_BRANCH_ID)
        self.assertEqual((root.kind, root.ending), (BRANCH_STORY, BRANCH_END))

    def test_legacy_version_1_is_migrated_to_story_branches(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branch = self.store.create_branch(message.id, "Старая ветка", "#3F7C85")
        raw = self._raw()
        raw["version"] = 1
        for item in raw["branches"]:
            item.pop("kind", None)
            item.pop("ending", None)
        (self.data_dir / "data.json").write_text(
            json.dumps(raw, ensure_ascii=False), encoding="utf-8"
        )

        migrated = Store(self.data_dir, seed_if_new=False)
        restored = migrated.get_branch(branch.id)
        self.assertEqual((restored.kind, restored.ending), (BRANCH_STORY, BRANCH_END))
        self.assertEqual(len(migrated.messages), 1)
        saved = self._raw()
        self.assertEqual(saved["version"], 3)
        self.assertEqual(saved["branches"][-1]["kind"], BRANCH_STORY)
        self.assertEqual(saved["branches"][-1]["ending"], BRANCH_END)

    def test_version_2_is_migrated_with_character_and_relation_defaults(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branch = self.store.create_branch(message.id, "Старая ветка", "#3F7C85")
        raw = self._raw()
        raw["version"] = 2
        for character in raw["characters"]:
            character.pop("kind", None)
            character.pop("max_trust", None)
        for item in raw["messages"]:
            item.pop("effects", None)
            item.pop("prompt_player_name", None)
        for item in raw["branches"]:
            item.pop("conditions", None)
        (self.data_dir / "data.json").write_text(
            json.dumps(raw, ensure_ascii=False), encoding="utf-8"
        )
        migrated = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(migrated.get_character(self.alice.id).kind, CHARACTER_NORMAL)
        self.assertEqual(migrated.get_character(self.alice.id).max_trust, 0)
        self.assertEqual(migrated.get_message(message.id).effects, [])
        self.assertFalse(migrated.get_message(message.id).prompt_player_name)
        self.assertEqual(migrated.get_branch(branch.id).conditions, [])
        self.assertEqual(self._raw()["version"], 3)

    def test_intermediate_version_4_drops_the_draft_hidden_flag(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branch = self.store.create_branch(message.id, "Старая ветка", "#3F7C85")
        raw = self._raw()
        raw["version"] = 4
        for item in raw["branches"]:
            item["hidden"] = True
        (self.data_dir / "data.json").write_text(
            json.dumps(raw, ensure_ascii=False), encoding="utf-8"
        )
        migrated = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(migrated.get_branch(branch.id).name, "Старая ветка")
        self.assertFalse(hasattr(migrated.get_branch(branch.id), "hidden"))
        saved = self._raw()
        self.assertEqual(saved["version"], 3)
        self.assertTrue(all("hidden" not in item for item in saved["branches"]))

    def test_character_kinds_max_trust_and_single_protagonist(self) -> None:
        hero = self.store.create_character(
            "ГГ", "hero", "#A63E56", "spark", kind=CHARACTER_PROTAGONIST
        )
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        self.assertEqual((hero.kind, hero.max_trust), (CHARACTER_PROTAGONIST, 0))
        self.assertEqual((yuki.kind, yuki.max_trust), (CHARACTER_STORY, 7))
        self.assertTrue(self.store.protagonist() is hero)
        with self.assertRaises(ValidationError):
            self.store.create_character(
                "Второй ГГ", "hero2", "#3F7C85", kind=CHARACTER_PROTAGONIST
            )
        for value in (0, 100):
            with self.assertRaises(ValidationError):
                self.store.create_character(
                    f"Неверный {value}", f"bad{value}", "#3F7C85", kind=CHARACTER_STORY, max_trust=value
                )
        updated = self.store.update_character(
            self.bob.id,
            self.bob.name,
            self.bob.role,
            self.bob.color,
            self.bob.glyph,
            kind=CHARACTER_STORY,
            max_trust=5,
        )
        self.assertEqual((updated.kind, updated.max_trust), (CHARACTER_STORY, 5))
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.get_character(self.bob.id).max_trust, 5)
        self.assertEqual(reloaded.protagonist().id, hero.id)

    def test_message_effects_name_prompt_and_validation(self) -> None:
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
        updated = self.store.set_message_options(
            message.id, {kit.id: 2, yuki.id: 1}, True
        )
        self.assertEqual(
            updated.effects,
            [
                {"character_id": yuki.id, "amount": 1},
                {"character_id": kit.id, "amount": 2},
            ],
        )
        self.assertTrue(updated.prompt_player_name)
        raw = self._raw()["messages"][-1]
        self.assertEqual(raw["effects"], updated.effects)
        self.assertTrue(raw["prompt_player_name"])
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertTrue(reloaded.get_message(message.id).prompt_player_name)

        with self.assertRaises(ValidationError):
            self.store.set_message_options(message.id, {self.alice.id: 1}, False)
        with self.assertRaises(ValidationError):
            self.store.set_message_options(message.id, {yuki.id: 0}, False)
        with self.assertRaises(ValidationError):
            self.store.set_message_options(message.id, {yuki.id: 8}, False)
        with self.assertRaises(ValidationError):
            self.store.set_message_options(message.id, {"missing": 1}, False)

        no_hero = Store(self.data_dir / "no-hero", seed_if_new=True)
        plain = no_hero.add_message(ROOT_BRANCH_ID, no_hero.characters[0].id, "Текст")
        with self.assertRaises(ValidationError):
            no_hero.set_message_options(plain.id, {}, True)
        no_hero.set_message_options(plain.id, {}, False)

    def test_branch_conditions_are_saved_and_validated(self) -> None:
        self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        yuki = self.store.story_characters()[0]
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branch = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            conditions={yuki.id: 4, kit.id: 2},
        )
        self.assertEqual(
            branch.conditions,
            [
                {"character_id": yuki.id, "min_trust": 4},
                {"character_id": kit.id, "min_trust": 2},
            ],
        )
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.get_branch(branch.id).conditions, branch.conditions)
        updated = self.store.update_branch(branch.id, conditions={yuki.id: 6})
        self.assertEqual(updated.conditions, [{"character_id": yuki.id, "min_trust": 6}])
        updated = self.store.update_branch(branch.id, conditions={yuki.id: 8})
        self.assertEqual(updated.conditions, [{"character_id": yuki.id, "min_trust": 8}])
        for conditions in (
            {self.alice.id: 1},
            {yuki.id: 100},
            [{"character_id": yuki.id, "min_trust": 1}, {"character_id": yuki.id, "min_trust": 2}],
        ):
            with self.subTest(conditions=conditions), self.assertRaises(ValidationError):
                self.store.update_branch(branch.id, conditions=conditions)
        with self.assertRaises(ValidationError):
            self.store.update_branch(ROOT_BRANCH_ID, conditions={yuki.id: 1})

    def test_lowering_character_maximum_keeps_conditions_above_the_new_limit(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        branch = self.store.create_branch(
            anchor.id, "Согласилась", "#3F7C85", conditions={yuki.id: 4}
        )
        message = self.store.add_message(
            branch.id, self.alice.id, "Согласилась."
        )
        self.store.set_message_options(message.id, {yuki.id: 5}, False)

        updated = self.store.update_character(
            yuki.id,
            yuki.name,
            yuki.role,
            yuki.color,
            yuki.glyph,
            kind=CHARACTER_STORY,
            max_trust=1,
        )

        self.assertEqual(updated.max_trust, 1)
        self.assertEqual(
            self.store.get_branch(branch.id).conditions,
            [{"character_id": yuki.id, "min_trust": 4}],
        )
        self.assertEqual(
            self.store.get_message(message.id).effects,
            [{"character_id": yuki.id, "amount": 1}],
        )
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(
            reloaded.get_branch(branch.id).conditions,
            [{"character_id": yuki.id, "min_trust": 4}],
        )

    def test_deleting_characters_removes_effects_conditions_and_prompt(self) -> None:
        hero = self.store.create_character(
            "ГГ", "hero", "#A63E56", kind=CHARACTER_PROTAGONIST
        )
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        message = self.store.add_message(ROOT_BRANCH_ID, hero.id, "Текст")
        self.store.set_message_options(message.id, {yuki.id: 1}, True)
        branch = self.store.create_branch(
            message.id, "Ветка", "#3F7C85", conditions={yuki.id: 2}
        )
        self.store.delete_character(yuki.id)
        self.assertEqual(self.store.get_message(message.id).effects, [])
        self.assertEqual(self.store.get_branch(branch.id).conditions, [])
        self.store.set_message_options(message.id, {}, True)
        self.store.delete_character(hero.id)
        self.assertFalse(self.store.get_message(message.id).prompt_player_name)

    def test_branch_and_character_names_are_unique_case_insensitive(self) -> None:
        root_msg = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Развилка")
        self.store.create_branch(root_msg.id, "Тропа", "#3F7C85")
        with self.assertRaises(ValidationError):
            self.store.create_branch(root_msg.id, "  тропа ", "#7A5EA8")
        with self.assertRaises(ValidationError):
            self.store.update_branch(root_msg.branch_id, name="ТРОПА")
        with self.assertRaises(ValidationError):
            self.store.update_branch(ROOT_BRANCH_ID, name="Тропа")
        with self.assertRaises(ValidationError):
            self.store.create_character("искра", "dup_role", "#CC6447")
        with self.assertRaises(ValidationError):
            self.store.update_character(self.bob.id, "ИСКРА", "other_role", "#3F7C85", "moon")

    def test_root_branch_can_be_renamed_and_recolored_but_not_deleted(self) -> None:
        self.store.update_branch(ROOT_BRANCH_ID, name="У костра", color="#ABC123")
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).name, "У костра")
        self.assertEqual(self.store.get_branch(ROOT_BRANCH_ID).color, "#ABC123")
        with self.assertRaises(ValidationError):
            self.store.delete_branch(ROOT_BRANCH_ID)
        self.assertTrue(self.store.get_branch(ROOT_BRANCH_ID))

    def test_delete_branch_cascades_only_its_subtree(self) -> None:
        root_msg = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Корень")
        first = self.store.create_branch(root_msg.id, "Первая", "#3F7C85")
        first_msg = self.store.add_message(first.id, self.bob.id, "Текст первой")
        nested = self.store.create_branch(first_msg.id, "Вложенная", "#B44F70")
        nested_msg = self.store.add_message(nested.id, self.alice.id, "Текст вложенной")
        other = self.store.create_branch(root_msg.id, "Соседняя", "#BF5A43")
        other_msg = self.store.add_message(other.id, self.alice.id, "Текст соседней")

        self.assertEqual(self.store.deletion_stats(first.id), (2, 2))
        removed = self.store.delete_branch(first.id)
        self.assertEqual(removed, (2, 2))
        remaining_branch_ids = {b.id for b in self.store.branches}
        self.assertEqual(remaining_branch_ids, {ROOT_BRANCH_ID, other.id})
        remaining_message_ids = {m.id for m in self.store.messages}
        self.assertEqual(remaining_message_ids, {root_msg.id, other_msg.id})
        self.assertNotIn(first_msg.id, remaining_message_ids)
        self.assertNotIn(nested_msg.id, remaining_message_ids)
        with self.assertRaises(ValidationError):
            self.store.get_branch(nested.id)
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual({m.id for m in reloaded.messages}, remaining_message_ids)

    # -------------------------------------------------------------- персонажи
    def test_create_and_update_character_and_sync_message_snapshots(self) -> None:
        created = self.store.create_character("Тихий Ветер", "wanderer", "#7a5ea8", "feather")
        self.assertEqual(created.color, "#7A5EA8")
        message = self.store.add_message(ROOT_BRANCH_ID, created.id, "Я слышу море.")
        updated = self.store.update_character(
            created.id, "Ветер", "guide", "#b44f70", "leaf"
        )
        self.assertEqual(updated.name, "Ветер")
        self.assertEqual(message.author["name"], "Ветер")
        self.assertEqual(message.author["color"], "#B44F70")
        self.assertEqual(message.author["glyph"], "leaf")
        self.assertEqual(self.store.get_message(message.id).author["role"], "guide")
        raw = self._raw()
        saved_message = raw["messages"][0]
        self.assertEqual(saved_message["author"]["name"], "Ветер")
        self.assertEqual(saved_message["author"]["color"], "#B44F70")
        raw_character = next(c for c in raw["characters"] if c["id"] == created.id)
        self.assertEqual(raw_character["role"], "guide")
        self.assertEqual(raw_character["glyph"], "leaf")

    def test_deleting_character_keeps_author_snapshot_in_messages(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Я останусь в тексте.")
        self.store.delete_character(self.alice.id)
        self.assertEqual(len(self.store.characters), 1)
        saved = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(len(saved.characters), 1)
        restored = saved.get_message(message.id)
        self.assertEqual(restored.author["name"], "Искра")
        self.assertEqual(restored.author["color"], self.alice.color)
        self.assertEqual(restored.author["glyph"], self.alice.glyph)

    def test_character_validation_and_latin_define_roles(self) -> None:
        with self.assertRaises(ValidationError):
            self.store.create_character("   ", "temp_role", "#CC6447")
        with self.assertRaises(ValidationError):
            self.store.create_character("Имя", "temp_role", "not-a-color")
        with self.assertRaises(ValidationError):
            self.store.create_character("Имя", "temp_role", "#CC6447", "rocket")
        with self.assertRaises(ValidationError):
            self.store.create_character("Длинное имя" * 5, "temp_role", "#CC6447")

        # Роль — это имя define в Ren'Py: только латиница, цифры и подчёркивание.
        for index, invalid_role in enumerate(
            ("", "   ", "рассказчик", "1guide", "my-role", "my role", "гид_2")
        ):
            with self.subTest(role=invalid_role), self.assertRaises(ValidationError):
                self.store.create_character(f"Персонаж {index}", invalid_role, "#CC6447")
        for reserved in (
            "class",
            "for",
            "menu",
            "label",
            "renpy",
            "Character",
            "narrator",
            "renpad_trust_yuki",
        ):
            with self.subTest(reserved=reserved), self.assertRaises(ValidationError):
                self.store.create_character(f"Служебный {reserved}", reserved, "#CC6447")

        character = self.store.create_character("Гид", "_guide_2", "#4b5b9a")
        self.assertEqual(character.role, "_guide_2")
        self.assertEqual(character.color, "#4B5B9A")
        self.assertEqual(character.glyph, "spark")

        # Совпадение ролей без учёта регистра запрещено.
        with self.assertRaises(ValidationError):
            self.store.create_character("Второй Гид", "_GUIDE_2", "#3F7C85")
        with self.assertRaises(ValidationError):
            self.store.update_character(self.bob.id, "Маяк", "ISKRA", "#3F7C85", "moon")
        self.assertEqual(self.store.get_character(self.bob.id).role, "mayak")
        # Собственное имя роли при редактировании не считается дубликатом.
        updated = self.store.update_character(
            character.id, "Гид", "_guide_2", "#B65B3F", "leaf"
        )
        self.assertEqual(updated.role, "_guide_2")
        self.assertEqual(updated.color, "#B65B3F")

    def test_default_roles_are_ready_for_renpy_defines(self) -> None:
        self.assertEqual([c.role for c in self.store.characters], ["iskra", "mayak"])
        with self.assertRaises(ValidationError):
            self.store.create_character("Дубль", "ISKRA", "#7A5EA8")

    # -------------------------------------------------------------- валидация и восстановление
    def test_message_and_branch_validation(self) -> None:
        with self.assertRaises(ValidationError):
            self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "  \n ")
        with self.assertRaises(ValidationError):
            self.store.add_message("missing", self.alice.id, "Текст")
        with self.assertRaises(ValidationError):
            self.store.add_message(ROOT_BRANCH_ID, "missing", "Текст")
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Текст")
        with self.assertRaises(ValidationError):
            self.store.create_branch(message.id, "   ", "#3F7C85")
        with self.assertRaises(ValidationError):
            self.store.create_branch(message.id, "Ветка", "#12345")
        with self.assertRaises(ValidationError):
            self.store.create_branch(message.id, "Ветка", "#GGGGGG")
        with self.assertRaises(ValidationError):
            self.store.create_branch("missing", "Ветка", "#3F7C85")

    def test_corrupt_json_is_backed_up_in_recovery_mode(self) -> None:
        path = self.data_dir / "data.json"
        path.write_text("{это не json", encoding="utf-8")
        with self.assertRaises(CorruptDataError):
            Store(self.data_dir, recover=False)
        recovered = Store(self.data_dir, seed_if_new=True, recover=True)
        self.assertIsNotNone(recovered.recovered_from)
        backup = recovered.recovered_from
        self.assertTrue(backup.exists())
        self.assertIn("data.corrupt-", backup.name)
        self.assertEqual(backup.read_text(encoding="utf-8"), "{это не json")
        self.assertEqual(len(recovered.branches), 1)
        self.assertEqual(len(recovered.messages), 0)
        self.assertTrue((self.data_dir / "data.json").exists())

    def test_structurally_invalid_data_is_rejected(self) -> None:
        message = self.store.add_message(ROOT_BRANCH_ID, self.alice.id, "Текст")
        raw = self._raw()
        raw["messages"][0]["parent_id"] = "msg_missing"
        (self.data_dir / "data.json").write_text(
            json.dumps(raw, ensure_ascii=False), encoding="utf-8"
        )
        with self.assertRaises(CorruptDataError):
            Store(self.data_dir, recover=False)

        raw = self._raw()
        raw["messages"][0]["parent_id"] = message.parent_id
        raw["branches"][0]["name"] = "Основная ветка"
        raw["branches"][0]["color"] = "#2F5D50"
        raw["version"] = 99
        (self.data_dir / "data.json").write_text(
            json.dumps(raw, ensure_ascii=False), encoding="utf-8"
        )
        with self.assertRaises(CorruptDataError):
            Store(self.data_dir, recover=False)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import re
import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from renpad.rpy_export import (  # noqa: E402
    RpyExportError,
    build_relationships_rpy,
    build_rpy,
    character_define_name,
    condition_limit_issues,
    condition_requirements_for_character,
    escape_renpy_text,
    export_stats,
    relationships_path_for,
    story_uses_relationships,
    trust_variable,
    unreachable_by_branch,
    unreachable_messages,
    validate_export,
    write_rpy,
)
from renpad.i18n import set_language  # noqa: E402
from renpad.storage import (  # noqa: E402
    BRANCH_CHOICE,
    BRANCH_END,
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    BRANCH_STORY,
    CHARACTER_PROTAGONIST,
    CHARACTER_STORY,
    ROOT_BRANCH_ID,
    Store,
    ValidationError,
)


class RpyExportTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_root = ROOT / ".test-tmp"
        temp_root.mkdir(exist_ok=True)
        self.data_dir = temp_root / f"renpad-rpy-{uuid.uuid4().hex[:10]}"
        self.data_dir.mkdir()
        set_language("ru")
        self.store = Store(self.data_dir, seed_if_new=True)
        self.iskra, self.mayak = self.store.characters

    def tearDown(self) -> None:
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def _labels(self, text: str) -> list[str]:
        return re.findall(r"^label ([A-Za-z_][A-Za-z0-9_]*):$", text, re.MULTILINE)

    def _jumps(self, text: str) -> list[str]:
        return re.findall(r"^\s+jump ([A-Za-z_][A-Za-z0-9_]*)$", text, re.MULTILINE)

    def _block(self, text: str, label: str) -> str:
        """Body of one label up to the next branch comment or label."""
        body = text.split(f"label {label}:\n", 1)[1]
        for marker in ("\n# Ветка:", "\nlabel "):
            if marker in body:
                body = body.split(marker, 1)[0]
        return body

    def _assert_script_is_consistent(self, text: str) -> None:
        labels = self._labels(text)
        self.assertEqual(len(labels), len(set(labels)), "метки не должны повторяться")
        for target in self._jumps(text):
            self.assertIn(target, labels, f"jump ведёт на несуществующую метку {target}")
        self.assertNotRegex(text, r"[\u0400-\u04FF]+\s*=\s*Character")

    # -------------------------------------------------------------- персонажи и текст
    def test_character_defines_use_role_name_and_color_from_store(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Первый голос.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Второй голос.")
        text = build_rpy(self.store)
        self.assertIn(
            'define renpad_char_iskra = Character("Искра", who_color="#CC6447")', text
        )
        self.assertIn(
            'define renpad_char_mayak = Character("Маяк", who_color="#3F7C85")', text
        )
        self.assertIn('    renpad_char_iskra "Первый голос."', text)
        self.assertIn('    renpad_char_mayak "Второй голос."', text)
        self.assertEqual(text.count("Character("), 2)
        self._assert_script_is_consistent(text)

    def test_character_defines_use_a_reserved_prefix_without_runtime_collisions(self) -> None:
        self.store.create_character(
            "ГГ", "hero", "#A63E56", "spark", kind=CHARACTER_PROTAGONIST
        )
        self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        self.store.create_character(
            "Доверие",
            "trust_yuki",
            "#3F7C85",
            "star",
            kind=CHARACTER_STORY,
            max_trust=7,
        )
        self.store.create_character(
            "Имя игрока",
            "player_name",
            "#7A5EA8",
            "moon",
            kind=CHARACTER_STORY,
            max_trust=3,
        )
        message = self.store.add_message(
            ROOT_BRANCH_ID, self.iskra.id, "Проверка имён."
        )
        self.store.set_message_options(message.id, {self.store.story_characters()[0].id: 1}, False)
        text = build_rpy(self.store)
        self.assertEqual(character_define_name("yuki"), "renpad_char_yuki")
        self.assertIn(
            'define renpad_char_yuki = Character("Юки", who_color="#B95474")',
            text,
        )
        self.assertIn(
            'define renpad_char_trust_yuki = Character("Доверие", who_color="#3F7C85")',
            text,
        )
        self.assertIn(
            'define renpad_char_player_name = Character("Имя игрока", '
            'who_color="#7A5EA8")',
            text,
        )
        self.assertIn('default renpad_player_name = "ГГ"', text)
        self.assertIn("$ renpad_trust_yuki = min(renpad_trust_yuki_max,", text)
        self._assert_script_is_consistent(text)

    def test_linear_story_gets_start_jump_labels_and_return(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Раз.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Два.")
        text = build_rpy(self.store)
        self.assertIn("label start:\n    jump renpad_root\n", text)
        self.assertIn("# Ветка: Основная ветка\nlabel renpad_root:\n", text)
        self.assertIn('    renpad_char_iskra "Раз."\n', text)
        body = text.split("label renpad_root:\n", 1)[1]
        self.assertTrue(body.rstrip().endswith("return"))
        self.assertNotIn("    menu:", text)
        self.assertNotIn("Продолжить", text)
        self.assertNotIn("config.menu_include_disabled", text)
        self.assertLess(text.index(first.text), text.index("return"))
        self._assert_script_is_consistent(text)

    def test_empty_story_gets_valid_skeleton_without_menu(self) -> None:
        text = build_rpy(self.store)
        self.assertIn("# В истории пока нет сообщений.", text)
        self.assertIn("label renpad_root:\n    pass\n    return", text)
        self.assertNotIn("    menu:", text)
        self._assert_script_is_consistent(text)

    def test_without_start_option_root_label_still_exists(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Текст.")
        text = build_rpy(self.store, include_start=False)
        self.assertNotIn("label start:", text)
        self.assertNotIn("jump renpad_root", text)
        self.assertIn("label renpad_root:", text)
        self.assertIn('    renpad_char_iskra "Текст."', text)
        self._assert_script_is_consistent(text)

    def test_text_names_and_captions_are_escaped_for_renpy(self) -> None:
        self.store.update_character(
            self.iskra.id, 'Искра "Тест"', "iskra", "#CC6447", "spark"
        )
        sample = 'Он сказал: "Привет, [мир] {b} 50%".\nПуть: C:\\tmp'
        expected = 'Он сказал: \\"Привет, [[мир] {{b} 50%%\\".\\nПуть: C:\\\\tmp'
        self.assertEqual(escape_renpy_text(sample), expected)
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, sample)
        anchor = self.store.messages[0]
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Хвост основной ветки.")
        branch = self.store.create_branch(
            anchor.id,
            'Ветка "А" 100% [x]',
            "#3F7C85",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        self.store.add_message(branch.id, self.mayak.id, "Ответ.")
        text = build_rpy(self.store)
        self.assertIn(
            'define renpad_char_iskra = Character("Искра \\"Тест\\"", who_color="#CC6447")', text
        )
        self.assertIn(f'    renpad_char_iskra "{expected}"', text)
        self.assertIn('        "Ветка \\"А\\" 100%% [[x]":', text)
        self.assertIn('        "Продолжить":', text)
        self._assert_script_is_consistent(text)

    # -------------------------------------------------------------- ветки
    def test_three_branches_become_three_menu_choices_with_jumps(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Развилка.")
        b1 = self.store.create_branch(anchor.id, "Тропа к маяку", "#3F7C85")
        b2 = self.store.create_branch(anchor.id, "Лесная тропа", "#5E7D4F")
        b3 = self.store.create_branch(anchor.id, "Тропа вдоль реки", "#BF5A43")
        self.store.add_message(b1.id, self.mayak.id, "Текст первой.")
        self.store.add_message(b2.id, self.iskra.id, "Текст второй.")
        self.store.add_message(b3.id, self.iskra.id, "Текст третьей.")
        text = build_rpy(self.store)

        menu_block = text.split("    menu:\n", 1)[1].split("    return", 1)[0]
        self.assertEqual(menu_block.count('":'), 3)
        self.assertNotIn("Продолжить", menu_block)
        self.assertIn('        "Тропа к маяку":\n            jump renpad_branch_1', menu_block)
        self.assertIn('        "Лесная тропа":\n            jump renpad_branch_2', menu_block)
        self.assertIn('        "Тропа вдоль реки":\n            jump renpad_branch_3', menu_block)
        # Содержимое каждой ветки находится только в её метке, а не внутри menu.
        self.assertNotIn("Текст первой.", text.split("label renpad_branch_1:", 1)[0])
        self.assertIn("label renpad_branch_1:", text)
        self.assertIn('    renpad_char_mayak "Текст первой."', text)
        self.assertIn('    renpad_char_iskra "Текст второй."', text)
        self.assertIn('    renpad_char_iskra "Текст третьей."', text)
        self._assert_script_is_consistent(text)

    def test_branch_at_last_message_has_no_continue_choice(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Начало.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Конец развилки.")
        b1 = self.store.create_branch(anchor.id, "Ветка", "#3F7C85")
        self.store.add_message(b1.id, self.iskra.id, "Продолжение.")
        text = build_rpy(self.store)
        menu_block = text.split("    menu:\n", 1)[1].split("    return", 1)[0]
        self.assertNotIn("Продолжить", menu_block)
        self.assertEqual(menu_block.count('":'), 1)
        self._assert_script_is_consistent(text)

    def test_mid_branch_anchor_adds_continue_choice_and_splits_tail(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "До развилки.")
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Сама развилка.")
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Остаток основной ветки.")
        branch = self.store.create_branch(
            anchor.id,
            "Ответвление",
            "#7A5EA8",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        self.store.add_message(branch.id, self.mayak.id, "Текст ответвления.")
        text = build_rpy(self.store)
        root_block = text.split("label renpad_root:\n", 1)[1].split("label renpad_root_after_2:", 1)[0]
        self.assertIn("    menu:\n", root_block)
        self.assertIn('        "Ответвление":\n            jump renpad_branch_1', root_block)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_2', root_block)
        self.assertNotIn("Остаток основной ветки.", root_block)
        tail_block = text.split("label renpad_root_after_2:\n", 1)[1].split("# Ветка:", 1)[0]
        self.assertIn('    renpad_char_iskra "Остаток основной ветки."', tail_block)
        self.assertTrue(tail_block.rstrip().endswith("return"))
        self.assertIn('    renpad_char_mayak "Текст ответвления."', text.split("label renpad_branch_1:", 1)[1])
        self._assert_script_is_consistent(text)

    def test_two_tails_in_one_branch_get_distinct_continue_labels(self) -> None:
        first = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Первый якорь.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Между якорями.")
        second = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Второй якорь.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Финальный хвост.")
        b1 = self.store.create_branch(
            first.id, "Первая", "#3F7C85", kind=BRANCH_OPTIONAL, ending=BRANCH_JOIN
        )
        b2 = self.store.create_branch(
            second.id, "Вторая", "#B44F70", kind=BRANCH_OPTIONAL, ending=BRANCH_JOIN
        )
        self.store.add_message(b1.id, self.iskra.id, "Первая ветка.")
        self.store.add_message(b2.id, self.mayak.id, "Вторая ветка.")
        text = build_rpy(self.store)
        self.assertIn("label renpad_root_after_1:", text)
        self.assertIn("label renpad_root_after_3:", text)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_1', text)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_3', text)
        self._assert_script_is_consistent(text)

    def test_nested_branches_become_nested_labels_and_jumps(self) -> None:
        root_msg = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Корень.")
        first = self.store.create_branch(root_msg.id, "Первая", "#3F7C85")
        first_msg = self.store.add_message(first.id, self.mayak.id, "Первая реплика.")
        second = self.store.create_branch(first_msg.id, "Вложенная", "#B44F70")
        self.store.add_message(second.id, self.iskra.id, "Вложенная реплика.")
        text = build_rpy(self.store)
        first_block = text.split("label renpad_branch_1:", 1)[1].split("label renpad_branch_2:", 1)[0]
        self.assertIn('        "Вложенная":\n            jump renpad_branch_2', first_block)
        nested_block = text.split("label renpad_branch_2:", 1)[1]
        self.assertIn('    renpad_char_iskra "Вложенная реплика."', nested_block)
        self.assertNotIn("Вложенная реплика.", first_block)
        self._assert_script_is_consistent(text)

    def test_empty_branch_gets_pass_and_return(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Развилка.")
        self.store.create_branch(anchor.id, "Пока пустая", "#7A5EA8")
        text = build_rpy(self.store)
        self.assertIn("label renpad_branch_1:\n    pass\n    return", text)
        self.assertIn('        "Пока пустая":\n            jump renpad_branch_1', text)
        self._assert_script_is_consistent(text)

    def test_story_branches_are_alternatives_and_join_the_common_story(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор: парк или кафе.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Общая сцена после выбора.")
        park = self.store.create_branch(
            anchor.id, "Парк", "#5E7D4F", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        cafe = self.store.create_branch(
            anchor.id, "Кафе", "#B44F70", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        self.store.add_message(park.id, self.iskra.id, "Только парк.")
        self.store.add_message(cafe.id, self.mayak.id, "Только кафе.")
        text = build_rpy(self.store)

        root_block = text.split("label renpad_root:\n", 1)[1].split(
            "label renpad_root_after_1:", 1
        )[0]
        self.assertNotIn("Продолжить", root_block)
        self.assertIn('        "Парк":\n            jump renpad_branch_1', root_block)
        self.assertIn('        "Кафе":\n            jump renpad_branch_2', root_block)
        park_block = self._block(text, "renpad_branch_1")
        cafe_block = self._block(text, "renpad_branch_2")
        self.assertTrue(park_block.rstrip().endswith("jump renpad_root_after_1"))
        self.assertTrue(cafe_block.rstrip().endswith("jump renpad_root_after_1"))
        self.assertNotIn("Только кафе.", park_block)
        self.assertNotIn("Только парк.", cafe_block)
        self._assert_script_is_consistent(text)

    def test_optional_scenes_return_to_the_choice_and_continue_leaves_the_menu(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Общая сцена.")
        park = self.store.create_branch(
            anchor.id, "Парк", "#5E7D4F", kind=BRANCH_OPTIONAL, ending=BRANCH_CHOICE
        )
        cafe = self.store.create_branch(
            anchor.id, "Кафе", "#B44F70", kind=BRANCH_OPTIONAL, ending=BRANCH_CHOICE
        )
        self.store.add_message(park.id, self.iskra.id, "Только парк.")
        self.store.add_message(cafe.id, self.mayak.id, "Только кафе.")
        text = build_rpy(self.store)

        self.assertIn("label renpad_root_choice_1:", text)
        root_block = text.split("label renpad_root:\n", 1)[1].split(
            "label renpad_root_choice_1:", 1
        )[0]
        self.assertTrue(root_block.rstrip().endswith("jump renpad_root_choice_1"))
        menu_block = text.split("label renpad_root_choice_1:\n", 1)[1].split(
            "label renpad_root_after_1:", 1
        )[0]
        self.assertIn('        "Парк":\n            jump renpad_branch_1', menu_block)
        self.assertIn('        "Кафе":\n            jump renpad_branch_2', menu_block)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_1', menu_block)
        for branch_label in ("renpad_branch_1", "renpad_branch_2"):
            block = self._block(text, branch_label)
            self.assertTrue(block.rstrip().endswith("jump renpad_root_choice_1"))
        self._assert_script_is_consistent(text)

    def test_optional_scene_can_continue_the_story_after_the_choice(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Общая сцена.")
        branch = self.store.create_branch(
            anchor.id, "Кафе", "#B44F70", kind=BRANCH_OPTIONAL, ending=BRANCH_JOIN
        )
        self.store.add_message(branch.id, self.iskra.id, "Только кафе.")
        text = build_rpy(self.store)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_1', text)
        self.assertNotIn("renpad_root_choice_1", text)
        branch_block = self._block(text, "renpad_branch_1")
        self.assertTrue(branch_block.rstrip().endswith("jump renpad_root_after_1"))
        self._assert_script_is_consistent(text)

    def test_mixed_story_and_optional_branches_have_no_continue(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Общая сцена.")
        self.store.create_branch(
            anchor.id, "Парк", "#5E7D4F", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        self.store.create_branch(
            anchor.id, "Кафе", "#B44F70", kind=BRANCH_OPTIONAL, ending=BRANCH_CHOICE
        )
        text = build_rpy(self.store)
        menu_block = text.split("label renpad_root_choice_1:\n", 1)[1].split(
            "label renpad_root_after_1:", 1
        )[0]
        self.assertNotIn("Продолжить", menu_block)
        self.assertIn('        "Парк":\n            jump renpad_branch_1', menu_block)
        self.assertIn('        "Кафе":\n            jump renpad_branch_2', menu_block)
        cafe_block = self._block(text, "renpad_branch_2")
        self.assertTrue(cafe_block.rstrip().endswith("jump renpad_root_choice_1"))
        self._assert_script_is_consistent(text)

    def test_optional_scene_at_the_last_message_has_continue_as_story_end(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Последний выбор.")
        self.store.create_branch(
            anchor.id, "Парк", "#5E7D4F", kind=BRANCH_OPTIONAL, ending=BRANCH_CHOICE
        )
        text = build_rpy(self.store)
        menu_block = text.split("label renpad_root_choice_1:\n", 1)[1].split(
            "# Ветка:", 1
        )[0]
        self.assertIn('        "Продолжить":\n            return', menu_block)
        self.assertIn("label renpad_branch_1:", text)
        branch_block = text.split("label renpad_branch_1:", 1)[1]
        self.assertTrue(branch_block.rstrip().endswith("jump renpad_root_choice_1"))
        self._assert_script_is_consistent(text)

    def test_empty_optional_scene_returns_to_choice_after_pass(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        self.store.create_branch(
            anchor.id, "Пустая сцена", "#7A5EA8", kind=BRANCH_OPTIONAL, ending=BRANCH_CHOICE
        )
        text = build_rpy(self.store)
        self.assertIn(
            "label renpad_branch_1:\n    pass\n    jump renpad_root_choice_1", text
        )
        self._assert_script_is_consistent(text)

    def test_nested_join_without_parent_tail_uses_parent_exit(self) -> None:
        root_message = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        parent = self.store.create_branch(
            root_message.id,
            "Кафе",
            "#B44F70",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_CHOICE,
        )
        parent_message = self.store.add_message(parent.id, self.mayak.id, "Последняя реплика кафе.")
        child = self.store.create_branch(
            parent_message.id,
            "Десерт",
            "#A87427",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        self.store.add_message(child.id, self.iskra.id, "Только десерт.")
        text = build_rpy(self.store)
        child_block = text.split("label renpad_branch_2:", 1)[1]
        self.assertTrue(child_block.rstrip().endswith("jump renpad_root_choice_1"))
        self.assertIn('        "Продолжить":\n            jump renpad_root_choice_1', text)
        self._assert_script_is_consistent(text)

    def test_branch_label_order_does_not_depend_on_cyrillic_names(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Развилка.")
        self.store.create_branch(anchor.id, "Лес", "#3F7C85")
        self.store.create_branch(anchor.id, "Море", "#5E7D4F")
        text = build_rpy(self.store)
        labels = self._labels(text)
        self.assertEqual(labels, ["start", "renpad_root", "renpad_branch_1", "renpad_branch_2"])
        self.assertIsNone(re.search(r"^label [^A-Za-z_]", text, re.MULTILINE))
        self._assert_script_is_consistent(text)

    def test_script_order_follows_branch_hierarchy_and_ends_with_root_tail(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Начало.")
        cafe_anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Кафе или дальше?")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "После кафе.")
        route_anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Пешком или на автобусе?")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Конец основной истории.")

        cafe = self.store.create_branch(
            cafe_anchor.id,
            "Кафе",
            "#8A5A44",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
        )
        self.store.add_message(cafe.id, self.iskra.id, "Кафе: первая реплика.")
        drink_anchor = self.store.add_message(cafe.id, self.iskra.id, "Чай или кофе?")
        self.store.add_message(cafe.id, self.mayak.id, "После напитка.")
        walk = self.store.create_branch(
            route_anchor.id, "Пешком", "#2F5D50", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        bus = self.store.create_branch(
            route_anchor.id, "На автобусе", "#8A5A44", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        tea = self.store.create_branch(
            drink_anchor.id, "Чай", "#A87427", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        coffee = self.store.create_branch(
            drink_anchor.id, "Кофе", "#4B5B9A", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        for branch, title in ((tea, "Чай"), (coffee, "Кофе"), (walk, "Пешком"), (bus, "Автобус")):
            self.store.add_message(branch.id, self.iskra.id, title + ".")

        text = build_rpy(self.store)
        self.assertEqual(
            self._labels(text),
            [
                "start",
                "renpad_root",
                "renpad_branch_1",          # Кафе
                "renpad_branch_2",          # Чай
                "renpad_branch_3",          # Кофе
                "renpad_branch_1_after_2",  # продолжение кафе
                "renpad_root_after_2",      # основная ветка после кафе
                "renpad_branch_4",          # Пешком
                "renpad_branch_5",          # На автобусе
                "renpad_root_after_4",      # конец основной ветки — последний
            ],
        )
        self.assertTrue(text.rstrip().endswith("return"))
        self.assertIn(
            "label renpad_root_after_4:\n"
            "    renpad_char_mayak \"Конец основной истории.\"",
            text,
        )
        self._assert_script_is_consistent(text)

    def test_protagonist_dynamic_name_and_name_prompt(self) -> None:
        hero = self.store.create_character(
            "ГГ", "hero", "#A63E56", "spark", kind=CHARACTER_PROTAGONIST
        )
        ask = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Как тебя зовут?")
        self.store.set_message_options(ask.id, {}, True)
        self.store.add_message(ROOT_BRANCH_ID, hero.id, "Привет, я герой.")
        text = build_rpy(self.store)
        self.assertIn('default renpad_player_name = "ГГ"', text)
        self.assertIn(
            'define renpad_char_hero = Character("[renpad_player_name]", who_color="#A63E56")', text
        )
        self.assertIn(
            '$ renpad_player_name = renpy.input("Введите имя", default="ГГ", '
            'length=24, exclude="[]{}").strip() or "ГГ"',
            text,
        )
        self.assertIn('    renpad_char_hero "Привет, я герой."', text)
        self.assertLess(text.index('"Как тебя зовут?"'), text.index("renpy.input"))
        self.assertLess(text.index("renpy.input"), text.index('hero "Привет, я герой."'))
        self._assert_script_is_consistent(text)

    def test_message_effects_and_conditional_story_branches_use_runtime_variables(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        first = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Ты молодец.")
        self.store.set_message_options(first.id, {yuki.id: 1}, False)
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Куда пойдём?")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Дальше.")
        cafe = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            ending=BRANCH_JOIN,
            conditions={yuki.id: 4},
        )
        home = self.store.create_branch(
            anchor.id,
            "Домой",
            "#2F5D50",
            ending=BRANCH_JOIN,
            conditions={kit.id: 2},
        )
        self.store.add_message(cafe.id, yuki.id, "Кафе!")
        self.store.add_message(home.id, kit.id, "Домой!")
        text = build_rpy(self.store)
        effect = (
            "$ renpad_trust_yuki = min(renpad_trust_yuki_max, "
            "renpad_trust_yuki + 1)"
        )
        self.assertIn(effect, text)
        self.assertNotIn("min(7,", text)
        self.assertTrue(story_uses_relationships(self.store))
        self.assertEqual(unreachable_messages(self.store), [])
        self.assertIn(
            "# Варианты, закрытые отношениями, остаются видимыми, но отключёнными.",
            text,
        )
        self.assertIn("define config.menu_include_disabled = True", text)
        self.assertLess(
            text.index("define config.menu_include_disabled = True"),
            text.index("label start:"),
        )
        self.assertIn('        "Кафе" if renpad_trust_yuki >= 4:', text)
        self.assertIn('        "Домой" if renpad_trust_kit >= 2:', text)
        self.assertIn(
            '        "Продолжить" if not ((renpad_trust_yuki >= 4) or '
            "(renpad_trust_kit >= 2)):",
            text,
        )
        self.assertLess(text.index(effect), text.index("    menu:"))
        self._assert_script_is_consistent(text)

    def test_zero_minimum_condition_does_not_enable_disabled_menu_setting(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        branch = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
            conditions={yuki.id: 0},
        )
        self.store.add_message(branch.id, self.iskra.id, "Кафе.")
        text = build_rpy(self.store)
        self.assertNotIn("config.menu_include_disabled", text)
        self.assertIn('        "Кафе":', text)
        self._assert_script_is_consistent(text)

    def test_optional_gated_scene_keeps_unconditional_continue(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Дальше.")
        branch = self.store.create_branch(
            anchor.id,
            "Кафе",
            "#8A5A44",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_JOIN,
            conditions={yuki.id: 3},
        )
        self.store.add_message(branch.id, self.iskra.id, "Кафе.")
        text = build_rpy(self.store)
        self.assertIn('        "Кафе" if renpad_trust_yuki >= 3:', text)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_1', text)
        self.assertNotIn("not ((", text)
        self._assert_script_is_consistent(text)

    def test_unreachable_warning_follows_story_branch_endings(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Продолжение.")
        first = self.store.create_branch(
            anchor.id, "Первая", "#3F7C85", kind=BRANCH_STORY, ending=BRANCH_END
        )
        second = self.store.create_branch(
            anchor.id, "Вторая", "#B44F70", kind=BRANCH_STORY, ending=BRANCH_END
        )
        self.store.add_message(first.id, self.iskra.id, "Первая реплика.")
        self.store.add_message(second.id, self.mayak.id, "Вторая реплика.")

        self.assertEqual(
            [message.id for message in unreachable_messages(self.store)],
            [tail.id],
        )
        text = build_rpy(self.store)
        self.assertIn("label renpad_root_after_1:", text)
        self.assertNotIn("jump renpad_root_after_1", text)

        self.store.update_branch(first.id, ending=BRANCH_JOIN)
        self.assertEqual(unreachable_messages(self.store), [])
        self.assertIn("jump renpad_root_after_1", build_rpy(self.store))

    def test_conditional_fallback_keeps_parent_tail_reachable(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        tail = self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Продолжение.")
        first = self.store.create_branch(
            anchor.id,
            "Первая",
            "#3F7C85",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
            conditions={yuki.id: 2},
        )
        second = self.store.create_branch(
            anchor.id,
            "Вторая",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
            conditions={yuki.id: 3},
        )
        self.store.add_message(first.id, self.iskra.id, "Первая реплика.")
        self.store.add_message(second.id, self.mayak.id, "Вторая реплика.")
        self.assertEqual(unreachable_messages(self.store), [])

        self.store.update_branch(first.id, conditions={})
        self.assertEqual(
            [message.id for message in unreachable_messages(self.store)],
            [tail.id],
        )
        self.store.update_branch(first.id, ending=BRANCH_JOIN)
        self.assertEqual(unreachable_messages(self.store), [])

    def test_return_to_choice_scene_keeps_parent_tail_reachable(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Продолжение.")
        scene = self.store.create_branch(
            anchor.id,
            "Сцена",
            "#3F7C85",
            kind=BRANCH_OPTIONAL,
            ending=BRANCH_CHOICE,
        )
        self.store.add_message(scene.id, self.iskra.id, "Сцена.")
        self.assertEqual(unreachable_messages(self.store), [])
        self.assertIn('        "Продолжить":', build_rpy(self.store))

    def test_condition_limit_issues_group_requirements_above_character_maximum(self) -> None:
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=3
        )
        kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=2
        )
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        first = self.store.create_branch(
            anchor.id,
            "Первая",
            "#3F7C85",
            conditions={yuki.id: 4, kit.id: 2},
        )
        second = self.store.create_branch(
            anchor.id,
            "Вторая",
            "#B44F70",
            conditions={yuki.id: 5, kit.id: 3},
        )
        self.assertEqual(
            [
                (
                    requirement_branch.id,
                    minimum,
                )
                for requirement_branch, minimum in condition_requirements_for_character(
                    self.store, yuki.id
                )
            ],
            [(first.id, 4), (second.id, 5)],
        )
        issues = {
            issue.character.id: (
                issue.character.max_trust,
                [
                    (branch.id, minimum)
                    for branch, minimum in issue.requirements
                ],
            )
            for issue in condition_limit_issues(self.store)
        }
        self.assertEqual(issues[yuki.id], (3, [(first.id, 4), (second.id, 5)]))
        self.assertEqual(issues[kit.id], (2, [(second.id, 3)]))

        self.store.update_character(
            yuki.id,
            yuki.name,
            yuki.role,
            yuki.color,
            yuki.glyph,
            kind=CHARACTER_STORY,
            max_trust=5,
        )
        issues = {
            issue.character.id: issue for issue in condition_limit_issues(self.store)
        }
        self.assertNotIn(yuki.id, issues)
        self.assertIn(kit.id, issues)

    def test_nested_dead_end_inside_a_joining_branch_is_reported(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Выбор.")
        root_tail = self.store.add_message(ROOT_BRANCH_ID, self.mayak.id, "Продолжение.")
        outer = self.store.create_branch(
            anchor.id, "Внешняя", "#3F7C85", kind=BRANCH_STORY, ending=BRANCH_JOIN
        )
        inner_anchor = self.store.add_message(
            outer.id, self.iskra.id, "Вложенный выбор."
        )
        outer_tail = self.store.add_message(outer.id, self.mayak.id, "Хвост внешней.")
        inner = self.store.create_branch(
            inner_anchor.id,
            "Вложенная",
            "#B44F70",
            kind=BRANCH_STORY,
            ending=BRANCH_END,
        )
        self.store.add_message(inner.id, self.iskra.id, "Вложенная реплика.")

        self.assertEqual(
            {message.id for message in unreachable_messages(self.store)},
            {root_tail.id, outer_tail.id},
        )
        grouped = unreachable_by_branch(self.store)
        self.assertEqual(
            [
                (issue.branch.id, [message.id for message in issue.messages])
                for issue in grouped
            ],
            [
                (ROOT_BRANCH_ID, [root_tail.id]),
                (outer.id, [outer_tail.id]),
            ],
        )
        self.store.update_branch(inner.id, ending=BRANCH_JOIN)
        self.assertEqual(unreachable_messages(self.store), [])
        self.assertIn("jump renpad_root_after_1", build_rpy(self.store))

    def test_relationships_file_contains_only_story_character_variables(self) -> None:
        self.store.create_character(
            "ГГ", "hero", "#A63E56", "spark", kind=CHARACTER_PROTAGONIST
        )
        yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=7
        )
        self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        text = build_relationships_rpy(self.store)
        self.assertIn("default renpad_trust_yuki = 0", text)
        self.assertIn("define renpad_trust_yuki_max = 7", text)
        self.assertIn("default renpad_trust_kit = 0", text)
        self.assertIn("define renpad_trust_kit_max = 5", text)
        self.assertNotIn("default renpad_trust_iskra", text)
        self.assertNotIn("default renpad_trust_hero", text)
        self.assertEqual(trust_variable(yuki), "renpad_trust_yuki")
        self.assertEqual(
            relationships_path_for("game/renpad_story.rpy").name,
            "renpad_relationships.rpy",
        )
        self.assertEqual(
            relationships_path_for("game/custom.rpy").name,
            "custom_relationships.rpy",
        )
        empty = Store(self.data_dir / "no-story", seed_if_new=True)
        self.assertIn("# Сюжетных персонажей нет.", build_relationships_rpy(empty))

    # -------------------------------------------------------------- авторы и валидация
    def test_deleted_author_gets_snapshot_define_and_unique_name_on_collision(self) -> None:
        old_message = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Старое сообщение.")
        self.store.delete_character(self.iskra.id)
        replacement = self.store.create_character("Новая Искра", "iskra", "#7A5EA8", "star")
        self.store.add_message(ROOT_BRANCH_ID, replacement.id, "Новое сообщение.")
        text = build_rpy(self.store)
        self.assertIn('define renpad_char_iskra = Character("Новая Искра", who_color="#7A5EA8")', text)
        self.assertIn('define renpad_char_iskra_2 = Character("Искра", who_color="#CC6447")', text)
        self.assertIn('    renpad_char_iskra_2 "Старое сообщение."', text)
        self.assertIn('    renpad_char_iskra "Новое сообщение."', text)
        self.assertLess(text.index("Старое сообщение."), text.index("Новое сообщение."))
        self._assert_script_is_consistent(text)
        result = write_rpy(self.store, self.data_dir / "story.rpy")
        self.assertEqual(result.synthetic_authors, 1)
        self.assertEqual(result.defines, 3)

    def test_deleted_author_keeps_role_when_it_is_free(self) -> None:
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Осталось после удаления.")
        self.store.delete_character(self.iskra.id)
        text = build_rpy(self.store)
        self.assertIn('define renpad_char_iskra = Character("Искра", who_color="#CC6447")', text)
        self.assertEqual(text.count("define renpad_char_iskra "), 1)
        self.assertIn('    renpad_char_iskra "Осталось после удаления."', text)
        self._assert_script_is_consistent(text)

    def test_legacy_cyrillic_role_loads_but_blocks_export(self) -> None:
        self.iskra.role = "рассказчица"
        self.store.save()
        reloaded = Store(self.data_dir, seed_if_new=False)
        self.assertEqual(reloaded.characters[0].role, "рассказчица")
        issues = validate_export(reloaded)
        self.assertTrue(issues)
        self.assertIn("Искра", issues[0])
        self.assertIn("латинские", issues[0])
        with self.assertRaises(RpyExportError) as context:
            build_rpy(reloaded)
        self.assertIn("рассказчица", str(context.exception))
        with self.assertRaises(RpyExportError):
            write_rpy(reloaded, self.data_dir / "blocked.rpy")
        self.assertFalse((self.data_dir / "blocked.rpy").exists())

    def test_duplicate_or_reserved_roles_are_reported_and_store_rejects_new_ones(self) -> None:
        self.mayak.role = "ISKRA"
        issues = validate_export(self.store)
        self.assertTrue(any("уже используется" in issue for issue in issues))
        with self.assertRaises(RpyExportError):
            build_rpy(self.store)
        self.mayak.role = "mayak"

        for invalid in ("гид", "1guide", "my-role", "my role", "", "class", "menu", "renpy"):
            with self.subTest(role=invalid), self.assertRaises(ValidationError):
                self.store.create_character(f"Новый {invalid}", invalid, "#7A5EA8")
            with self.subTest(update_role=invalid), self.assertRaises(ValidationError):
                self.store.update_character(
                    self.mayak.id, "Маяк", invalid, "#3F7C85", "moon"
                )
        with self.assertRaises(ValidationError):
            self.store.create_character("Дубль", "MAYAK", "#7A5EA8")
        with self.assertRaises(ValidationError):
            self.store.update_character(self.mayak.id, "Маяк", "ISKRA", "#3F7C85", "moon")
        self.assertEqual(self.store.get_character(self.mayak.id).role, "mayak")

    # -------------------------------------------------------------- файл
    def test_write_rpy_is_utf8_atomic_and_returns_statistics(self) -> None:
        anchor = self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Привет, мир!")
        branch = self.store.create_branch(anchor.id, "Ветка", "#3F7C85")
        self.store.add_message(branch.id, self.mayak.id, "— Привет!")
        target = self.data_dir / "nested" / "game" / "story.rpy"
        result = write_rpy(self.store, target)
        self.assertTrue(target.exists())
        self.assertEqual(target.read_text(encoding="utf-8"), result.text)
        self.assertEqual(result.text, build_rpy(self.store))
        self.assertIn("Привет, мир!", target.read_text(encoding="utf-8"))
        self.assertEqual(result.defines, 2)
        self.assertEqual(result.branches, 2)
        self.assertEqual(result.messages, 2)
        self.assertEqual(result.synthetic_authors, 0)
        self.assertEqual(list(target.parent.glob("*.tmp")), [])
        self.assertEqual(export_stats(self.store).messages, 2)
        self._assert_script_is_consistent(result.text)

        # Повторная запись заменяет файл целиком и не оставляет временных файлов.
        self.store.add_message(ROOT_BRANCH_ID, self.iskra.id, "Второй заход.")
        result_two = write_rpy(self.store, target, include_start=False)
        self.assertNotIn("label start:", result_two.text)
        self.assertEqual(target.read_text(encoding="utf-8"), result_two.text)
        self.assertEqual(list(target.parent.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()

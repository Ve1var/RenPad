from __future__ import annotations

import ast
import json
import re
import shutil
import sys
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from renpad import theme  # noqa: E402
from renpad.demo import populate_demo  # noqa: E402
from renpad.i18n import (  # noqa: E402
    DEFAULT_LANGUAGE,
    RU_TRANSLATIONS,
    get_language,
    load_language,
    missing_translations,
    normalize_language,
    plural_text,
    reset_missing_translations,
    save_language,
    set_language,
    tr,
)
from renpad.rpy_export import build_rpy  # noqa: E402
from renpad.storage import (  # noqa: E402
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    GLYPH_LABELS,
    ROOT_BRANCH_ID,
    Store,
    ValidationError,
)
from renpad.utils import format_message_time  # noqa: E402


class I18nTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_root = ROOT / ".test-tmp"
        temp_root.mkdir(exist_ok=True)
        self.data_dir = temp_root / f"renpad-i18n-{uuid.uuid4().hex[:10]}"
        self.data_dir.mkdir()
        set_language("en")
        reset_missing_translations()

    def tearDown(self) -> None:
        set_language("en")
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def test_english_is_default_and_source_strings_are_english(self) -> None:
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(get_language(), "en")
        self.assertEqual(tr("Cancel"), "Cancel")
        self.assertEqual(tr("Branch “{name}”", name="Forest"), "Branch “Forest”")
        self.assertEqual(tr("Unknown future key"), "Unknown future key")
        self.assertEqual(normalize_language("de"), "en")
        self.assertEqual(normalize_language(None), "en")
        self.assertEqual(normalize_language("ru"), "ru")

    def test_russian_translation_and_placeholders(self) -> None:
        set_language("ru")
        self.assertEqual(tr("Cancel"), "Отмена")
        self.assertEqual(tr("Branch “{name}”", name="Лес"), "Ветка «Лес»")
        self.assertEqual(
            tr("Language changed to {language}.", language="Русский"),
            "Язык изменён на Русский.",
        )
        self.assertEqual(missing_translations(), [])

    def test_plural_text_english_and_russian(self) -> None:
        self.assertEqual(
            [plural_text(n, "message", "en") for n in (0, 1, 2, 5, 11, 21)],
            ["0 messages", "1 message", "2 messages", "5 messages", "11 messages", "21 messages"],
        )
        self.assertEqual(
            [plural_text(n, "branch", "en") for n in (1, 2, 5)],
            ["1 branch", "2 branches", "5 branches"],
        )
        self.assertEqual(
            [plural_text(n, "message", "ru") for n in (0, 1, 2, 5, 11, 21)],
            ["0 сообщений", "1 сообщение", "2 сообщения", "5 сообщений", "11 сообщений", "21 сообщение"],
        )
        self.assertEqual(
            [plural_text(n, "branch", "ru") for n in (1, 2, 5)],
            ["1 ветка", "2 ветки", "5 веток"],
        )
        self.assertEqual(
            [plural_text(n, "character", "ru") for n in (1, 3, 5)],
            ["1 персонаж", "3 персонажа", "5 персонажей"],
        )
        self.assertEqual(
            [plural_text(n, "problem", "ru") for n in (1, 2, 5)],
            ["1 проблема", "2 проблемы", "5 проблем"],
        )

    def test_language_settings_roundtrip_preserve_other_keys_and_are_atomic(self) -> None:
        settings = self.data_dir / "settings.json"
        self.assertEqual(load_language(self.data_dir), "en")
        settings.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
        save_language(self.data_dir, "ru")
        self.assertEqual(load_language(self.data_dir), "ru")
        payload = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual(payload, {"theme": "dark", "language": "ru"})
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

        save_language(self.data_dir, "xx")
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8"))["language"], "en")
        settings.write_text("{broken", encoding="utf-8")
        self.assertEqual(load_language(self.data_dir), "en")
        save_language(self.data_dir, "ru")
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8"))["language"], "ru")

    def test_english_and_russian_store_seeds_differ_by_language(self) -> None:
        en_dir = self.data_dir / "en"
        en_store = Store(en_dir, seed_if_new=True)
        self.assertEqual([c.name for c in en_store.characters], ["Spark", "Beacon"])
        self.assertEqual([c.role for c in en_store.characters], ["spark", "beacon"])
        self.assertEqual(en_store.get_branch(ROOT_BRANCH_ID).name, "Main branch")

        set_language("ru")
        ru_store = Store(self.data_dir / "ru", seed_if_new=True)
        self.assertEqual([c.name for c in ru_store.characters], ["Искра", "Маяк"])
        self.assertEqual([c.role for c in ru_store.characters], ["iskra", "mayak"])
        self.assertEqual(ru_store.get_branch(ROOT_BRANCH_ID).name, "Основная ветка")
        with self.assertRaises(ValidationError) as context:
            ru_store.create_character("Дубль", "ISKRA", "#CC6447")
        self.assertIn("уже используется", str(context.exception))

    def test_demo_story_is_fully_english_or_russian(self) -> None:
        en_store = Store(self.data_dir / "demo-en", seed_if_new=True)
        populate_demo(en_store, "en")
        self.assertEqual(len(en_store.characters), 3)
        self.assertEqual(len(en_store.branches), 6)
        self.assertEqual(len(en_store.messages), 13)
        self.assertEqual([c.name for c in en_store.characters], ["Spark", "Beacon", "Quiet Wind"])
        self.assertEqual([c.role for c in en_store.characters], ["spark", "beacon", "wind"])
        self.assertEqual(en_store.get_branch(ROOT_BRANCH_ID).name, "By the Campfire")
        english_text = " ".join(
            [b.name for b in en_store.branches]
            + [m.text for m in en_store.messages]
            + [c.name for c in en_store.characters]
        )
        self.assertIsNone(re.search(r"[А-Яа-яЁё]", english_text))
        self.assertIn("Path to the Lighthouse", [b.name for b in en_store.branches])

        ru_store = Store(self.data_dir / "demo-ru", seed_if_new=True)
        populate_demo(ru_store, "ru")
        self.assertEqual(len(ru_store.characters), 3)
        self.assertEqual(len(ru_store.branches), 6)
        self.assertEqual(len(ru_store.messages), 13)
        self.assertEqual([c.name for c in ru_store.characters], ["Искра", "Маяк", "Тихий Ветер"])
        self.assertEqual(ru_store.get_branch(ROOT_BRANCH_ID).name, "У костра")
        self.assertIn("Тропа к маяку", [b.name for b in ru_store.branches])

    def test_english_export_uses_english_comments_continue_and_no_cyrillic(self) -> None:
        set_language("en")
        store = Store(self.data_dir / "export-en", seed_if_new=True)
        populate_demo(store, "en")
        text = build_rpy(store)
        self.assertIn("# Generated by RenPad.", text)
        self.assertIn("# Only characters, text and branches: no backgrounds, images or audio.", text)
        self.assertIn("# Characters", text)
        self.assertIn("# Story", text)
        self.assertIn("define renpad_char_spark = Character(\"Spark\", who_color=\"#CC6447\")", text)
        self.assertIn("define renpad_char_beacon = Character(\"Beacon\", who_color=\"#3F7C85\")", text)
        self.assertIn("# Branch: By the Campfire", text)
        self.assertIn("label start:\n    jump renpad_root", text)
        self.assertIn("label renpad_branch_1:", text)
        self.assertIn('        "Path to the Lighthouse":\n            jump renpad_branch_1', text)
        self.assertIsNone(re.search(r"[А-Яа-яЁё]", text))

        # English "Continue" for a fork in the middle of a branch.
        store2 = Store(self.data_dir / "export-en2", seed_if_new=True)
        spark = store2.characters[0]
        store2.add_message(ROOT_BRANCH_ID, spark.id, "Before the fork.")
        anchor = store2.add_message(ROOT_BRANCH_ID, spark.id, "At the fork.")
        store2.add_message(ROOT_BRANCH_ID, spark.id, "After the fork.")
        branch = store2.create_branch(
            anchor.id, "Side Path", "#3F7C85", kind=BRANCH_OPTIONAL, ending=BRANCH_JOIN
        )
        store2.add_message(branch.id, spark.id, "On the side path.")
        english = build_rpy(store2)
        self.assertIn('        "Continue":\n            jump renpad_root_after_2', english)
        self.assertNotIn("Продолжить", english)
        self.assertNotIn("Ветка", english)

        set_language("ru")
        russian = build_rpy(store2)
        self.assertIn("# Сгенерировано приложением RenPad.", russian)
        self.assertIn('        "Продолжить":\n            jump renpad_root_after_2', russian)
        self.assertIn("# Ветка:", russian)
        self.assertNotIn("# Generated by RenPad.", russian)

    def test_message_and_branch_dates_follow_language(self) -> None:
        now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
        today_iso = now.astimezone().isoformat(timespec="seconds")
        local_time = now.astimezone().strftime("%H:%M")
        set_language("en")
        self.assertEqual(
            format_message_time(today_iso, now=now),
            f"today, {local_time}",
        )
        set_language("ru")
        self.assertEqual(
            format_message_time(today_iso, now=now),
            f"сегодня, {local_time}",
        )

        set_language("en")
        previous = (now.astimezone() - timedelta(days=1)).replace(hour=11, minute=5)
        expected_en = f"{previous.day} Dec, 11:05"
        self.assertEqual(format_message_time(previous.isoformat(), now=now), expected_en)
        older = previous.replace(year=previous.year - 1, month=3, day=5, hour=7, minute=9)
        expected_en_old = f"5 Mar {older.year}, 07:09"
        self.assertEqual(format_message_time(older.isoformat(), now=now), expected_en_old)
        set_language("ru")
        expected_ru = f"{previous.day} декабря, 11:05"
        self.assertEqual(format_message_time(previous.isoformat(), now=now), expected_ru)
        expected_ru_old = f"5 марта {older.year}, 07:09"
        self.assertEqual(format_message_time(older.isoformat(), now=now), expected_ru_old)

    def test_russian_catalog_covers_all_tr_keys_and_placeholders_match(self) -> None:
        keys: set[str] = set()
        tr_tree_calls: list[str] = []
        for path in sorted((ROOT / "renpad").glob("*.py")):
            if path.name == "i18n.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            tr_tree_calls.append(path.name)
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "tr"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                ):
                    keys.add(node.args[0].value)
        keys.update({"Name", "Branch name", "Continue"})
        keys.update(GLYPH_LABELS.values())
        keys.update(name for name, _ in theme.CHARACTER_PALETTE)
        keys.update(name for name, _ in theme.BRANCH_PALETTE)
        keys.update({"today, {time}", "{day} {month}, {time}", "{day} {month} {year}, {time}"})
        missing = sorted(key for key in keys if key not in RU_TRANSLATIONS)
        self.assertEqual(missing, [], "Russian catalog is missing source strings")

        placeholder = re.compile(r"\{([a-z_]+)\}")
        for key in sorted(keys):
            self.assertTrue(RU_TRANSLATIONS[key].strip(), key)
            self.assertEqual(
                set(placeholder.findall(key)),
                set(placeholder.findall(RU_TRANSLATIONS[key])),
                f"placeholder mismatch for: {key}",
            )
        self.assertTrue(tr_tree_calls)


if __name__ == "__main__":
    unittest.main()

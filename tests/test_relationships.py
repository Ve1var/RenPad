from __future__ import annotations

import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from renpad.i18n import set_language  # noqa: E402
from renpad.relationships import relationship_states  # noqa: E402
from renpad.storage import (  # noqa: E402
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    CHARACTER_STORY,
    ROOT_BRANCH_ID,
    Store,
)


class RelationshipStateTests(unittest.TestCase):
    def setUp(self) -> None:
        temp_root = ROOT / ".test-tmp"
        temp_root.mkdir(exist_ok=True)
        self.data_dir = temp_root / f"renpad-relations-{uuid.uuid4().hex[:10]}"
        self.data_dir.mkdir()
        set_language("ru")
        self.store = Store(self.data_dir, seed_if_new=True)
        self.narrator = self.store.characters[0]
        self.yuki = self.store.create_character(
            "Юки", "yuki", "#B95474", "leaf", kind=CHARACTER_STORY, max_trust=3
        )
        self.kit = self.store.create_character(
            "Кит", "kit", "#A63E56", "spark", kind=CHARACTER_STORY, max_trust=5
        )
        self.first = self.store.add_message(ROOT_BRANCH_ID, self.narrator.id, "Начало.")
        self.anchor = self.store.add_message(ROOT_BRANCH_ID, self.narrator.id, "Кафе?")
        self.tail = self.store.add_message(ROOT_BRANCH_ID, self.narrator.id, "После кафе.")
        self.cafe = self.store.create_branch(
            self.anchor.id, "Кафе", "#8A5A44", kind=BRANCH_OPTIONAL, ending=BRANCH_JOIN
        )
        self.cafe_first = self.store.add_message(self.cafe.id, self.yuki.id, "Чай!")
        self.cafe_last = self.store.add_message(self.cafe.id, self.kit.id, "Кофе!")
        self.store.set_message_options(
            self.cafe_first.id, {self.yuki.id: 2, self.kit.id: 1}, False
        )
        self.store.set_message_options(self.cafe_last.id, {self.yuki.id: 2}, False)
        self.store.set_message_options(self.tail.id, {self.yuki.id: 1}, False)

    def tearDown(self) -> None:
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def test_closed_optional_branch_contributes_zero_and_is_listed_as_other(self) -> None:
        yuki = relationship_states(self.store, ROOT_BRANCH_ID, self.tail.id)[0]
        self.assertEqual(yuki.value, 1)  # only the effect on the selected main message
        self.assertEqual([s.message.id for s in yuki.counted_sources], [self.tail.id])
        cafe_ids = {s.message.id for s in yuki.other_sources}
        self.assertEqual(cafe_ids, {self.cafe_first.id, self.cafe_last.id})
        self.assertEqual(
            {s.branch.name for s in yuki.other_sources}, {"Кафе"}
        )

    def test_open_branch_adds_its_effects_and_respects_the_maximum(self) -> None:
        whole_route = relationship_states(self.store, self.cafe.id)[0]
        self.assertEqual(whole_route.value, 3)
        self.assertEqual(
            [source.message.id for source in whole_route.counted_sources],
            [self.cafe_first.id, self.cafe_last.id, self.tail.id],
        )
        self.assertEqual(whole_route.other_sources, ())

        yuki = relationship_states(self.store, self.cafe.id, self.cafe_last.id)[0]
        self.assertEqual(yuki.value, 3)
        self.assertEqual(
            [s.message.id for s in yuki.counted_sources],
            [self.cafe_first.id, self.cafe_last.id],
        )
        self.assertEqual(
            [s.message.id for s in yuki.other_sources], [self.tail.id]
        )  # the main tail after the anchor is not visible while the cafe is open
        kit = relationship_states(self.store, self.cafe.id, self.cafe_last.id)[1]
        self.assertEqual(kit.value, 1)

    def test_selected_message_limits_the_counted_path(self) -> None:
        after_first = relationship_states(self.store, self.cafe.id, self.cafe_first.id)[0]
        after_last = relationship_states(self.store, self.cafe.id, self.cafe_last.id)[0]
        self.assertEqual(after_first.value, 2)
        self.assertEqual(after_last.value, 3)
        self.assertEqual(
            [s.message.id for s in after_last.other_sources],
            [self.tail.id],
        )

    def test_relationship_sources_follow_multiple_open_branches(self) -> None:
        second = self.store.create_branch(
            self.tail.id,
            "Вторая ветка",
            "#3F7C85",
            ending=BRANCH_JOIN,
        )
        second_message = self.store.add_message(
            second.id, self.yuki.id, "Ещё одна реплика."
        )
        self.store.set_message_options(second_message.id, {self.yuki.id: 2}, False)
        state = relationship_states(
            self.store,
            second.id,
            open_branch_ids={self.cafe.id, second.id},
        )[0]
        self.assertEqual(state.value, 3)
        self.assertEqual(
            [source.message.id for source in state.counted_sources],
            [
                self.cafe_first.id,
                self.cafe_last.id,
                self.tail.id,
                second_message.id,
            ],
        )
        self.assertEqual(state.other_sources, ())


if __name__ == "__main__":
    unittest.main()

"""Curated mini-story for README screenshots.

The example is based on the author's Kit/Yuki chat and is only used by
``tools/make_screenshots.py``. It is not the application's ``--demo`` story.
"""

from __future__ import annotations

from renpad.storage import (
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


_STORIES: dict[str, dict] = {
    "en": {
        "root_name": "An Evening Together",
        "characters": {
            "narrator": (
                "Narrator",
                "storyteller",
                "#53636A",
                "star",
                CHARACTER_NORMAL,
                0,
            ),
            "kit": ("Kit", "kit", "#A63E56", "spark", CHARACTER_PROTAGONIST, 0),
            "yuki": ("Yuki", "yuki", "#B95474", "leaf", CHARACTER_STORY, 7),
        },
        "root": [
            ("narrator", "The evening begins simply: Yuki is waiting for you by the park entrance."),
            ("kit", "Hi, beautiful. Did you miss me?"),
            ("yuki", "More than you know! Shall we go?"),
            ("narrator", "Maybe we could stop somewhere first?"),
            ("kit", "So, ready to head home?"),
            ("yuki", "Yes, let's go. But you choose how we get there."),
            ("narrator", "Are we walking or taking the bus?"),
            ("kit", "How about we watch a movie?"),
            ("narrator", "And so the evening came to a quiet, cozy end."),
        ],
        "branches": [
            {
                "anchor": 3,
                "name": "Café",
                "color": "#8A5A44",
                "kind": BRANCH_OPTIONAL,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("kit", "Maybe we could stop by the café? My treat.", {"yuki": 1}),
                    ("yuki", "Oh, yes! I'll have tea."),
                    ("kit", "Hmm, I'll think about what I want."),
                    ("narrator", "So what will you have: tea or coffee?"),
                    ("narrator", "You finished your drinks slowly and stepped back outside."),
                ],
                "children": [
                    {
                        "anchor": 3,
                        "name": "Tea",
                        "color": "#A87427",
                        "kind": BRANCH_STORY,
                        "ending": BRANCH_JOIN,
                        "messages": [
                            ("kit", "I'll have tea.", {"yuki": 1}),
                            ("yuki", "Great choice! Tea makes the evening cozier."),
                        ],
                    },
                    {
                        "anchor": 3,
                        "name": "Coffee",
                        "color": "#4B6FA8",
                        "kind": BRANCH_STORY,
                        "ending": BRANCH_JOIN,
                        "messages": [
                            ("kit", "I'll have coffee."),
                            ("yuki", "A bold choice. Though tea would have been healthier."),
                        ],
                    },
                ],
            },
            {
                "anchor": 6,
                "name": "On Foot",
                "color": "#2F5D50",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("narrator", "You decided to walk. The journey took about forty minutes."),
                    ("kit", "Home at last."),
                    ("yuki", "I'm so tired…"),
                    ("kit", "I think I'm about to collapse. Why did we walk?"),
                    ("yuki", "It's all your fault! I'm taking a shower, and dinner is on you."),
                    ("narrator", "Yuki disappeared into the bathroom while you stayed in the kitchen."),
                    ("yuki", "Phew, finally some fresh air."),
                    ("kit", "Enjoy your shower."),
                    ("yuki", "Yeah, right! I'm still a little upset with you."),
                    ("narrator", "After dinner, you settled onto the couch in the living room."),
                ],
            },
            {
                "anchor": 6,
                "name": "By Bus",
                "color": "#3F7C85",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("narrator", "You took the bus. The ride took only five minutes."),
                    ("kit", "That was fast! I don't think I even got tired."),
                    ("yuki", "Perfect."),
                    ("kit", "Go take a shower, and I'll make dinner."),
                    ("yuki", "Okay. I'll be quick! Wait for me?"),
                    ("kit", "Of course."),
                    ("narrator", "Yuki disappeared into the bathroom with a smile while you set the table."),
                    ("yuki", "Oh, that feels wonderful!"),
                    ("kit", "Enjoy your shower."),
                    ("yuki", "Thank you. So, shall we eat?"),
                    ("kit", "Yes."),
                    ("narrator", "You laughed over dinner and made plans for the weekend. Then you moved to the living room."),
                ],
            },
            {
                "anchor": 7,
                "name": "She Agrees",
                "color": "#56636E",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "conditions": {"yuki": 2},
                "messages": [
                    ("yuki", "I'm in! Just pick something that isn't too scary."),
                    ("narrator", "You curled up under one blanket. By the closing credits, Yuki was already asleep on your shoulder."),
                ],
            },
            {
                "anchor": 7,
                "name": "She Declines",
                "color": "#B44F70",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("yuki", "Let's just lie here for a while instead. I'm completely exhausted."),
                    ("kit", "Of course. Then we'll just stay close."),
                    ("narrator", "You held Yuki close, and she quietly fell asleep on your shoulder."),
                ],
            },
        ],
    },
    "ru": {
        "root_name": "Вечер вдвоём",
        "characters": {
            "narrator": (
                "Рассказчик",
                "storyteller",
                "#53636A",
                "star",
                CHARACTER_NORMAL,
                0,
            ),
            "kit": ("Кит", "kit", "#A63E56", "spark", CHARACTER_PROTAGONIST, 0),
            "yuki": ("Юки", "yuki", "#B95474", "leaf", CHARACTER_STORY, 7),
        },
        "root": [
            ("narrator", "Этот вечер начинается просто: Юки ждёт тебя у входа в парк."),
            ("kit", "Привет, красавица. Соскучилась?"),
            ("yuki", "Ещё как! Пойдём?"),
            ("narrator", "Может, сначала заглянем куда-нибудь?"),
            ("kit", "Ну что, пойдём домой?"),
            ("yuki", "Да, давай. Только выбери, как поедем."),
            ("narrator", "Как пойдём: пешком или на автобусе?"),
            ("kit", "Может, посмотрим фильм?"),
            ("narrator", "Так закончился этот вечер — тихий и по-домашнему тёплый."),
        ],
        "branches": [
            {
                "anchor": 3,
                "name": "Кафе",
                "color": "#8A5A44",
                "kind": BRANCH_OPTIONAL,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("kit", "Может, заглянем в кафе? Я угощаю.", {"yuki": 1}),
                    ("yuki", "О, давай! Я буду чай."),
                    ("kit", "А я ещё подумаю."),
                    ("narrator", "Что же ты будешь пить: чай или кофе?"),
                    ("narrator", "Вы неспешно допили напитки и вышли на улицу."),
                ],
                "children": [
                    {
                        "anchor": 3,
                        "name": "Чай",
                        "color": "#A87427",
                        "kind": BRANCH_STORY,
                        "ending": BRANCH_JOIN,
                        "messages": [
                            ("kit", "Я буду чай.", {"yuki": 1}),
                            ("yuki", "Отличный выбор! С чаем вечер становится уютнее."),
                        ],
                    },
                    {
                        "anchor": 3,
                        "name": "Кофе",
                        "color": "#4B6FA8",
                        "kind": BRANCH_STORY,
                        "ending": BRANCH_JOIN,
                        "messages": [
                            ("kit", "Я буду кофе."),
                            ("yuki", "Смелый выбор. Хотя чай был бы полезнее."),
                        ],
                    },
                ],
            },
            {
                "anchor": 6,
                "name": "Пешком",
                "color": "#2F5D50",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("narrator", "Вы пошли пешком. Дорога заняла около сорока минут."),
                    ("kit", "Наконец-то дома."),
                    ("yuki", "Я так устала…"),
                    ("kit", "Кажется, я сейчас упаду. Зачем мы пошли пешком?"),
                    ("yuki", "Сам виноват! Я в душ, а ужин на тебе."),
                    ("narrator", "Юки ушла в ванную, а ты остался на кухне."),
                    ("yuki", "Фух, наконец-то свежо."),
                    ("kit", "С лёгким паром."),
                    ("yuki", "Ага, как же! Я всё ещё немного в обиде."),
                    ("narrator", "После ужина вы устроились на диване в гостиной."),
                ],
            },
            {
                "anchor": 6,
                "name": "На автобусе",
                "color": "#3F7C85",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("narrator", "Вы поехали на автобусе. Дорога заняла всего пять минут."),
                    ("kit", "Как быстро! Кажется, я даже не успел устать."),
                    ("yuki", "Вот и отлично."),
                    ("kit", "Иди пока в душ, а я приготовлю ужин."),
                    ("yuki", "Хорошо. Я быстро! Подождёшь?"),
                    ("kit", "Да, конечно."),
                    ("narrator", "Юки с улыбкой скрылась в ванной, а ты накрыл на стол."),
                    ("yuki", "Ох, как же хорошо!"),
                    ("kit", "С лёгким паром."),
                    ("yuki", "Спасибо. Ну что, садимся ужинать?"),
                    ("kit", "Ага."),
                    ("narrator", "За ужином вы смеялись и строили планы на выходные. Потом перебрались в комнату."),
                ],
            },
            {
                "anchor": 7,
                "name": "Согласилась",
                "color": "#56636E",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "conditions": {"yuki": 2},
                "messages": [
                    ("yuki", "Я за! Только выбери что-нибудь не слишком страшное."),
                    ("narrator", "Вы устроились под одним пледом. К финальным титрам Юки уже спала у тебя на плече."),
                ],
            },
            {
                "anchor": 7,
                "name": "Отказалась",
                "color": "#B44F70",
                "kind": BRANCH_STORY,
                "ending": BRANCH_JOIN,
                "messages": [
                    ("yuki", "Давай лучше просто полежим. Я совсем вымоталась."),
                    ("kit", "Конечно. Тогда просто побудем рядом."),
                    ("narrator", "Ты обнял Юки, и она тихо уснула у тебя на плече."),
                ],
            },
        ],
    },
}


def _add_messages(
    store: Store,
    characters: dict,
    branch_id: str,
    messages: list,
    *,
    prompt_indices: set[int] = frozenset(),
) -> list:
    created = []
    for index, item in enumerate(messages):
        speaker, text, *rest = item
        effects = rest[0] if rest else {}
        message = store.add_message(branch_id, characters[speaker].id, text)
        prompt = index in prompt_indices
        if effects or prompt:
            store.set_message_options(
                message.id,
                {
                    characters[key].id: amount
                    for key, amount in effects.items()
                },
                prompt,
            )
        created.append(message)
    return created


def _add_branch(
    store: Store,
    characters: dict,
    parent_messages: list,
    definition: dict,
) -> None:
    anchor = parent_messages[definition["anchor"]]
    conditions = {
        characters[key].id: minimum
        for key, minimum in definition.get("conditions", {}).items()
    }
    branch = store.create_branch(
        anchor.id,
        definition["name"],
        definition["color"],
        kind=definition.get("kind", BRANCH_STORY),
        ending=definition.get("ending", BRANCH_END),
        conditions=conditions,
    )
    created = _add_messages(
        store,
        characters,
        branch.id,
        definition["messages"],
        prompt_indices=set(definition.get("prompt_indices", ())),
    )
    for child in definition.get("children", ()):
        _add_branch(store, characters, created, child)


def populate_screenshot_story(store: Store, language: str) -> None:
    """Fill a fresh store with the bilingual Kit/Yuki screenshot story."""
    story = _STORIES[language]
    characters = {
        key: store.create_character(
            name,
            role,
            color,
            glyph,
            kind=kind,
            max_trust=max_trust,
        )
        for key, (name, role, color, glyph, kind, max_trust) in story[
            "characters"
        ].items()
    }
    store.update_branch(ROOT_BRANCH_ID, name=story["root_name"], color="#2F5D50")
    root_messages = _add_messages(
        store,
        characters,
        ROOT_BRANCH_ID,
        story["root"],
        prompt_indices={0},
    )
    for definition in story["branches"]:
        _add_branch(store, characters, root_messages, definition)

"""Demo workspace: three characters, six branches and nested forks."""

from __future__ import annotations

from .i18n import get_language, normalize_language
from .storage import ROOT_BRANCH_ID


_STORIES: dict[str, dict] = {
    "en": {
        "characters": {
            "a": ("Spark", "spark", "#CC6447", "spark"),
            "b": ("Beacon", "beacon", "#3F7C85", "moon"),
            "c": ("Quiet Wind", "wind", "#7A5EA8", "feather"),
        },
        "root_name": "By the Campfire",
        "root": [
            ("a", "Every story has more than one road. Tonight we stand at a fork — and we can take them all."),
            ("b", "Then let's start with a map. I'll draw the shore, and you decide where the path leads."),
            ("a", "The sea roars on the left, the forest rises on the right. Between them runs a path to the old tower."),
        ],
        "branches": [
            {
                "anchor": 2,
                "name": "Path to the Lighthouse",
                "color": "#3F7C85",
                "messages": [
                    ("b", "The salt wind stings our faces. On the lighthouse door is a sign made of three waves."),
                    ("a", "A voice comes from behind the door. It sounds as if they have been waiting for us."),
                ],
                "children": [
                    {
                        "anchor": 1,
                        "name": "Voice Behind the Door",
                        "color": "#B44F70",
                        "messages": [
                            ("c", "So you have come after all. I have been waiting for you at the lighthouse."),
                            ("a", "Are you the keeper? We thought the lighthouse had been empty for years."),
                            ("c", "A lighthouse is never empty while someone can hear its light. Come in — the tea is ready."),
                        ],
                    },
                    {
                        "anchor": 1,
                        "name": "Walk Around the Lighthouse",
                        "color": "#A87427",
                        "messages": [
                            ("b", "Let's walk around the walls first. Sometimes the answer is hidden not behind the door, but under it."),
                        ],
                    },
                ],
            },
            {
                "anchor": 2,
                "name": "Forest Trail",
                "color": "#5E7D4F",
                "messages": [
                    ("b", "The forest greets us with silence. Only the leaves whisper underfoot, as if telling a secret."),
                    ("a", "Old steps lie between the roots. It seems no one has used them for ages."),
                ],
            },
            {
                "anchor": 2,
                "name": "River Path",
                "color": "#BF5A43",
                "messages": [
                    ("c", "The river carries everything unnecessary out to sea. Only what truly matters remains."),
                    ("a", "There's a light on the far bank. Is someone waiting for us there?"),
                ],
            },
        ],
    },
    "ru": {
        "characters": {
            "a": ("Искра", "iskra", "#CC6447", "spark"),
            "b": ("Маяк", "mayak", "#3F7C85", "moon"),
            "c": ("Тихий Ветер", "wind", "#7A5EA8", "feather"),
        },
        "root_name": "У костра",
        "root": [
            ("a", "У каждой истории больше одной дороги. Сегодня мы стоим у развилки — и можем пойти по всем сразу."),
            ("b", "Тогда начнём с карты. Я нарисую берег, а ты решишь, куда ведёт тропа."),
            ("a", "Слева шумит море, справа поднимается лес. А между ними — тропа к старой башне."),
        ],
        "branches": [
            {
                "anchor": 2,
                "name": "Тропа к маяку",
                "color": "#3F7C85",
                "messages": [
                    ("b", "Солёный ветер бьёт в лицо. На двери маяка — знак из трёх волн."),
                    ("a", "За дверью слышится голос. Кажется, нас давно ждут."),
                ],
                "children": [
                    {
                        "anchor": 1,
                        "name": "Голос за дверью",
                        "color": "#B44F70",
                        "messages": [
                            ("c", "Вы всё-таки пришли. Я ждал вас у самого маяка."),
                            ("a", "Ты — смотритель? Мы думали, маяк давно опустел."),
                            ("c", "Маяк не пустует, пока кто-то слышит его свет. Проходите, чай уже готов."),
                        ],
                    },
                    {
                        "anchor": 1,
                        "name": "Обойти маяк",
                        "color": "#A87427",
                        "messages": [
                            ("b", "Сначала осмотрим стены снаружи. Иногда ответ спрятан не за дверью, а под ней."),
                        ],
                    },
                ],
            },
            {
                "anchor": 2,
                "name": "Лесная тропа",
                "color": "#5E7D4F",
                "messages": [
                    ("b", "Лес встречает нас тишиной. Только листья шумят под ногами, будто шепчут что-то."),
                    ("a", "Между корнями — старые ступени. Кажется, ими давно никто не пользовался."),
                ],
            },
            {
                "anchor": 2,
                "name": "Тропа вдоль реки",
                "color": "#BF5A43",
                "messages": [
                    ("c", "Река уносит к морю всё лишнее. Остаётся только то, что действительно важно."),
                    ("a", "На том берегу — огонёк. Кто-то ждёт нас там?"),
                ],
            },
        ],
    },
}


def _add_messages(store, characters: dict, branch_id: str, messages: list) -> list:
    return [
        store.add_message(branch_id, characters[speaker].id, text)
        for speaker, text in messages
    ]


def _add_branch(
    store,
    characters: dict,
    parent_messages: list,
    definition: dict,
) -> None:
    anchor = parent_messages[definition["anchor"]]
    branch = store.create_branch(anchor.id, definition["name"], definition["color"])
    created = _add_messages(store, characters, branch.id, definition["messages"])
    for child in definition.get("children", []):
        _add_branch(store, characters, created, child)


def populate_demo(store, language: str | None = None) -> None:
    """Fill a fresh (or cleared) store with the demo story in the chosen language."""
    lang = normalize_language(language if language is not None else get_language())
    story = _STORIES[lang]
    for character in list(store.characters):
        store.delete_character(character.id)
    characters = {
        key: store.create_character(*data)
        for key, data in story["characters"].items()
    }
    store.update_branch(ROOT_BRANCH_ID, name=story["root_name"], color="#2F5D50")
    root_messages = _add_messages(store, characters, ROOT_BRANCH_ID, story["root"])
    for branch_definition in story["branches"]:
        _add_branch(store, characters, root_messages, branch_definition)

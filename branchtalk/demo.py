"""Демонстрационное пространство: несколько персонажей, веток и вложенных развилок."""

from __future__ import annotations

from .storage import ROOT_BRANCH_ID


def populate_demo(store) -> None:
    """Наполнить пустое (или только что созданное) хранилище примером истории."""
    for character in list(store.characters):
        store.delete_character(character.id)
    iskra = store.create_character("Искра", "рассказчица", "#CC6447", "spark")
    mayak = store.create_character("Маяк", "хранитель историй", "#3F7C85", "moon")
    wind = store.create_character("Тихий Ветер", "странник", "#7A5EA8", "feather")

    store.update_branch(ROOT_BRANCH_ID, name="У костра", color="#2F5D50")
    store.add_message(
        ROOT_BRANCH_ID,
        iskra.id,
        "У каждой истории больше одной дороги. Сегодня мы стоим у развилки — и можем пойти по всем сразу.",
    )
    store.add_message(
        ROOT_BRANCH_ID,
        mayak.id,
        "Тогда начнём с карты. Я нарисую берег, а ты решишь, куда ведёт тропа.",
    )
    anchor = store.add_message(
        ROOT_BRANCH_ID,
        iskra.id,
        "Слева шумит море, справа поднимается лес. А между ними — тропа к старой башне.",
    )

    lighthouse = store.create_branch(anchor.id, "Тропа к маяку", "#3F7C85")
    store.add_message(
        lighthouse.id,
        mayak.id,
        "Солёный ветер бьёт в лицо. На двери маяка — знак из трёх волн.",
    )
    lighthouse_anchor = store.add_message(
        lighthouse.id,
        iskra.id,
        "За дверью слышится голос. Кажется, нас давно ждут.",
    )

    voice = store.create_branch(lighthouse_anchor.id, "Голос за дверью", "#B44F70")
    store.add_message(
        voice.id,
        wind.id,
        "Вы всё-таки пришли. Я ждал вас у самого маяка.",
    )
    store.add_message(
        voice.id,
        iskra.id,
        "Ты — смотритель? Мы думали, маяк давно опустел.",
    )
    store.add_message(
        voice.id,
        wind.id,
        "Маяк не пустует, пока кто-то слышит его свет. Проходите, чай уже готов.",
    )

    around = store.create_branch(lighthouse_anchor.id, "Обойти маяк", "#A87427")
    store.add_message(
        around.id,
        mayak.id,
        "Сначала осмотрим стены снаружи. Иногда ответ спрятан не за дверью, а под ней.",
    )

    forest = store.create_branch(anchor.id, "Лесная тропа", "#5E7D4F")
    store.add_message(
        forest.id,
        mayak.id,
        "Лес встречает нас тишиной. Только листья шумят под ногами, будто шепчут что-то.",
    )
    store.add_message(
        forest.id,
        iskra.id,
        "Между корнями — старые ступени. Кажется, ими давно никто не пользовался.",
    )

    river = store.create_branch(anchor.id, "Тропа вдоль реки", "#BF5A43")
    store.add_message(
        river.id,
        wind.id,
        "Река уносит к морю всё лишнее. Остаётся только то, что действительно важно.",
    )
    store.add_message(
        river.id,
        iskra.id,
        "На том берегу — огонёк. Кто-то ждёт нас там?",
    )

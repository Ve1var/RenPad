"""Rebuild README screenshots from the curated Kit & Yuki story.

Run from the repository root: python tools/make_screenshots.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(__file__).resolve().parent
for folder in (ROOT, TOOLS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    )

from PyQt5.QtCore import QPoint  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402

from renpad import theme  # noqa: E402
from renpad.app import create_application  # noqa: E402
from renpad.dialogs import BranchDialog, CharacterDialog, MessageOptionsDialog  # noqa: E402
from renpad.i18n import missing_translations, reset_missing_translations, set_language  # noqa: E402
from renpad.main_window import MainWindow  # noqa: E402
from renpad.rpy_dialog import RpyExportDialog  # noqa: E402
from renpad.storage import BRANCH_END, CHARACTER_STORY, Store  # noqa: E402
from screenshot_story import populate_screenshot_story  # noqa: E402


_BRANCH_NAMES = {
    "en": {
        "cafe": "Café",
        "tea": "Tea",
        "foot": "On Foot",
        "bus": "By Bus",
        "agrees": "She Agrees",
        "declines": "She Declines",
    },
    "ru": {
        "cafe": "Кафе",
        "tea": "Чай",
        "foot": "Пешком",
        "bus": "На автобусе",
        "agrees": "Согласилась",
        "declines": "Отказалась",
    },
}


def _store(directory: Path, language: str) -> Store:
    shutil.rmtree(directory, ignore_errors=True)
    directory.mkdir(parents=True)
    store = Store(directory, seed_if_new=False)
    populate_screenshot_story(store, language)
    return store


def _branch(store: Store, language: str, key: str):
    name = _BRANCH_NAMES[language][key]
    return next(branch for branch in store.branches if branch.name == name)


def _window(store: Store, theme_name: str) -> MainWindow:
    theme.set_theme(theme_name)
    window = MainWindow(store)
    window.resize(1440, 960)
    window.show()
    QTest.qWait(260)
    return window


def _save(widget, path: Path) -> None:
    widget.grab().save(str(path))


def _close_dialog(dialog) -> None:
    if hasattr(dialog, "_dirty"):
        dialog._dirty = False
    dialog.close()
    QTest.qWait(50)


def _show_route_frame(window: MainWindow, branch_id: str) -> None:
    frame = next(
        (item for item in window.chat.route_frames if item.branch.id == branch_id),
        None,
    )
    if frame is None:
        return
    bar = window.chat.scroll.verticalScrollBar()
    top = frame.mapTo(window.chat.content, QPoint(0, 0)).y()
    bar.setValue(max(0, min(bar.maximum(), top - 1)))
    QTest.qWait(80)


def capture_normal(app, language: str, temp_dir: Path, shots: Path) -> None:
    store = _store(temp_dir / language / "normal", language)
    characters = {character.role: character for character in store.characters}
    cafe = _branch(store, language, "cafe")
    tea = _branch(store, language, "tea")
    agrees = _branch(store, language, "agrees")
    bus = _branch(store, language, "bus")
    cafe_messages = store.branch_messages(cafe.id)
    tea_messages = store.branch_messages(tea.id)
    root_messages = store.branch_messages("root")
    movie_message = root_messages[7]

    language_shots = shots / language
    language_shots.mkdir(parents=True, exist_ok=True)
    for old in language_shots.glob("*.png"):
        old.unlink()

    window = _window(store, "light")
    try:
        window.select_branch(tea.id)
        window.relationship_panel._expanded.add(characters["yuki"].id)
        window.refresh(scroll="anchor", anchor_id=tea_messages[0].id)
        QTest.qWait(300)
        _show_route_frame(window, tea.id)
        _save(window, language_shots / "main-light.png")

        characters_dialog = CharacterDialog(store, window)
        characters_dialog.show()
        QTest.qWait(140)
        characters_dialog._reload_all(characters["kit"].id)
        QTest.qWait(220)
        _save(characters_dialog, language_shots / "characters-kit-light.png")
        _close_dialog(characters_dialog)

        branch_dialog = BranchDialog(store, branch_id=agrees.id, parent=window)
        branch_dialog.show()
        QTest.qWait(200)
        _save(branch_dialog, language_shots / "branch-settings-light.png")
        _close_dialog(branch_dialog)

        relationships_dialog = MessageOptionsDialog(store, cafe_messages[0].id, window)
        relationships_dialog.show()
        QTest.qWait(200)
        focused = relationships_dialog.focusWidget()
        if focused is not None:
            focused.clearFocus()
        QTest.qWait(40)
        _save(relationships_dialog, language_shots / "relationships-light.png")
        _close_dialog(relationships_dialog)

        exporter = RpyExportDialog(store, window)
        exporter.show()
        QTest.qWait(200)
        _save(exporter, language_shots / "export-light.png")
        _close_dialog(exporter)
    finally:
        window.close()
        QTest.qWait(80)

    window = _window(store, "dark")
    try:
        for key in ("cafe", "tea", "bus", "agrees"):
            window.activate_branch_chip(_branch(store, language, key).id)
            QTest.qWait(90)
        window.relationship_panel._expanded.add(characters["yuki"].id)
        window.refresh(scroll="anchor", anchor_id=movie_message.id)
        QTest.qWait(300)
        bar = window.chat.scroll.verticalScrollBar()
        top = window.chat.cards[movie_message.id].mapTo(
            window.chat.content, QPoint(0, 0)
        ).y()
        bar.setValue(max(0, min(bar.maximum(), top - 50)))
        QTest.qWait(80)
        _save(window, language_shots / "main-dark.png")

        characters_dialog = CharacterDialog(store, window)
        characters_dialog.show()
        QTest.qWait(140)
        characters_dialog.new_button.click()
        QTest.qWait(100)
        characters_dialog.name_input.setText("Aya" if language == "en" else "Ая")
        characters_dialog.role_input.setText("aya")
        characters_dialog.story_type_radio.click()
        characters_dialog.max_trust_spin.setValue(5)
        characters_dialog._set_color("#4F7FAE")
        characters_dialog._set_glyph("moon")
        QTest.qWait(220)
        _save(characters_dialog, language_shots / "character-new-dark.png")
        _close_dialog(characters_dialog)

        exporter = RpyExportDialog(store, window)
        exporter.show()
        QTest.qWait(200)
        _save(exporter, language_shots / "export-dark.png")
        _close_dialog(exporter)
    finally:
        window.close()
        QTest.qWait(80)

    warning_store = _store(temp_dir / language / "warning", language)
    yuki = next(c for c in warning_store.characters if c.role == "yuki")
    agrees = _branch(warning_store, language, "agrees")
    declines = _branch(warning_store, language, "declines")
    warning_store.update_character(
        yuki.id,
        yuki.name,
        yuki.role,
        yuki.color,
        yuki.glyph,
        kind=CHARACTER_STORY,
        max_trust=1,
    )
    warning_store.update_branch(agrees.id, ending=BRANCH_END)
    warning_store.update_branch(declines.id, ending=BRANCH_END)

    window = _window(warning_store, "light")
    try:
        window.refresh(scroll="top")
        QTest.qWait(300)
        _save(window, language_shots / "warnings-light.png")

        window.open_warning_link(f"character:{yuki.id}")
        QTest.qWait(240)
        characters_dialog = window._characters_dialog
        if characters_dialog is None:
            raise RuntimeError("Character warning did not open the Characters window")
        _save(characters_dialog, language_shots / "character-max-warning-light.png")
        _close_dialog(characters_dialog)

        branch_dialog = BranchDialog(warning_store, branch_id=agrees.id, parent=window)
        branch_dialog.show()
        QTest.qWait(200)
        _save(branch_dialog, language_shots / "branch-warning-light.png")
        _close_dialog(branch_dialog)
    finally:
        window.close()
        QTest.qWait(80)


def capture_language(app, temp_dir: Path, shots: Path, language: str) -> None:
    set_language(language)
    reset_missing_translations()
    capture_normal(app, language, temp_dir, shots)
    missing = missing_translations()
    if missing:
        raise RuntimeError(
            f"Missing Russian translations ({language}): " + "; ".join(missing)
        )


def main() -> int:
    app = create_application()
    temp_dir = ROOT / ".screenshots-tmp"
    shutil.rmtree(temp_dir, ignore_errors=True)
    temp_dir.mkdir(parents=True)
    shots = ROOT / "docs" / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    for language in ("en", "ru"):
        capture_language(app, temp_dir, shots, language)
    set_language("en")
    shutil.rmtree(temp_dir, ignore_errors=True)
    print("Screenshots saved to", shots)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

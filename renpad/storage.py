"""Модель данных и надёжное автосохранение RenPad в JSON.

Каждая операция, изменяющая состояние, сразу пишет данные на диск атомарно:
сначала во временный файл, затем через os.replace(). Поэтому после отправки
сообщения его текст, автор, цвет, значки и позиция в дереве уже сохранены.
"""

from __future__ import annotations

import json
import keyword
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from .i18n import get_language, tr


SCHEMA_VERSION = 2
LEGACY_SCHEMA_VERSION = 1
ROOT_BRANCH_ID = "root"
MAX_NAME_LENGTH = 32
MAX_ROLE_LENGTH = 48
MAX_BRANCH_NAME_LENGTH = 48

BRANCH_STORY = "story"
BRANCH_OPTIONAL = "optional"
BRANCH_END = "end"
BRANCH_JOIN = "join"
BRANCH_CHOICE = "choice"
BRANCH_KINDS = (BRANCH_STORY, BRANCH_OPTIONAL)
BRANCH_ENDINGS = (BRANCH_END, BRANCH_JOIN, BRANCH_CHOICE)
BRANCH_ENDINGS_BY_KIND = {
    BRANCH_STORY: frozenset({BRANCH_END, BRANCH_JOIN}),
    BRANCH_OPTIONAL: frozenset({BRANCH_CHOICE, BRANCH_JOIN}),
}

GLYPHS = ("spark", "leaf", "feather", "star", "moon")
GLYPH_LABELS = {
    "spark": "Spark",
    "leaf": "Leaf",
    "feather": "Feather",
    "star": "Star",
    "moon": "Moon",
}

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
DEFINE_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Имена, которые нельзя занимать под define: ключевые слова Python и важные
# имена пространства имён Ren'Py. Иначе сгенерированный .rpy либо не
# разберётся движком, либо сломает его штатные механизмы.
RENPY_RESERVED_NAMES = frozenset(
    {
        "Character",
        "DynamicCharacter",
        "ADVCharacter",
        "NVLCharacter",
        "narrator",
        "renpy",
        "store",
        "config",
        "gui",
        "persistent",
        "preferences",
        "build",
        "style",
        "theme",
        "ui",
        "screen",
        "label",
        "menu",
        "jump",
        "call",
        "say",
        "scene",
        "show",
        "hide",
        "play",
        "stop",
        "queue",
        "voice",
        "pause",
        "python",
        "init",
        "define",
        "default",
        "image",
        "transform",
        "translate",
        "window",
        "nvl",
        "camera",
        "layeredimage",
        "testcase",
        "main_menu",
        "quick_menu",
        "save_name",
    }
)


class StoreError(Exception):
    """Базовая ошибка хранилища с понятным пользователю текстом."""


class ValidationError(StoreError):
    """Пользовательские данные не прошли проверку."""


class CorruptDataError(StoreError):
    """Файл данных повреждён или имеет неизвестный формат."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_color(value: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(tr("Color must be in #RRGGBB format."))
    value = value.strip()
    if not _HEX_COLOR.match(value):
        raise ValidationError(tr("Color must be in #RRGGBB format."))
    return value.upper()


def _clean_single_line(value: str, field_name: str, max_length: int) -> str:
    field = tr(field_name)
    if not isinstance(value, str):
        raise ValidationError(tr("The “{field}” field must be text.", field=field))
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValidationError(tr("Fill in the “{field}” field.", field=field))
    if len(cleaned) > max_length:
        raise ValidationError(
            tr(
                "The “{field}” field must not be longer than {max_length} characters.",
                field=field,
                max_length=max_length,
            )
        )
    return cleaned


def validate_define_name(value: str) -> str:
    """Проверить роль как имя переменной для ``define`` в Ren'Py.

    Допустимы только латинские буквы, цифры и подчёркивание; имя начинается
    с буквы или подчёркивания, не является ключевым словом Python и не
    занимает служебное имя Ren'Py.
    """
    if not isinstance(value, str):
        raise ValidationError(tr("The role or caption must be text."))
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(
            tr(
                "Enter a role or caption — it will become the define name in Ren’Py. "
                "For example: iskra, guide_2."
            )
        )
    if len(cleaned) > MAX_ROLE_LENGTH:
        raise ValidationError(
            tr(
                "The role or caption must not be longer than {max_length} characters.",
                max_length=MAX_ROLE_LENGTH,
            )
        )
    if not cleaned.isascii() or not DEFINE_NAME_PATTERN.fullmatch(cleaned):
        raise ValidationError(
            tr(
                "The role or caption is a define name in Ren’Py: use only Latin letters, "
                "digits and “_”, starting with a letter or “_”. Cyrillic characters and "
                "spaces are not allowed. For example: iskra, guide_2."
            )
        )
    if keyword.iskeyword(cleaned) or cleaned in RENPY_RESERVED_NAMES:
        raise ValidationError(
            tr(
                "The name “{name}” is reserved by Python or Ren’Py. "
                "Choose another role name.",
                name=cleaned,
            )
        )
    return cleaned


def validate_branch_mode(kind: str, ending: str) -> tuple[str, str]:
    """Validate the branch type and its allowed ending.

    Story branches either continue the common story or end the story.
    Optional scenes return to their choice or continue the story after it.
    """
    if kind not in BRANCH_KINDS:
        raise ValidationError(tr("Unknown branch type."))
    if ending not in BRANCH_ENDINGS:
        raise ValidationError(tr("Unknown branch ending."))
    if ending not in BRANCH_ENDINGS_BY_KIND[kind]:
        raise ValidationError(
            tr("This ending is not available for this branch type.")
        )
    return kind, ending


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


@dataclass
class Character:
    id: str
    name: str
    role: str
    color: str
    glyph: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "color": self.color,
            "glyph": self.glyph,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def snapshot(self) -> dict[str, str]:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "color": self.color,
            "glyph": self.glyph,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "Character":
        if not isinstance(raw, dict):
            raise ValueError("Персонаж должен быть объектом.")
        required = ("id", "name", "role", "color", "glyph", "created_at", "updated_at")
        for key in required:
            if not isinstance(raw.get(key), str):
                raise ValueError(f"У персонажа отсутствует поле {key}.")
        name = raw["name"].strip()
        if not name or len(name) > MAX_NAME_LENGTH:
            raise ValueError("Некорректное имя персонажа.")
        role = raw["role"].strip()
        if not role or len(role) > MAX_ROLE_LENGTH:
            raise ValueError("Некорректная роль персонажа.")
        try:
            color = normalize_color(raw["color"])
        except ValidationError as exc:
            raise ValueError(str(exc)) from exc
        if raw["glyph"] not in GLYPHS:
            raise ValueError("Неизвестный значок персонажа.")
        return cls(
            id=raw["id"],
            name=name,
            role=role,
            color=color,
            glyph=raw["glyph"],
            created_at=raw["created_at"],
            updated_at=raw["updated_at"],
        )


@dataclass
class Branch:
    id: str
    name: str
    color: str
    parent_branch_id: Optional[str]
    anchor_message_id: Optional[str]
    created_at: str
    kind: str = BRANCH_STORY
    ending: str = BRANCH_END

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "color": self.color,
            "parent_branch_id": self.parent_branch_id,
            "anchor_message_id": self.anchor_message_id,
            "created_at": self.created_at,
            "kind": self.kind,
            "ending": self.ending,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "Branch":
        if not isinstance(raw, dict):
            raise ValueError("Ветка должна быть объектом.")
        if not isinstance(raw.get("id"), str) or not raw["id"]:
            raise ValueError("У ветки отсутствует идентификатор.")
        if not isinstance(raw.get("name"), str) or not raw["name"].strip():
            raise ValueError("У ветки отсутствует название.")
        if not isinstance(raw.get("created_at"), str):
            raise ValueError("У ветки отсутствует дата создания.")
        try:
            color = normalize_color(raw.get("color"))
        except ValidationError as exc:
            raise ValueError(str(exc)) from exc
        parent = raw.get("parent_branch_id")
        anchor = raw.get("anchor_message_id")
        if parent is not None and not isinstance(parent, str):
            raise ValueError("Некорректная родительская ветка.")
        if anchor is not None and not isinstance(anchor, str):
            raise ValueError("Некорректное исходное сообщение ветки.")
        kind = raw.get("kind", BRANCH_STORY)
        if not isinstance(kind, str) or kind not in BRANCH_KINDS:
            raise ValueError("Неизвестный тип ветки.")
        ending = raw.get("ending")
        if ending is None:
            ending = BRANCH_END if kind == BRANCH_STORY else BRANCH_CHOICE
        if not isinstance(ending, str) or ending not in BRANCH_ENDINGS_BY_KIND[kind]:
            raise ValueError("Некорректное окончание ветки.")
        return cls(
            id=raw["id"],
            name=raw["name"].strip(),
            color=color,
            parent_branch_id=parent,
            anchor_message_id=anchor,
            created_at=raw["created_at"],
            kind=kind,
            ending=ending,
        )


@dataclass
class Message:
    id: str
    branch_id: str
    parent_id: Optional[str]
    author_id: str
    author: dict[str, str]
    text: str
    created_at: str
    edited_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "branch_id": self.branch_id,
            "parent_id": self.parent_id,
            "author_id": self.author_id,
            "author": dict(self.author),
            "text": self.text,
            "created_at": self.created_at,
            "edited_at": self.edited_at,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "Message":
        if not isinstance(raw, dict):
            raise ValueError("Сообщение должно быть объектом.")
        for key in ("id", "branch_id", "author_id", "text", "created_at"):
            if not isinstance(raw.get(key), str):
                raise ValueError(f"У сообщения отсутствует поле {key}.")
        if not raw["id"] or not raw["branch_id"] or not raw["author_id"]:
            raise ValueError("Пустой идентификатор сообщения.")
        parent_id = raw.get("parent_id")
        if parent_id is not None and not isinstance(parent_id, str):
            raise ValueError("Некорректная ссылка на предыдущее сообщение.")
        edited_at = raw.get("edited_at")
        if edited_at is not None and not isinstance(edited_at, str):
            raise ValueError("Некорректная дата редактирования.")
        snapshot = raw.get("author")
        if not isinstance(snapshot, dict):
            raise ValueError("У сообщения отсутствует автор.")
        for key in ("id", "name", "role", "color", "glyph"):
            if not isinstance(snapshot.get(key), str):
                raise ValueError(f"У автора сообщения отсутствует поле {key}.")
        if snapshot["id"] != raw["author_id"]:
            raise ValueError("Автор сообщения не совпадает с его идентификатором.")
        if snapshot["glyph"] not in GLYPHS:
            raise ValueError("Неизвестный значок автора сообщения.")
        try:
            color = normalize_color(snapshot["color"])
        except ValidationError as exc:
            raise ValueError(str(exc)) from exc
        author = {
            "id": snapshot["id"],
            "name": snapshot["name"],
            "role": snapshot["role"],
            "color": color,
            "glyph": snapshot["glyph"],
        }
        return cls(
            id=raw["id"],
            branch_id=raw["branch_id"],
            parent_id=parent_id,
            author_id=raw["author_id"],
            author=author,
            text=raw["text"],
            created_at=raw["created_at"],
            edited_at=edited_at,
        )


class Store:
    """Состояние приложения и единственная точка изменения данных."""

    def __init__(
        self,
        data_dir: str | os.PathLike[str],
        seed_if_new: bool = True,
        recover: bool = False,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "data.json"
        self.characters: list[Character] = []
        self.branches: list[Branch] = []
        self.messages: list[Message] = []
        self.updated_at: Optional[str] = None
        self.recovered_from: Optional[Path] = None

        if self.path.exists():
            try:
                self._load_from_disk()
            except CorruptDataError:
                if not recover:
                    raise
                self.recovered_from = self._backup_corrupt_file()
                self._reset(seed=seed_if_new)
                self.save()
        else:
            self._reset(seed=seed_if_new)
            self.save()

    # ------------------------------------------------------------------ load/save
    def _reset(self, seed: bool) -> None:
        now = utc_now()
        self.branches = [
            Branch(
                id=ROOT_BRANCH_ID,
                name=tr("Main branch"),
                color="#2F5D50",
                parent_branch_id=None,
                anchor_message_id=None,
                created_at=now,
                kind=BRANCH_STORY,
                ending=BRANCH_END,
            )
        ]
        self.messages = []
        self.characters = []
        self.updated_at = now
        if seed:
            if get_language() == "ru":
                defaults = [
                    ("Искра", "iskra", "#CC6447", "spark"),
                    ("Маяк", "mayak", "#3F7C85", "moon"),
                ]
            else:
                defaults = [
                    ("Spark", "spark", "#CC6447", "spark"),
                    ("Beacon", "beacon", "#3F7C85", "moon"),
                ]
            for name, role, color, glyph in defaults:
                self.characters.append(
                    Character(
                        id=_new_id("ch"),
                        name=name,
                        role=role,
                        color=color,
                        glyph=glyph,
                        created_at=now,
                        updated_at=now,
                    )
                )

    def _load_from_disk(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise CorruptDataError(f"Файл данных повреждён: {exc}") from exc
        if not isinstance(raw, dict):
            raise CorruptDataError("Корневой элемент файла данных должен быть объектом.")
        raw_version = raw.get("version")
        if raw_version not in (LEGACY_SCHEMA_VERSION, SCHEMA_VERSION):
            raise CorruptDataError("Неизвестная версия формата файла данных.")
        for key, label in (
            ("characters", "персонажей"),
            ("branches", "веток"),
            ("messages", "сообщений"),
        ):
            if not isinstance(raw.get(key), list):
                raise CorruptDataError(f"Список {label} повреждён.")
        try:
            characters = [Character.from_dict(item) for item in raw["characters"]]
            branches = [Branch.from_dict(item) for item in raw["branches"]]
            messages = [Message.from_dict(item) for item in raw["messages"]]
        except (ValueError, TypeError) as exc:
            raise CorruptDataError(f"Файл данных содержит ошибку: {exc}") from exc

        self._validate_loaded(characters, branches, messages)
        root = next(branch for branch in branches if branch.id == ROOT_BRANCH_ID)
        self.branches = [root] + [b for b in branches if b.id != ROOT_BRANCH_ID]
        self.characters = characters
        self.messages = messages
        self.updated_at = raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else utc_now()
        if raw_version == LEGACY_SCHEMA_VERSION:
            # Version 1 had no branch type/ending fields. Their defaults
            # (story + end) reproduce the old ending of a branch.
            self.save()

    def _validate_loaded(
        self,
        characters: list[Character],
        branches: list[Branch],
        messages: list[Message],
    ) -> None:
        if len({c.id for c in characters}) != len(characters):
            raise CorruptDataError("В файле есть персонажи с одинаковыми идентификаторами.")
        if len({b.id for b in branches}) != len(branches):
            raise CorruptDataError("В файле есть ветки с одинаковыми идентификаторами.")
        if len({m.id for m in messages}) != len(messages):
            raise CorruptDataError("В файле есть сообщения с одинаковыми идентификаторами.")

        branch_map = {b.id: b for b in branches}
        roots = [b for b in branches if b.id == ROOT_BRANCH_ID]
        if len(roots) != 1:
            raise CorruptDataError("В файле отсутствует основная ветка.")
        if roots[0].parent_branch_id is not None or roots[0].anchor_message_id is not None:
            raise CorruptDataError("Основная ветка не может иметь родителя.")
        if roots[0].kind != BRANCH_STORY or roots[0].ending != BRANCH_END:
            raise CorruptDataError("Основная ветка должна продолжать историю и завершать её.")
        for branch in branches:
            if branch.kind not in BRANCH_ENDINGS_BY_KIND or branch.ending not in BRANCH_ENDINGS_BY_KIND[branch.kind]:
                raise CorruptDataError(f"У ветки «{branch.name}» некорректный тип или окончание.")
            if branch.id == ROOT_BRANCH_ID:
                continue
            if branch.parent_branch_id not in branch_map:
                raise CorruptDataError(f"У ветки «{branch.name}» не найден родитель.")
            if branch.parent_branch_id == branch.id:
                raise CorruptDataError("Ветка не может быть родителем самой себе.")
            if branch.anchor_message_id is None:
                raise CorruptDataError(f"У ветки «{branch.name}» не указано исходное сообщение.")
        for branch in branches:
            seen: set[str] = set()
            cursor: Optional[Branch] = branch
            while cursor is not None:
                if cursor.id in seen:
                    raise CorruptDataError("Обнаружен цикл в дереве веток.")
                seen.add(cursor.id)
                cursor = branch_map.get(cursor.parent_branch_id) if cursor.parent_branch_id else None

        message_map = {m.id: m for m in messages}
        for branch in branches:
            if branch.id == ROOT_BRANCH_ID:
                continue
            anchor = message_map.get(branch.anchor_message_id or "")
            if anchor is None:
                raise CorruptDataError(f"У ветки «{branch.name}» не найдено исходное сообщение.")
            if anchor.branch_id != branch.parent_branch_id:
                raise CorruptDataError(f"Ветка «{branch.name}» ссылается на чужое сообщение.")

        for message in messages:
            if message.branch_id not in branch_map:
                raise CorruptDataError("Сообщение ссылается на несуществующую ветку.")
            if not message.author["name"].strip():
                raise CorruptDataError("У сообщения пустое имя автора.")
            if not message.text.strip():
                raise CorruptDataError("В файле есть пустое сообщение.")

        for branch in branches:
            expected_parent = branch.anchor_message_id if branch.id != ROOT_BRANCH_ID else None
            for message in messages:
                if message.branch_id != branch.id:
                    continue
                if message.parent_id != expected_parent:
                    raise CorruptDataError(
                        f"Нарушена последовательность сообщений в ветке «{branch.name}»."
                    )
                expected_parent = message.id

    def save(self) -> None:
        now = utc_now()
        self.updated_at = now
        payload = {
            "version": SCHEMA_VERSION,
            "app": "RenPad",
            "updated_at": now,
            "characters": [c.to_dict() for c in self.characters],
            "branches": [b.to_dict() for b in self.branches],
            "messages": [m.to_dict() for m in self.messages],
        }
        temp_path = self.path.with_name(self.path.name + ".tmp")
        try:
            with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self.path)
        except Exception:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def _backup_corrupt_file(self) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.data_dir / f"data.corrupt-{stamp}.json"
        suffix = 2
        while backup.exists():
            backup = self.data_dir / f"data.corrupt-{stamp}-{suffix}.json"
            suffix += 1
        os.replace(self.path, backup)
        return backup

    # ------------------------------------------------------------------ чтение
    def get_character(self, character_id: str) -> Character:
        for character in self.characters:
            if character.id == character_id:
                return character
        raise ValidationError(tr("Character not found. They may have been deleted."))

    def find_character(self, character_id: Optional[str]) -> Optional[Character]:
        for character in self.characters:
            if character.id == character_id:
                return character
        return None

    def get_branch(self, branch_id: str) -> Branch:
        for branch in self.branches:
            if branch.id == branch_id:
                return branch
        raise ValidationError(tr("Branch not found."))

    def get_message(self, message_id: str) -> Message:
        for message in self.messages:
            if message.id == message_id:
                return message
        raise ValidationError(tr("Message not found."))

    def branch_path(self, branch_id: str) -> list[Branch]:
        branch = self.get_branch(branch_id)
        path: list[Branch] = []
        seen: set[str] = set()
        cursor: Optional[Branch] = branch
        while cursor is not None:
            if cursor.id in seen:
                raise ValidationError(tr("A cycle was found in the branch tree."))
            seen.add(cursor.id)
            path.append(cursor)
            cursor = self.get_branch(cursor.parent_branch_id) if cursor.parent_branch_id else None
        path.reverse()
        return path

    def branch_depth(self, branch_id: str) -> int:
        return len(self.branch_path(branch_id)) - 1

    def child_branches(self, branch_id: str) -> list[Branch]:
        return [b for b in self.branches if b.parent_branch_id == branch_id]

    def branches_at(self, anchor_message_id: str) -> list[Branch]:
        return [b for b in self.branches if b.anchor_message_id == anchor_message_id]

    def branch_messages(self, branch_id: str) -> list[Message]:
        return [m for m in self.messages if m.branch_id == branch_id]

    def message_count(self, branch_id: str) -> int:
        return sum(1 for m in self.messages if m.branch_id == branch_id)

    def branch_segment(
        self, branch_id: str, stop_at_message_id: Optional[str] = None
    ) -> list[Message]:
        messages = self.branch_messages(branch_id)
        if stop_at_message_id is None:
            return messages
        for index, message in enumerate(messages):
            if message.id == stop_at_message_id:
                return messages[: index + 1]
        raise ValidationError(tr("The source message was not found in the parent branch."))

    def visible_chain(self, branch_id: str) -> tuple[list[Message], dict[str, str]]:
        """Сообщения, видимые при открытой ветке, и карта активных кнопок.

        Карта ``anchor_message_id -> branch_id`` показывает, какая из дочерних
        веток раскрыта под каждым сообщением. В каждый момент раскрыта только
        одна ветка-продолжение на каждом узле.
        """
        path = self.branch_path(branch_id)
        visible: list[Message] = []
        active_children: dict[str, str] = {}
        for index, branch in enumerate(path):
            stop_at = path[index + 1].anchor_message_id if index + 1 < len(path) else None
            visible.extend(self.branch_segment(branch.id, stop_at))
            if index + 1 < len(path):
                child = path[index + 1]
                if child.anchor_message_id is not None:
                    active_children[child.anchor_message_id] = child.id
        return visible, active_children

    def branch_tree(self) -> list[tuple[Branch, int]]:
        """Все ветки в порядке обхода дерева вместе с их глубиной.

        Каждая ветка идёт сразу после своего родителя; соседние ветки
        сохраняют порядок создания. Это порядок отображения в боковой панели.
        """
        children_by_parent: dict[Optional[str], list[Branch]] = {}
        for branch in self.branches:
            children_by_parent.setdefault(branch.parent_branch_id, []).append(branch)
        root = self.get_branch(ROOT_BRANCH_ID)
        result: list[tuple[Branch, int]] = []
        stack: list[tuple[Branch, int]] = [(root, 0)]
        while stack:
            branch, depth = stack.pop()
            result.append((branch, depth))
            children = children_by_parent.get(branch.id, [])
            for child in reversed(children):
                stack.append((child, depth + 1))
        return result

    def suggest_branch_name(self) -> str:
        used = {branch.name.casefold() for branch in self.branches}
        number = 1
        while tr("Branch {number}", number=number).casefold() in used:
            number += 1
        return tr("Branch {number}", number=number)

    # ------------------------------------------------------------------ персонажи
    def create_character(
        self, name: str, role: str, color: str, glyph: str = "spark"
    ) -> Character:
        name = _clean_single_line(name, "Name", MAX_NAME_LENGTH)
        role_clean = validate_define_name(role)
        color = normalize_color(color)
        if glyph not in GLYPHS:
            raise ValidationError(tr("Choose one of the suggested glyphs."))
        if any(c.name.casefold() == name.casefold() for c in self.characters):
            raise ValidationError(
                tr("A character named “{name}” already exists.", name=name)
            )
        for existing in self.characters:
            if existing.role.casefold() == role_clean.casefold():
                raise ValidationError(
                    tr(
                        "The define name “{role}” is already used by character “{name}”. "
                        "All character roles must be unique.",
                        role=role_clean,
                        name=existing.name,
                    )
                )
        now = utc_now()
        character = Character(
            id=_new_id("ch"),
            name=name,
            role=role_clean,
            color=color,
            glyph=glyph,
            created_at=now,
            updated_at=now,
        )
        self.characters.append(character)
        self.save()
        return character

    def update_character(
        self, character_id: str, name: str, role: str, color: str, glyph: str
    ) -> Character:
        character = self.get_character(character_id)
        name = _clean_single_line(name, "Name", MAX_NAME_LENGTH)
        role_clean = validate_define_name(role)
        color = normalize_color(color)
        if glyph not in GLYPHS:
            raise ValidationError(tr("Choose one of the suggested glyphs."))
        if any(
            c.id != character.id and c.name.casefold() == name.casefold()
            for c in self.characters
        ):
            raise ValidationError(
                tr("A character named “{name}” already exists.", name=name)
            )
        for existing in self.characters:
            if (
                existing.id != character.id
                and existing.role.casefold() == role_clean.casefold()
            ):
                raise ValidationError(
                    tr(
                        "The define name “{role}” is already used by character “{name}”. "
                        "All character roles must be unique.",
                        role=role_clean,
                        name=existing.name,
                    )
                )
        character.name = name
        character.role = role_clean
        character.color = color
        character.glyph = glyph
        character.updated_at = utc_now()
        # Снимок автора хранится в каждом сообщении. При изменении карточки
        # обновляем его, чтобы цвет и имя оставались едиными во всей переписке.
        for message in self.messages:
            if message.author_id == character.id:
                message.author = character.snapshot()
        self.save()
        return character

    def delete_character(self, character_id: str) -> Character:
        character = self.get_character(character_id)
        self.characters = [c for c in self.characters if c.id != character_id]
        # Сообщения не удаляются: в них остаётся сохранённый снимок автора.
        self.save()
        return character

    # ------------------------------------------------------------------ ветки
    def create_branch(
        self,
        anchor_message_id: str,
        name: str,
        color: str,
        kind: str = BRANCH_STORY,
        ending: Optional[str] = None,
    ) -> Branch:
        anchor = self.get_message(anchor_message_id)
        name = _clean_single_line(name, "Branch name", MAX_BRANCH_NAME_LENGTH)
        color = normalize_color(color)
        if ending is None:
            ending = BRANCH_END if kind == BRANCH_STORY else BRANCH_CHOICE
        kind, ending = validate_branch_mode(kind, ending)
        if any(b.name.casefold() == name.casefold() for b in self.branches):
            raise ValidationError(
                tr("A branch named “{name}” already exists.", name=name)
            )
        branch = Branch(
            id=_new_id("br"),
            name=name,
            color=color,
            parent_branch_id=anchor.branch_id,
            anchor_message_id=anchor.id,
            created_at=utc_now(),
            kind=kind,
            ending=ending,
        )
        self.branches.append(branch)
        self.save()
        return branch

    def update_branch(
        self,
        branch_id: str,
        name: Optional[str] = None,
        color: Optional[str] = None,
        kind: Optional[str] = None,
        ending: Optional[str] = None,
    ) -> Branch:
        branch = self.get_branch(branch_id)
        if branch.id == ROOT_BRANCH_ID:
            if kind is not None and kind != BRANCH_STORY:
                raise ValidationError(tr("The main branch must remain a story branch."))
            if ending is not None and ending != BRANCH_END:
                raise ValidationError(tr("The main branch must end the story."))
            new_kind = BRANCH_STORY
            new_ending = BRANCH_END
        else:
            new_kind = branch.kind if kind is None else kind
            if ending is not None:
                new_ending = ending
            else:
                new_ending = branch.ending
                if (
                    kind is not None
                    and new_ending not in BRANCH_ENDINGS_BY_KIND.get(new_kind, frozenset())
                ):
                    new_ending = BRANCH_END if new_kind == BRANCH_STORY else BRANCH_CHOICE
            new_kind, new_ending = validate_branch_mode(new_kind, new_ending)
        new_name = branch.name
        new_color = branch.color
        if name is not None:
            new_name = _clean_single_line(name, "Branch name", MAX_BRANCH_NAME_LENGTH)
            if any(
                b.id != branch.id and b.name.casefold() == new_name.casefold()
                for b in self.branches
            ):
                raise ValidationError(
                    tr("A branch named “{name}” already exists.", name=new_name)
                )
        if color is not None:
            new_color = normalize_color(color)
        if (
            new_name == branch.name
            and new_color == branch.color
            and new_kind == branch.kind
            and new_ending == branch.ending
        ):
            return branch
        branch.name = new_name
        branch.color = new_color
        branch.kind = new_kind
        branch.ending = new_ending
        self.save()
        return branch

    def _branch_subtree_ids(self, branch_id: str) -> set[str]:
        result: set[str] = set()
        stack = [branch_id]
        while stack:
            current = stack.pop()
            if current in result:
                continue
            result.add(current)
            stack.extend(b.id for b in self.branches if b.parent_branch_id == current)
        return result

    def deletion_stats(self, branch_id: str) -> tuple[int, int]:
        """Сколько веток и сообщений будет удалено вместе с веткой."""
        self.get_branch(branch_id)
        ids = self._branch_subtree_ids(branch_id)
        return len(ids), sum(1 for m in self.messages if m.branch_id in ids)

    def delete_branch(self, branch_id: str) -> tuple[int, int]:
        if branch_id == ROOT_BRANCH_ID:
            raise ValidationError(
                tr("The root branch cannot be deleted — it can only be renamed.")
            )
        self.get_branch(branch_id)
        ids = self._branch_subtree_ids(branch_id)
        removed_branches = len(ids)
        removed_messages = sum(1 for m in self.messages if m.branch_id in ids)
        self.branches = [b for b in self.branches if b.id not in ids]
        self.messages = [m for m in self.messages if m.branch_id not in ids]
        self.save()
        return removed_branches, removed_messages

    def _branches_attached_to_message(self, message_id: str) -> set[str]:
        """Все ветки, которые будут удалены вместе с сообщением-якорем."""
        branch_ids: set[str] = set()
        for child in self.branches_at(message_id):
            branch_ids.update(self._branch_subtree_ids(child.id))
        return branch_ids

    def message_deletion_stats(self, message_id: str) -> tuple[int, int]:
        """Сколько веток и сообщений удалится вместе с этим сообщением."""
        message = self.get_message(message_id)
        branch_ids = self._branches_attached_to_message(message.id)
        message_count = 1 + sum(1 for m in self.messages if m.branch_id in branch_ids)
        return len(branch_ids), message_count

    def delete_message(self, message_id: str) -> tuple[int, int]:
        """Удалить сообщение, переподключив цепочку и убрав его ветки."""
        message = self.get_message(message_id)
        branch_ids = self._branches_attached_to_message(message.id)
        removed_branches = len(branch_ids)
        removed_messages = 1 + sum(
            1 for m in self.messages if m.branch_id in branch_ids
        )
        next_message = next(
            (
                m
                for m in self.messages
                if m.branch_id == message.branch_id and m.parent_id == message.id
            ),
            None,
        )
        if next_message is not None:
            next_message.parent_id = message.parent_id
        self.branches = [b for b in self.branches if b.id not in branch_ids]
        self.messages = [
            m
            for m in self.messages
            if m.id != message.id and m.branch_id not in branch_ids
        ]
        self.save()
        return removed_branches, removed_messages

    # ------------------------------------------------------------------ сообщения
    def add_message(self, branch_id: str, author_id: str, text: str) -> Message:
        branch = self.get_branch(branch_id)
        character = self.get_character(author_id)
        if not isinstance(text, str):
            raise ValidationError(tr("Message text must be a string."))
        cleaned = text.strip()
        if not cleaned:
            raise ValidationError(tr("A message cannot be empty."))
        existing = self.branch_messages(branch.id)
        parent_id: Optional[str]
        if existing:
            parent_id = existing[-1].id
        else:
            parent_id = branch.anchor_message_id
        message = Message(
            id=_new_id("msg"),
            branch_id=branch.id,
            parent_id=parent_id,
            author_id=character.id,
            author=character.snapshot(),
            text=cleaned,
            created_at=utc_now(),
            edited_at=None,
        )
        self.messages.append(message)
        self.save()
        return message

    def edit_message(self, message_id: str, text: str) -> Message:
        message = self.get_message(message_id)
        if not isinstance(text, str):
            raise ValidationError(tr("Message text must be a string."))
        cleaned = text.strip()
        if not cleaned:
            raise ValidationError(tr("A message cannot be empty."))
        if cleaned == message.text:
            return message
        message.text = cleaned
        message.edited_at = utc_now()
        self.save()
        return message


def iter_descendant_branches(branches: Iterable[Branch], branch_id: str) -> list[str]:
    """Публичный помощник для тестов и внешних сценариев."""
    children: dict[Optional[str], list[str]] = {}
    for branch in branches:
        children.setdefault(branch.parent_branch_id, []).append(branch.id)
    result: list[str] = []
    queue = [branch_id]
    while queue:
        current = queue.pop(0)
        result.append(current)
        queue.extend(children.get(current, []))
    return result

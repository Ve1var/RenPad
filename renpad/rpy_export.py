"""Генерация сценария Ren'Py (.rpy) из истории RenPad.

Модуль намеренно не зависит от Qt: на вход подаётся Store, на выходе —
текст .rpy или записанный файл. Экспортируются только персонажи, реплики и
ветки: без фонов, изображений, звука и оформления.
"""

from __future__ import annotations

import hashlib
import keyword
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from .storage import (
    BRANCH_CHOICE,
    BRANCH_END,
    BRANCH_JOIN,
    BRANCH_OPTIONAL,
    DEFINE_NAME_PATTERN,
    RENPY_RESERVED_NAMES,
    ROOT_BRANCH_ID,
    ValidationError,
    validate_define_name,
)


LABEL_PREFIX = "renpad_"
ROOT_LABEL = f"{LABEL_PREFIX}root"
CONTINUE_CAPTION = "Continue"


class RpyExportError(Exception):
    """Экспорт невозможен из-за некорректных данных истории."""


@dataclass(frozen=True)
class CharacterDefinition:
    define_name: str
    display_name: str
    color: str


@dataclass(frozen=True)
class ExportStats:
    characters: int
    branches: int
    messages: int


@dataclass(frozen=True)
class RpyExportResult:
    path: Path
    text: str
    defines: int
    branches: int
    messages: int
    synthetic_authors: int


def escape_renpy_text(text: str) -> str:
    """Экранировать обычный текст для строки Ren'Py в двойных кавычках.

    Ren'Py использует обратный слэш, ``[`` для интерполяции, ``{`` для
    текстовых тегов и ``%`` для защищённого процента. Обычный текст из
    приложения не должен случайно превращаться в разметку.
    """
    normalized = str(text).replace("\r\n", "\n").replace("\r", "\n")
    result: list[str] = []
    for character in normalized:
        if character == "\\":
            result.append("\\\\")
        elif character == '"':
            result.append('\\"')
        elif character == "\n":
            result.append("\\n")
        elif character == "\t":
            result.append("\\t")
        elif character == "[":
            result.append("[[")
        elif character == "{":
            result.append("{{")
        elif character == "%":
            result.append("%%")
        elif ord(character) < 32:
            result.append(" ")
        else:
            result.append(character)
    return "".join(result)


def validate_export(store) -> list[str]:
    """Вернуть список причин, по которым .rpy сейчас нельзя собрать."""
    issues: list[str] = []
    seen_roles: dict[str, str] = {}
    for character in store.characters:
        try:
            role = validate_define_name(character.role)
        except ValidationError as exc:
            issues.append(
                tr(
                    "“{name}”: role “{role}” is invalid. {reason}",
                    name=character.name,
                    role=character.role,
                    reason=exc,
                )
            )
            continue
        key = role.casefold()
        if key in seen_roles:
            issues.append(
                tr(
                    "The define name “{role}” is already used by characters "
                    "“{first}” and “{name}”. Roles must be unique.",
                    role=role,
                    first=seen_roles[key],
                    name=character.name,
                )
            )
        else:
            seen_roles[key] = character.name
    return issues


def export_stats(store) -> ExportStats:
    return ExportStats(
        characters=len(store.characters),
        branches=len(store.branches),
        messages=len(store.messages),
    )


def _is_usable_define(name: str) -> bool:
    if not isinstance(name, str) or not name:
        return False
    if not name.isascii() or not DEFINE_NAME_PATTERN.fullmatch(name):
        return False
    return not keyword.iskeyword(name) and name not in RENPY_RESERVED_NAMES


def _collect_definitions(store) -> tuple[list[CharacterDefinition], dict[str, str], int]:
    """Собрать define-имена для активных и уже удалённых авторов.

    Активные персонажи всегда используют роль из карточки. Для авторов,
    которых удалили после отправки сообщений, создаётся отдельный define из
    сохранённого снимка; при совпадении с чужой ролью к имени добавляется
    числовой суффикс, чтобы не перепутать двух разных авторов.
    """
    definitions: list[CharacterDefinition] = []
    author_to_define: dict[str, str] = {}
    used: set[str] = set()

    for character in store.characters:
        define_name = character.role
        definitions.append(
            CharacterDefinition(
                define_name=define_name,
                display_name=character.name,
                color=character.color,
            )
        )
        author_to_define[character.id] = define_name
        used.add(define_name.casefold())

    synthetic = 0
    for message in store.messages:
        author_id = message.author_id
        if author_id in author_to_define:
            continue
        snapshot = message.author
        snapshot_role = snapshot.get("role", "")
        if _is_usable_define(snapshot_role):
            base = snapshot_role
        else:
            digest = hashlib.sha1(author_id.encode("utf-8")).hexdigest()[:8]
            base = f"author_{digest}"
        candidate = base
        suffix = 2
        while candidate.casefold() in used:
            candidate = f"{base}_{suffix}"
            suffix += 1
        definitions.append(
            CharacterDefinition(
                define_name=candidate,
                display_name=snapshot.get("name") or tr("Author"),
                color=snapshot.get("color") or "#777777",
            )
        )
        author_to_define[author_id] = candidate
        used.add(candidate.casefold())
        synthetic += 1
    return definitions, author_to_define, synthetic


def _branch_labels(store) -> dict[str, str]:
    labels: dict[str, str] = {}
    for index, (branch, _depth) in enumerate(store.branch_tree()):
        if branch.id == ROOT_BRANCH_ID:
            labels[branch.id] = ROOT_LABEL
        else:
            labels[branch.id] = f"{LABEL_PREFIX}branch_{index}"
    return labels


def _render(store, include_start: bool) -> tuple[str, int, int]:
    issues = validate_export(store)
    if issues:
        raise RpyExportError(
            tr("The script cannot be built yet:")
            + "\n"
            + "\n".join(f"— {issue}" for issue in issues)
        )

    definitions, author_to_define, synthetic = _collect_definitions(store)
    labels = _branch_labels(store)
    branches_by_id = {branch.id: branch for branch in store.branches}
    messages_by_branch = {
        branch.id: store.branch_messages(branch.id) for branch in store.branches
    }

    # Position right after the anchor message, counted in parent messages.
    anchor_positions: dict[str, int] = {}
    for branch in store.branches:
        if branch.id == ROOT_BRANCH_ID:
            continue
        parent_messages = messages_by_branch[branch.parent_branch_id]
        for index, message in enumerate(parent_messages):
            if message.id == branch.anchor_message_id:
                anchor_positions[branch.id] = index + 1
                break

    # A repeatable choice needs its own label so returning to it does not
    # replay the message that introduced the menu.
    choice_labels: dict[tuple[str, str], str] = {}
    for branch in store.branches:
        if branch.id != ROOT_BRANCH_ID and branch.ending == BRANCH_CHOICE:
            parent_id = branch.parent_branch_id
            after = anchor_positions[branch.id]
            choice_labels[(parent_id, branch.anchor_message_id)] = (
                f"{labels[parent_id]}_choice_{after}"
            )

    exit_cache: dict[str, str | None] = {ROOT_BRANCH_ID: None}

    def branch_continuation(branch_id: str, after: int) -> str | None:
        """Target after ``after`` messages of a branch have been consumed."""
        if after < len(messages_by_branch[branch_id]):
            return f"{labels[branch_id]}_after_{after}"
        return branch_exit_target(branch_id)

    def branch_exit_target(branch_id: str) -> str | None:
        """Label to jump to when a branch ends; ``None`` means ``return``."""
        if branch_id in exit_cache:
            return exit_cache[branch_id]
        branch = branches_by_id[branch_id]
        if branch.ending == BRANCH_END:
            target: str | None = None
        elif branch.ending == BRANCH_CHOICE:
            # Optional scene: go back to the menu at its source message.
            target = choice_labels[(branch.parent_branch_id, branch.anchor_message_id)]
        elif branch.ending == BRANCH_JOIN:
            # Continue the parent branch after the choice. If the parent has
            # no tail, follow the parent's own exit instead.
            parent_id = branch.parent_branch_id
            target = branch_continuation(parent_id, anchor_positions[branch_id])
        else:  # pragma: no cover - rejected by the storage layer
            raise RpyExportError(tr("Unknown branch ending."))
        exit_cache[branch_id] = target
        return target

    lines: list[str] = [
        tr("# Generated by RenPad."),
        tr("# Only characters, text and branches: no backgrounds, images or audio."),
        "",
        tr("# Characters"),
    ]
    if definitions:
        for definition in definitions:
            lines.append(
                f'define {definition.define_name} = Character('
                f'"{escape_renpy_text(definition.display_name)}", '
                f'who_color="{definition.color}")'
            )
    else:
        lines.append(tr("# No active characters."))
    lines.extend(["", tr("# Story")])
    if not store.messages:
        lines.append(tr("# No messages in the story yet."))
        lines.append("")
    else:
        lines.append("")

    if include_start:
        lines.extend(
            [
                "label start:",
                f"    jump {ROOT_LABEL}",
                "",
            ]
        )

    emitted: set[str] = set()

    def emit_segment(
        branch_id: str,
        label: str,
        base_label: str,
        messages: list,
        start_index: int,
    ) -> None:
        lines.append(f"label {label}:")
        index = start_index
        while index < len(messages):
            message = messages[index]
            index += 1
            lines.append(
                f'    {author_to_define[message.author_id]} '
                f'"{escape_renpy_text(message.text)}"'
            )
            children = store.branches_at(message.id)
            if not children:
                continue

            choice_label = choice_labels.get((branch_id, message.id))
            if choice_label is not None:
                # Leave the current segment without replaying the message when
                # an optional scene returns to this menu.
                lines.append(f"    jump {choice_label}")
                lines.append("")
                lines.append(f"label {choice_label}:")
            lines.append("    menu:")
            for child in children:
                lines.append(f'        "{escape_renpy_text(child.name)}":')
                lines.append(f"            jump {labels[child.id]}")
            # "Continue" is a skip option only when every branch at this
            # message is an optional scene. A story branch is itself a way
            # forward, so no automatic Continue is added in that case.
            if all(child.kind == BRANCH_OPTIONAL for child in children):
                lines.append(f'        "{tr(CONTINUE_CAPTION)}":')
                target = branch_continuation(branch_id, index)
                if target is None:
                    lines.append("            return")
                else:
                    lines.append(f"            jump {target}")
            lines.append("    return")
            lines.append("")

            # Keep the generated script in the same hierarchy as the tree:
            # the child branches first, then the parent's own continuation.
            for child in children:
                emit_branch(child.id)
            if index < len(messages):
                tail_label = f"{base_label}_after_{index}"
                emit_segment(branch_id, tail_label, base_label, messages, index)
            return

        if start_index >= len(messages):
            lines.append("    pass")
        target = branch_exit_target(branch_id)
        if target is None:
            lines.append("    return")
        else:
            lines.append(f"    jump {target}")
        lines.append("")

    def emit_branch(branch_id: str) -> None:
        if branch_id in emitted:
            return
        emitted.add(branch_id)
        branch = store.get_branch(branch_id)
        messages = store.branch_messages(branch_id)
        title = re.sub(r"\s+", " ", branch.name).strip()
        lines.append(
            tr("# Branch: {title}", title=title) if title else tr("# Branch")
        )
        emit_segment(branch_id, labels[branch_id], labels[branch_id], messages, 0)

    emit_branch(ROOT_BRANCH_ID)

    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n", len(definitions), synthetic


def build_rpy(store, *, include_start: bool = True) -> str:
    """Собрать текст .rpy, не записывая его на диск."""
    text, _defines, _synthetic = _render(store, include_start)
    return text


def write_rpy(store, path: str | os.PathLike[str], *, include_start: bool = True) -> RpyExportResult:
    """Атомарно записать .rpy в UTF-8 и вернуть сведения об экспорте."""
    target = Path(path).expanduser()
    text, defines, synthetic = _render(store, include_start)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".tmp")
    try:
        with temp.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    except Exception:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    stats = export_stats(store)
    return RpyExportResult(
        path=target,
        text=text,
        defines=defines,
        branches=stats.branches,
        messages=stats.messages,
        synthetic_authors=synthetic,
    )

"""Небольшие текстовые и временные помощники."""

from __future__ import annotations

from datetime import datetime, timezone

from .i18n import get_language, tr


_MONTHS_EN = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)
_MONTHS_RU = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)


def parse_iso(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone()


def format_message_time(value: str, now: datetime | None = None) -> str:
    parsed = parse_iso(value)
    if parsed is None:
        return ""
    local_now = (now or datetime.now().astimezone()).astimezone()
    months = _MONTHS_RU if get_language() == "ru" else _MONTHS_EN
    month = months[parsed.month - 1]
    if parsed.date() == local_now.date():
        return tr("today, {time}", time=f"{parsed:%H:%M}")
    if parsed.year == local_now.year:
        return tr(
            "{day} {month}, {time}",
            day=parsed.day,
            month=month,
            time=f"{parsed:%H:%M}",
        )
    return tr(
        "{day} {month} {year}, {time}",
        day=parsed.day,
        month=month,
        year=parsed.year,
        time=f"{parsed:%H:%M}",
    )


def format_short_time(value: str) -> str:
    parsed = parse_iso(value)
    return f"{parsed:%H:%M}" if parsed else ""


def shorten(text: str, limit: int = 110) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def format_hidden_messages(messages, *, limit: int = 2) -> str:
    """Short list of hidden message texts, with a count for the remainder."""
    details = []
    for message in list(messages)[:limit]:
        details.append(f"“{shorten(message.text, 42)}”")
    if len(messages) > limit:
        details.append(tr("and {count} more", count=len(messages) - limit))
    return "; ".join(details)


def unreachable_issue_text(issue, *, limit: int = 2) -> str:
    """Actionable text for a branch containing messages hidden by the ending."""
    return tr(
        "“{branch}”: {messages}",
        branch=issue.branch.name,
        messages=format_hidden_messages(issue.messages, limit=limit),
    )


def condition_requirements_text(requirements) -> str:
    """Branch thresholds rendered as “branch” (minimum) entries."""
    return ", ".join(
        tr(
            "“{branch}” ({minimum})",
            branch=branch.name,
            minimum=minimum,
        )
        for branch, minimum in requirements
    )


def condition_issue_text(issue) -> str:
    """Actionable text for requirements above a character's maximum."""
    return tr(
        "“{name}”: maximum {maximum}, but the branches require more — {requirements}",
        name=issue.character.name,
        maximum=issue.character.max_trust,
        requirements=condition_requirements_text(issue.requirements),
    )


def condition_requirement_text(character, minimum: int) -> str:
    """One character threshold compared with that character's maximum."""
    return tr(
        "{name}: required {minimum}, maximum {maximum}",
        name=character.name,
        minimum=minimum,
        maximum=character.max_trust,
    )


def format_unreachable_warning(store, messages, *, limit: int = 2) -> str:
    """Human-readable non-blocking warning for messages hidden by branch endings."""
    if not messages:
        return ""
    details = []
    for message in list(messages)[:limit]:
        branch = store.get_branch(message.branch_id)
        details.append(
            tr(
                "“{message}” — {branch}",
                message=shorten(message.text, 42),
                branch=branch.name,
            )
        )
    if len(messages) > limit:
        details.append(tr("and {count} more", count=len(messages) - limit))
    return (
        tr(
            "Some messages in your story are never shown. "
            "Review the branch endings."
        )
        + "\n"
        + tr("Not shown: {messages}", messages="; ".join(details))
    )

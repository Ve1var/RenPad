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

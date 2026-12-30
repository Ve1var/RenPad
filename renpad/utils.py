"""Небольшие текстовые и временные помощники."""

from __future__ import annotations

from datetime import datetime, timezone


_MONTHS_GENITIVE = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


def plural_ru(number: int, one: str, few: str, many: str) -> str:
    number = abs(number)
    mod_100 = number % 100
    mod_10 = number % 10
    if 11 <= mod_100 <= 19:
        return many
    if mod_10 == 1:
        return one
    if 2 <= mod_10 <= 4:
        return few
    return many


def plural_text(number: int, one: str, few: str, many: str) -> str:
    return f"{number} {plural_ru(number, one, few, many)}"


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
    if parsed.date() == local_now.date():
        return f"сегодня, {parsed:%H:%M}"
    if parsed.year == local_now.year:
        return f"{parsed.day} {_MONTHS_GENITIVE[parsed.month - 1]}, {parsed:%H:%M}"
    return f"{parsed.day} {_MONTHS_GENITIVE[parsed.month - 1]} {parsed.year}, {parsed:%H:%M}"


def format_short_time(value: str) -> str:
    parsed = parse_iso(value)
    return f"{parsed:%H:%M}" if parsed else ""


def shorten(text: str, limit: int = 110) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"

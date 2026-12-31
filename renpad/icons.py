"""Векторные SVG-иконки приложения.

Никаких растровых файлов: каждая иконка — это SVG-путь, который
растеризуется Qt только в момент отрисовки (с учётом High DPI).
"""

from __future__ import annotations

from functools import lru_cache

from PyQt5.QtCore import QByteArray, QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtSvg import QSvgRenderer


ICON_PATHS: dict[str, str] = {
    "branch": (
        '<circle cx="6" cy="12" r="2.2"/>'
        '<circle cx="18" cy="5.5" r="2.2"/>'
        '<circle cx="18" cy="18.5" r="2.2"/>'
        '<path d="M8.1 11.2c2.8-.2 3.8-4.7 7.7-5.1M8.1 12.8c2.8.2 3.8 4.7 7.7 5.1"/>'
    ),
    "branch-plus": (
        '<circle cx="6" cy="12" r="2.2"/>'
        '<circle cx="18" cy="5.5" r="2.2"/>'
        '<circle cx="18" cy="18.5" r="2.2"/>'
        '<path d="M8.1 11.2c2.8-.2 3.8-4.7 7.7-5.1M8.1 12.8c2.8.2 3.8 4.7 7.7 5.1"/>'
    ),
    "file-code": (
        '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/>'
        '<path d="M14 3v5h5"/>'
        '<path d="m10.2 12.3-1.8 1.9 1.8 1.9M13.8 12.3l1.8 1.9-1.8 1.9"/>'
    ),
    "globe": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M3 12h18"/>'
        '<path d="M12 3c2.7 2.5 4 5.5 4 9s-1.3 6.5-4 9c-2.7-2.5-4-5.5-4-9s1.3-6.5 4-9Z"/>'
    ),
    "send": '<path d="M21 3 3 10l7 3 3 7 8-17Z"/><path d="m21 3-11 10"/>',
    "copy": (
        '<rect x="8" y="8" width="12" height="12" rx="2.5"/>'
        '<path d="M16 8V6.5A2.5 2.5 0 0 0 13.5 4h-7A2.5 2.5 0 0 0 4 6.5v7A2.5 2.5 0 0 0 6.5 16H8"/>'
    ),
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "double-check": '<path d="m2.5 12.5 4 4L14 8"/><path d="m10 12.5 4 4L22 8"/>',
    "edit": (
        '<path d="M12 20h9"/>'
        '<path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>'
    ),
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "users": (
        '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>'
        '<circle cx="9" cy="7" r="4"/>'
        '<path d="M22 21v-2a4 4 0 0 0-3-3.87"/>'
        '<path d="M16 3.13a4 4 0 0 1 0 7.75"/>'
    ),
    "user": (
        '<circle cx="12" cy="8" r="4"/>'
        '<path d="M4 21c0-4.1 3.6-7 8-7s8 2.9 8 7"/>'
    ),
    "x": '<path d="M6 6l12 12M18 6 6 18"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-up": '<path d="m6 15 6-6 6 6"/>',
    "chevron-right": '<path d="m9 6 6 6-6 6"/>',
    "trash": (
        '<path d="M3 6h18"/>'
        '<path d="M8 6V4h8v2"/>'
        '<path d="m19 6-1 14H6L5 6"/>'
        '<path d="M10 11v5M14 11v5"/>'
    ),
    "palette": (
        '<path d="M12 3a9 9 0 1 0 0 18h1.2a1.8 1.8 0 0 0 1.1-3.2 1.8 1.8 0 0 1 1.1-3.2H17a4 4 0 0 0 4-4C21 6 17 3 12 3Z"/>'
        '<circle cx="7.8" cy="10" r="1" fill="{c}" stroke="none"/>'
        '<circle cx="11" cy="7" r="1" fill="{c}" stroke="none"/>'
        '<circle cx="15" cy="8.5" r="1" fill="{c}" stroke="none"/>'
    ),
    "check-circle": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="m8.2 12.3 2.6 2.6 5-5.2"/>'
    ),
    "more": (
        '<circle cx="5" cy="12" r="1.4" fill="{c}" stroke="none"/>'
        '<circle cx="12" cy="12" r="1.4" fill="{c}" stroke="none"/>'
        '<circle cx="19" cy="12" r="1.4" fill="{c}" stroke="none"/>'
    ),
    "shield-check": (
        '<path d="M12 3 5 6v5c0 4.4 2.8 8.2 7 10 4.2-1.8 7-5.6 7-10V6l-7-3Z"/>'
        '<path d="m9 12 2.1 2.1L15 10"/>'
    ),
    "warning": (
        '<path d="M12 4 3 20h18L12 4Z"/>'
        '<path d="M12 9.5v4.5"/>'
        '<circle cx="12" cy="16.8" r=".8" fill="{c}" stroke="none"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 11v5"/>'
        '<circle cx="12" cy="7.6" r=".8" fill="{c}" stroke="none"/>'
    ),
    "message": (
        '<path d="M20 12a8 8 0 0 1-11.8 7L4 20l1.2-4A8 8 0 1 1 20 12Z"/>'
        '<path d="M8.5 11h7M8.5 14h4.5"/>'
    ),
    "arrow-down": '<path d="M12 4v16"/><path d="m6 14 6 6 6-6"/>',
    "arrow-right": '<path d="M4 12h16"/><path d="m14 6 6 6-6 6"/>',
    "arrow-up": '<path d="M12 20V4"/><path d="m6 10 6-6 6 6"/>',
    "spark": (
        '<path d="M12 3c.8 5.1 3.9 8.2 9 9-5.1.8-8.2 3.9-9 9-.8-5.1-3.9-8.2-9-9 5.1-.8 8.2-3.9 9-9Z"/>'
    ),
    "leaf": (
        '<path d="M19.5 4.5C11 4.5 5 8.5 5 15.2c0 2.4 1.4 4.3 3.6 4.3 6.8 0 10.9-6 10.9-15Z"/>'
        '<path d="M4 20c2.8-4.5 6.2-7.4 11-9.5"/>'
    ),
    "feather": (
        '<path d="M19.5 4.5c-7.8.2-13 4.2-13 10.2 0 1.5.4 2.7 1.2 3.6 6.2-.2 11.6-4.8 11.8-13.8Z"/>'
        '<path d="M5 20 15 10M9 16h5"/>'
    ),
    "star": (
        '<path d="m12 3 2.8 5.8 6.3.9-4.5 4.4 1 6.3L12 17.4l-5.6 3 1-6.3L2.9 9.7l6.3-.9L12 3Z"/>'
    ),
    "moon": '<path d="M19.5 14.2A8.2 8.2 0 0 1 9.8 4.5 8.5 8.5 0 1 0 19.5 14.2Z"/>',
    "sun": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2.5M12 19.5V22M4.93 4.93l1.77 1.77M17.3 17.3l1.77 1.77M2 12h2.5M19.5 12H22M4.93 19.07l1.77-1.77M17.3 6.7l1.77-1.77"/>'
    ),
    "quote": (
        '<path d="M9.5 6C6.5 7.4 5 9.8 5 13.3V18h5v-5H7.6c.1-1.8.8-3 2.8-4L9.5 6Z"/>'
        '<path d="M19 6c-3 1.4-4.5 3.8-4.5 7.3V18h5v-5h-2.4c.1-1.8.8-3 2.8-4L19 6Z"/>'
    ),
    "heart": (
        '<path d="M20.8 4.7a5.5 5.5 0 0 0-7.8 0L12 5.8l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.7-7.4 1.1-1.1a5.5 5.5 0 0 0 0-7.8Z"/>'
    ),
}


def svg_source(name: str, color: str, stroke_width: float | None = None) -> str:
    if name not in ICON_PATHS:
        raise KeyError(f"Неизвестная иконка: {name}")
    width = stroke_width if stroke_width is not None else 1.8
    body = ICON_PATHS[name].replace("{c}", color)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'width="24" height="24" fill="none" stroke="{color}" '
        f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )


@lru_cache(maxsize=256)
def _renderer(name: str, color: str, stroke_width: float | None = None) -> QSvgRenderer:
    renderer = QSvgRenderer(QByteArray(svg_source(name, color, stroke_width).encode("utf-8")))
    if not renderer.isValid():
        raise ValueError(f"Не удалось собрать SVG для иконки {name!r}")
    return renderer


def draw_icon(
    painter: QPainter,
    name: str,
    rect: QRectF,
    color: str,
    *,
    stroke_width: float | None = None,
) -> None:
    _renderer(name, color, stroke_width).render(painter, rect)


def icon_pixmap(
    name: str,
    color: str,
    size: int = 18,
    *,
    stroke_width: float | None = None,
    device_pixel_ratio: float = 2.0,
) -> QPixmap:
    physical = max(1, round(size * device_pixel_ratio))
    pixmap = QPixmap(physical, physical)
    pixmap.fill(Qt.transparent)
    pixmap.setDevicePixelRatio(device_pixel_ratio)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    draw_icon(painter, name, QRectF(0, 0, size, size), color, stroke_width=stroke_width)
    painter.end()
    return pixmap


def svg_icon(
    name: str,
    color: str,
    size: int = 18,
    *,
    stroke_width: float | None = None,
) -> QIcon:
    icon = QIcon()
    icon.addPixmap(icon_pixmap(name, color, size, stroke_width=stroke_width, device_pixel_ratio=2.0))
    return icon


def app_icon() -> QIcon:
    """Векторная иконка приложения для заголовка окна и панели задач."""
    icon = QIcon()
    for size in (24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        inset = size * 0.04
        radius = size * 0.24
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#1B2A24"))
        painter.drawRoundedRect(QRectF(inset, inset, size - 2 * inset, size - 2 * inset), radius, radius)
        pen = QPen(QColor(226, 191, 118, 60), max(1.0, size * 0.012))
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(
            QRectF(inset * 2.2, inset * 2.2, size - 4.4 * inset, size - 4.4 * inset),
            radius * 0.8,
            radius * 0.8,
        )
        glyph_size = size * 0.60
        glyph_rect = QRectF(
            (size - glyph_size) / 2, (size - glyph_size) / 2, glyph_size, glyph_size
        )
        draw_icon(painter, "branch", glyph_rect, "#E2BF76", stroke_width=1.7)
        painter.end()
        icon.addPixmap(pixmap)
    return icon

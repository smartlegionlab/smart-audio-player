# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen,
    QPixmap, QPolygonF
)

from .meta import __app_name__
from .theme import ModernDarkTheme

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ICON = PACKAGE_ROOT.parent / "data" / "icons" / "icon.png"

GLYPH_SIZES = (12, 14, 16, 18, 20, 22, 24, 28, 32, 40, 48, 64)
APP_ICON_SIZES = (16, 22, 24, 32, 48, 64, 96, 128, 256)
BADGE_SIZES = (16, 22, 24, 32, 48, 64)
CANVAS = 24.0

STATE_COLORS = {
    "playing": ModernDarkTheme.ACCENT_GREEN,
    "paused": ModernDarkTheme.ACCENT_YELLOW,
    "stopped": ModernDarkTheme.TEXT_MUTED,
    "error": ModernDarkTheme.ERROR_COLOR,
}

_glyph_cache: dict = {}
_app_icon_cache: Optional[QIcon] = None
_state_icon_cache: dict = {}


def _font(size: int, bold: bool = True) -> QFont:
    font = QFont("DejaVu Sans")
    font.setBold(bold)
    font.setPixelSize(max(4, size))
    return font


def _triangle(points) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in points])


def _draw_glyph(painter: QPainter, name: str, color: str):
    accent = QColor(color)
    pen = QPen(accent)
    pen.setWidthF(2.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(accent)

    if name == "play":
        painter.drawPolygon(_triangle([(8.0, 5.0), (19.0, 12.0), (8.0, 19.0)]))
    elif name == "pause":
        painter.drawRoundedRect(QRectF(7.0, 5.0, 3.6, 14.0), 1.2, 1.2)
        painter.drawRoundedRect(QRectF(13.4, 5.0, 3.6, 14.0), 1.2, 1.2)
    elif name == "stop":
        painter.drawRoundedRect(QRectF(6.5, 6.5, 11.0, 11.0), 2.0, 2.0)
    elif name == "next":
        painter.drawPolygon(_triangle([(6.0, 5.0), (16.0, 12.0), (6.0, 19.0)]))
        painter.drawRoundedRect(QRectF(16.6, 5.0, 2.6, 14.0), 1.0, 1.0)
    elif name == "previous":
        painter.drawPolygon(_triangle([(18.0, 5.0), (8.0, 12.0), (18.0, 19.0)]))
        painter.drawRoundedRect(QRectF(4.8, 5.0, 2.6, 14.0), 1.0, 1.0)
    elif name == "shuffle":
        path = QPainterPath(QPointF(3.0, 7.5))
        path.lineTo(8.5, 7.5)
        path.lineTo(15.0, 16.5)
        path.lineTo(18.0, 16.5)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        path = QPainterPath(QPointF(3.0, 16.5))
        path.lineTo(8.5, 16.5)
        path.lineTo(15.0, 7.5)
        path.lineTo(18.0, 7.5)
        painter.drawPath(path)
        painter.setBrush(accent)
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(_triangle([(17.0, 5.0), (21.0, 7.5), (17.0, 10.0)]))
        painter.drawPolygon(_triangle([(17.0, 14.0), (21.0, 16.5), (17.0, 19.0)]))
    elif name in ("repeat", "repeat_one"):
        painter.setBrush(Qt.NoBrush)
        painter.drawArc(QRectF(5.0, 5.0, 14.0, 14.0), 60 * 16, 300 * 16)
        painter.setPen(Qt.NoPen)
        painter.setBrush(accent)
        painter.drawPolygon(_triangle([(16.6, 10.6), (21.0, 10.6), (18.8, 14.2)]))
        if name == "repeat_one":
            painter.setPen(accent)
            font = _font(9)
            painter.setFont(font)
            painter.drawText(QRectF(0.0, 6.0, 24.0, 12.0), Qt.AlignCenter, "1")
    elif name in ("volume", "mute", "volume_low"):
        painter.setBrush(accent)
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(_triangle([
            (3.0, 9.0), (6.4, 9.0), (10.6, 5.0), (10.6, 19.0), (6.4, 15.0), (3.0, 15.0)
        ]))
        if name == "mute":
            pen = QPen(accent)
            pen.setWidthF(2.0)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawLine(QPointF(13.6, 9.4), QPointF(19.4, 14.6))
            painter.drawLine(QPointF(19.4, 9.4), QPointF(13.6, 14.6))
        elif name == "volume_low":
            pen = QPen(accent)
            pen.setWidthF(1.8)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(QRectF(9.0, 8.0, 7.0, 8.0), -60 * 16, 120 * 16)
        else:
            pen = QPen(accent)
            pen.setWidthF(1.8)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(QRectF(9.0, 8.0, 7.0, 8.0), -60 * 16, 120 * 16)
            painter.drawArc(QRectF(9.0, 5.5, 12.0, 13.0), -55 * 16, 110 * 16)
    elif name == "music":
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(4.0, 14.5, 5.2, 4.6))
        painter.drawEllipse(QRectF(14.8, 12.0, 5.2, 4.6))
        pen = QPen(accent)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(QPointF(9.2, 16.8), QPointF(9.2, 6.5))
        painter.drawLine(QPointF(20.0, 14.3), QPointF(20.0, 4.0))
        painter.drawLine(QPointF(9.2, 6.5), QPointF(20.0, 4.0))
    elif name == "folder":
        path = QPainterPath(QPointF(3.2, 6.0))
        path.lineTo(9.2, 6.0)
        path.lineTo(11.2, 8.2)
        path.lineTo(20.8, 8.2)
        path.lineTo(20.8, 18.0)
        path.lineTo(3.2, 18.0)
        path.closeSubpath()
        painter.setBrush(Qt.NoBrush)
        pen = QPen(accent)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(path)
    elif name == "note_add":
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(3.0, 14.5, 5.0, 4.4))
        pen = QPen(accent)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(8.0, 16.6), QPointF(8.0, 6.0))
        painter.drawLine(QPointF(8.0, 6.0), QPointF(14.0, 4.5))
        painter.drawLine(QPointF(16.6, 11.0), QPointF(16.6, 19.0))
        painter.drawLine(QPointF(12.6, 15.0), QPointF(20.6, 15.0))
    elif name == "plus":
        pen = QPen(accent)
        pen.setWidthF(2.0)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(QPointF(12.0, 5.5), QPointF(12.0, 18.5))
        painter.drawLine(QPointF(5.5, 12.0), QPointF(18.5, 12.0))
    elif name == "edit":
        pen = QPen(accent)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPolygon(_triangle([
            (5.0, 17.5), (6.2, 13.4), (14.4, 5.2), (17.8, 8.6), (9.6, 16.8)
        ]))
        painter.drawLine(QPointF(13.0, 6.6), QPointF(16.4, 10.0))
        painter.drawLine(QPointF(5.0, 17.5), QPointF(9.6, 16.8))
    elif name == "trash":
        pen = QPen(accent)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(QPointF(4.4, 6.6), QPointF(19.6, 6.6))
        painter.drawLine(QPointF(9.4, 4.4), QPointF(14.6, 4.4))
        painter.drawRoundedRect(QRectF(6.2, 6.6, 11.6, 13.0), 1.4, 1.4)
        painter.drawLine(QPointF(10.2, 9.6), QPointF(10.2, 16.6))
        painter.drawLine(QPointF(13.8, 9.6), QPointF(13.8, 16.6))


def glyph(name: str, color: str = ModernDarkTheme.TEXT_SECONDARY, size: int = 24) -> QIcon:
    key = (name, color, size)
    cached = _glyph_cache.get(key)
    if cached is not None:
        return cached
    ratio = _device_ratio()
    icon = QIcon()
    for dimension in GLYPH_SIZES:
        if dimension > size * 2:
            continue
        icon.addPixmap(_render_glyph(name, dimension, color, ratio))
    _glyph_cache[key] = icon
    return icon


def _render_glyph(name: str, size: int, color: str, ratio: float = 1.0) -> QPixmap:
    physical = max(1, int(round(size * ratio)))
    pixmap = QPixmap(physical, physical)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.scale(physical / CANVAS, physical / CANVAS)
    _draw_glyph(painter, name, color)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def _device_ratio() -> float:
    try:
        from PyQt5.QtWidgets import QApplication

        application = QApplication.instance()
        if application is None:
            return 1.0
        screen = application.primaryScreen()
        return float(screen.devicePixelRatio() or 1.0) if screen is not None else 1.0
    except (ImportError, RuntimeError, AttributeError):
        return 1.0


def _render_app(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)

    rect = QRectF(0.0, 0.0, float(size), float(size))
    radius = size * 0.23
    gradient = QLinearGradient(0.0, 0.0, float(size), float(size))
    gradient.setColorAt(0.0, QColor(ModernDarkTheme.PRIMARY_HOVER))
    gradient.setColorAt(1.0, QColor(ModernDarkTheme.PRIMARY_PRESSED))
    painter.setPen(Qt.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(rect, radius, radius)

    painter.setBrush(QColor("#ffffff"))
    painter.setPen(Qt.NoPen)
    center_x = size * 0.53
    center_y = size * 0.5
    height = size * 0.42
    width = height * 0.86
    painter.drawPolygon(_triangle([
        (center_x - width * 0.42, center_y - height * 0.5),
        (center_x + width * 0.58, center_y),
        (center_x - width * 0.42, center_y + height * 0.5),
    ]))

    bar_color = QColor("#ffffff")
    bar_color.setAlpha(120)
    painter.setBrush(bar_color)
    bar_width = max(1.0, size * 0.055)
    gap = bar_width * 1.5
    heights = (0.16, 0.24, 0.16)
    bottom = size * 0.80
    left = size * 0.20
    for index, ratio in enumerate(heights):
        bar_height = size * ratio
        painter.drawRoundedRect(
            QRectF(left + index * (bar_width + gap), bottom - bar_height,
                   bar_width, bar_height),
            bar_width / 2.0, bar_width / 2.0
        )

    painter.end()
    return pixmap


def app_icon() -> QIcon:
    global _app_icon_cache
    if _app_icon_cache is not None:
        return _app_icon_cache
    icon = QIcon()
    if PROJECT_ICON.exists():
        icon = QIcon(str(PROJECT_ICON))
        if icon.isNull():
            icon = QIcon()
    if icon.isNull():
        for size in APP_ICON_SIZES:
            icon.addPixmap(_render_app(size))
    _app_icon_cache = icon
    return icon


def state_icon(state: str = "stopped") -> QIcon:
    state = state if state in STATE_COLORS else "stopped"
    cached = _state_icon_cache.get(state)
    if cached is not None:
        return cached
    color = STATE_COLORS[state]
    icon = QIcon()
    for size in BADGE_SIZES:
        pixmap = _render_app(size)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        diameter = max(5.0, size * 0.34)
        ring = diameter * 0.28
        center = QPointF(size - diameter * 0.62, size - diameter * 0.62)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(ModernDarkTheme.DARK_BG))
        painter.drawEllipse(center, diameter / 2.0 + ring, diameter / 2.0 + ring)
        painter.setBrush(QColor(color))
        painter.drawEllipse(center, diameter / 2.0, diameter / 2.0)
        painter.end()
        icon.addPixmap(pixmap)
    _state_icon_cache[state] = icon
    return icon


def cover_placeholder(size: int = 220) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    rect = QRectF(0.0, 0.0, float(size), float(size))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(ModernDarkTheme.COVER_BG))
    painter.drawRoundedRect(rect, size * 0.04, size * 0.04)
    painter.setPen(QPen(QColor(ModernDarkTheme.BORDER_COLOR)))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), size * 0.04, size * 0.04)
    painter.translate(size / 2.0 - size * 0.28, size / 2.0 - size * 0.28)
    painter.scale(size * 0.56 / CANVAS, size * 0.56 / CANVAS)
    _draw_glyph(painter, "music", ModernDarkTheme.BORDER_STRONG)
    painter.end()
    return pixmap


def tray_tooltip(text: str) -> str:
    body = (text or "").strip()
    return f"{__app_name__}\n{body}" if body else __app_name__


def write_icon_file(path, size: int = 256) -> bool:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        return bool(_render_app(size).save(str(path), "PNG"))
    except (OSError, RuntimeError):
        return False

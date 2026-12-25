# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import Optional

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QImage, QImageReader, QPixmap
from PyQt5.QtWidgets import QApplication

MAX_SOURCE_PIXELS = 1600
TARGET_SIZE = 512


def target_size() -> QSize:
    ratio = 1.0
    application = QApplication.instance()
    if application is not None:
        screen = application.primaryScreen()
        if screen is not None:
            ratio = float(screen.devicePixelRatio() or 1.0)
    side = int(TARGET_SIZE * ratio)
    return QSize(side, side)


def decode_cover_image(data: bytes, target: Optional[QSize] = None) -> Optional[QImage]:
    if not data:
        return None
    limit = target or target_size()
    try:
        buffer = QImage.fromData(data)
    except (TypeError, ValueError, MemoryError):
        return None
    if buffer.isNull():
        return None
    if buffer.width() > MAX_SOURCE_PIXELS or buffer.height() > MAX_SOURCE_PIXELS:
        buffer = buffer.scaled(
            MAX_SOURCE_PIXELS, MAX_SOURCE_PIXELS,
            Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
    if buffer.width() > limit.width() or buffer.height() > limit.height():
        buffer = buffer.scaled(
            limit, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
    if buffer.isNull():
        return None
    return buffer


def to_pixmap(image: Optional[QImage]) -> Optional[QPixmap]:
    if image is None or image.isNull():
        return None
    return QPixmap.fromImage(image)


def decode_cover(data: bytes, target: Optional[QSize] = None) -> Optional[QPixmap]:
    return to_pixmap(decode_cover_image(data, target))


def read_embedded_cover(path, target: Optional[QSize] = None) -> Optional[QPixmap]:
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        return None
    limit = target or target_size()
    if image.width() > limit.width() or image.height() > limit.height():
        image = image.scaled(limit, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return to_pixmap(image)

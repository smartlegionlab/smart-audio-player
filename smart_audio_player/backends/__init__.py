# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from .null import UNAVAILABLE, NullBackend

BACKEND_NAME = "Unavailable"
BACKEND_AVAILABLE = False
Backend = NullBackend
_IMPORT_ERROR = ""

try:
    from . import gst as _gst

    if _gst.is_available():
        Backend = _gst.GstBackend
        BACKEND_NAME = "GStreamer"
        BACKEND_AVAILABLE = True
    else:
        _IMPORT_ERROR = _gst.availability_message()
except Exception as error:
    _IMPORT_ERROR = str(error)


def create_backend():
    try:
        return Backend()
    except Exception as error:
        return NullBackend(str(error))


def backend_error() -> str:
    return _IMPORT_ERROR or UNAVAILABLE


__all__ = [
    "BACKEND_AVAILABLE",
    "BACKEND_NAME",
    "Backend",
    "NullBackend",
    "backend_error",
    "create_backend",
]

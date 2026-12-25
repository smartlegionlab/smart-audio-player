# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import inspect
import os
import sys
import tempfile
import traceback
import wave
from pathlib import Path

try:
    import pytest
except ImportError:
    pytest = None

if pytest is not None:
    def _write_wave(path: Path, seconds: float = 1.0, rate: int = 8000):
        frames = int(rate * seconds)
        with wave.open(str(path), "w") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(rate)
            handle.writeframes(b"\x00\x00" * frames)

    @pytest.fixture
    def audio_dir(tmp_path):
        folder = tmp_path / "music"
        folder.mkdir()
        _write_wave(folder / "first.wav", 1.0)
        _write_wave(folder / "second.wav", 2.0)
        nested = folder / "album"
        nested.mkdir()
        _write_wave(nested / "third.wav", 3.0)
        (folder / "notes.txt").write_text("not audio", encoding="utf-8")
        (folder / ".hidden.wav").write_bytes(b"")
        return folder

    @pytest.fixture
    def config_dirs(tmp_path, monkeypatch):
        config = tmp_path / "config"
        cache = tmp_path / "cache"
        monkeypatch.setenv("SMART_AUDIO_PLAYER_CONFIG_DIR", str(config))
        monkeypatch.setenv("SMART_AUDIO_PLAYER_CACHE_DIR", str(cache))
        return config, cache

    @pytest.fixture(scope="session")
    def qt_app():
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication

        application = QApplication.instance() or QApplication([])
        yield application


def build_audio_dir(base: Path) -> Path:
    folder = base / "music"
    folder.mkdir(parents=True, exist_ok=True)
    for name, seconds in (("first.wav", 1.0), ("second.wav", 2.0)):
        frames = int(8000 * seconds)
        with wave.open(str(folder / name), "w") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(8000)
            handle.writeframes(b"\x00\x00" * frames)
    nested = folder / "album"
    nested.mkdir(exist_ok=True)
    frames = int(8000 * 3.0)
    with wave.open(str(nested / "third.wav"), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\x00\x00" * frames)
    (folder / "notes.txt").write_text("not audio", encoding="utf-8")
    (folder / ".hidden.wav").write_bytes(b"")
    return folder


class TempPath:
    def __init__(self, base: Path):
        self.base = base

    def __truediv__(self, name: str) -> Path:
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def __fspath__(self):
        return str(self.base)


def resolve_fixture(name: str, cache: dict):
    if name in cache:
        return cache[name]
    import tempfile
    if name == "qt_app":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication
        application = QApplication.instance() or QApplication([])
        cache[name] = application
        return application
    if name == "tmp_path":
        directory = Path(tempfile.mkdtemp(prefix="smart-audio-player-"))
        cache[name] = directory
        return directory
    if name == "tmp_path_factory":
        cache[name] = None
        return None
    if name == "audio_dir":
        value = build_audio_dir(resolve_fixture("tmp_path", cache))
        cache[name] = value
        return value
    if name == "config_dirs":
        base = resolve_fixture("tmp_path", cache)
        config = base / "config"
        cache_ = base / "cache"
        os.environ["SMART_AUDIO_PLAYER_CONFIG_DIR"] = str(config)
        os.environ["SMART_AUDIO_PLAYER_CACHE_DIR"] = str(cache_)
        cache[name] = (config, cache_)
        cache[name] = (config, cache_)
        return cache[name]
    if name == "monkeypatch":
        cache[name] = _MonkeyPatch()
        return cache[name]
    if name in ("window", "main_window"):
        resolve_fixture("config_dirs", cache)
        from smart_audio_player.main_window import MainWindow
        main = MainWindow()
        cache[name] = main
        return main
    raise LookupError(name)


class _MonkeyPatch:
    def __init__(self):
        self._undo = []

    def setattr(self, target, name, value=None, raising=True):
        if isinstance(target, str):
            module_path, _, attribute = target.rpartition(".")
            import importlib
            module = importlib.import_module(module_path)
            target, name, value = module, attribute, name
        self._undo.append((target, name, getattr(target, name, None)))
        setattr(target, name, value)

    def setenv(self, name, value):
        key = str(value)
        self._undo.append((os.environ, name, os.environ.get(name)))
        os.environ[name] = key

    def undo(self):
        for target, name, value in reversed(self._undo):
            if value is None:
                try:
                    delattr(target, name) if not isinstance(target, dict) else os.environ.pop(name, None)
                except (AttributeError, KeyError):
                    pass
            else:
                setattr(target, name, value)
        self._undo.clear()


def resolve_arguments(function, cache: dict):
    values = {}
    for name, parameter in inspect.signature(function).parameters.items():
        if parameter.default is not inspect.Parameter.empty:
            continue
        values[name] = resolve_fixture(name, cache)
    return values


if __name__ == "__main__":
    import inspect
    import sys
    import traceback

    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    if "--verbose" in sys.argv:
        import logging
        logging.basicConfig(level=logging.DEBUG)
    passed = 0
    failures = []
    for path in sorted((root / "tests").glob("test_*.py")):
        module_name = f"tests.{path.stem}"
        try:
            module = __import__(module_name, fromlist=["*"])
        except Exception as error:
            failures.append((module_name, "import", error, ""))
            continue
        cache = {}
        scratch = Path(tempfile.mkdtemp(prefix="smart-audio-player-"))
        for variable in ("SMART_AUDIO_PLAYER_CONFIG_DIR",
                         "SMART_AUDIO_PLAYER_CACHE_DIR"):
            os.environ[variable] = str(scratch / variable.lower())
        resolve_fixture("qt_app", cache)
        for name, function in inspect.getmembers(module, inspect.isfunction):
            if not name.startswith("test_") or function.__module__ != module.__name__:
                continue
            monkeypatch = None
            cache.pop("tmp_path", None)
            cache.pop("config_dirs", None)
            cache.pop("window", None)
            cache.pop("main_window", None)
            try:
                arguments = resolve_arguments(function, cache)
                monkeypatch = arguments.get("monkeypatch")
                function(**arguments)
                passed += 1
            except Exception as error:
                failures.append((module_name, name, error,
                                 traceback.format_exc().splitlines()[-4:]))
            finally:
                if monkeypatch is not None:
                    monkeypatch.undo()
                for variable in ("SMART_AUDIO_PLAYER_CONFIG_DIR",
                                 "SMART_AUDIO_PLAYER_CACHE_DIR"):
                    os.environ.pop(variable, None)

                window = cache.get("window")
                if window is not None and name.startswith("test_"):
                    window.deleteLater()
    for module_name, name, error, info in failures:
        print(f"FAIL {module_name}::{name}: {error}")
        for line in info:
            print(f"     {line}")
    print(f"\npassed={passed} failed={len(failures)}")
    sys.exit(0 if not failures else 1)

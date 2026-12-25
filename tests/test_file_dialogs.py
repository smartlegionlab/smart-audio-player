# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path

from PyQt5.QtWidgets import QFileDialog

from smart_audio_player.ui.dialogs import file_dialogs


def test_prepare_disables_native_dialog(qt_app, tmp_path):
    dialog = QFileDialog(None)
    prepared = file_dialogs._prepare(dialog, str(tmp_path))
    assert prepared.testOption(QFileDialog.DontUseNativeDialog)


def test_prepare_uses_existing_directory(qt_app, tmp_path):
    dialog = QFileDialog(None)
    prepared = file_dialogs._prepare(dialog, str(tmp_path))
    assert Path(prepared.directory().absolutePath()) == tmp_path


def test_prepare_uses_parent_for_file(qt_app, tmp_path):
    target = tmp_path / "song.mp3"
    target.write_bytes(b"x")
    dialog = QFileDialog(None)
    prepared = file_dialogs._prepare(dialog, str(target))
    assert Path(prepared.directory().absolutePath()) == tmp_path


def test_prepare_without_start(qt_app):
    dialog = QFileDialog(None)
    prepared = file_dialogs._prepare(dialog, None)
    assert prepared.testOption(QFileDialog.DontUseNativeDialog)


def test_ask_directory_cancelled(qt_app, monkeypatch):
    monkeypatch.setattr(QFileDialog, "exec_", lambda self: 0)
    assert file_dialogs.ask_directory(None, "Pick") == ""


def test_ask_directory_returns_selection(qt_app, tmp_path, monkeypatch):
    monkeypatch.setattr(QFileDialog, "exec_", lambda self: QFileDialog.Accepted)
    monkeypatch.setattr(QFileDialog, "selectedFiles",
                        lambda self: [str(tmp_path)])
    assert file_dialogs.ask_directory(None, "Pick") == str(tmp_path)


def test_ask_open_files_returns_list(qt_app, tmp_path, monkeypatch):
    monkeypatch.setattr(QFileDialog, "exec_", lambda self: QFileDialog.Accepted)
    monkeypatch.setattr(QFileDialog, "selectedFiles",
                        lambda self: [str(tmp_path / "a.mp3"), str(tmp_path / "b.mp3")])
    assert file_dialogs.ask_open_files(None, "Pick", str(tmp_path),
                                       "Audio (*.mp3)") == [
        str(tmp_path / "a.mp3"), str(tmp_path / "b.mp3")]


def test_ask_open_file_cancelled(qt_app, monkeypatch):
    monkeypatch.setattr(QFileDialog, "exec_", lambda self: 0)
    assert file_dialogs.ask_open_file(None, "Pick") == ""


def test_ask_save_file_cancelled(qt_app, tmp_path, monkeypatch):
    monkeypatch.setattr(QFileDialog, "exec_", lambda self: 0)
    assert file_dialogs.ask_save_file(None, "Save", str(tmp_path / "x.m3u8")) == ""


def test_ask_save_file_preselects_name(qt_app, tmp_path, monkeypatch):
    captured = {}

    def fake_exec(self):
        captured["dir"] = self.directory().absolutePath()
        return 0

    monkeypatch.setattr(QFileDialog, "exec_", fake_exec)
    file_dialogs.ask_save_file(None, "Save", str(tmp_path / "list.m3u8"),
                               "M3U8 (*.m3u8)")
    assert Path(captured["dir"]) == tmp_path

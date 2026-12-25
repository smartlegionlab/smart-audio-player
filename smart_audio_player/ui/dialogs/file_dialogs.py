# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path
from typing import List, Optional, Tuple

from PyQt5.QtWidgets import QFileDialog, QWidget

NON_NATIVE_OPTION = QFileDialog.DontUseNativeDialog


def _prepare(dialog: QFileDialog, start: Optional[str]) -> QFileDialog:
    dialog.setOption(NON_NATIVE_OPTION, True)
    if start:
        candidate = Path(start).expanduser()
        if candidate.is_dir():
            dialog.setDirectory(str(candidate))
        elif candidate.parent.is_dir():
            dialog.setDirectory(str(candidate.parent))
    return dialog


def ask_directory(parent: QWidget, caption: str, start: Optional[str] = None,
                  initial_name: str = "") -> str:
    dialog = _prepare(QFileDialog(parent, caption), start)
    dialog.setFileMode(QFileDialog.Directory)
    dialog.setOption(QFileDialog.ShowDirsOnly, True)
    dialog.setAcceptMode(QFileDialog.AcceptOpen)
    if initial_name:
        dialog.selectFile(initial_name)
    dialog.resize(900, 600)
    if dialog.exec_() != QFileDialog.Accepted:
        return ""
    selected = dialog.selectedFiles()
    return selected[0] if selected else ""


def ask_open_files(parent: QWidget, caption: str, start: Optional[str] = None,
                   filters: str = "") -> List[str]:
    dialog = _prepare(QFileDialog(parent, caption), start)
    dialog.setFileMode(QFileDialog.ExistingFiles)
    dialog.setAcceptMode(QFileDialog.AcceptOpen)
    if filters:
        dialog.setNameFilters([item.strip() for item in filters.split(";;") if item.strip()])
    dialog.resize(980, 640)
    if dialog.exec_() != QFileDialog.Accepted:
        return []
    return list(dialog.selectedFiles())


def ask_open_file(parent: QWidget, caption: str, start: Optional[str] = None,
                  filters: str = "") -> str:
    dialog = _prepare(QFileDialog(parent, caption), start)
    dialog.setFileMode(QFileDialog.ExistingFile)
    dialog.setAcceptMode(QFileDialog.AcceptOpen)
    if filters:
        dialog.setNameFilters([item.strip() for item in filters.split(";;") if item.strip()])
    dialog.resize(980, 640)
    if dialog.exec_() != QFileDialog.Accepted:
        return ""
    selected = dialog.selectedFiles()
    return selected[0] if selected else ""


def ask_save_file(parent: QWidget, caption: str, suggested: Optional[str] = None,
                  filters: str = "") -> str:
    suggestion = Path(suggested).expanduser() if suggested else None
    dialog = _prepare(QFileDialog(parent, caption),
                      str(suggestion.parent) if suggestion else None)
    dialog.setFileMode(QFileDialog.AnyFile)
    dialog.setAcceptMode(QFileDialog.AcceptSave)
    dialog.setOption(QFileDialog.DontConfirmOverwrite, False)
    if filters:
        dialog.setNameFilters([item.strip() for item in filters.split(";;") if item.strip()])
    if suggestion is not None:
        dialog.selectFile(suggestion.name)
    dialog.resize(980, 640)
    if dialog.exec_() != QFileDialog.Accepted:
        return ""
    selected = dialog.selectedFiles()
    return selected[0] if selected else ""

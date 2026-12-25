# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import sys
import time

from PyQt5.QtCore import QLockFile, Qt
from PyQt5.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from . import diagnostics
from .backends import BACKEND_AVAILABLE
from .icons import app_icon, state_icon
from .main_window import MainWindow
from .meta import __app_name__, __package_name__
from .paths import cache_dir
from .theme import ModernDarkTheme


def create_application(argv=None) -> QApplication:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    application = QApplication.instance()
    if application is not None:
        return application
    application = QApplication(argv if argv is not None else sys.argv)
    application.setApplicationName(__app_name__)
    application.setApplicationDisplayName(__app_name__)
    application.setOrganizationName(__package_name__)
    application.setDesktopFileName(__package_name__)
    application.setQuitOnLastWindowClosed(False)
    ModernDarkTheme.apply(application)
    application.setWindowIcon(app_icon())
    return application


def _notify_running(application: QApplication) -> bool:
    if not QSystemTrayIcon.isSystemTrayAvailable() or not QSystemTrayIcon.supportsMessages():
        return False
    tray = QSystemTrayIcon(state_icon("stopped"))
    tray.setToolTip(__app_name__)
    tray.show()
    tray.showMessage(
        __app_name__,
        "Already running. Use the tray icon to open the window.",
        QSystemTrayIcon.Information,
        4000,
    )
    application.processEvents()
    deadline = time.monotonic() + 4.0
    while time.monotonic() < deadline:
        application.processEvents()
        time.sleep(0.05)
    tray.hide()
    tray.deleteLater()
    application.processEvents()
    return True


def run(application: QApplication, argv) -> int:
    start_hidden = "--minimized" in argv or "--hidden" in argv
    diagnose = "--diagnose" in argv or diagnostics.is_enabled()

    lock_path = cache_dir() / "smart-audio-player.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(lock_path))
    lock.setStaleLockTime(30000)
    if not lock.tryLock(100):
        if not _notify_running(application):
            QMessageBox.warning(
                None,
                __app_name__,
                f"{__app_name__} is already running.\n"
                "Use the tray icon to open the window.",
            )
        return 0
    application.lock_file = lock

    window = MainWindow(start_hidden=start_hidden)
    application.aboutToQuit.connect(window.shutdown)
    if diagnose:
        diagnostics.install_faulthandler()
        window.start_watchdog()
        window.status_message.setText(
            f"Diagnostics enabled, log: {diagnostics.log_path()}"
        )

    if QSystemTrayIcon.isSystemTrayAvailable():
        window.tray.show()
    window.show_initial()

    if not BACKEND_AVAILABLE:
        window.status_message.setText(
            "Audio backend is unavailable. Install PyGObject and GStreamer plugins."
        )

    return application.exec_()


def main(argv=None) -> int:
    arguments = list(argv if argv is not None else sys.argv)
    application = create_application(arguments)
    return run(application, arguments[1:])

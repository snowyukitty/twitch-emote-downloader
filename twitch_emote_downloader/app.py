"""Application entry point."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .config import load_settings
from .main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Twitch Emote Downloader")
    # Keep running when the window is closed (we live in the system tray).
    app.setQuitOnLastWindowClosed(False)

    settings = load_settings()
    window = MainWindow(settings)
    if settings.start_minimized and settings.close_to_tray:
        window.hide()
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

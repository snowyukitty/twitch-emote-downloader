"""Background download worker (QThread) so the UI never freezes.

All signals are delivered to the GUI thread via Qt's queued connections. The
worker iterates streamers sequentially but downloads each streamer's images in
parallel (see EmoteDownloader). Cancellation is cooperative via an Event.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from .config import Settings
from .downloader import EmoteDownloader, StreamerSummary


class DownloadWorker(QThread):
    log = Signal(str)
    streamer_started = Signal(str)            # login
    streamer_progress = Signal(str, int, int)  # login, done, total
    streamer_finished = Signal(object)         # StreamerSummary
    all_finished = Signal(list)                # list[StreamerSummary]

    def __init__(self, settings: Settings, logins: list[str], parent=None):
        super().__init__(parent)
        self.settings = settings
        self.logins = logins
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def run(self) -> None:
        downloader = EmoteDownloader(self.settings)
        summaries: list[StreamerSummary] = []
        for login in self.logins:
            if self._cancel.is_set():
                self.log.emit("已停止剩餘下載。")
                break
            self.streamer_started.emit(login)
            summary = downloader.download_streamer(
                login,
                log=self.log.emit,
                progress=lambda d, t, lg=login: self.streamer_progress.emit(lg, d, t),
                is_cancelled=self._cancel.is_set,
            )
            summaries.append(summary)
            self.streamer_finished.emit(summary)
        self.all_finished.emit(summaries)

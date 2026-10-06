"""The PySide6 main window: streamer management + embedded download console +
system-tray behaviour."""
from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .config import Settings, save_settings
from .streamers import StreamerList, url_for
from .workers import DownloadWorker


def resource_path(name: str) -> Path:
    """Locate a bundled resource both from source and from a PyInstaller bundle."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = Path(base) / name
        if p.exists():
            return p
    return Path(__file__).resolve().parents[1] / name


def open_in_explorer(path: Path) -> None:
    try:
        if path.exists():
            os.startfile(str(path))  # type: ignore[attr-defined]  # Windows
    except Exception:
        pass


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.streamers = StreamerList(settings.streamers_path)
        self.worker: DownloadWorker | None = None
        self._really_quit = False
        self._job_total = 0
        self._job_done = 0
        self._tray_hint_shown = False

        self.setWindowTitle("Twitch Emote Downloader")
        self.resize(940, 600)
        self._icon = self._load_icon()
        self.setWindowIcon(self._icon)

        self._build_ui()
        self._build_tray()
        self.refresh_list()
        self._update_buttons()

    # ---------------------------------------------------------------- UI setup
    def _load_icon(self) -> QIcon:
        ico = resource_path("app_icon.ico")
        if ico.exists():
            return QIcon(str(ico))
        return self.style().standardIcon(QStyle.SP_ArrowDown)

    def _build_ui(self) -> None:
        splitter = QSplitter(Qt.Horizontal)

        # ---- left: streamer management
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.addWidget(QLabel("Streamers"))
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QListWidget.ExtendedSelection)
        self.list_widget.itemDoubleClicked.connect(self._open_selected_folder)
        lv.addWidget(self.list_widget, 1)

        add_row = QHBoxLayout()
        self.add_input = QLineEdit()
        self.add_input.setPlaceholderText("貼上 twitch 網址或頻道名，例：nakomoonvt")
        self.add_input.returnPressed.connect(self._add_streamer)
        add_btn = QPushButton("新增")
        add_btn.clicked.connect(self._add_streamer)
        add_row.addWidget(self.add_input, 1)
        add_row.addWidget(add_btn)
        lv.addLayout(add_row)

        self.remove_btn = QPushButton("移除選取")
        self.remove_btn.clicked.connect(self._remove_selected)
        lv.addWidget(self.remove_btn)

        # ---- right: actions + progress + console
        right = QWidget()
        rv = QVBoxLayout(right)

        actions = QHBoxLayout()
        self.dl_selected_btn = QPushButton("下載選取")
        self.dl_selected_btn.clicked.connect(self._download_selected)
        self.dl_all_btn = QPushButton("下載全部（增量）")
        self.dl_all_btn.clicked.connect(self._download_all)
        self.stop_btn = QPushButton("停止")
        self.stop_btn.clicked.connect(self._stop)
        self.open_btn = QPushButton("開啟表情資料夾")
        self.open_btn.clicked.connect(lambda: open_in_explorer(self.settings.emotes_path))
        for b in (self.dl_selected_btn, self.dl_all_btn, self.stop_btn, self.open_btn):
            actions.addWidget(b)
        actions.addStretch(1)
        rv.addLayout(actions)

        self.overall_label = QLabel("待命")
        rv.addWidget(self.overall_label)
        self.overall_bar = QProgressBar()
        rv.addWidget(self.overall_bar)
        self.current_bar = QProgressBar()
        self.current_bar.setFormat("%v / %m")
        rv.addWidget(self.current_bar)

        rv.addWidget(QLabel("後台輸出"))
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(5000)
        rv.addWidget(self.console, 1)

        self.tray_checkbox = QCheckBox("關閉視窗時最小化到系統列（下載於背景持續）")
        self.tray_checkbox.setChecked(self.settings.close_to_tray)
        self.tray_checkbox.toggled.connect(self._toggle_close_to_tray)
        rv.addWidget(self.tray_checkbox)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([280, 660])
        self.setCentralWidget(splitter)

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self._icon, self)
        self.tray.setToolTip("Twitch Emote Downloader")
        menu = QMenu()
        self.act_show = QAction("顯示視窗", self)
        self.act_show.triggered.connect(self._show_window)
        self.act_dl_all = QAction("下載全部（增量）", self)
        self.act_dl_all.triggered.connect(self._download_all)
        self.act_quit = QAction("結束", self)
        self.act_quit.triggered.connect(self._quit_app)
        menu.addAction(self.act_show)
        menu.addAction(self.act_dl_all)
        menu.addSeparator()
        menu.addAction(self.act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    # ---------------------------------------------------------------- helpers
    @property
    def is_downloading(self) -> bool:
        return self.worker is not None and self.worker.isRunning()

    def log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.console.appendPlainText(f"[{ts}] {msg}")

    def refresh_list(self) -> None:
        self.list_widget.clear()
        for login in self.streamers.logins:
            item = QListWidgetItem(login)
            item.setData(Qt.UserRole, login)
            self.list_widget.addItem(item)

    def _selected_logins(self) -> list[str]:
        return [i.data(Qt.UserRole) for i in self.list_widget.selectedItems()]

    def _update_buttons(self) -> None:
        busy = self.is_downloading
        self.dl_selected_btn.setEnabled(not busy)
        self.dl_all_btn.setEnabled(not busy)
        self.remove_btn.setEnabled(not busy)
        self.stop_btn.setEnabled(busy)
        self.act_dl_all.setEnabled(not busy)

    # ---------------------------------------------------------------- actions
    def _add_streamer(self) -> None:
        text = self.add_input.text().strip()
        if not text:
            return
        login = self.streamers.add(text)
        if login:
            self.add_input.clear()
            self.refresh_list()
            self.log(f"已新增 streamer: {login}")
        else:
            QMessageBox.warning(self, "無法新增", "網址/名稱無效，或已存在於名單中。")

    def _remove_selected(self) -> None:
        logins = self._selected_logins()
        if not logins:
            return
        if QMessageBox.question(
            self, "移除確認",
            "確定要從名單移除？\n（已下載的表情檔案不會被刪除）\n\n" + "\n".join(logins),
        ) != QMessageBox.Yes:
            return
        for login in logins:
            self.streamers.remove(login)
        self.refresh_list()
        self.log(f"已移除: {', '.join(logins)}")

    def _open_selected_folder(self, item: QListWidgetItem) -> None:
        login = item.data(Qt.UserRole)
        folder = self.settings.emotes_path / login
        if folder.exists():
            open_in_explorer(folder)
        else:
            self.log(f"{login} 尚未下載任何表情。")

    def _download_selected(self) -> None:
        logins = self._selected_logins()
        if not logins:
            QMessageBox.information(self, "提示", "請先在左側選取至少一個 streamer。")
            return
        self._start_download(logins)

    def _download_all(self) -> None:
        logins = self.streamers.logins
        if not logins:
            QMessageBox.information(self, "提示", "名單是空的，請先新增 streamer。")
            return
        self._start_download(logins)

    def _start_download(self, logins: list[str]) -> None:
        if self.is_downloading:
            return
        self._job_total = len(logins)
        self._job_done = 0
        self.overall_bar.setMaximum(len(logins))
        self.overall_bar.setValue(0)
        self.current_bar.setMaximum(0)
        self.current_bar.setValue(0)
        self.log(f"開始下載 {len(logins)} 個 streamer…")

        self.worker = DownloadWorker(self.settings, logins)
        self.worker.log.connect(self.log)
        self.worker.streamer_started.connect(self._on_streamer_started)
        self.worker.streamer_progress.connect(self._on_streamer_progress)
        self.worker.streamer_finished.connect(self._on_streamer_finished)
        self.worker.all_finished.connect(self._on_all_finished)
        self.worker.start()
        self._update_buttons()

    def _stop(self) -> None:
        if self.is_downloading and self.worker:
            self.worker.cancel()
            self.log("已要求停止，等待目前項目結束…")
            self.stop_btn.setEnabled(False)

    def _on_streamer_started(self, login: str) -> None:
        self.overall_label.setText(
            f"下載中: {login}  （{self._job_done + 1}/{self._job_total}）"
        )
        self.current_bar.setMaximum(0)  # busy until we know the count
        self.current_bar.setValue(0)

    def _on_streamer_progress(self, login: str, done: int, total: int) -> None:
        self.current_bar.setMaximum(max(total, 1) if total else 1)
        self.current_bar.setValue(done)

    def _on_streamer_finished(self, summary) -> None:
        self._job_done += 1
        self.overall_bar.setValue(self._job_done)

    def _on_all_finished(self, summaries: list) -> None:
        ok = [s for s in summaries if not s.error]
        added = sum(s.added for s in ok)
        failed = sum(len(s.failed) for s in ok) + sum(1 for s in summaries if s.error)
        self.overall_label.setText(
            f"完成：處理 {len(summaries)} 個頻道，新增 {added} 個表情"
            + (f"，失敗 {failed}" if failed else "")
        )
        self.current_bar.setMaximum(1)
        self.current_bar.setValue(1)
        self.log("=== 全部完成 ===")
        if self.tray.isVisible() and not self.isActiveWindow():
            self.tray.showMessage(
                "下載完成", self.overall_label.text(), self._icon, 5000
            )
        self.worker = None
        self._update_buttons()

    # ---------------------------------------------------------------- tray/quit
    def _toggle_close_to_tray(self, checked: bool) -> None:
        self.settings.close_to_tray = checked
        save_settings(self.settings)

    def _tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_window()

    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_app(self) -> None:
        if self.is_downloading:
            if QMessageBox.question(
                self, "下載進行中",
                "下載尚未完成，確定要結束程式嗎？\n未完成的下載會被取消。",
            ) != QMessageBox.Yes:
                return
            if self.worker:
                self.worker.cancel()
                self.worker.wait(5000)
        self._really_quit = True
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if self._really_quit:
            event.accept()
            return

        # Auto-minimise tray app: closing the window just hides it; downloads keep
        # running in the background, so no prompt is needed.
        if self.settings.close_to_tray and self.tray.isVisible():
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray.showMessage(
                    "仍在背景執行",
                    "程式已最小化到系統列，下載會持續進行。\n右鍵點圖示可結束。",
                    self._icon,
                    4000,
                )
            return

        # Not a tray app: warn if a download is in progress.
        if self.is_downloading:
            if QMessageBox.question(
                self, "下載進行中",
                "下載尚未完成，確定要關閉嗎？\n未完成的下載會被取消。",
            ) != QMessageBox.Yes:
                event.ignore()
                return
            if self.worker:
                self.worker.cancel()
                self.worker.wait(5000)
        self._really_quit = True
        self.tray.hide()
        event.accept()
        # quitOnLastWindowClosed is disabled (tray app), so quit explicitly.
        QApplication.quit()

# Twitch Emote Downloader

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6-green.svg)](https://wiki.qt.io/Qt_for_Python)
[![Platform: Windows](https://img.shields.io/badge/platform-Windows-lightgrey.svg)](https://www.microsoft.com/windows)
[![License: MIT](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)

A clean, self-contained Windows desktop application built with **PySide6** to manage Twitch streamers and incrementally download their channel emotes (subscription tiers and follower emotes) at maximum resolution (`light/3.0`).

---

## Key Features

- **Zero Credentials Required**: Direct query against Twitch's public web GraphQL endpoint (`gql.twitch.tv`). No developer application registration, OAuth tokens, or login credentials needed. Immune to DOM/CSS breaking changes.
- **Smart Incremental Syncing**: Backed by a local `.manifest.json` keyed by unique emote IDs:
  - Only fetches newly added emotes.
  - Automatically renames existing local files when a streamer renames an emote token.
  - Safely keeps previously downloaded emotes that have been removed upstream.
- **Accurate File Formats**: File extensions (`.gif`, `.png`, `.webp`) are resolved directly from the HTTP `Content-Type` header upon download, guaranteeing exact format accuracy even for follower emotes lacking asset type metadata.
- **Interactive Offline Gallery**: Automatically generates a self-contained `_gallery.html` in each streamer's emote directory with instant client-side search and dark/light background toggling.
- **Clean Background Operation**: Runs smoothly in the Windows system tray with a non-blocking threaded download pool and embedded live console log.
- **Portable & Self-Contained**: Automatically resolves all paths relative to the project base. No dependencies or state leaked outside the application directory.

---

## Quick Start

### 1. Requirements

- Python 3.10+
- Windows 10/11

Install dependencies:

```powershell
pip install -r requirements.txt
```

### 2. Launch GUI

Run directly via Python:

```powershell
python main.py
```

Or run without a console window via PowerShell:

```powershell
./run.ps1
```

---

## Building Standalone Executable

To bundle the application into a single, windowed Windows executable (`TwitchEmoteDownloader.exe`):

```powershell
pip install pyinstaller
./build.ps1
```

The compiled binary will be placed at `dist\TwitchEmoteDownloader.exe`.

> **Note on PyInstaller**: `build.ps1` automatically detects the Python interpreter that has `PySide6` installed to prevent bundling a broken binary missing Qt libraries.

---

## Configuration

Settings are saved in `app_settings.json` in the application base directory:

| Setting | Description | Default |
| :--- | :--- | :--- |
| `streamers_file` | Path to managed streamer list (Markdown) | `twitch_streamers.md` |
| `emotes_dir` | Directory where emotes are saved | `emotes/` |
| `theme` | Image theme variant | `light` |
| `scale` | Emote scale size (3.0 is highest resolution) | `3.0` |
| `concurrency` | Concurrent image download threads per streamer | `8` |
| `close_to_tray` | Minimize to system tray when closing window | `true` |
| `start_minimized` | Launch directly to system tray | `false` |

---

## Output Layout

Downloaded assets are organized into per-streamer subdirectories:

```text
emotes/
  nakomoonvt/
    tsukinakoLurk.gif
    tsukinakoHi.png
    ...
    _gallery.html        # Open in any browser to inspect emotes
    .manifest.json       # Incremental sync tracking state
```

---

## Project Structure

```text
twitch-emote-downloader/
  main.py                     # Application launcher
  twitch_emote_downloader/
    app.py                    # QApplication entry point & tray lifecycle
    config.py                 # Dynamic path resolution & settings IO
    downloader.py             # Incremental sync engine & Content-Type inspector
    gallery.py                # Standalone _gallery.html generator
    main_window.py            # PySide6 main window & system tray UI
    streamers.py              # Parser and manager for twitch_streamers.md
    twitch.py                 # Public GraphQL client
    workers.py                # QThread background worker & progress signals
  tests/
    test_core.py              # Automated unit tests
  build.ps1                   # Standalone PyInstaller build script
  run.ps1                     # Windowed background runner
  requirements.txt            # Python dependencies
  LICENSE                     # MIT License
```

---

## Testing

Run the automated test suite:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

---

## Disclaimer & Legal

- Twitch and the Twitch logo are trademarks of Twitch Interactive, Inc.
- All emotes and channel artwork are the intellectual property of their respective creators and streamers.
- This software is an independent open-source tool intended for personal archiving, study, and viewing purposes. Please respect streamers' content rights and copyright.

---

## 繁體中文說明

**Twitch Emote Downloader** 是一個使用 PySide6 開發的 Windows 桌面應用程式，專為管理 Twitch 實況主清單並自動增量下載頻道表情貼圖（含訂閱與追隨者表情）而設計。

- **免登入與金鑰**：直接透過 Twitch 公開網頁 GraphQL 介面取得結構化資料，不受網頁版型變動影響。
- **智慧增量**：基於 Emote ID 的本機 manifest 比對，僅下載新表情，自動重命名變更代碼之檔案，並保留已被移除的舊表情。
- **真實格式檢測**：依據下載時的 HTTP `Content-Type` 判定動態與靜態格式（gif / png / webp）。
- **離線圖庫**：每個實況主資料夾自動產生包含深淺色切換與即時搜尋的 `_gallery.html`。
- **系統匣背景常駐**：支援最小化至系統匣背景下載，介面操作流暢不卡頓。

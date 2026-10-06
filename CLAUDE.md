# CLAUDE.md

Guidance for AI assistants working in this repo.

## What this is
A self-contained Windows desktop app (PySide6) that manages a list of Twitch
streamers and incrementally downloads each channel's emotes (subscription +
follower) at best quality (`light/3.0`). Everything lives inside this folder.

## Run / build / verify
```powershell
pip install -r requirements.txt
./run.ps1            # launch GUI (pythonw, no console)
./build.ps1          # build dist\TwitchEmoteDownloader.exe (auto-picks a PySide6 Python)
python -m unittest tests/test_core.py  # run unit tests
```
- After building, ALWAYS launch the exe and confirm it stays alive a few seconds
  (a Qt-less build crashes in 1–2s).

## Architecture (one responsibility per module)
- `twitch.py` — fetches emotes from Twitch's public web GraphQL endpoint
  (`gql.twitch.tv`, public web Client-ID `kimne78kx3ncx6brgo4mv6wki5h1ko`). One
  inline query returns subscription + follower emotes. No login / no app reg.
- `downloader.py` — incremental engine. Keyed by emote `id` in a per-folder
  `.manifest.json`: new ids download, renamed tokens rename files, removed emotes
  are kept. **File extension is decided by the HTTP `Content-Type`** of the 3.0
  image (gif/png/webp), not by any metadata field.
- `gallery.py` — writes `_gallery.html` per streamer folder.
- `workers.py` — `DownloadWorker(QThread)`; downloads run in a thread pool, but
  progress is emitted from the worker thread via `as_completed`.
- `main_window.py` — window + system tray + close-to-tray / download-in-progress
  prompt behaviour.
- `config.py` — all paths resolve dynamically inside this project (frozen relative
  to exe; source relative to package root). Never write outside this folder.

## Gotchas (learned the hard way — see LESSONS_LEARNED.md)
1. **Interpreter mismatch**: PowerShell's `python` and Bash tool's `python` may be
   different installs. Only the one with PySide6 can build a working exe.
   `build.ps1` guards this; don't call bare `pyinstaller`.
2. **onefile exe locks files**: it spawns a child process; kill ALL
   `TwitchEmoteDownloader.exe` processes (`Get-CimInstance Win32_Process`) before
   deleting/moving `dist`.
3. **Can't rename the session's working directory**: use `robocopy /E /MOVE` to
   move contents; delete the empty old root afterwards.
4. Keep the app **independent** — streamer list, emotes, settings all inside this
   folder; never touch sibling projects or the parent workspace root.

## Data note
Output emotes (`emotes/`) and generated/preview files are git-ignored; source,
`twitch_streamers.md`, and `app_icon.ico` are tracked.

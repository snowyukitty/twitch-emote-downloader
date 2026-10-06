"""Application paths and persisted settings.

Everything this app reads or writes lives inside the project base directory
so it is fully self-contained. Streamer list, emotes output, and settings are
all kept here; all are overridable via app_settings.json.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path


def _resolve_project_dir() -> Path:
    """Resolve the project base directory dynamically.
    When running frozen (PyInstaller onefile exe in <project>/dist/ or <project>/),
    the base is resolved relative to the executable.
    When running from source, base is resolved relative to the package root.
    """
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        if exe_dir.name.lower() == "dist":
            return exe_dir.parent
        return exe_dir
    return Path(__file__).resolve().parents[1]


# Self-contained base = the project directory.
DEFAULT_BASE = _resolve_project_dir()

SETTINGS_FILE = DEFAULT_BASE / "app_settings.json"


@dataclass
class Settings:
    # Where the managed streamer list is stored (Markdown), inside the project.
    streamers_file: str = str(DEFAULT_BASE / "twitch_streamers.md")
    # Root folder under which one sub-folder per streamer is created, inside the project.
    emotes_dir: str = str(DEFAULT_BASE / "emotes")
    # Image theme variant to download (user chose light only).
    theme: str = "light"
    # Emote scale; 3.0 is the highest quality Twitch serves.
    scale: str = "3.0"
    # Concurrent image downloads per streamer.
    concurrency: int = 8
    # When True, clicking the window's close button hides to the system tray and
    # keeps any running download going in the background (no prompt needed).
    close_to_tray: bool = True
    # Start minimized to the tray.
    start_minimized: bool = False

    @property
    def streamers_path(self) -> Path:
        return Path(self.streamers_file)

    @property
    def emotes_path(self) -> Path:
        return Path(self.emotes_dir)


def load_settings() -> Settings:
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            known = {f for f in Settings().__dict__}
            return Settings(**{k: v for k, v in data.items() if k in known})
        except Exception:
            # Corrupt settings should never block the app — fall back to defaults.
            pass
    return Settings()


def save_settings(settings: Settings) -> None:
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(
            json.dumps(asdict(settings), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass

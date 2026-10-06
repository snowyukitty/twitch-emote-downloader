"""Read/write the managed streamer list (twitch_streamers.md).

The file is a simple Markdown list of channel URLs, one per line. We preserve a
header comment and store each streamer as a full twitch.tv URL so the file stays
human-friendly and clickable.
"""
from __future__ import annotations

import re
from pathlib import Path

HEADER = "# Twitch Streamers - 由 Twitch Emote Downloader 管理"

_URL_RE = re.compile(r"twitch\.tv/([A-Za-z0-9_]+)", re.IGNORECASE)
_LOGIN_RE = re.compile(r"^[A-Za-z0-9_]{2,40}$")


def normalize_login(text: str) -> str | None:
    """Extract a lowercase channel login from a URL or bare name. None if invalid."""
    text = (text or "").strip()
    if not text:
        return None
    m = _URL_RE.search(text)
    login = m.group(1) if m else text
    login = login.strip().lstrip("@").lower()
    if _LOGIN_RE.match(login):
        return login
    return None


def url_for(login: str) -> str:
    return f"https://www.twitch.tv/{login}"


class StreamerList:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._logins: list[str] = []
        self.load()

    @property
    def logins(self) -> list[str]:
        return list(self._logins)

    def load(self) -> list[str]:
        logins: list[str] = []
        seen: set[str] = set()
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                login = normalize_login(line)
                if login and login not in seen:
                    seen.add(login)
                    logins.append(login)
        self._logins = logins
        return self.logins

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lines = [HEADER, ""]
        lines += [url_for(login) for login in self._logins]
        lines.append("")
        self.path.write_text("\n".join(lines), encoding="utf-8")

    def add(self, text: str) -> str | None:
        """Add a streamer (URL or name). Returns the login added, or None if
        invalid/duplicate."""
        login = normalize_login(text)
        if not login or login in self._logins:
            return None
        self._logins.append(login)
        self.save()
        return login

    def remove(self, login: str) -> bool:
        login = login.lower()
        if login in self._logins:
            self._logins.remove(login)
            self.save()
            return True
        return False

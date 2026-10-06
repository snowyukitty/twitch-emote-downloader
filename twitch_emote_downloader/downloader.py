"""Incremental emote download per streamer.

Strategy (incremental & maintainable):
  * Fetch the channel's full emote list from Twitch.
  * Compare against a per-folder .manifest.json keyed by emote id.
  * Download only NEW emotes; rename files when an emote keeps its id but changes
    its token; keep (don't delete) emotes that vanished upstream.
  * The file extension is decided by the HTTP Content-Type of the 3.0 image, so it
    is always correct (gif vs png vs webp), even for follower emotes that lack an
    assetType hint.
  * Regenerate a _gallery.html for easy viewing.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

import requests

from .config import Settings
from .gallery import write_gallery
from .twitch import ChannelEmotes, Emote, TwitchClient

MANIFEST_NAME = ".manifest.json"

_CONTENT_TYPE_EXT = {
    "image/gif": "gif",
    "image/png": "png",
    "image/webp": "webp",
    "image/jpeg": "jpg",
    "image/avif": "avif",
}

_INVALID_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(token: str) -> str:
    name = _INVALID_FS.sub("_", token).strip().rstrip(".")
    return name or "emote"


Logger = Callable[[str], None]
Progress = Callable[[int, int], None]
Cancelled = Callable[[], bool]


@dataclass
class StreamerSummary:
    login: str
    display_name: str = ""
    total: int = 0
    added: int = 0
    renamed: int = 0
    skipped: int = 0
    removed: int = 0
    failed: list[str] = field(default_factory=list)
    error: str | None = None

    def one_line(self) -> str:
        if self.error:
            return f"{self.login}: 失敗 — {self.error}"
        parts = [f"共 {self.total}", f"新增 {self.added}"]
        if self.renamed:
            parts.append(f"改名 {self.renamed}")
        parts.append(f"已有 {self.skipped}")
        if self.removed:
            parts.append(f"上游已移除 {self.removed}")
        if self.failed:
            parts.append(f"失敗 {len(self.failed)}")
        return f"{self.login}: " + "、".join(parts)


def _load_manifest(folder: Path) -> dict:
    f = folder / MANIFEST_NAME
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"emotes": {}}


def _save_manifest(folder: Path, data: dict) -> None:
    (folder / MANIFEST_NAME).write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


class EmoteDownloader:
    def __init__(self, settings: Settings, client: TwitchClient | None = None):
        self.settings = settings
        self.client = client or TwitchClient()

    def _download_one(self, emote: Emote, folder: Path, used_names: set[str]) -> dict:
        url = emote.image_url(self.settings.theme, self.settings.scale)
        resp = self.client.session.get(url, timeout=self.client.timeout)
        resp.raise_for_status()
        ctype = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
        ext = _CONTENT_TYPE_EXT.get(ctype)
        if not ext:
            ext = "gif" if emote.asset_type == "ANIMATED" else "png"

        base = safe_filename(emote.token)
        candidate = f"{base}.{ext}"
        # Disambiguate the rare case where two tokens collide after sanitising.
        if candidate.lower() in used_names:
            candidate = f"{base}_{emote.id[-8:]}.{ext}"
        used_names.add(candidate.lower())

        (folder / candidate).write_bytes(resp.content)
        return {
            "token": emote.token,
            "ext": ext,
            "file": candidate,
            "type": emote.type,
            "asset_type": emote.asset_type,
            "downloaded_at": datetime.now().isoformat(timespec="seconds"),
        }

    def download_streamer(
        self,
        login: str,
        log: Logger,
        progress: Progress,
        is_cancelled: Cancelled,
    ) -> StreamerSummary:
        summary = StreamerSummary(login=login)
        try:
            log(f"[{login}] 取得表情清單…")
            channel: ChannelEmotes = self.client.fetch_channel_emotes(login)
        except Exception as e:  # noqa: BLE001 — report any fetch failure per streamer
            summary.error = str(e)
            log(f"[{login}] ✗ {e}")
            return summary

        summary.display_name = channel.display_name
        summary.total = len(channel.emotes)
        folder = self.settings.emotes_path / login
        folder.mkdir(parents=True, exist_ok=True)
        manifest = _load_manifest(folder)
        entries: dict = manifest.get("emotes", {})
        used_names = {
            v["file"].lower() for v in entries.values() if "file" in v
        }

        log(f"[{login}] {channel.display_name}: 共 {summary.total} 個表情")

        to_download: list[Emote] = []
        for emote in channel.emotes:
            prev = entries.get(emote.id)
            if prev and (folder / prev.get("file", "")).exists():
                if prev.get("token") == emote.token:
                    summary.skipped += 1
                    continue
                # Same id, new token -> rename in place (no re-download needed).
                old_path = folder / prev["file"]
                new_name = f"{safe_filename(emote.token)}.{prev.get('ext', 'png')}"
                try:
                    used_names.discard(prev["file"].lower())
                    if new_name.lower() in used_names:
                        new_name = f"{safe_filename(emote.token)}_{emote.id[-8:]}.{prev.get('ext','png')}"
                    old_path.rename(folder / new_name)
                    used_names.add(new_name.lower())
                    prev["token"] = emote.token
                    prev["file"] = new_name
                    entries[emote.id] = prev
                    summary.renamed += 1
                    log(f"[{login}] 改名 {prev.get('token')} → {emote.token}")
                    continue
                except OSError:
                    to_download.append(emote)  # rename failed -> just fetch fresh
            else:
                to_download.append(emote)

        # Anything in the manifest no longer offered upstream (kept on disk).
        current_ids = {e.id for e in channel.emotes}
        summary.removed = sum(1 for eid in entries if eid not in current_ids)

        done = 0
        total_jobs = len(to_download)
        if total_jobs == 0:
            log(f"[{login}] 已是最新，無新增表情")
        progress(done, total_jobs)

        if total_jobs and not is_cancelled():
            with ThreadPoolExecutor(max_workers=self.settings.concurrency) as pool:
                futures = {
                    pool.submit(self._download_one, e, folder, used_names): e
                    for e in to_download
                }
                for fut in as_completed(futures):
                    emote = futures[fut]
                    if is_cancelled():
                        pool.shutdown(wait=False, cancel_futures=True)
                        log(f"[{login}] 已取消")
                        break
                    try:
                        entries[emote.id] = fut.result()
                        summary.added += 1
                    except Exception as e:  # noqa: BLE001
                        summary.failed.append(emote.token)
                        log(f"[{login}] ✗ {emote.token}: {e}")
                    done += 1
                    progress(done, total_jobs)

        # Persist manifest + regenerate gallery from what is actually on disk.
        manifest.update(
            {
                "login": channel.login,
                "display_name": channel.display_name,
                "user_id": channel.user_id,
                "theme": self.settings.theme,
                "scale": self.settings.scale,
                "updated_at": datetime.now().isoformat(timespec="seconds"),
                "emotes": entries,
            }
        )
        _save_manifest(folder, manifest)

        gallery_items = [
            {"file": v["file"], "token": v.get("token", ""), "type": v.get("type", "")}
            for v in entries.values()
            if (folder / v.get("file", "")).exists()
        ]
        try:
            write_gallery(folder, channel.display_name, gallery_items)
        except Exception as e:  # noqa: BLE001 — gallery is non-critical
            log(f"[{login}] (gallery 產生失敗: {e})")

        log(f"[{login}] ✓ {summary.one_line()}")
        return summary

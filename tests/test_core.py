"""Core unit tests for Twitch Emote Downloader."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from twitch_emote_downloader.downloader import (
    MANIFEST_NAME,
    _CONTENT_TYPE_EXT,
    _load_manifest,
    _save_manifest,
    safe_filename,
)
from twitch_emote_downloader.gallery import write_gallery
from twitch_emote_downloader.streamers import StreamerList, normalize_login, url_for
from twitch_emote_downloader.twitch import Emote


class TestStreamers(unittest.TestCase):
    def test_normalize_login_variants(self) -> None:
        self.assertEqual(normalize_login("https://www.twitch.tv/nakomoonvt"), "nakomoonvt")
        self.assertEqual(normalize_login("https://twitch.tv/NakoMoonVT/"), "nakomoonvt")
        self.assertEqual(normalize_login("twitch.tv/hitohira_hana"), "hitohira_hana")
        self.assertEqual(normalize_login("@suiyo"), "suiyo")
        self.assertEqual(normalize_login("yanomo"), "yanomo")

    def test_normalize_login_invalid(self) -> None:
        self.assertIsNone(normalize_login(""))
        self.assertIsNone(normalize_login("   "))
        self.assertIsNone(normalize_login("a"))  # Twitch logins are at least 2 chars
        self.assertIsNone(normalize_login("invalid-chars!"))

    def test_url_for(self) -> None:
        self.assertEqual(url_for("nakomoonvt"), "https://www.twitch.tv/nakomoonvt")

    def test_streamer_list_io_and_dedupe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            file_path = Path(tmp) / "twitch_streamers.md"
            file_path.write_text(
                "# Managed list\n"
                "https://www.twitch.tv/nakomoonvt\n"
                "nakomoonvt\n"
                "https://www.twitch.tv/hitohira_hana\n",
                encoding="utf-8",
            )
            s_list = StreamerList(file_path)
            self.assertEqual(s_list.logins, ["nakomoonvt", "hitohira_hana"])

            # Test adding duplicates
            self.assertIsNone(s_list.add("nakomoonvt"))
            self.assertIsNone(s_list.add("https://www.twitch.tv/NAKOMOONVT"))

            # Test adding new streamer
            self.assertEqual(s_list.add("suiyo"), "suiyo")
            self.assertIn("suiyo", s_list.logins)

            # Test reload from saved file
            reloaded = StreamerList(file_path)
            self.assertEqual(reloaded.logins, ["nakomoonvt", "hitohira_hana", "suiyo"])

            # Test removing
            self.assertTrue(s_list.remove("hitohira_hana"))
            self.assertFalse(s_list.remove("nonexistent"))
            self.assertEqual(s_list.logins, ["nakomoonvt", "suiyo"])


class TestFilenameSanitization(unittest.TestCase):
    def test_safe_filename(self) -> None:
        self.assertEqual(safe_filename("tsukinakoLurk"), "tsukinakoLurk")
        self.assertEqual(safe_filename('bad:name*with?chars"<>|/\\'), "bad_name_with_chars______")
        self.assertEqual(safe_filename("trailing.dot."), "trailing.dot")
        self.assertEqual(safe_filename(""), "emote")
        self.assertEqual(safe_filename("   "), "emote")


class TestContentTypeMapping(unittest.TestCase):
    def test_supported_extensions(self) -> None:
        self.assertEqual(_CONTENT_TYPE_EXT.get("image/gif"), "gif")
        self.assertEqual(_CONTENT_TYPE_EXT.get("image/png"), "png")
        self.assertEqual(_CONTENT_TYPE_EXT.get("image/webp"), "webp")
        self.assertEqual(_CONTENT_TYPE_EXT.get("image/jpeg"), "jpg")
        self.assertEqual(_CONTENT_TYPE_EXT.get("image/avif"), "avif")


class TestManifest(unittest.TestCase):
    def test_manifest_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            data = {
                "login": "tester",
                "emotes": {
                    "12345": {
                        "token": "testEmote",
                        "file": "testEmote.png",
                        "ext": "png",
                    }
                },
            }
            _save_manifest(folder, data)
            loaded = _load_manifest(folder)
            self.assertEqual(loaded["login"], "tester")
            self.assertEqual(loaded["emotes"]["12345"]["token"], "testEmote")

    def test_manifest_corrupted_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / MANIFEST_NAME).write_text("invalid json content", encoding="utf-8")
            loaded = _load_manifest(folder)
            self.assertEqual(loaded, {"emotes": {}})


class TestGallery(unittest.TestCase):
    def test_write_gallery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            items = [
                {"file": "emote1.png", "token": "testOne", "type": "SUBSCRIPTIONS"},
                {"file": "emote2.gif", "token": "test<Two>&", "type": "FOLLOWER"},
            ]
            write_gallery(folder, "Test Channel", items)
            gallery_path = folder / "_gallery.html"
            self.assertTrue(gallery_path.exists())
            content = gallery_path.read_text(encoding="utf-8")

            # Check escaping and cards
            self.assertIn("Test Channel — Emotes (2)", content)
            self.assertIn("emote1.png", content)
            self.assertIn("test&lt;Two&gt;&amp;", content)
            self.assertIn("SUBSCRIPTIONS", content)
            self.assertIn("FOLLOWER", content)


if __name__ == "__main__":
    unittest.main()

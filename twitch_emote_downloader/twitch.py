"""Twitch emote data access via the public web GraphQL endpoint.

This uses the same data source the Twitch website itself uses to render the chat
emote picker — the public web Client-ID. No login, no OAuth, and no developer app
registration is required. A single inline query returns both subscription and
follower emotes for a channel, which is far more robust than scraping the DOM
(immune to CSS/markup changes and to lock state).
"""
from __future__ import annotations

from dataclasses import dataclass

import requests

GQL_URL = "https://gql.twitch.tv/gql"
# Public Client-ID used by the Twitch web client (not a secret).
WEB_CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"
CDN = "https://static-cdn.jtvnw.net/emoticons/v2"

# One query fetches the channel id, display name, all subscription-tier emotes
# (with assetType so we know static vs animated) and the follower emote sets.
_QUERY = """
query($login: String!) {
  user(login: $login) {
    id
    login
    displayName
    subscriptionProducts { emotes { id token assetType type } }
    channel { localEmoteSets { id emotes { id token } } }
  }
}
""".strip()


class TwitchError(Exception):
    pass


class ChannelNotFound(TwitchError):
    pass


@dataclass(frozen=True)
class Emote:
    id: str
    token: str
    asset_type: str  # "ANIMATED", "STATIC" or "" (unknown -> decided by Content-Type)
    type: str        # "SUBSCRIPTIONS", "FOLLOWER", ...

    def image_url(self, theme: str = "light", scale: str = "3.0") -> str:
        return f"{CDN}/{self.id}/default/{theme}/{scale}"


@dataclass
class ChannelEmotes:
    login: str
    user_id: str
    display_name: str
    emotes: list[Emote]


class TwitchClient:
    def __init__(self, timeout: float = 20.0):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Client-Id": WEB_CLIENT_ID,
                "Content-Type": "application/json",
                "User-Agent": "TwitchEmoteDownloader/1.0",
            }
        )
        self.timeout = timeout

    def fetch_channel_emotes(self, login: str) -> ChannelEmotes:
        login = login.strip().lower()
        payload = {"query": _QUERY, "variables": {"login": login}}
        try:
            resp = self.session.post(GQL_URL, json=payload, timeout=self.timeout)
            resp.raise_for_status()
            body = resp.json()
        except requests.RequestException as e:
            raise TwitchError(f"網路錯誤: {e}") from e
        except ValueError as e:
            raise TwitchError(f"回應解析失敗: {e}") from e

        if isinstance(body, list):
            body = body[0] if body else {}
        if body.get("errors"):
            raise TwitchError(f"GraphQL 錯誤: {body['errors']}")

        user = (body.get("data") or {}).get("user")
        if not user:
            raise ChannelNotFound(f"找不到頻道: {login}")

        emotes: dict[str, Emote] = {}

        # Subscription emotes (carry assetType + type).
        for product in user.get("subscriptionProducts") or []:
            for e in product.get("emotes") or []:
                eid = e.get("id")
                token = e.get("token")
                if not eid or not token:
                    continue
                emotes[eid] = Emote(
                    id=eid,
                    token=token,
                    asset_type=(e.get("assetType") or "").upper(),
                    type=(e.get("type") or "SUBSCRIPTIONS").upper(),
                )

        # Follower / local emote sets (no assetType — Content-Type decides ext).
        channel = user.get("channel") or {}
        for emote_set in channel.get("localEmoteSets") or []:
            for e in emote_set.get("emotes") or []:
                eid = e.get("id")
                token = e.get("token")
                if not eid or not token or eid in emotes:
                    continue
                emotes[eid] = Emote(id=eid, token=token, asset_type="", type="FOLLOWER")

        return ChannelEmotes(
            login=user.get("login") or login,
            user_id=user.get("id") or "",
            display_name=user.get("displayName") or login,
            emotes=sorted(emotes.values(), key=lambda x: x.token.lower()),
        )

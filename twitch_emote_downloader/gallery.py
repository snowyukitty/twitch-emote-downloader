"""Generate a self-contained _gallery.html for a streamer folder so the emotes
are easy to browse (with a light/dark background toggle, since light-theme emotes
can be hard to see on dark backgrounds)."""
from __future__ import annotations

import html
from pathlib import Path

_TEMPLATE = """<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — Emotes ({count})</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font-family: "Segoe UI", system-ui, sans-serif; margin: 0; padding: 16px;
          background: #fff; color: #111; transition: background .15s; }}
  body.dark {{ background: #18181b; color: #efeff1; }}
  header {{ display: flex; align-items: center; gap: 16px; flex-wrap: wrap;
            margin-bottom: 16px; }}
  h1 {{ font-size: 18px; margin: 0; }}
  .meta {{ opacity: .7; font-size: 13px; }}
  button {{ font: inherit; padding: 6px 12px; border-radius: 8px; cursor: pointer;
            border: 1px solid #8884; background: #9147ff; color: #fff; }}
  input {{ font: inherit; padding: 6px 10px; border-radius: 8px;
           border: 1px solid #8888; background: transparent; color: inherit; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(120px,1fr));
           gap: 10px; }}
  figure {{ margin: 0; padding: 8px; border: 1px solid #8883; border-radius: 10px;
            text-align: center; background: #00000008; }}
  body.dark figure {{ background: #ffffff08; }}
  figure img {{ width: 72px; height: 72px; object-fit: contain; image-rendering: auto; }}
  figcaption {{ font-size: 12px; margin-top: 6px; word-break: break-all; opacity: .85; }}
  .tag {{ font-size: 10px; opacity: .55; }}
</style>
</head>
<body>
<header>
  <h1>{title}</h1>
  <span class="meta">{count} 個表情 · 由 Twitch Emote Downloader 產生</span>
  <button id="bg">切換深色背景</button>
  <input id="q" type="search" placeholder="搜尋表情名稱…">
</header>
<div class="grid" id="grid">
{cards}
</div>
<script>
  document.getElementById('bg').onclick = () => document.body.classList.toggle('dark');
  const q = document.getElementById('q'), grid = document.getElementById('grid');
  q.oninput = () => {{
    const t = q.value.toLowerCase();
    for (const fig of grid.children)
      fig.style.display = fig.dataset.name.includes(t) ? '' : 'none';
  }};
</script>
</body>
</html>
"""

_CARD = (
    '<figure data-name="{name_l}">'
    '<img loading="lazy" src="{file}" alt="{name}" title="{name}">'
    '<figcaption>{name}<br><span class="tag">{tag}</span></figcaption>'
    "</figure>"
)


def write_gallery(folder: Path, title: str, items: list[dict]) -> None:
    """items: list of {file, token, type}. `file` is a path relative to folder."""
    cards = []
    for it in sorted(items, key=lambda x: x["token"].lower()):
        name = html.escape(it["token"])
        cards.append(
            _CARD.format(
                name_l=html.escape(it["token"].lower(), quote=True),
                file=html.escape(it["file"], quote=True),
                name=name,
                tag=html.escape(it.get("type", "")),
            )
        )
    out = _TEMPLATE.format(
        title=html.escape(title),
        count=len(items),
        cards="\n".join(cards),
    )
    (folder / "_gallery.html").write_text(out, encoding="utf-8")

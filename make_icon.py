"""Generate a refined, minimal app icon (app_icon.ico).

Concept: a Twitch-purple rounded square holding a white chat speech-bubble
(emotes live in chat) with a purple download arrow knocked out of it. Three
shapes only, strong figure/ground contrast — stays legible down to 16px.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

PURPLE_TOP = (157, 92, 255)     # #9D5CFF
PURPLE_BOT = (124, 58, 237)     # #7C3AED
WHITE = (255, 255, 255, 255)

SS = 8          # supersample factor for crisp anti-aliasing
BASE = 256      # design canvas
SIZES = [16, 24, 32, 48, 64, 128, 256]


def _vertical_gradient(size: int, top: tuple, bot: tuple) -> Image.Image:
    grad = Image.new("RGB", (1, size))
    for y in range(size):
        t = y / max(size - 1, 1)
        grad.putpixel(
            (0, y),
            tuple(round(top[i] + (bot[i] - top[i]) * t) for i in range(3)),
        )
    return grad.resize((size, size))


def _rounded_mask(size: int, radius: int) -> Image.Image:
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size - 1, size - 1], radius, fill=255)
    return m


def render(px: int) -> Image.Image:
    S = BASE * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Background: gradient clipped to a rounded square.
    bg = _vertical_gradient(S, PURPLE_TOP, PURPLE_BOT).convert("RGBA")
    img.paste(bg, (0, 0), _rounded_mask(S, int(0.235 * S)))

    d = ImageDraw.Draw(img)

    def s(v: float) -> int:
        return int(v * S)

    # White speech bubble (rounded rect + a small tail at the bottom-left).
    bx0, by0, bx1, by1 = s(0.205), s(0.165), s(0.795), s(0.660)
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=s(0.135), fill=WHITE)
    d.polygon(
        [(s(0.315), s(0.610)), (s(0.315), s(0.815)), (s(0.500), s(0.610))],
        fill=WHITE,
    )

    # Download arrow knocked out of the bubble in the gradient colour.
    cx = s(0.500)
    stem_w = s(0.058)
    stem_top, stem_bot = s(0.250), s(0.430)
    head_w = s(0.150)
    head_tip = s(0.560)
    arrow_color = (*PURPLE_BOT, 255)
    d.rectangle([cx - stem_w, stem_top, cx + stem_w, stem_bot], fill=arrow_color)
    d.polygon(
        [(cx - head_w, s(0.405)), (cx + head_w, s(0.405)), (cx, head_tip)],
        fill=arrow_color,
    )

    return img.resize((px, px), Image.LANCZOS)


def main() -> None:
    out = Path(__file__).resolve().parent / "app_icon.ico"
    frames = [render(p) for p in SIZES]
    # Also drop a PNG preview for quick visual inspection.
    frames[-1].save(out.with_name("app_icon_preview.png"))
    frames[0].save(
        out,
        format="ICO",
        sizes=[(p, p) for p in SIZES],
        append_images=frames[1:],
    )
    print(f"wrote {out} with sizes {SIZES}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Generate the SubsDump app icon (flat vector style, deterministic).

Rounded-square indigo→violet gradient, white subtitle card with two caption
bars, and a download badge — the app's identity: search subtitles, download
them. Renders at 4x and downsamples for clean edges.

Outputs: subsdump/icon-512.png (512) and subsdump/icon.png (256).
"""
import os

from PIL import Image, ImageDraw

S = 4096  # supersample factor canvas
OUT = os.path.join(os.path.dirname(__file__), "..", "subsdump")


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def build():
    # Diagonal gradient (indigo-900 -> violet-600) via a tiny image upscaled.
    c1, c2 = (49, 46, 129), (124, 58, 237)
    g = 64
    grad = Image.new("RGB", (g, g))
    px = grad.load()
    for y in range(g):
        for x in range(g):
            px[x, y] = lerp(c1, c2, (x + y) / (2 * g - 2))
    bg = grad.resize((S, S), Image.BILINEAR).convert("RGBA")

    # Rounded-square mask (iOS-ish corner radius).
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, S - 1, S - 1], radius=int(S * 0.224), fill=255
    )
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(bg, (0, 0), mask)

    # Soft shadow under the card.
    white = (255, 255, 255, 255)
    cw, ch = int(S * 0.62), int(S * 0.44)
    cx, cy = (S - cw) // 2, int(S * 0.235)
    card_r = int(S * 0.05)
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [cx + int(S * 0.012), cy + int(S * 0.02), cx + cw + int(S * 0.012),
         cy + ch + int(S * 0.02)],
        radius=card_r, fill=(17, 12, 46, 120),
    )
    from PIL import ImageFilter
    sh = sh.filter(ImageFilter.GaussianBlur(int(S * 0.008)))
    icon = Image.alpha_composite(icon, sh)

    d = ImageDraw.Draw(icon)
    # White subtitle card.
    d.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=card_r, fill=white)

    # Two caption bars (indigo-700 long, violet-500 short).
    bar_h = int(S * 0.045)
    bar_r = bar_h // 2
    bx = cx + int(cw * 0.12)
    by1 = cy + int(ch * 0.28)
    d.rounded_rectangle([bx, by1, bx + int(cw * 0.76), by1 + bar_h],
                        radius=bar_r, fill=(67, 56, 202, 255))
    by2 = by1 + int(ch * 0.26)
    d.rounded_rectangle([bx, by2, bx + int(cw * 0.52), by2 + bar_h],
                        radius=bar_r, fill=(139, 92, 246, 255))

    # Download badge at the card's bottom-right corner.
    br = int(S * 0.115)
    bcx, bcy = cx + cw - int(br * 0.5), cy + ch - int(br * 0.3)
    d.ellipse([bcx - br - int(S * 0.008), bcy - br - int(S * 0.008),
               bcx + br + int(S * 0.008), bcy + br + int(S * 0.008)], fill=white)
    d.ellipse([bcx - br, bcy - br, bcx + br, bcy + br], fill=(76, 29, 149, 255))
    # Arrow: shaft, head, tray.
    aw = int(br * 0.17)
    d.rounded_rectangle([bcx - aw // 2, bcy - int(br * 0.55),
                         bcx + aw // 2, bcy + int(br * 0.05)],
                        radius=aw // 2, fill=white)
    d.polygon([(bcx - int(br * 0.40), bcy - int(br * 0.05)),
               (bcx + int(br * 0.40), bcy - int(br * 0.05)),
               (bcx, bcy + int(br * 0.40))], fill=white)
    tw = int(br * 0.9)
    d.rounded_rectangle([bcx - tw // 2, bcy + int(br * 0.55),
                         bcx + tw // 2, bcy + int(br * 0.68)],
                        radius=int(br * 0.06), fill=white)

    return icon


def main():
    icon = build()
    os.makedirs(OUT, exist_ok=True)
    for size, name in ((512, "icon-512.png"), (256, "icon.png")):
        icon.resize((size, size), Image.LANCZOS).save(os.path.join(OUT, name))
        print(f"wrote {name} ({size}x{size})")


if __name__ == "__main__":
    main()
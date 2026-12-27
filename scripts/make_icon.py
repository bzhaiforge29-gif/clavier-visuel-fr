"""Génère l'icône de l'application (assets/icon.ico + assets/icon.png).

Usage : python scripts/make_icon.py
Nécessite Pillow (dépendance de développement uniquement).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SIZES = [16, 24, 32, 48, 64, 128, 256]


def rounded_rect(draw: ImageDraw.ImageDraw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def render(size: int = 256) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # fond arrondi bleu nuit avec liseré
    pad = int(s * 0.03)
    rounded_rect(draw, [pad, pad, s - pad, s - pad], int(s * 0.20), (30, 34, 42, 255))
    rounded_rect(draw, [pad, pad, s - pad, s - pad], int(s * 0.20), None)
    draw.rounded_rectangle([pad, pad, s - pad, s - pad], radius=int(s * 0.20),
                           outline=(79, 140, 255, 255), width=max(1, int(s * 0.025)))

    # corps du clavier
    kb_x0, kb_y0 = int(s * 0.14), int(s * 0.24)
    kb_x1, kb_y1 = int(s * 0.86), int(s * 0.76)
    draw.rounded_rectangle([kb_x0, kb_y0, kb_x1, kb_y1], radius=int(s * 0.07),
                           fill=(44, 50, 61, 255), outline=(160, 174, 196, 255),
                           width=max(1, int(s * 0.015)))

    # rangées de touches
    rows = 3
    cols = 6
    margin_x = int(s * 0.045)
    margin_y = int(s * 0.05)
    gap = max(1, int(s * 0.018))
    inner_w = (kb_x1 - kb_x0) - 2 * margin_x
    inner_h = (kb_y1 - kb_y0) - 2 * margin_y
    key_w = (inner_w - gap * (cols - 1)) / cols
    key_h = (inner_h - gap * (rows - 1)) / rows
    accent = (79, 140, 255, 255)
    for r in range(rows):
        for c in range(cols):
            if r == rows - 1 and 1 <= c <= cols - 2:
                # barre d'espace sur la dernière rangée
                if c == 1:
                    x0 = kb_x0 + margin_x + c * (key_w + gap)
                    x1 = x0 + 4 * key_w + 3 * gap
                    y0 = kb_y0 + margin_y + r * (key_h + gap)
                    draw.rounded_rectangle([x0, y0, x1, y0 + key_h], radius=int(s * 0.02),
                                           fill=(232, 237, 246, 255))
                continue
            x0 = kb_x0 + margin_x + c * (key_w + gap)
            y0 = kb_y0 + margin_y + r * (key_h + gap)
            color = accent if (r == 0 and c == 0) else (232, 237, 246, 255)
            draw.rounded_rectangle([x0, y0, x0 + key_w, y0 + key_h], radius=int(s * 0.02),
                                   fill=color)

    # pastille « FR » en bas à droite
    r = int(s * 0.15)
    cx, cy = int(s * 0.80), int(s * 0.80)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(79, 140, 255, 255),
                 outline=(30, 34, 42, 255), width=max(1, int(s * 0.02)))
    try:
        from PIL import ImageFont

        font = None
        for candidate in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ):
            if Path(candidate).exists():
                font = ImageFont.truetype(candidate, int(s * 0.14))
                break
        if font is None:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), "FR", font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1]), "FR", font=font,
                  fill=(8, 18, 40, 255))
    except Exception:
        pass
    return img


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    base = render(256)
    base.save(ASSETS / "icon.png")
    base.save(ASSETS / "icon.ico", format="ICO", sizes=[(s, s) for s in SIZES])
    # variante pour raccourcis/tâche
    base.resize((64, 64), Image.LANCZOS).save(ASSETS / "icon_64.png")
    print("icône générée :", ASSETS / "icon.ico", (ASSETS / "icon.ico").stat().st_size, "octets")


if __name__ == "__main__":
    main()

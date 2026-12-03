"""Download and prepare clean 256x256 transparent flat-color emblem PNGs for all 14 categories."""

from collections import deque
from io import BytesIO
from pathlib import Path
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(r"C:\Users\agilb\Downloads\web\WEB-ChaveirosGeek")
OUT_DIR = ROOT / "assets/categorias/icones"
ART_DIR = Path(r"C:\Users\agilb\.gemini\antigravity\brain\1b036744-7f6b-45f7-bc5e-22b6b41eacfb")
UPLOAD_DIR = ART_DIR / ".user_uploaded"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def fetch_icons8(slug, size=256):
    url = f"https://img.icons8.com/color/{size}/{slug}.png"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=12) as r:
        im = Image.open(BytesIO(r.read())).convert("RGBA")
    return im


def remove_white_bg(im, tol=24):
    """Flood-fill remove outer white background while preserving inner whites (eyes, sticker rim)."""
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    H, W = arr.shape[:2]
    diff = np.abs(arr[..., :3].astype(np.int32) - 255).max(axis=-1)
    is_white = diff <= tol
    visited = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if is_white[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if is_white[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and is_white[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    arr[visited, 3] = 0
    return Image.fromarray(arr, "RGBA")


def remove_outer_bg_and_halo(im, tol=48):
    """Flood-fill remove outer white/light-gray sticker border and drop shadow up to the dark outline."""
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    H, W = arr.shape[:2]
    r, g, b = arr[..., 0].astype(np.int32), arr[..., 1].astype(np.int32), arr[..., 2].astype(np.int32)
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    lum = (r + g + b) // 3
    # Match white sticker rim and neutral gray drop shadow (low saturation, light/medium gray)
    is_bg = (sat <= 18) & (lum >= 145)
    visited = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if is_bg[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if is_bg[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and is_bg[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    arr[visited, 3] = 0
    return Image.fromarray(arr, "RGBA")


def fill_enclosed_white(im):
    """Fill transparent interior of an outlined icon (like Hello Kitty) with crisp white."""
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    H, W = arr.shape[:2]
    is_trans = arr[..., 3] < 90
    outside = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if is_trans[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if is_trans[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < H and 0 <= nx < W and not outside[ny, nx] and is_trans[ny, nx]:
                outside[ny, nx] = True
                q.append((ny, nx))
    # Every pixel NOT reached from outside is inside the silhouette -> paint white behind original pixels
    bg = np.zeros((H, W, 4), dtype=np.uint8)
    bg[~outside] = (255, 255, 255, 255)
    base = Image.fromarray(bg, "RGBA")
    base.alpha_composite(im)
    return base


def trim_and_pad(im, size=256, pad=18):
    im = im.convert("RGBA")
    bbox = im.getchannel("A").getbbox()
    if bbox:
        im = im.crop(bbox)
    inner = size - pad * 2
    im.thumbnail((inner, inner), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    return canvas


def draw_omnitrix_icon(size=256):
    """Render a crisp 4x supersampled flat-color Omnitrix badge matching the Icons8 aesthetic."""
    S = size * 4
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = S // 2
    R = int(S * 0.43)

    # Outer dark charcoal metallic bezel
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(38, 44, 52, 255), outline=(18, 22, 28, 255), width=22)

    # Silver-gray inner ring + 4 iconic Omnitrix bezel lugs (top, bottom, left, right)
    R2 = int(R * 0.87)
    d.ellipse([cx - R2, cy - R2, cx + R2, cy + R2], fill=(164, 174, 184, 255), outline=(28, 32, 38, 255), width=16)

    # 4 corner green/gray locking pips on bezel
    for ang_deg in (45, 135, 225, 315):
        ang = np.deg2rad(ang_deg)
        px = cx + int(np.cos(ang) * R * 0.90)
        py = cy + int(np.sin(ang) * R * 0.90)
        pr = int(S * 0.048)
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(92, 232, 74, 255), outline=(22, 28, 24, 255), width=14)

    # Inner dial face (deep black circular dial)
    R3 = int(R * 0.72)
    d.ellipse([cx - R3, cy - R3, cx + R3, cy + R3], fill=(22, 26, 30, 255), outline=(14, 18, 20, 255), width=14)

    # Iconic neon-green Omnitrix hourglass (top triangle + bottom triangle meeting at center)
    pad_y = int(R3 * 0.96)
    half_top = int(R3 * 0.68)
    waist = int(R3 * 0.14)
    # Build green hourglass polygon clipped inside inner dial circle
    dial_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(dial_mask).ellipse([cx - R3 + 8, cy - R3 + 8, cx + R3 - 8, cy + R3 - 8], fill=255)

    hg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hg)
    # Bright neon green hourglass
    top_tri = [(cx - half_top, cy - pad_y), (cx + half_top, cy - pad_y), (cx + waist, cy), (cx - waist, cy)]
    bot_tri = [(cx - waist, cy), (cx + waist, cy), (cx + half_top, cy + pad_y), (cx - half_top, cy + pad_y)]
    hd.polygon(top_tri, fill=(102, 242, 72, 255))
    hd.polygon(bot_tri, fill=(102, 242, 72, 255))
    # Subtle highlight wedge on left half of hourglass
    hd.polygon([(cx - half_top, cy - pad_y), (cx, cy - pad_y), (cx, cy), (cx - waist, cy)], fill=(142, 255, 108, 255))
    # Thick white/dark diagonal divider borders along the hourglass edges
    for p1, p2 in [
        ((cx - half_top, cy - pad_y), (cx - waist, cy)),
        ((cx + half_top, cy - pad_y), (cx + waist, cy)),
        ((cx - waist, cy), (cx - half_top, cy + pad_y)),
        ((cx + waist, cy), (cx + half_top, cy + pad_y)),
    ]:
        hd.line([p1, p2], fill=(242, 255, 240, 255), width=18)

    im.paste(hg, (0, 0), dial_mask)
    # Re-stroke inner dial rim cleanly on top
    d.ellipse([cx - R3, cy - R3, cx + R3, cy + R3], outline=(24, 28, 34, 255), width=16)

    return im.resize((size, size), Image.Resampling.LANCZOS)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # All 14 categories mapped to their clean transparent PNG icon
    icons = {}

    # 1. User-uploaded Sonic sticker & Stan Marsh (cleaned to transparent PNG)
    sonic_up = UPLOAD_DIR / "media_1796256414709_a6acb24f.jpg"
    stan_up = UPLOAD_DIR / "media_1796256424406_a01ca60b.jpg"

    if sonic_up.is_file():
        icons["sonic"] = trim_and_pad(remove_outer_bg_and_halo(Image.open(sonic_up)), pad=12)
    else:
        icons["sonic"] = trim_and_pad(fetch_icons8("sonic-the-hedgehog-1"))

    if stan_up.is_file():
        icons["south-park"] = trim_and_pad(remove_white_bg(Image.open(stan_up), tol=20), pad=14)
    else:
        icons["south-park"] = trim_and_pad(fetch_icons8("stan-marsh"))

    # 2. Clean online transparent PNG icons from Icons8 Color set
    remote_map = {
        "originais": "fox",
        "paisagem": "sunflower",
        "itens": "controller",
        "diversidade": "ghost",
        "pokemon": "pokeball-2",
        "sanrio": "hello-kitty",
        "dragon-ball": "son-goku",
        "tartarugas-ninja": "ninja-turtle",
        "scooby-doo": "scooby-doo",
        "terror": "jason-voorhees",
        "animes-games": "monkey-d-luffy",
    }
    for key, slug in remote_map.items():
        fetched = fetch_icons8(slug)
        if key == "sanrio":
            fetched = fill_enclosed_white(fetched)
        icons[key] = trim_and_pad(fetched, pad=16)
        print(f"Downloaded icon: {key} <- icons8/{slug}")

    # 3. Crisp flat-color Omnitrix badge for Ben 10
    icons["ben-10"] = trim_and_pad(draw_omnitrix_icon(256), pad=14)
    print("Generated icon: ben-10 <- omnitrix")

    # Save all 14 PNGs
    order = [
        ("originais", "Originais", "#c0ef51"),
        ("paisagem", "Paisagem", "#47d97a"),
        ("itens", "Itens", "#b5a7f0"),
        ("diversidade", "Diversidade", "#ff9767"),
        ("pokemon", "Pokémon", "#ffd633"),
        ("south-park", "South Park", "#e09f6d"),
        ("sonic", "Sonic", "#3b9eff"),
        ("sanrio", "Sanrio", "#ff78b8"),
        ("dragon-ball", "Dragon Ball", "#ff9e2c"),
        ("ben-10", "Ben 10", "#46e068"),
        ("tartarugas-ninja", "Tartarugas Ninja", "#7ee04a"),
        ("scooby-doo", "Scooby-Doo", "#46d4be"),
        ("terror", "Terror", "#ff4c5b"),
        ("animes-games", "Animes & Games", "#66c7ff"),
    ]
    for key, _, _ in order:
        icons[key].save(OUT_DIR / f"{key}.png")

    # Build QA preview sheet showing every icon inside its circular dark orb badge
    cols = 7
    rows = 2
    cw, ch = 190, 215
    sheet = Image.new("RGB", (cols * cw, rows * ch), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for i, (key, label, accent) in enumerate(order):
        r, c = divmod(i, cols)
        x0, y0 = c * cw, r * ch
        cx, cy = x0 + cw // 2, y0 + 88
        rad = 68
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(38, 40, 37), outline=accent, width=3)
        im = icons[key].copy()
        im.thumbnail((112, 112), Image.Resampling.LANCZOS)
        sheet.paste(im, (cx - im.width // 2, cy - im.height // 2), im)
        draw.text((x0 + 18, y0 + 174), label, fill=(242, 240, 232))

    qa_path = ART_DIR / "qa_category_icons.png"
    sheet.save(qa_path)
    print(f"Saved all 14 icons + QA sheet: {qa_path}")


if __name__ == "__main__":
    main()

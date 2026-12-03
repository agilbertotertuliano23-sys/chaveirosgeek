"""Extract pixel art characters & multi-character boards from Downloads, build 3D bead GLBs,
render their 3D studio photos (.preview.webp), and append them to assets/selecao/catalogo.js."""

from collections import deque
import json
from pathlib import Path
import sys

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_icon_keychains import ROOT, build, finish_maps
from build_layer_showcase import enquadramento, thumbnail
from render_keychains import FRAGMENT, VERTEX

DOWNLOADS = Path(r"C:\Users\agilb\Downloads")
OUTPUT = ROOT / "assets/selecao"
RECORTES = OUTPUT / "downloads/_recortes"
ART_DIR = Path(r"C:\Users\agilb\.gemini\antigravity\brain\1b036744-7f6b-45f7-bc5e-22b6b41eacfb")


def color_dist(arr, rgb):
    diff = arr[..., :3].astype(np.int32) - np.asarray(rgb, dtype=np.int32)
    return np.sqrt((diff * diff).sum(axis=-1))


def flood_remove_bg(im, bg_colors, tol=28, seeds=None):
    """Flood-fill remove background starting from image borders (or custom seeds)."""
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    H, W = arr.shape[:2]
    matches = np.zeros((H, W), dtype=bool)
    for rgb in bg_colors:
        matches |= color_dist(arr, rgb) <= tol
    matches |= arr[..., 3] < 40

    visited = np.zeros((H, W), dtype=bool)
    q = deque()
    if seeds is None:
        for x in range(W):
            for y in (0, H - 1):
                if matches[y, x] and not visited[y, x]:
                    visited[y, x] = True
                    q.append((y, x))
        for y in range(H):
            for x in (0, W - 1):
                if matches[y, x] and not visited[y, x]:
                    visited[y, x] = True
                    q.append((y, x))
    else:
        for sx, sy in seeds:
            if 0 <= sy < H and 0 <= sx < W and matches[sy, sx] and not visited[sy, sx]:
                visited[sy, sx] = True
                q.append((sy, sx))

    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and matches[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    arr[visited, 3] = 0
    return Image.fromarray(arr, "RGBA")


def remove_interior_bg_pockets(im, bg_colors, tol=22, min_area=10):
    """Also remove enclosed pockets matching the exact background color (e.g. between legs/arms)."""
    arr = np.array(im.convert("RGBA"), dtype=np.uint8)
    H, W = arr.shape[:2]
    matches = np.zeros((H, W), dtype=bool)
    for rgb in bg_colors:
        matches |= (arr[..., 3] > 0) & (color_dist(arr, rgb) <= tol)
    visited = np.zeros((H, W), dtype=bool)
    for sy in range(H):
        for sx in range(W):
            if not matches[sy, sx] or visited[sy, sx]:
                continue
            q = deque([(sy, sx)])
            visited[sy, sx] = True
            comp = []
            while q:
                y, x = q.popleft()
                comp.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and matches[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            if len(comp) >= min_area:
                for cy, cx in comp:
                    arr[cy, cx, 3] = 0
    return Image.fromarray(arr, "RGBA")


def crop_alpha(im, pad=2):
    bbox = im.getchannel("A").getbbox()
    if not bbox:
        return im
    x0, y0, x1, y1 = bbox
    w, h = im.size
    return im.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)))


def extract_components(im, min_pixels=80, merge_gap=6):
    """Find separated foreground sprite bounding boxes on a transparent image."""
    alpha = np.array(im.getchannel("A")) > 60
    H, W = alpha.shape
    # Dilate slightly so disconnected effects/sparkles/heads attach to their character
    from PIL import ImageFilter
    dil = np.array(Image.fromarray(alpha.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(merge_gap * 2 + 1))) > 0
    visited = np.zeros((H, W), dtype=bool)
    boxes = []
    for sy in range(H):
        for sx in range(W):
            if not dil[sy, sx] or visited[sy, sx]:
                continue
            q = deque([(sy, sx)])
            visited[sy, sx] = True
            minx = maxx = sx
            miny = maxy = sy
            cnt = 0
            while q:
                y, x = q.popleft()
                if alpha[y, x]:
                    cnt += 1
                    if x < minx: minx = x
                    if x > maxx: maxx = x
                    if y < miny: miny = y
                    if y > maxy: maxy = y
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and dil[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            if cnt >= min_pixels:
                boxes.append((minx, miny, maxx + 1, maxy + 1))
    return boxes


def sort_reading_order(boxes, row_tol=55):
    """Sort bounding boxes top-to-bottom by rows, then left-to-right."""
    boxes = sorted(boxes, key=lambda b: (b[1] + b[3]) / 2)
    rows = []
    for b in boxes:
        cy = (b[1] + b[3]) / 2
        if not rows or abs(cy - rows[-1][0]) > row_tol:
            rows.append([cy, [b]])
        else:
            rows[-1][1].append(b)
    ordered = []
    for _, row in rows:
        ordered.extend(sorted(row, key=lambda b: b[0]))
    return ordered


def remove_checkerboard(im):
    """Remove gray/light-gray fake PNG checkerboard connected to image borders."""
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    H, W = arr.shape[:2]
    r, g, b = arr[..., 0].astype(np.int16), arr[..., 1].astype(np.int16), arr[..., 2].astype(np.int16)
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    bright = (r + g + b) / 3.0
    # Checkerboard tiles are neutral grays around ~126 and ~192 (or 153/204)
    is_tile = (chroma <= 14) & (((bright >= 105) & (bright <= 155)) | ((bright >= 175) & (bright <= 220)))
    visited = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if is_tile[y, x] and not visited[y, x]:
                visited[y, x] = True; q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if is_tile[y, x] and not visited[y, x]:
                visited[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and is_tile[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    arr[visited, 3] = 0
    return Image.fromarray(arr, "RGBA")


def keep_main_sprite(im, min_ratio=0.06, merge_gap=3):
    """Keep the main character component(s) and discard tiny stray border lines or neighbor fragments."""
    arr = np.array(im.convert("RGBA"), dtype=np.uint8)
    alpha = arr[..., 3] > 60
    H, W = alpha.shape
    from PIL import ImageFilter
    dil = np.array(Image.fromarray(alpha.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(merge_gap * 2 + 1))) > 0
    visited = np.zeros((H, W), dtype=bool)
    comps = []
    for sy in range(H):
        for sx in range(W):
            if not dil[sy, sx] or visited[sy, sx]:
                continue
            q = deque([(sy, sx)])
            visited[sy, sx] = True
            pts = []
            while q:
                y, x = q.popleft()
                if alpha[y, x]:
                    pts.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and dil[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            if pts:
                comps.append(pts)
    if not comps:
        return im
    max_len = max(len(c) for c in comps)
    keep = np.zeros((H, W), dtype=bool)
    for c in comps:
        if len(c) >= max_len * min_ratio:
            for y, x in c:
                keep[y, x] = True
    arr[~keep, 3] = 0
    return Image.fromarray(arr, "RGBA")


def extract_all():
    """Returns list of dicts: {slug, nome, serie, categorias, formato, img}."""
    items = []

    def add(slug, nome, serie, img, categorias=None):
        img = crop_alpha(img, pad=1)
        items.append(dict(
            slug=slug,
            nome=nome,
            serie=serie,
            categorias=categorias or serie,
            formato="Pixel · miçanga",
            img=img
        ))

    # --- 1. Single characters & icons ---
    # Dawn de bike (#2)
    im = Image.open(DOWNLOADS / "dawn.jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=26)
    im = remove_interior_bg_pockets(im, [(255, 255, 255)], tol=14, min_area=18)
    add("pokemon-dawn-bike", "Dawn de bike", "Pokémon", im)

    # Gato na lua (#3 - crop only the purple wall art panel, remove purple bg)
    im = Image.open(DOWNLOADS / "Cute Pixel Cat Sitting On The Moon Large Metal Print Wall Art.jfif")
    w, h = im.size
    im = im.crop((int(w * 0.24), int(h * 0.14), int(w * 0.88), int(h * 0.86)))
    bg_rgb = tuple(int(v) for v in np.median(np.array(im.convert("RGB"))[:15, :15].reshape(-1, 3), axis=0))
    im = flood_remove_bg(im, [bg_rgb], tol=38)
    add("gato-na-lua", "Gato na lua", "Originais", im, "originais|paisagem|diversidade")

    # Maguinho pixel (#4)
    im = Image.open(DOWNLOADS / "download (13).jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=24)
    add("maguinho-pixel", "Maguinho pixel", "Originais", im, "originais|diversidade")

    # Zumbi PvZ (#5)
    im = Image.open(DOWNLOADS / "download (12).jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=26)
    im = remove_interior_bg_pockets(im, [(255, 255, 255)], tol=16, min_area=20)
    add("zumbi-pvz", "Zumbi PvZ", "Animes & Games", im, "Animes & Games|diversidade")

    # Nick Wilde (#7)
    im = Image.open(DOWNLOADS / "download (10).jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=26)
    add("nick-wilde", "Nick Wilde", "Animes & Games", im, "Animes & Games|diversidade")

    # Judy Hopps (#8)
    im = Image.open(DOWNLOADS / "download (9).jfif")
    bg_rgb = tuple(int(v) for v in np.median(np.array(im.convert("RGB"))[:15, :15].reshape(-1, 3), axis=0))
    im = flood_remove_bg(im, [bg_rgb], tol=26)
    im = remove_interior_bg_pockets(im, [bg_rgb], tol=18, min_area=18)
    add("judy-hopps", "Judy Hopps", "Animes & Games", im, "Animes & Games|diversidade")

    # Taça Copa do Mundo (#10 - trim top-right text watermark)
    im = Image.open(DOWNLOADS / "copa del mundo.jfif")
    w, h = im.size
    im = im.crop((0, int(h * 0.04), w, h))
    im = flood_remove_bg(im, [(255, 255, 255)], tol=26)
    add("taca-copa-do-mundo", "Taça da Copa", "Originais", im, "originais|itens")

    # Chapéu de Palha (#11)
    im = Image.open(DOWNLOADS / "Pixelated _Straw hat from One Piece, with a red band, slightly tilted and casting a soft shadow__ I.jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=28)
    add("chapeu-de-palha", "Chapéu de Palha", "Animes & Games", im, "Animes & Games|itens")

    # Coroa pixel (#12)
    im = Image.open(DOWNLOADS / "download (8).jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=26)
    add("coroa-pixel", "Coroa pixel", "Originais", im, "originais|itens")

    # Jake de fone (#13)
    im = Image.open(DOWNLOADS / "é o jake.jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=24)
    add("jake-de-fone", "Jake de fone", "Animes & Games", im, "Animes & Games|diversidade")

    # Kratos (#15 - crop away tiny bottom-right star watermark + clean light gray bg)
    im = Image.open(DOWNLOADS / "download (6).jfif").convert("RGBA")
    arr = np.array(im)
    arr[-56:, -56:, 3] = 0
    bg_rgb = tuple(int(v) for v in np.median(arr[:20, :20, :3].reshape(-1, 3), axis=0))
    im = flood_remove_bg(Image.fromarray(arr, "RGBA"), [bg_rgb, (168, 168, 168), (186, 186, 186)], tol=28)
    im = keep_main_sprite(im, min_ratio=0.15)
    add("kratos", "Kratos", "Animes & Games", im, "Animes & Games|diversidade")

    # Satoru Gojo (#20)
    im = Image.open(DOWNLOADS / "gojo pixl.jfif")
    bg_rgb = tuple(int(v) for v in np.median(np.array(im.convert("RGB"))[:15, :15].reshape(-1, 3), axis=0))
    im = flood_remove_bg(im, [bg_rgb], tol=24)
    im = remove_interior_bg_pockets(im, [bg_rgb], tol=16, min_area=12)
    add("satoru-gojo", "Satoru Gojo", "Animes & Games", im, "Animes & Games|diversidade")

    # Yuji Itadori (#21)
    im = Image.open(DOWNLOADS / "Yugi itadori pixel art! 👾.jfif")
    bg_rgb = tuple(int(v) for v in np.median(np.array(im.convert("RGB"))[:15, :15].reshape(-1, 3), axis=0))
    im = flood_remove_bg(im, [bg_rgb], tol=24)
    im = remove_interior_bg_pockets(im, [bg_rgb], tol=16, min_area=12)
    add("yuji-itadori", "Yuji Itadori", "Animes & Games", im, "Animes & Games|diversidade")

    # --- 2. Multi-character boards (Quadros de personagens) ---

    # Finn & Jake (#9 - outer flood fill only so white hats/eyes stay solid!)
    im = Image.open(DOWNLOADS / "69a4cff3f7d340fc781b0dbc40968a78_gif (500×377).jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=24)
    w, h = im.size
    add("finn", "Finn", "Animes & Games", keep_main_sprite(im.crop((0, 0, int(w * 0.54), h))), "Animes & Games|diversidade")
    add("jake", "Jake", "Animes & Games", keep_main_sprite(im.crop((int(w * 0.55), 0, w, h))), "Animes & Games|diversidade")

    # Cuphead & Mugman (#16 - outer flood fill only so white cup faces stay solid!)
    im = Image.open(DOWNLOADS / "download (5).jfif")
    im = flood_remove_bg(im, [(255, 255, 255)], tol=24)
    w, h = im.size
    add("cuphead", "Cuphead", "Animes & Games", keep_main_sprite(im.crop((0, 0, int(w * 0.50), h)), min_ratio=0.04), "Animes & Games|diversidade")
    add("mugman", "Mugman", "Animes & Games", keep_main_sprite(im.crop((int(w * 0.50), 0, w, h)), min_ratio=0.04), "Animes & Games|diversidade")

    # Tartarugas Ninja (#18 - 5 characters on pink bg with pale pink decorative border)
    im = Image.open(DOWNLOADS / "Pixel Art Characters - TMNT_ Shredder's Revenge!.jfif")
    w, h = im.size
    im = im.crop((int(w * 0.16), int(h * 0.14), int(w * 0.84), int(h * 0.67)))
    arr = np.array(im.convert("RGB"))
    bg_pink = tuple(int(v) for v in np.median(arr[:12, :12].reshape(-1, 3), axis=0))
    clean = flood_remove_bg(im, [bg_pink, (255, 200, 228), (255, 165, 210)], tol=46)
    clean = remove_interior_bg_pockets(clean, [bg_pink, (255, 200, 228)], tol=34, min_area=8)
    cw, ch = clean.size
    tmnt_boxes = [
        ("michelangelo", "Michelangelo", (0, 0, int(cw * 0.41), int(ch * 0.54))),
        ("mestre-splinter", "Mestre Splinter", (int(cw * 0.37), int(ch * 0.18), int(cw * 0.65), int(ch * 0.55))),
        ("donatello", "Donatello", (int(cw * 0.56), 0, cw, int(ch * 0.55))),
        ("leonardo", "Leonardo", (int(cw * 0.15), int(ch * 0.50), int(cw * 0.51), ch)),
        ("raphael", "Raphael", (int(cw * 0.49), int(ch * 0.54), int(cw * 0.85), ch)),
    ]
    for slug, nome, box in tmnt_boxes:
        add(slug, nome, "Tartarugas Ninja", keep_main_sprite(clean.crop(box), min_ratio=0.20, merge_gap=2))

    # Scooby-Doo (#19 - 5 characters on tan bg with cream decorative border)
    im = Image.open(DOWNLOADS / "Pixel Art Characters - Scooby-Doo!.jfif")
    w, h = im.size
    im = im.crop((int(w * 0.22), int(h * 0.22), int(w * 0.78), int(h * 0.67)))
    arr = np.array(im.convert("RGB"))
    bg_tan = tuple(int(v) for v in np.median(arr[:12, :12].reshape(-1, 3), axis=0))
    clean = flood_remove_bg(im, [bg_tan, (226, 215, 190), (205, 192, 164)], tol=38)
    clean = remove_interior_bg_pockets(clean, [bg_tan, (226, 215, 190)], tol=28, min_area=8)
    cw, ch = clean.size
    scooby_boxes = [
        ("velma", "Velma", (0, 0, int(cw * 0.36), int(ch * 0.50))),
        ("fred", "Fred", (int(cw * 0.34), 0, int(cw * 0.65), int(ch * 0.50))),
        ("daphne", "Daphne", (int(cw * 0.63), 0, cw, int(ch * 0.50))),
        ("salsicha", "Salsicha", (int(cw * 0.16), int(ch * 0.49), int(cw * 0.49), ch)),
        ("scooby-doo", "Scooby-Doo", (int(cw * 0.48), int(ch * 0.49), int(cw * 0.84), ch)),
    ]
    for slug, nome, box in scooby_boxes:
        add(slug, nome, "Scooby-Doo", keep_main_sprite(clean.crop(box), min_ratio=0.25, merge_gap=2))

    # Dragon Ball (#17 - 2 rows x 6 columns on dark gray bg)
    im = Image.open(DOWNLOADS / "download (4).jfif")
    w, h = im.size
    im = im.crop((0, int(h * 0.04), w, int(h * 0.96)))
    arr = np.array(im.convert("RGB"))
    bg_db = tuple(int(v) for v in np.median(arr[:12, :12].reshape(-1, 3), axis=0))
    clean = flood_remove_bg(im, [bg_db], tol=24)
    clean = remove_interior_bg_pockets(clean, [bg_db], tol=18, min_area=12)
    cw, ch = clean.size
    db_names = [
        [("goku-classico", "Goku Clássico"), ("piccolo", "Piccolo"), ("gogeta-blue", "Gogeta Blue"),
         ("gohan-ssj2", "Gohan SSJ2"), ("goku-ssj", "Goku Super Saiyajin"), ("vegeta-ssj", "Vegeta Super Saiyajin")],
        [("goku-black", "Goku Black"), ("vegeta-base", "Vegeta"), ("bulma", "Bulma"),
         ("cooler", "Cooler Forma Final"), ("vegito-blue", "Vegito Blue"), ("gohan-beast", "Gohan Beast")],
    ]
    col_edges = [0, int(cw * 0.18), int(cw * 0.33), int(cw * 0.49), int(cw * 0.66), int(cw * 0.81), cw]
    row_edges = [0, int(ch * 0.48), ch]
    for r_idx in range(2):
        for c_idx in range(6):
            slug, nome = db_names[r_idx][c_idx]
            sub = clean.crop((col_edges[c_idx], row_edges[r_idx], col_edges[c_idx + 1], row_edges[r_idx + 1]))
            add(slug, nome, "Dragon Ball", sub)

    # Terror (#14 - 5 rows x 4 columns on brownish-gray bg)
    im = Image.open(DOWNLOADS / "download (7).jfif")
    w, h = im.size
    im = im.crop((0, 0, w, int(h * 0.945)))
    arr = np.array(im.convert("RGB"))
    bg_tr = tuple(int(v) for v in np.median(arr[:15, :15].reshape(-1, 3), axis=0))
    clean = flood_remove_bg(im, [bg_tr], tol=26)
    clean = remove_interior_bg_pockets(clean, [bg_tr], tol=20, min_area=10)
    cw, ch = clean.size
    terror_names = [
        [("pennywise", "Pennywise"), ("freddy-krueger", "Freddy Krueger"), ("ghostface", "Ghostface"), ("demogorgon", "Demogorgon")],
        [("carrie", "Carrie"), ("victor-crowley", "Sloth Terror"), ("michael-myers", "Michael Myers"), ("jason-voorhees", "Jason Voorhees")],
        [("gemeas-grady", "Gêmeas Grady"), ("pinhead", "Pinhead"), ("jack-torrance", "Jack Torrance"), ("hannibal-lecter", "Hannibal Lecter")],
        [("leatherface", "Leatherface"), ("a-freira", "A Freira"), ("billy-jigsaw", "Billy Jigsaw"), ("capitao-spaulding", "Capitão Spaulding")],
        [("samara", "Samara"), ("regan", "Regan"), ("sam-halloween", "Sam"), ("chucky", "Chucky")],
    ]
    t_cols = [int(cw * f) for f in (0.04, 0.30, 0.50, 0.67, 0.96)]
    t_rows = [int(ch * f) for f in (0.02, 0.24, 0.44, 0.63, 0.83, 1.0)]
    for r_idx in range(5):
        for c_idx in range(4):
            slug, nome = terror_names[r_idx][c_idx]
            sub = clean.crop((t_cols[c_idx], t_rows[r_idx], t_cols[c_idx + 1], t_rows[r_idx + 1]))
            add(slug, nome, "Terror", sub)

    # Ben 10 (#22 - explicit 4-row grid for all 22 aliens & Bens on checkerboard bg)
    im = Image.open(DOWNLOADS / "Ben 10 Sprites, Now With Alien Force! _ Ben10.jfif")
    clean = remove_checkerboard(im)
    bw, bh = clean.size
    ben_rows = [
        # Row 1 (y: 0%..24%): 6 sprites
        (0.00, 0.24, [
            ("ben-10-classico", "Ben 10 Clássico", 0.00, 0.12),
            ("besta", "Besta", 0.11, 0.32),
            ("quatro-bracos", "Quatro Braços", 0.32, 0.565),
            ("massa-cinzenta", "Massa Cinzenta", 0.568, 0.618),
            ("xlr8", "XLR8", 0.61, 0.82),
            ("ultra-t", "Ultra T", 0.82, 1.00),
        ]),
        # Row 2 (y: 23%..46%): 5 sprites
        (0.23, 0.46, [
            ("diamante", "Diamante", 0.00, 0.22),
            ("aquatico", "Aquático", 0.23, 0.42),
            ("insectoide", "Insectóide", 0.42, 0.64),
            ("fantasmatico", "Fantasmático", 0.65, 0.81),
            ("chama", "Chama", 0.81, 1.00),
        ]),
        # Row 3 (y: 46%..72%): 5 sprites
        (0.46, 0.72, [
            ("ben-10-forca-alienigena", "Ben 10 Força Alienígena", 0.00, 0.15),
            ("enormossauro", "Enormossauro", 0.15, 0.41),
            ("fogo-fatuo", "Fogo Fátuo", 0.41, 0.57),
            ("eco-eco", "Eco Eco", 0.57, 0.68),
            ("friagem", "Friagem", 0.68, 1.00),
        ]),
        # Row 4 (y: 72%..100%): 6 sprites
        (0.72, 1.00, [
            ("artropode", "Artrópode", 0.00, 0.21),
            ("arraia-a-jato", "Arraia-à-Jato", 0.21, 0.39),
            ("cromatico", "Cromático", 0.39, 0.54),
            ("macaco-aranha", "Macaco-Aranha", 0.54, 0.72),
            ("gosma", "Gosma", 0.72, 0.86),
            ("alien-x", "Alien X", 0.86, 1.00),
        ]),
    ]
    for ry0, ry1, cols_spec in ben_rows:
        for slug, nome, rx0, rx1 in cols_spec:
            y0 = 0.14 if slug == "massa-cinzenta" else ry0
            sub = clean.crop((int(bw * rx0), int(bh * y0), int(bw * rx1), int(bh * ry1)))
            add(slug, nome, "Ben 10", keep_main_sprite(sub, min_ratio=0.05, merge_gap=3))

    return items


def image_beads_smart(im, max_dim=36):
    """Convert a clean RGBA pixel sprite into crisp 3D bead coordinates & colors."""
    im = im.convert("RGBA")
    bbox = im.getchannel("A").getbbox()
    if bbox:
        im = im.crop(bbox)
    w, h = im.size
    # Resize preserving sharp pixel look without losing small details
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        nw = max(1, round(w * scale))
        nh = max(1, round(h * scale))
        im = im.resize((nw, nh), Image.Resampling.NEAREST)
    mask = np.asarray(im.getchannel("A")) >= 120
    yy, xx = np.nonzero(mask)
    if len(xx) == 0:
        raise ValueError("Empty sprite after mask")
    colors = np.asarray(im.convert("RGB"))[yy, xx]
    limited = Image.fromarray(colors.reshape(1, -1, 3)).quantize(colors=32, dither=Image.Dither.NONE)
    return [(int(x), int(y), tuple(map(int, rgb))) for x, y, rgb
            in zip(xx, yy, np.asarray(limited.convert("RGB"))[0])]


def save_sheet(pairs, out_path, cols=8):
    cw, ch = 150, 174
    rows = (len(pairs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw, rows * ch), "#1a1a1f")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 12)
    for i, (label, img) in enumerate(pairs):
        x, y = (i % cols) * cw, (i // cols) * ch
        draw.rectangle([x + 2, y + 2, x + cw - 2, y + ch - 2], outline="#33333c")
        thumb = img.convert("RGBA").copy()
        thumb.thumbnail((cw - 14, ch - 34), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x + (cw - thumb.width) // 2, y + 6 + (ch - 34 - thumb.height) // 2), thumb)
        draw.text((x + 6, y + ch - 22), label[:20], font=font, fill="#eeeee4")
    sheet.save(out_path, quality=88)
    print(f"Saved sheet ({len(pairs)} items): {out_path}")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--build"
    items = extract_all()
    print(f"Total extracted sprites: {len(items)}")

    RECORTES.mkdir(parents=True, exist_ok=True)
    for it in items:
        it["img"].save(RECORTES / (it["slug"] + ".png"))
    save_sheet([(it["nome"], it["img"]) for it in items], ART_DIR / "qa_downloads_cutouts.jpg")

    if mode == "--extract-only":
        return

    finishes = finish_maps()
    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    frame = ctx.simple_framebuffer((576, 576), components=4)

    # Preserve existing 28 entries in assets/selecao/catalogo.js (non-downloads)
    cat_path = OUTPUT / "catalogo.js"
    existing = json.loads(cat_path.read_text(encoding="utf8").split(" = ", 1)[1].strip().removesuffix(";"))
    base_entries = [row for row in existing if not row["modelo"].startswith("assets/selecao/downloads/")]

    new_entries = []
    previews = []
    for idx, it in enumerate(items, 1):
        folder = it["serie"].lower().replace(" ", "-").replace("&", "e").replace("é", "e").replace("ó", "o").replace("ç", "c").replace("ã", "a")
        model = OUTPUT / "downloads" / folder / (it["slug"] + ".glb")
        beads = image_beads_smart(it["img"], max_dim=34)
        build(model, it["nome"], beads, finishes)
        thumbnail(model, ctx, program, frame)
        entry = dict(
            nome=it["nome"],
            serie=it["serie"],
            formato=it["formato"],
            modelo=model.relative_to(ROOT).as_posix(),
            quadro=enquadramento(model),
        )
        if it["categorias"] != it["serie"]:
            entry["categorias"] = it["categorias"]
        new_entries.append(entry)
        previews.append((it["nome"], Image.open(model.with_suffix(".preview.webp"))))
        if idx % 15 == 0 or idx == len(items):
            print(f"Built 3D + photo: {idx}/{len(items)}", flush=True)

    frame.release()
    program.release()
    ctx.release()

    all_entries = base_entries + new_entries
    data = json.dumps(all_entries, ensure_ascii=False, separators=(",", ":"))
    cat_path.write_text("window.SELECAO_CHAVEIROS = " + data + ";\n", encoding="utf8")
    save_sheet(previews, ART_DIR / "qa_downloads_3d_photos.jpg")
    print(f"Done! {len(base_entries)} existing + {len(new_entries)} new = {len(all_entries)} total in catalogo.js")


if __name__ == "__main__":
    main()

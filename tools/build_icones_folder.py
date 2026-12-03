"""Extract all pixel art icons, characters, and sprite grids from Downloads/icones,
build normal single-layer 3D bead GLB keychains + studio preview photos, and append to catalogo.js."""

from collections import deque
import json
from pathlib import Path
import sys

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from build_icon_keychains import ROOT, build, finish_maps
from build_downloads_keychains import (
    color_dist,
    crop_alpha,
    flood_remove_bg,
    image_beads_smart,
    remove_interior_bg_pockets,
    save_sheet,
)
from build_layer_showcase import enquadramento, thumbnail
from render_keychains import FRAGMENT, VERTEX

SRC_DIR = Path(r"C:\Users\agilb\Downloads\icones")
OUTPUT = ROOT / "assets/selecao"
RECORTES = OUTPUT / "icones/_recortes"
ART_DIR = Path(r"C:\Users\agilb\.gemini\antigravity\brain\1b036744-7f6b-45f7-bc5e-22b6b41eacfb")


def border_colors(im, step=8):
    """Sample representative border RGB colors (corners + edges)."""
    arr = np.array(im.convert("RGB"), dtype=np.uint8)
    H, W = arr.shape[:2]
    pts = [
        arr[0, 0], arr[0, W - 1], arr[H - 1, 0], arr[H - 1, W - 1],
        arr[0, W // 2], arr[H - 1, W // 2], arr[H // 2, 0], arr[H // 2, W - 1],
    ]
    uniq = []
    for p in pts:
        rgb = tuple(int(c) for c in p)
        if not any(np.linalg.norm(np.array(rgb) - np.array(u)) < 14 for u in uniq):
            uniq.append(rgb)
    return uniq


def keep_main_components(im, min_ratio=0.05, merge_gap=5):
    """Keep foreground connected components that are at least min_ratio of the largest component."""
    arr = np.array(im.convert("RGBA"), dtype=np.uint8)
    alpha = arr[..., 3] > 60
    if not alpha.any():
        return im
    H, W = alpha.shape
    dil = np.array(Image.fromarray(alpha.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(merge_gap * 2 + 1))) > 0
    visited = np.zeros((H, W), dtype=bool)
    comps = []
    for sy in range(H):
        for sx in range(W):
            if not dil[sy, sx] or visited[sy, sx]:
                continue
            q = deque([(sy, sx)])
            visited[sy, sx] = True
            pixels = []
            while q:
                y, x = q.popleft()
                pixels.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and dil[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            fg_count = sum(1 for y, x in pixels if alpha[y, x])
            if fg_count > 0:
                comps.append((fg_count, pixels))
    if not comps:
        return im
    max_fg = max(c[0] for c in comps)
    keep_mask = np.zeros((H, W), dtype=bool)
    for fg_count, pixels in comps:
        if fg_count >= max_fg * min_ratio:
            for y, x in pixels:
                if alpha[y, x]:
                    keep_mask[y, x] = True
    arr[~keep_mask, 3] = 0
    return crop_alpha(Image.fromarray(arr, "RGBA"), pad=2)


def clean_single(path, tol=30, interior=False, interior_tol=20, crop_box=None,
                 extra_bg=(), min_ratio=0.04, merge_gap=6):
    im = Image.open(path).convert("RGBA")
    if crop_box is not None:
        w, h = im.size
        im = im.crop((int(w * crop_box[0]), int(h * crop_box[1]), int(w * crop_box[2]), int(h * crop_box[3])))
    bgs = border_colors(im) + list(extra_bg)
    out = flood_remove_bg(im, bgs, tol=tol)
    if interior:
        out = remove_interior_bg_pockets(out, bgs, tol=interior_tol, min_area=18)
    out = keep_main_components(out, min_ratio=min_ratio, merge_gap=merge_gap)
    return out


def clean_miles_morales(path):
    """Segment Miles Morales from the purple/blue/magenta spider-web gradient background."""
    im = Image.open(path).convert("RGBA")
    arr = np.array(im, dtype=np.uint8)
    H, W = arr.shape[:2]
    r = arr[..., 0].astype(np.int32)
    g = arr[..., 1].astype(np.int32)
    b = arr[..., 2].astype(np.int32)

    # Background is dark/mid purple-blue-magenta where green is significantly lower than blue and red+blue dominates
    # Miles has bright cyan/green hoodie (high g), pure red sneakers/mask lines (high r, low b), deep black suit (very low r,g,b), white eyes/soles/web
    is_bg_purple = (
        (b > 65) & (g < 85) & (b - g > 28) & (r < 175) &
        ~((r > 135) & (b < 75))  # protect red mask/shoes
    )
    # Also include darker indigo corners
    is_bg_indigo = (b > 42) & (g < 50) & (r < 88) & (b - g > 14) & (b > r + 4)
    # Magenta/purple text "PIXEL BERRY" and glowing pink-purple streaks in top-left
    is_bg_magenta = (r > 70) & (r < 185) & (b > 75) & (g < 65) & (b - g > 25) & (r - g > 25)
    bg_cand = is_bg_purple | is_bg_indigo | is_bg_magenta

    # Flood-fill from all border pixels through bg_cand
    visited = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # Also remove enclosed purple pockets between arms/legs
    interior_bg = bg_cand & ~visited
    # Only drop interior purple pockets of reasonable area (>= 40 px) so suit shading stays intact
    vis2 = np.zeros((H, W), dtype=bool)
    for sy in range(H):
        for sx in range(W):
            if not interior_bg[sy, sx] or vis2[sy, sx]:
                continue
            q = deque([(sy, sx)])
            vis2[sy, sx] = True
            comp = []
            while q:
                y, x = q.popleft()
                comp.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < H and 0 <= nx < W and not vis2[ny, nx] and interior_bg[ny, nx]:
                        vis2[ny, nx] = True
                        q.append((ny, nx))
            if len(comp) >= 60:
                for cy, cx in comp:
                    visited[cy, cx] = True

    arr[visited, 3] = 0
    return keep_main_components(Image.fromarray(arr, "RGBA"), min_ratio=0.12, merge_gap=6)


def clean_bee_no_shadow(path, shadow_y_ratio=0.80, tol=30):
    """Remove background and floating oval shadow underneath bee/ladybug."""
    im = Image.open(path).convert("RGBA")
    bgs = border_colors(im)
    out = flood_remove_bg(im, bgs, tol=tol)
    arr = np.array(out, dtype=np.uint8)
    H, W = arr.shape[:2]
    # Remove detached shadow below shadow_y_ratio by keeping only the main upper sprite
    arr[int(H * shadow_y_ratio):, :, 3] = 0
    return keep_main_components(Image.fromarray(arr, "RGBA"), min_ratio=0.10, merge_gap=5)


def extract_all():
    items = []

    def add(slug, nome, serie, img, categorias=None):
        items.append(dict(
            slug=slug,
            nome=nome,
            serie=serie,
            formato="Pixel · miçanga",
            categorias=categorias or serie,
            img=img,
        ))

    # --- 1. Hollow Knight & Games / Pop Culture ---
    add("hollow-knight-ataque", "Hollow Knight (Ataque)", "Animes & Games",
        clean_single(SRC_DIR / "#hollow_knight  #pixelart.jfif", tol=30, interior=True, interior_tol=24),
        "Animes & Games|diversidade")

    add("fantasma-hallownest", "Fantasma de Hallownest", "Animes & Games",
        clean_single(SRC_DIR / "[OC] ghost of hallownest.jfif", tol=24, interior=False, min_ratio=0.15, merge_gap=4),
        "Animes & Games|diversidade")

    add("hollow-knight-perfil", "Hollow Knight (Perfil)", "Animes & Games",
        clean_single(SRC_DIR / "Pixel art.jfif", tol=26, interior=True, interior_tol=18),
        "Animes & Games|diversidade")

    add("miles-morales", "Miles Morales", "Animes & Games",
        clean_miles_morales(SRC_DIR / "download (6).jfif"),
        "Animes & Games|diversidade")

    add("kermit", "Kermit", "Animes & Games",
        clean_single(SRC_DIR / "Kermit Frog.jfif", tol=11, interior=False, min_ratio=0.15, merge_gap=4),
        "Animes & Games|diversidade")

    # Voxel Monsters University (Sulley left + Mike right)
    mu = Image.open(SRC_DIR / "Voxel Monsters University.jfif").convert("RGBA")
    mu_clean = flood_remove_bg(mu, border_colors(mu), tol=28)
    mu_clean = remove_interior_bg_pockets(mu_clean, border_colors(mu), tol=22, min_area=40)
    mw, mh = mu_clean.size
    # Sulley on left (0..60%), Mike on right (60%..100%) using ORIGINAL image background color only
    sulley_im = keep_main_components(mu_clean.crop((0, int(mh * 0.14), int(mw * 0.60), int(mh * 0.88))), min_ratio=0.15, merge_gap=5)
    mike_raw = mu.crop((int(mw * 0.635), int(mh * 0.54), int(mw * 0.96), int(mh * 0.87)))
    bg_mu = [tuple(int(c) for c in np.array(mu)[10, mw - 10, :3])]
    mike_clean = flood_remove_bg(mike_raw, bg_mu, tol=24)
    marr = np.array(mike_clean, dtype=np.uint8)
    mH, mW = marr.shape[:2]
    r_, g_, b_ = marr[..., 0].astype(np.int32), marr[..., 1].astype(np.int32), marr[..., 2].astype(np.int32)
    is_floor = (marr[..., 3] > 0) & (np.arange(mH)[:, None] > int(mH * 0.66)) & (b_ >= g_ - 8) & (r_ > 140) & (b_ > 155)
    marr[is_floor, 3] = 0
    mike_im = keep_main_components(Image.fromarray(marr, "RGBA"), min_ratio=0.35, merge_gap=2)
    add("sulley", "Sulley", "Animes & Games", sulley_im, "Animes & Games|diversidade")
    add("mike-wazowski", "Mike Wazowski", "Animes & Games", mike_im, "Animes & Games|diversidade")

    # --- 2. Animais & Personagens Fofos ---
    add("capivara-cafe", "Capivara com Café", "Originais",
        clean_single(SRC_DIR / "download (10).jfif", tol=34, interior=False, min_ratio=0.04, merge_gap=8),
        "originais|diversidade")

    add("dino-verde", "Dinossaurinho Verde", "Originais",
        clean_single(SRC_DIR / "download (11).jfif", tol=30, interior=True, interior_tol=22),
        "originais|diversidade")

    add("agapornis", "Periquito Agapornis", "Originais",
        clean_single(SRC_DIR / "download (12).jfif", tol=28, interior=True, interior_tol=20),
        "originais|diversidade")

    # Patinho dormindo: crop bottom watermark bar (bottom 15%) and drop detached floating Zzz so ring centers on duck
    add("patinho-dormindo", "Patinho Dormindo", "Originais",
        clean_single(SRC_DIR / "download (13).jfif", tol=24, crop_box=(0.0, 0.0, 1.0, 0.84), min_ratio=0.28, merge_gap=3),
        "originais|diversidade")

    add("salsicha-caramelo", "Salsicha Caramelo", "Originais",
        clean_single(SRC_DIR / "download (14).jfif", tol=28, interior=True, interior_tol=22),
        "originais|diversidade")

    add("salsicha-apaixonado", "Salsicha Apaixonado", "Originais",
        clean_single(SRC_DIR / "download (15).jfif", tol=28, interior=True, interior_tol=22, min_ratio=0.06, merge_gap=18),
        "originais|diversidade")

    add("salsicha-sorridente", "Salsicha Sorridente", "Originais",
        clean_single(SRC_DIR / "download (16).jfif", tol=28, interior=True, interior_tol=22),
        "originais|diversidade")

    add("pombo-pao", "Pombo com Pão", "Originais",
        clean_single(SRC_DIR / "download (7).jfif", tol=28, interior=True, interior_tol=22),
        "originais|diversidade")

    add("abelha-pixel", "Abelha Pixel", "Originais",
        clean_bee_no_shadow(SRC_DIR / "download (8).jfif", shadow_y_ratio=0.73, tol=30),
        "originais|diversidade")

    add("abelha-rainha", "Abelha Rainha", "Originais",
        clean_bee_no_shadow(SRC_DIR / "download (9).jfif", shadow_y_ratio=0.84, tol=30),
        "originais|diversidade")

    add("pato-arco-iris", "Pato Arco-Íris", "Originais",
        clean_single(SRC_DIR / "duck puke rainbow.jfif", tol=26, interior=True, interior_tol=20),
        "originais|diversidade")

    # Make him spin duck: crop out bottom white caption bar (y > 83%)
    add("patinho-3d", "Patinho 3D", "Originais",
        clean_single(SRC_DIR / "Make him spin.jfif", tol=24, crop_box=(0.0, 0.0, 1.0, 0.82), min_ratio=0.15, merge_gap=5),
        "originais|diversidade")

    add("gatinho-cinza", "Gatinho Cinza", "Originais",
        clean_single(SRC_DIR / "pixelated cat grey.jfif", tol=26, interior=False),
        "originais|diversidade")

    add("pardal-pixel", "Pardal Pixel", "Originais",
        clean_single(SRC_DIR / "Горобец пиксель арт.jfif", tol=28, interior=True, interior_tol=22),
        "originais|diversidade")

    # Joaninha: cream yellow background, slight floor shadow directly under legs
    add("joaninha-pixel", "Joaninha Pixel", "Originais",
        clean_single(SRC_DIR / "🐞.jfif", tol=34, extra_bg=[(247, 211, 146), (239, 198, 128)], interior=False),
        "originais|diversidade")

    # --- 3. Quadro 4x4: Pixel monsters⚔️adventure.jfif (16 RPG Monsters) ---
    rpg_im = Image.open(SRC_DIR / "Pixel monsters⚔️adventure.jfif").convert("RGBA")
    rpg_clean = flood_remove_bg(rpg_im, [(255, 255, 255)], tol=30)
    rpg_clean = remove_interior_bg_pockets(rpg_clean, [(255, 255, 255)], tol=24, min_area=14)
    rw, rh = rpg_clean.size
    rpg_grid = [
        [
            ("rpg-cavaleiro", "Cavaleiro Armadura", "originais|diversidade"),
            ("rpg-dragao-vermelho", "Dragão Vermelho", "originais|diversidade"),
            ("rpg-anjo", "Anjo de Luz", "originais|diversidade"),
            ("rpg-besouro", "Besouro Guerreiro", "originais|diversidade"),
        ],
        [
            ("rpg-vela-magica", "Vela Mágica", "originais|diversidade"),
            ("rpg-cogumelo-guerreiro", "Cogumelo Guerreiro", "originais|diversidade"),
            ("rpg-gargula", "Gárgula Alada", "originais|diversidade"),
            ("rpg-polvo-fantasma", "Polvo Fantasma", "originais|diversidade"),
        ],
        [
            ("rpg-mago-roxo", "Guaxinim Mago", "originais|diversidade"),
            ("rpg-cao-bardo", "Esqueleto Viajante", "originais|diversidade"),
            ("rpg-sapo-mago", "Sapo Mago", "originais|diversidade"),
            ("rpg-golem-cristal", "Golem de Cristal", "originais|diversidade"),
        ],
        [
            ("rpg-bau-mimico", "Baú Mímico", "originais|itens|diversidade"),
            ("rpg-morcego-rosa", "Morcego Bardo", "originais|diversidade"),
            ("rpg-feiticeira", "Chapéu Estelar", "originais|diversidade"),
            ("rpg-kitsune", "Kitsune Raposa", "originais|diversidade"),
        ],
    ]
    for r_idx, row_spec in enumerate(rpg_grid):
        for c_idx, (slug, nome, cats) in enumerate(row_spec):
            x0 = int(rw * c_idx / 4)
            x1 = int(rw * (c_idx + 1) / 4)
            y0 = int(rh * r_idx / 4)
            y1 = int(rh * (r_idx + 1) / 4)
            cell = rpg_clean.crop((x0, y0, x1, y1))
            # Re-flood borders of cell to ensure crisp edges
            cell = flood_remove_bg(cell, [(255, 255, 255)], tol=28)
            cell = keep_main_components(cell, min_ratio=0.12, merge_gap=2)
            add(slug, nome, "Originais", cell, cats)

    # --- 4. Grade 2x4: 复古像素游戏机软萌元素九宫格.jfif (8 Ícones Retrô Fofos) ---
    retro_im = Image.open(SRC_DIR / "复古像素游戏机软萌元素九宫格.jfif").convert("RGBA")
    tw, th = retro_im.size
    retro_grid = [
        [
            ("retro-gameboy", "Game Boy Clássico", "originais|itens"),
            ("retro-presente", "Presente Retrô", "originais|itens"),
        ],
        [
            ("retro-garota-chapeu", "Garota de Chapéu", "originais|diversidade"),
            ("retro-morango", "Morango Pixel", "originais|paisagem|itens"),
        ],
        [
            ("retro-arvore", "Árvore Pixel", "originais|paisagem"),
            ("retro-nuvem", "Nuvem Fofa", "originais|paisagem"),
        ],
        [
            ("retro-arco-iris", "Arco-Íris Pixel", "originais|paisagem"),
            ("retro-planeta", "Planeta Saturno", "originais|paisagem|itens"),
        ],
    ]
    for r_idx, row_spec in enumerate(retro_grid):
        for c_idx, (slug, nome, cats) in enumerate(row_spec):
            x0 = int(tw * c_idx / 2)
            x1 = int(tw * (c_idx + 1) / 2)
            y0 = int(th * r_idx / 4)
            y1 = int(th * (r_idx + 1) / 4)
            cell = retro_im.crop((x0, y0, x1, y1))
            # Remove dark background (#000000 - #1a1a22)
            cell = flood_remove_bg(cell, [(0, 0, 0), (14, 14, 18), (22, 22, 28)], tol=34)
            # Clear tiny floating top-right badge icon on Game Boy & Morango
            if slug in ("retro-gameboy", "retro-morango"):
                carr = np.array(cell, dtype=np.uint8)
                ch_, cw_ = carr.shape[:2]
                carr[:int(ch_ * 0.34), int(cw_ * 0.66):, 3] = 0
                cell = Image.fromarray(carr, "RGBA")
            # Keep only the main icon
            cell = keep_main_components(cell, min_ratio=0.30, merge_gap=2)
            add(slug, nome, "Originais", cell, cats)

    return items


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--build"
    items = extract_all()
    print(f"Total extracted icon sprites: {len(items)}")

    RECORTES.mkdir(parents=True, exist_ok=True)
    for it in items:
        it["img"].save(RECORTES / (it["slug"] + ".png"))
    save_sheet([(it["nome"], it["img"]) for it in items], ART_DIR / "qa_icones_cutouts.jpg", cols=8)

    if mode == "--extract-only":
        return

    finishes = finish_maps()
    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    frame = ctx.simple_framebuffer((576, 576), components=4)

    cat_path = OUTPUT / "catalogo.js"
    existing = json.loads(cat_path.read_text(encoding="utf8").split(" = ", 1)[1].strip().removesuffix(";"))
    base_entries = [row for row in existing if not row["modelo"].startswith("assets/selecao/icones/")]

    new_entries = []
    previews = []
    for idx, it in enumerate(items, 1):
        folder = it["serie"].lower().replace(" ", "-").replace("&", "e").replace("é", "e").replace("ó", "o").replace("ç", "c").replace("ã", "a")
        model = OUTPUT / "icones" / folder / (it["slug"] + ".glb")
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
        if idx % 10 == 0 or idx == len(items):
            print(f"Built 3D + photo: {idx}/{len(items)}", flush=True)

    frame.release()
    program.release()
    ctx.release()

    all_entries = base_entries + new_entries
    data = json.dumps(all_entries, ensure_ascii=False, separators=(",", ":"))
    cat_path.write_text("window.SELECAO_CHAVEIROS = " + data + ";\n", encoding="utf8")
    save_sheet(previews, ART_DIR / "qa_icones_3d_photos.jpg", cols=8)
    print(f"Done! {len(base_entries)} existing + {len(new_entries)} new = {len(all_entries)} total in catalogo.js")


if __name__ == "__main__":
    main()

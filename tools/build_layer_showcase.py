"""Prepare the four-layer catalog from the exported GLBs and render their thumbnails."""
import json
import shutil
import struct
from itertools import zip_longest

import moderngl
from PIL import Image

from build_icon_keychains import ROOT, read_catalog
from render_keychains import FRAGMENT, VERTEX, KeychainScene, rotation

DEST = ROOT / "assets/quatro-camadas"

def enquadramento(model):
    # These GLBs use translation-only bead instances plus individual metal links.
    with model.open("rb") as file:
        file.seek(12)
        length, kind = struct.unpack("<I4s", file.read(8))
        assert kind == b"JSON"
        doc = json.loads(file.read(length))
    bounds = []
    for node in doc["nodes"]:
        primitive = doc["meshes"][node["mesh"]]["primitives"][0]
        geometry = doc["accessors"][primitive["attributes"]["POSITION"]]
        instances = node.get("extensions", {}).get("EXT_mesh_gpu_instancing")
        offsets = doc["accessors"][instances["attributes"]["TRANSLATION"]] if instances else {}
        shift = node.get("translation", [0, 0, 0])
        bounds.append([[a + b + c for a, b, c in zip(geometry[side], offsets.get(side, [0, 0, 0]), shift)]
                       for side in ("min", "max")])
    low = list(map(min, zip(*(b[0] for b in bounds))))
    high = list(map(max, zip(*(b[1] for b in bounds))))
    return {"centro": [round((a+b)/2, 7) for a,b in zip(low, high)],
            "dimensoes": [round(b-a, 7) for a,b in zip(low, high)]}

def universo_da_referencia(item):
    source = item["u"]
    if source == "smash ultimate cabecas":
        return {"mario": "Super Mario", "bowser": "Super Mario",
                "bayonetta": "Bayonetta", "cloud": "Final Fantasy"}.get(item["n"], "Super Smash Bros.")
    prefixes = {
        "pokemon": "Pokémon", "poke balls": "Pokémon", "minecraft": "Minecraft",
        "super mario": "Super Mario", "mario": "Super Mario", "dr mario": "Super Mario",
        "pac man": "Arcade clássico", "space invaders": "Arcade clássico", "tetris": "Arcade clássico",
        "smash 64 kirby": "Kirby", "terraria": "Terraria", "animal crossing": "Animal Crossing",
        "zelda": "Zelda", "scooby doo": "Scooby-Doo", "cartoon network": "Cartoon Network",
    }
    return next((name for prefix, name in prefixes.items() if source.startswith(prefix)), None)


def catalog_groups():
    groups = []
    for u in read_catalog(ROOT / "assets/universos-dados.js", "UNIVERSOS"):
        rows = []
        for item in u["itens"]:
            model = (ROOT / item["src"]).with_suffix(".glb")
            rows.append((item["nome"], u["nome"], model, None))
        groups.append(rows)

    kit = ROOT / "kit-referencias"
    for c in read_catalog(kit / "biblioteca/vitrine-dados.js", "VITRINE"):
        rows = []
        for number, item in enumerate(c["itens"], 1):
            relative = f"{c['id']}/{number}.glb"
            source = kit / "modelos-3d" / relative
            model = DEST / relative
            model.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, model)
            rows.append((item["n"], c["nome"], model, universo_da_referencia(item)))
        groups.append(rows)
    return groups


def thumbnail(model, ctx, prog, frame):
    scene = KeychainScene(model, ctx, prog)
    try:
        frame.use()
        ctx.clear(0, 0, 0, 0, depth=1)
        scene.draw(scene.center, rotation(23, -4), scene.size * 1.04)
        image = Image.frombytes("RGBA", frame.size, frame.read(components=4, alignment=1))
        image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        # Match the original catalog portraits: the image bounds follow the piece.
        image = image.crop(image.getchannel("A").getbbox())
        image.thumbnail((440, 440), Image.Resampling.LANCZOS)
        image.save(model.with_suffix(".preview.webp"), quality=90, method=4)
    finally:
        scene.release()


def main():
    groups = catalog_groups()
    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    prog = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    frame = ctx.simple_framebuffer((576, 576), components=4)
    entries = []
    # Alternate groups so the first page includes different kinds of charms.
    for batch in zip_longest(*groups):
        for row in batch:
            if row is None:
                continue
            name, group, model, universe = row
            thumbnail(model, ctx, prog, frame)
            entry = dict(nome=name, serie=group, modelo=model.relative_to(ROOT).as_posix(),
                         quadro=enquadramento(model))
            if universe:
                entry["universo"] = universe
            entries.append(entry)
    frame.release()
    prog.release()
    ctx.release()
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
    (DEST / "catalogo.js").write_text("window.CHAVEIROS_EM_CAMADAS = " + data + ";\n", encoding="utf8")
    print(f"{len(entries)} modelos e miniaturas")


if __name__ == "__main__":
    main()

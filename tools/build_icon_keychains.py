"""Build four-layer bead charms for the site's universe icons and the local kit showcase."""
import json
from collections import defaultdict
from math import gcd
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor

from build_keychains import GLB, PITCH, ROOT, bead_geometry, finish_maps, wire


def read_catalog(path, variable):
    source = path.read_text(encoding="utf8")
    return json.loads(source.split("window." + variable + " = ", 1)[1].strip().removesuffix(";"))


def icon_beads(path, pixel):
    im = Image.open(path).convert("RGBA")
    return image_beads(im, pixel)


def image_beads(im, pixel):
    im = im.crop(im.getchannel("A").getbbox())
    if pixel:
        # Recover native pixels from nearest-neighbour scaled sprites.
        arr = np.asarray(im)
        xs = np.flatnonzero((arr[:, 1:] != arr[:, :-1]).any(axis=(0, 2))) + 1
        ys = np.flatnonzero((arr[1:] != arr[:-1]).any(axis=(1, 2))) + 1
        scale = gcd(im.width, im.height, *xs, *ys)
        im = im.resize((im.width // scale, im.height // scale), Image.Resampling.NEAREST)
    im.thumbnail((32, 32), Image.Resampling.NEAREST if pixel else Image.Resampling.LANCZOS)
    mask = np.asarray(im.getchannel("A")) >= 128
    yy, xx = np.nonzero(mask)
    colors = np.asarray(im.convert("RGB"))[yy, xx]
    # Quantize only opaque pixels; transparency must not darken the edge.
    limited = Image.fromarray(colors.reshape(1, -1, 3)).quantize(colors=32, dither=Image.Dither.NONE)
    return [(int(x), int(y), tuple(map(int, rgb))) for x, y, rgb
            in zip(xx, yy, np.asarray(limited.convert("RGB"))[0])]


def build(path, name, beads, finishes):
    """Build a normal single-layer bead charm matching the original catalog geometry."""
    glb = GLB()
    glb.add_finishes(finishes)
    glb.doc["scenes"][0]["name"] = name
    front, back = bead_geometry(glb, whole=False)
    min_x = min(x for x, _, _ in beads)
    max_x = max(x for x, _, _ in beads)
    width = max_x - min_x + 1
    half_width = (min_x + max_x) / 2
    height = max(y for _, y, _ in beads) + 1
    # Hang the charm from an actual top bead near its horizontal centre.
    attach = min(beads, key=lambda b: b[1] + .40 * abs(b[0] - half_width))
    ax, ay = attach[0] - half_width, height - attach[1]

    groups = defaultdict(list)
    for x, y, color in beads:
        groups[color].append(((x - half_width) * PITCH, (height - y) * PITCH, 0.0))

    for rgb, xy in groups.items():
        hexcolor = "%02x%02x%02x" % tuple(rgb)
        material = glb.material("Polímero #" + hexcolor, rgb, 0, .44)
        glb.part("Frente " + hexcolor, front, material, xy)
    backing = glb.material("Verso preto acetinado", (22, 22, 24), 0, .56)
    glb.part("Verso preto", back, backing, [p for xy in groups.values() for p in xy])

    steel = glb.material("Aço escovado", (212, 217, 224), .97, .265)
    for i, angle in enumerate((86, 8, 81)):
        wire(glb, "Elo " + str(i + 1), (ax, ay + 1 + i * 1.64, 0), 1.04, 1.06, .119, angle, steel)
    radius = float(np.clip(width * .245, 3.8, 5.5))
    wire(glb, "Argola dupla", (ax, ay + 5.18 + radius, 0), radius, radius, .22, -7, steel, split=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    glb.save(path)


def main():
    finishes = finish_maps()
    count = 0
    for universe in read_catalog(ROOT / "assets/universos-dados.js", "UNIVERSOS"):
        for item in universe["itens"]:
            src = ROOT / item["src"]
            build(src.with_suffix(".glb"), item["nome"], icon_beads(src, item["pixel"]), finishes)
            count += 1
    print(f"Seu universo: {count} GLBs")

    kit = ROOT / "kit-referencias"
    manifest = kit / "biblioteca/vitrine-dados.js"
    if manifest.exists():
        count = 0
        for category in read_catalog(manifest, "VITRINE"):
            for index, item in enumerate(category["itens"], 1):
                palette = {k: ImageColor.getrgb(v) for k, v in item["pal"].items()}
                beads = [(x, y, palette[c]) for y, row in enumerate(item["map"])
                         for x, c in enumerate(row) if c != "."]
                path = kit / "modelos-3d" / category["id"] / f"{index}.glb"
                build(path, item["n"], beads, finishes)
                count += 1
        print(f"Vitrine local: {count} GLBs")


if __name__ == "__main__":
    main()

"""Build the selected references for the public catalog and its 3D detail boards."""
import json

import moderngl
from PIL import Image, ImageDraw

from build_icon_keychains import ROOT, build, finish_maps, image_beads
from build_layer_showcase import enquadramento, thumbnail
from render_keychains import FRAGMENT, VERTEX

LIBRARY = ROOT / "kit-referencias/biblioteca"
OUTPUT = ROOT / "assets/selecao"
SOURCES = [
    ("1-pixel/pokemon-menu", "*.png", "Pokémon", "Pixel · miçanga"),
    ("1-pixel/sonic", "sonic-sonic-correndo-direita-1.png", "Sonic", "Pixel · miçanga"),
    ("1-pixel/south-park", "*.png", "South Park", "Pixel · miçanga"),
    ("4-acrilico/sonic", "*.webp", "Sonic", "Acrílico · desenho"),
    ("4-acrilico/sanrio", "*.webp", "Sanrio", "Acrílico · desenho"),
]

# One complete front-facing idle pose from each sprite sheet.
POSES = {
    "eric-cartman-extended": ((12, 73, 54, 116), "Eric Cartman"),
    "jerome-chef-mcelroy": ((8, 75, 57, 149), 'Jerome “Chef” McElroy'),
    "kenny-mccormick": ((20, 106, 58, 149), "Kenny McCormick"),
    "kyle-broflovski-extended": ((20, 62, 55, 105), "Kyle Broflovski"),
    "stan-marsh": ((22, 62, 57, 105), "Stan Marsh"),
}


def main():
    finishes = finish_maps()
    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    frame = ctx.simple_framebuffer((576, 576), components=4)
    entries = []
    for folder, pattern, series, style in SOURCES:
        files = sorted((LIBRARY / folder).glob(pattern))
        if not files:
            raise FileNotFoundError(LIBRARY / folder / pattern)
        for source in files:
            pixel = folder.startswith("1-pixel/")
            name = source.stem.replace("-", " ").title()
            with Image.open(source) as original:
                art = original.convert("RGBA")
            if series == "South Park":
                box, name = POSES[source.stem]
                art = art.crop(box)
                ImageDraw.floodfill(art, (0, 0), (0, 0, 0, 0))
            elif series == "Sonic" and pixel:
                name = "Sonic correndo"
            elif series == "Pokémon" and source.stem == "umbreon":
                # The source has a near-black matte connected to the outside.
                ImageDraw.floodfill(art, (0, 0), (0, 0, 0, 0))
            model = OUTPUT / folder / (source.stem + ".glb")
            build(model, name, image_beads(art, pixel), finishes)
            thumbnail(model, ctx, program, frame)
            entries.append(dict(nome=name, serie=series, formato=style,
                                modelo=model.relative_to(ROOT).as_posix(), quadro=enquadramento(model)))
    frame.release()
    program.release()
    ctx.release()
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
    (OUTPUT / "catalogo.js").write_text("window.SELECAO_CHAVEIROS = " + data + ";\n", encoding="utf8")
    print(f"{len(entries)} modelos da seleção.")


if __name__ == "__main__":
    main()

"""Render a 360-degree MP4 alongside each instanced four-layer GLB."""
from pathlib import Path
import json
import shutil
import sys

import moderngl

from build_keychains import ROOT
from render_keychains import VERTEX, FRAGMENT, KeychainScene
from render_expositor_videos import BACK_VERTEX, BACK_FRAGMENT, dominant_hue, encode


def main():
    paths = [Path(p) for p in sys.argv[1:]]
    if not paths:
        data = (ROOT / "assets/quatro-camadas/catalogo.js").read_text(encoding="utf8")
        paths = [ROOT / item["modelo"] for item in json.loads(data.split(" = ", 1)[1].strip().rstrip(";"))]
        paths.extend(sorted((ROOT / "assets/animes").glob("*/*.glb")))
    ctx = moderngl.create_standalone_context()
    shader = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    bg = ctx.program(vertex_shader=BACK_VERTEX, fragment_shader=BACK_FRAGMENT)
    triangle = ctx.vertex_array(bg, [])
    for i, path in enumerate(paths, 1):
        out = path.with_suffix(".giro.mp4")
        kit = ROOT / "kit-referencias/animes" / path.parent.name
        copy_to_kit = path.parent.parent.resolve() == ROOT / "assets/animes" and kit.is_dir()
        if out.exists() and out.stat().st_mtime >= path.stat().st_mtime:
            if copy_to_kit:
                shutil.copy2(out, kit / out.name)
            continue
        scene = KeychainScene(path, ctx, shader)
        try:
            encode(scene, ctx, bg, triangle, "giro", (480, 480), dominant_hue(scene),
                   path.parent, stem=out.stem, save_poster=False)
        finally:
            scene.release()
        if copy_to_kit:
            shutil.copy2(out, kit / out.name)
        if i == 1 or i % 10 == 0 or i == len(paths):
            print(f"{i}/{len(paths)} {path}", flush=True)
    triangle.release()
    bg.release()
    shader.release()
    ctx.release()


if __name__ == "__main__":
    main()

"""Render dramatic 3/4 side-angle 3D perspective studio portraits for the #elenco showcase.

Uso: python tools/render_palco_lado.py                 (os 10 clássicos de assets/3d)
     python tools/render_palco_lado.py --catalogo      (os chaveiros gerados de assets/selecao/catalogo.js)
     python tools/render_palco_lado.py --catalogo chucky goku   (só os do catálogo cujo id contém um dos termos)
O id do catálogo é o caminho do .glb sem "assets/" e sem ".glb", com "/" -> "-" (o mesmo de mostruario-camadas.js).
"""

import json
import sys
from pathlib import Path
import moderngl
import numpy as np
from PIL import Image

from render_keychains import DIR, ROOT, KeychainScene, FRAGMENT

IDS = [
    "raposa", "panda", "guaxinim", "astronauta", "visitante",
    "robo", "dragao", "gato", "guardiao", "aventureiro",
]
OUT_HERO = ROOT / "assets/palco/destaque"
OUT_CARD = ROOT / "assets/palco/card"

# True perspective shader so the 3/4 side angle reveals bead thickness and depth dramatically
PERSP_VERTEX = """
#version 330
in vec3 pos, normal, offset;
in vec2 uv;
uniform mat3 rotation;
uniform vec3 center;
uniform float size;
uniform float aspect;
uniform float camDist;
out vec3 N;
out vec3 point;
out vec2 st;
void main() {
    vec3 p = rotation * (pos + offset - center) / size;
    float z = max(0.35, camDist - p.z);
    float persp = camDist / z;
    gl_Position = vec4((p.x * persp) / aspect, p.y * persp, -p.z * 0.12, 1.0);
    N = rotation * normal;
    point = p;
    st = uv;
}
"""


def rot3d(yaw, pitch=0.0, roll=0.0):
    ay, ap, ar = np.deg2rad([yaw, pitch, roll])
    cy, sy = np.cos(ay), np.sin(ay)
    cp, sp = np.cos(ap), np.sin(ap)
    cr, sr = np.cos(ar), np.sin(ar)
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], "f4")
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], "f4")
    rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]], "f4")
    return rz @ rx @ ry


def catalogo(termos=()):
    texto = (ROOT / "assets/selecao/catalogo.js").read_text(encoding="utf-8")
    itens = json.loads(texto[texto.index("["):texto.rindex("]") + 1])
    saida = []
    for it in itens:
        cid = it["modelo"][len("assets/"):-len(".glb")].replace("/", "-")
        if termos and not any(t in cid for t in termos):
            continue
        saida.append((cid, ROOT / it["modelo"]))
    return saida


def main():
    if "--catalogo" in sys.argv:
        alvos = catalogo([a for a in sys.argv[1:] if a != "--catalogo"])
    else:
        alvos = [(key, DIR / f"{key}.glb") for key in IDS]
    OUT_HERO.mkdir(parents=True, exist_ok=True)
    OUT_CARD.mkdir(parents=True, exist_ok=True)

    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    prog = ctx.program(vertex_shader=PERSP_VERTEX, fragment_shader=FRAGMENT)

    hero_rsize = (950, 1200)
    hero_out = (760, 960)
    card_rsize = (525, 750)
    card_out = (420, 600)

    fbo_hero = ctx.simple_framebuffer(hero_rsize, components=4)
    fbo_card = ctx.simple_framebuffer(card_rsize, components=4)

    for key, glb in alvos:
        scene = KeychainScene(glb, ctx, prog)
        try:
            # 1. Hero 3/4 side-angle dramatic close-up (turned facing right, showing side bead depth)
            fbo_hero.use()
            ctx.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
            prog["camDist"].value = 2.65
            target_h = scene.center.copy()
            target_h[1] -= scene.height * 0.145
            target_h[0] += scene.height * 0.015
            scene.draw(
                target_h,
                rot3d(48.0, -7.0, -2.0),
                scene.size * 0.66,
                aspect=hero_rsize[0] / hero_rsize[1],
                tint=(1.04, 0.98, 1.12),
                sweep=-0.26,
            )
            im_h = Image.frombytes("RGBA", hero_rsize, fbo_hero.read(components=4, alignment=1))
            im_h = im_h.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize(hero_out, Image.Resampling.LANCZOS)
            im_h.save(OUT_HERO / f"{key}.webp", quality=92, method=5)

            # 2. Full standing 3/4 side-angle card render (with metal ring & chain)
            fbo_card.use()
            ctx.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
            prog["camDist"].value = 3.2
            target_c = scene.center.copy()
            scene.draw(
                target_c,
                rot3d(40.0, 5.0, 0.0),
                scene.size * 1.08,
                aspect=card_rsize[0] / card_rsize[1],
                tint=(1.02, 1.0, 1.08),
                sweep=-0.18,
            )
            im_c = Image.frombytes("RGBA", card_rsize, fbo_card.read(components=4, alignment=1))
            im_c = im_c.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize(card_out, Image.Resampling.LANCZOS)
            im_c.save(OUT_CARD / f"{key}.webp", quality=90, method=5)
            print(f"Rendered perspective 3/4 side views: {key}")
        finally:
            scene.release()

    fbo_hero.release()
    fbo_card.release()
    prog.release()
    ctx.release()
    print(f"Done rendering {len(alvos)} perspective side-angle portraits!")


if __name__ == "__main__":
    main()

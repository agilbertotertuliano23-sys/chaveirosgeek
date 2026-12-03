"""Render seamless, silent product loops from the same GLBs used in the expositor."""

from colorsys import rgb_to_hsv, hsv_to_rgb
from math import cos, pi, sin
from pathlib import Path
import json
import subprocess
import sys

import moderngl
import numpy as np
from PIL import Image

from render_keychains import DIR, VERTEX, FRAGMENT, KeychainScene, rotation

FPS = 24
FRAMES = 72
VIEW_SHOTS = {
    "frente": (320, 320),
    "direita": (320, 320),
    "esquerda": (320, 320),
    "verso": (320, 320),
    "topo": (320, 320),
    "base": (320, 320),
}
LEGACY_SHOTS = {"giro": (512, 288), "contas": (320, 320), "argola": (320, 320)}
SHOTS = VIEW_SHOTS
DEST = DIR / "filmes"

BACK_VERTEX = """
#version 330
out vec2 uv;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, .99, 1.);
}
"""
BACK_FRAGMENT = """
#version 330
in vec2 uv;
uniform vec3 accent;
uniform vec2 origin;
uniform float studioLift;
out vec4 color;
void main() {
    float vig = 1.0 - 0.34 * length((uv - vec2(0.5)) * vec2(1.15, 1.15));
    float glow = exp(-3.4 * length((uv - origin) * vec2(.95, 1.08)));
    float fill = exp(-4.2 * distance(uv, 1.0 - origin));
    vec3 neutral = vec3(0.215, 0.210, 0.210) * clamp(vig, 0.72, 1.05);
    vec3 dark = vec3(.046, .045, .055);
    vec3 baseBg = mix(dark, neutral, studioLift);
    vec3 studio = baseBg + glow * (accent * mix(.44, .11, studioLift) + .04)
                         + fill * accent.brg * mix(.11, .035, studioLift);
    color = vec4(studio, 1.);
}
"""


def rotation_3d(yaw, pitch=0.0, roll=0.0):
    ay, ap, ar = np.deg2rad([yaw, pitch, roll])
    cy, sy = np.cos(ay), np.sin(ay)
    cp, sp = np.cos(ap), np.sin(ap)
    cr, sr = np.cos(ar), np.sin(ar)
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], "f4")
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], "f4")
    rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]], "f4")
    return rz @ rx @ ry


def dominant_hue(scene):
    weights = np.zeros(36)
    for _, count, mat in scene.groups:
        pbr = mat["pbrMetallicRoughness"]
        if pbr["metallicFactor"] > .5:
            continue
        rgb = np.power(pbr["baseColorFactor"][:3], 1/2.2)
        hue, saturation, brightness = rgb_to_hsv(*rgb)
        weights[round(hue*36) % 36] += count*saturation**2*brightness**2
    return np.argmax(weights)/36


def camera(scene, shot, phase):
    center = scene.center.copy()
    if shot == "frente":
        return center, rotation_3d(14 * sin(phase), 3 * cos(phase), 1.8 * sin(phase)), scene.size * 1.12
    if shot == "direita":
        return center, rotation_3d(-58 + 14 * sin(phase), 7 + 4 * cos(phase), 1.5 * sin(phase)), scene.size * 1.10
    if shot == "esquerda":
        return center, rotation_3d(58 + 14 * sin(phase), -6 + 4 * cos(phase), -1.5 * sin(phase)), scene.size * 1.10
    if shot == "verso":
        return center, rotation_3d(166 + 18 * cos(phase), 5 + 4 * sin(phase), 1.5 * sin(phase)), scene.size * 1.12
    if shot == "topo":
        return center, rotation_3d(20 * sin(phase) + 18 * cos(phase), 58 + 7 * cos(phase), 2 * sin(phase)), scene.size * 0.94
    if shot == "base":
        return center, rotation_3d(-24 * cos(phase) - 18 * sin(phase), -54 + 7 * cos(phase), -2 * sin(phase)), scene.size * 0.96
    if shot == "giro":
        return center, rotation(np.rad2deg(phase)+9, 3*sin(phase)), scene.size*1.03
    if shot == "contas":
        center[0] += scene.height*.047*sin(phase)
        center[1] -= scene.height*(.22+.026*cos(phase))
        return center, rotation(12+24*sin(phase), -5+3*cos(phase)), scene.size*(.465+.025*cos(phase))
    center = scene.ring_center.copy()
    center[1] -= scene.ring_radius*.43
    return center, rotation(23+32*sin(phase), -7+5*cos(phase)), scene.ring_radius*(1.66+.06*cos(phase))


def encode(scene, ctx, bg, triangle, shot, resolution, hue, directory, *, stem=None, save_poster=True):
    stem = stem or shot
    output = directory/(stem+".mp4")
    w,h = resolution
    temp = directory/(stem+".partial.mp4")
    # A higher-resolution framebuffer gives the bead holes clean edges after scaling.
    render_size = (w*5//4,h*5//4)
    frame = ctx.simple_framebuffer(render_size, components=3)
    phase_offsets = {
        "frente": 0.0,
        "direita": 0.05,
        "esquerda": 0.10,
        "verso": 0.15,
        "topo": 0.42,
        "base": 0.08,
        "giro": 0.0,
        "contas": 0.085,
        "argola": 0.48,
    }
    phase_offset = phase_offsets.get(shot, 0.0)
    is_view_shot = shot in VIEW_SHOTS
    accent = hsv_to_rgb((hue+phase_offset)%1, .52 if is_view_shot else (.73 if shot!="argola" else .55), .92)
    bg["accent"].value = accent
    if "studioLift" in bg:
        bg["studioLift"].value = 1.0 if is_view_shot else 0.0
    tint = np.array(accent)*.38+.82 if is_view_shot else np.array(accent)*.86+.58
    cmd = ["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo",
           "-pix_fmt","rgb24","-s",f"{render_size[0]}x{render_size[1]}","-r",str(FPS),
           "-i","pipe:0","-an","-vf",f"vflip,scale={w}:{h}:flags=lanczos",
           "-c:v","libx264","-preset","veryfast","-crf","22","-threads","2",
           "-pix_fmt","yuv420p","-movflags","+faststart",str(temp)]
    try:
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
            for i in range(FRAMES):
                phase = 2*pi*i/FRAMES
                frame.use()
                ctx.clear(depth=1)
                ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
                bg["origin"].value = (.26+.14*sin(phase), .78+.08*cos(phase))
                triangle.render(vertices=3)
                ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
                target,turn,size = camera(scene,shot,phase)
                scene.draw(target,turn,size,w/h,tint,sweep=.46*sin(phase+.4))
                pixels = frame.read(components=3,alignment=1)
                if i==0 and save_poster:
                    poster = Image.frombytes("RGB",render_size,pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                    poster.resize(resolution,Image.Resampling.LANCZOS).save(directory/(shot+".webp"),quality=87)
                encoder.stdin.write(pixels)
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError(f"Falha ao codificar {output}")
        temp.replace(output)
    finally:
        frame.release()
        temp.unlink(missing_ok=True)


def main():
    ctx = moderngl.create_standalone_context()
    prog = ctx.program(vertex_shader=VERTEX,fragment_shader=FRAGMENT)
    bg = ctx.program(vertex_shader=BACK_VERTEX,fragment_shader=BACK_FRAGMENT)
    triangle = ctx.vertex_array(bg,[])
    args = [a for a in sys.argv[1:] if a != "--force"]
    force = "--force" in sys.argv[1:]
    assets = DIR.parent
    def mostruario_paths():
        source = (assets/"selecao/catalogo.js").read_text(encoding="utf8")
        rows = json.loads(source.split(" = ", 1)[1].strip().removesuffix(";"))
        return [assets.parent/row["modelo"] for row in rows]
    if args == ["--mostruario"]:
        paths = mostruario_paths()
    elif len(args) == 2 and args[0] == "--mostruario-slice":
        all_m = mostruario_paths()
        idx_s, total_s = map(int, args[1].split("/"))
        paths = [p for i, p in enumerate(all_m) if i % total_s == idx_s]
    elif args == ["--all"]:
        paths = sorted(DIR.glob("*.glb")) + mostruario_paths()
    else:
        paths = [DIR/(k+".glb") for k in args] or sorted(DIR.glob("*.glb"))
    for i,path in enumerate(paths,1):
        key = path.stem if path.parent == DIR else "-".join(path.relative_to(DIR.parent).with_suffix("").parts)
        directory = DEST/key
        directory.mkdir(parents=True,exist_ok=True)
        scene = KeychainScene(path,ctx,prog)
        try:
            hue = dominant_hue(scene)
            for shot,resolution in SHOTS.items():
                if force or not all((directory/(shot+ext)).is_file() and (directory/(shot+ext)).stat().st_mtime >= path.stat().st_mtime for ext in (".mp4",".webp")):
                    encode(scene,ctx,bg,triangle,shot,resolution,hue,directory)
        finally:
            scene.release()
        print(f"{i}/{len(paths)}  {key}",flush=True)
    triangle.release()
    bg.release()
    prog.release()
    ctx.release()


if __name__=="__main__":
    main()

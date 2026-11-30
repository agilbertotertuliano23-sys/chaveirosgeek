"""Render seamless, silent product loops from the same GLBs used in the expositor."""

from colorsys import rgb_to_hsv, hsv_to_rgb
from math import cos, pi, sin
from pathlib import Path
import subprocess
import sys

import moderngl
import numpy as np
from PIL import Image

from render_keychains import DIR, VERTEX, FRAGMENT, KeychainScene, rotation

FPS = 24
FRAMES = 96
SHOTS = {"giro": (512, 288), "contas": (320, 320), "argola": (320, 320)}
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
out vec4 color;
void main() {
    float glow = exp(-3.1 * length((uv-origin)*vec2(.92,1.1)));
    float fill = exp(-4.0 * distance(uv,1.0-origin));
    vec3 studio = vec3(.046,.045,.055) + glow*(accent*.44+.07) + fill*accent.brg*.11;
    color = vec4(studio,1.);
}
"""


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
    if shot == "giro":
        return center, rotation(np.rad2deg(phase)+9, 3*sin(phase)), scene.size*1.03
    if shot == "contas":
        center[0] += scene.height*.047*sin(phase)
        center[1] -= scene.height*(.22+.026*cos(phase))
        return center, rotation(12+24*sin(phase), -5+3*cos(phase)), scene.size*(.465+.025*cos(phase))
    center = scene.ring_center.copy()
    center[1] -= scene.ring_radius*.43
    return center, rotation(23+32*sin(phase), -7+5*cos(phase)), scene.ring_radius*(1.66+.06*cos(phase))


def encode(scene, ctx, bg, triangle, shot, resolution, hue, directory):
    output = directory/(shot+".mp4")
    w,h = resolution
    temp = directory/(shot+".partial.mp4")
    # A higher-resolution framebuffer gives the bead holes clean edges after scaling.
    render_size = (w*5//4,h*5//4)
    frame = ctx.simple_framebuffer(render_size, components=3)
    phase_offset = {"giro": 0, "contas": .085, "argola": .48}[shot]
    accent = hsv_to_rgb((hue+phase_offset)%1, .73 if shot!="argola" else .55, .94)
    bg["accent"].value = accent
    tint = np.array(accent)*.86+.58
    cmd = ["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo",
           "-pix_fmt","rgb24","-s",f"{render_size[0]}x{render_size[1]}","-r",str(FPS),
           "-i","pipe:0","-an","-vf",f"vflip,scale={w}:{h}:flags=lanczos",
           "-c:v","libx264","-preset","veryfast","-crf","21","-threads","2",
           "-pix_fmt","yuv420p","-movflags","+faststart",str(temp)]
    try:
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
            for i in range(FRAMES):
                phase = 2*pi*i/FRAMES
                frame.use()
                ctx.clear(depth=1)
                ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
                bg["origin"].value = (.23+.13*sin(phase), .80+.08*cos(phase))
                triangle.render(vertices=3)
                ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
                target,turn,size = camera(scene,shot,phase)
                scene.draw(target,turn,size,w/h,tint,sweep=.46*sin(phase+.4))
                pixels = frame.read(components=3,alignment=1)
                if i==0:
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
    paths = [DIR/(k+".glb") for k in sys.argv[1:]] or sorted(DIR.glob("*.glb"))
    for i,path in enumerate(paths,1):
        directory = DEST/path.stem
        directory.mkdir(parents=True,exist_ok=True)
        scene = KeychainScene(path,ctx,prog)
        try:
            hue = dominant_hue(scene)
            for shot,resolution in SHOTS.items():
                if not all((directory/(shot+ext)).is_file() for ext in (".mp4",".webp")):
                    encode(scene,ctx,bg,triangle,shot,resolution,hue,directory)
        finally:
            scene.release()
        print(f"{i}/{len(paths)}  {path.stem}",flush=True)
    triangle.release()
    bg.release()
    prog.release()
    ctx.release()


if __name__=="__main__":
    main()

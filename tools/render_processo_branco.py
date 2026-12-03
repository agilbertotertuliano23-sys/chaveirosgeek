"""Render 3D stop-motion process videos on a pure white studio background (#FFFFFF)
using the sleek single-layer GLB keychains."""

from math import cos, pi, sin
from pathlib import Path
import subprocess

import moderngl
import numpy as np
from PIL import Image

from render_keychains import DIR, ROOT, unpack

FPS = 30
RES = (960, 600)
OUT_DIR = ROOT / "assets/processo-branco"

WHITE_VERTEX = """
#version 330
in vec3 pos, normal, offset;
in vec2 uv;
uniform mat3 rotation;
uniform vec3 center;
uniform float size;
uniform float aspect;
uniform float scale;
uniform vec3 shift;
out vec3 N;
out vec3 point;
out vec2 st;
void main() {
    vec3 p = rotation * (pos * scale + offset + shift - center) / size;
    gl_Position = vec4(p.x / aspect, p.y, -p.z * 0.10, 1.0);
    N = rotation * normal;
    point = p;
    st = uv;
}
"""

WHITE_FRAGMENT = """
#version 330
in vec3 N;
in vec3 point;
in vec2 st;
uniform vec3 base;
uniform float metal;
uniform float sweep;
uniform float glossBoost;
uniform float rough, strength;
uniform sampler2D micro, roughmap;
out vec4 color;
void main() {
    vec3 n = normalize(N);
    vec3 q1 = dFdx(point), q2 = dFdy(point);
    vec2 t1 = dFdx(st), t2 = dFdy(st);
    vec3 tx = cross(q2, n) * t1.x + cross(n, q1) * t2.x;
    vec3 ty = cross(q2, n) * t1.y + cross(n, q1) * t2.y;
    float inv = inversesqrt(max(0.000000001, max(dot(tx, tx), dot(ty, ty))));
    vec3 mapped = texture(micro, st).rgb * 2.0 - 1.0;
    n = normalize(n * mapped.z + (tx * mapped.x + ty * mapped.y) * strength * inv);

    vec3 light = normalize(vec3(-0.45 + sweep, 0.78, 1.0));
    vec3 fillLight = normalize(vec3(0.65, -0.25, 0.75));
    float diff = max(dot(n, light), 0.0);
    float fill = max(dot(n, fillLight), 0.0);
    float rgh = max(0.08, rough * texture(roughmap, st).g - glossBoost * 0.25);
    float spec = pow(max(dot(n, normalize(light + vec3(0.0, 0.0, 1.0))), 0.0), mix(140.0, 22.0, rgh));
    vec3 r = reflect(vec3(0.0, 0.0, -1.0), n);
    float softbox = smoothstep(0.10, 0.48, abs(r.x) - r.y * 0.18);
    float rim = pow(1.0 - abs(n.z), 2.8);

    // Bright studio illumination tuned for pure white backdrop (#FFFFFF)
    vec3 plastic = base * (0.52 + 0.56 * diff + 0.18 * fill) + vec3((0.08 + glossBoost * 0.16) * spec + 0.04 * rim);
    vec3 steel = vec3(0.28, 0.30, 0.34) + softbox * vec3(0.68, 0.70, 0.74)
                 + vec3(0.14 * max(n.y, 0.0)) + spec * 0.55 - 0.08 * rgh;
    vec3 col = mix(plastic, steel, metal);
    color = vec4(pow(max(col, vec3(0.0)), vec3(1.0 / 2.2)), 1.0);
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


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * pow(t - 1.0, 3) + c1 * pow(t - 1.0, 2)


class AnimKeychain:
    """Loads a GLB with mutable per-instance offset buffers for real 3D stop-motion."""
    def __init__(self, path, ctx, prog):
        self.prog = prog
        self.parts = []
        self.resources = []
        raw_parts, self.textures = unpack(path, ctx)
        minima, maxima = [], []
        for idx, (pos, normals, uv, indices, offsets, mat) in enumerate(raw_parts):
            vb = ctx.buffer(np.c_[pos, normals, uv].astype("f4").tobytes())
            ib = ctx.buffer(indices.tobytes())
            base_off = offsets.astype("f4").copy()
            ob = ctx.buffer(reserve=max(12, base_off.nbytes), dynamic=True)
            ob.write(base_off.tobytes())
            vao = ctx.vertex_array(prog, [(vb, "3f 3f 2f", "pos", "normal", "uv"), (ob, "3f/i", "offset")], ib, index_element_size=2)
            self.resources.extend([vao, vb, ib, ob])
            pbr = mat["pbrMetallicRoughness"]
            is_metal = pbr["metallicFactor"] > 0.5
            is_back = (not is_metal) and (sum(pbr["baseColorFactor"][:3]) < 0.03) and len(base_off) > 30
            self.parts.append({
                "vao": vao,
                "ob": ob,
                "base_offsets": base_off,
                "mat": mat,
                "is_metal": is_metal,
                "is_back": is_back,
                "min": pos.min(axis=0) + base_off.min(axis=0),
                "max": pos.max(axis=0) + base_off.max(axis=0),
            })
            minima.append(self.parts[-1]["min"])
            maxima.append(self.parts[-1]["max"])
        lo, hi = np.min(minima, axis=0), np.max(maxima, axis=0)
        self.lo, self.hi = lo, hi
        self.center = (lo + hi) / 2.0
        self.height = float(hi[1] - lo[1])
        self.size = float(max(hi - lo) * 0.56)
        self.metals = [p for p in self.parts if p["is_metal"]]
        self.beads = [p for p in self.parts if not p["is_metal"]]
        self.top_bead_y = max(p["max"][1] for p in self.beads)
        self.bead_center = (
            np.min([p["min"] for p in self.beads], axis=0) +
            np.max([p["max"] for p in self.beads], axis=0)
        ) / 2.0
        prog["micro"].value = 0
        prog["roughmap"].value = 1

    def draw_part(self, part, count=None, shift=(0.0, 0.0, 0.0), scale=1.0, gloss=0.0):
        n = len(part["base_offsets"]) if count is None else count
        if n <= 0:
            return
        prog = self.prog
        mat = part["mat"]
        m = mat["pbrMetallicRoughness"]
        self.textures[mat["normalTexture"]["index"]].use(0)
        self.textures[m["metallicRoughnessTexture"]["index"]].use(1)
        prog["strength"].value = mat["normalTexture"]["scale"]
        prog["rough"].value = m["roughnessFactor"]
        prog["base"].value = tuple(m["baseColorFactor"][:3])
        prog["metal"].value = m["metallicFactor"]
        prog["shift"].value = tuple(float(v) for v in shift)
        prog["scale"].value = float(scale)
        prog["glossBoost"].value = float(gloss)
        part["vao"].render(instances=n)

    def set_camera(self, target, rotation_matrix, size, aspect, sweep=0.0):
        prog = self.prog
        prog["center"].value = tuple(float(v) for v in target)
        prog["rotation"].write(rotation_matrix.T.tobytes())
        prog["size"].value = float(size)
        prog["aspect"].value = float(aspect)
        prog["sweep"].value = float(sweep)

    def release(self):
        for r in self.resources + self.textures:
            r.release()


def start_encoder(out_path, render_size, resolution):
    temp = out_path.with_suffix(".partial.mp4")
    w, h = resolution
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{render_size[0]}x{render_size[1]}", "-r", str(FPS),
        "-i", "pipe:0", "-an",
        "-vf", f"vflip,scale={w}:{h}:flags=lanczos",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp)
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE), temp


def render_montagem(ctx, prog):
    """Video 01: Bead-by-bead 3D stop-motion assembly on pure white #FFFFFF."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / "processo-01-montagem.mp4"
    out_webp = OUT_DIR / "processo-01-montagem.webp"
    scene = AnimKeychain(DIR / "raposa.glb", ctx, prog)
    w, h = RES
    rsize = (w * 5 // 4, h * 5 // 4)
    fbo = ctx.simple_framebuffer(rsize, components=3)
    frames = 150  # 5s @ 30fps

    # Compute per-bead drop schedule (bottom-to-top wave with subtle x sweep)
    bead_min_y = min(p["base_offsets"][:, 1].min() for p in scene.beads)
    bead_max_y = max(p["base_offsets"][:, 1].max() for p in scene.beads)
    bead_min_x = min(p["base_offsets"][:, 0].min() for p in scene.beads)
    bead_max_x = max(p["base_offsets"][:, 0].max() for p in scene.beads)
    yrange = max(1e-5, bead_max_y - bead_min_y)
    xrange = max(1e-5, bead_max_x - bead_min_x)

    schedules = []
    for p in scene.beads:
        offs = p["base_offsets"]
        yn = (offs[:, 1] - bead_min_y) / yrange
        xn = (offs[:, 0] - bead_min_x) / xrange
        # Back layer appears smoothly alongside the beads
        t_start = 0.04 + 0.62 * (yn * 0.78 + xn * 0.22)
        schedules.append(t_start)

    enc, temp = start_encoder(out_mp4, rsize, RES)
    try:
        for i in range(frames):
            t = i / (frames - 1)
            fbo.use()
            ctx.clear(1.0, 1.0, 1.0, depth=1.0)
            ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
            yaw = -24.0 + 42.0 * smoothstep(t)
            pitch = 26.0 - 16.0 * smoothstep(t)
            zoom = scene.size * (0.86 + 0.16 * smoothstep(t))
            target = scene.bead_center * (1.0 - 0.35 * smoothstep(max(0.0, (t - 0.65) / 0.35))) + scene.center * (0.35 * smoothstep(max(0.0, (t - 0.65) / 0.35)))
            scene.set_camera(target, rot3d(yaw, pitch, 1.5 * sin(2 * pi * t)), zoom, w / h, sweep=0.25 * sin(2 * pi * t))

            for p, t_starts in zip(scene.beads, schedules):
                offs = p["base_offsets"]
                local_t = (t - t_starts) / 0.14
                visible = local_t > 0.0
                if not np.any(visible):
                    continue
                cur = offs[visible].copy()
                lt = np.clip(local_t[visible], 0.0, 1.0)
                # Drop cleanly from above with elastic bounce
                drop = np.array([1.0 - ease_out_back(float(v)) for v in lt], dtype="f4")
                cur[:, 2] += drop * scene.height * 0.22
                cur[:, 1] += drop * scene.height * 0.12
                p["ob"].write(cur.tobytes())
                scene.draw_part(p, count=len(cur))

            # Hardware drops cleanly right at the end (t > 0.72)
            for m_idx, mp in enumerate(scene.metals):
                mt = (t - (0.72 + m_idx * 0.04)) / 0.12
                if mt <= 0.0:
                    continue
                e = ease_out_back(min(1.0, mt))
                scene.draw_part(mp, shift=(0.0, (1.0 - e) * scene.height * 0.18, 0.0))

            pixels = fbo.read(components=3, alignment=1)
            if i == int(frames * 0.58):
                im = Image.frombytes("RGB", rsize, pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                im.resize(RES, Image.Resampling.LANCZOS).save(out_webp, quality=90)
            enc.stdin.write(pixels)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError(f"FFmpeg failed on {out_mp4}")
        temp.replace(out_mp4)
        print(f"Rendered {out_mp4.name}")
    finally:
        fbo.release()
        scene.release()
        temp.unlink(missing_ok=True)


def render_fusao(ctx, prog):
    """Video 02: Sleek single-layer fusion & warm gloss reveal on pure white #FFFFFF."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / "processo-02-fusao.mp4"
    out_webp = OUT_DIR / "processo-02-fusao.webp"
    scene = AnimKeychain(ROOT / "assets/selecao/downloads/dragon-ball/goku-ssj.glb", ctx, prog)
    w, h = RES
    rsize = (w * 5 // 4, h * 5 // 4)
    fbo = ctx.simple_framebuffer(rsize, components=3)
    frames = 144  # 4.8s @ 30fps

    enc, temp = start_encoder(out_mp4, rsize, RES)
    try:
        for i in range(frames):
            t = i / (frames - 1)
            fbo.use()
            ctx.clear(1.0, 1.0, 1.0, depth=1.0)
            ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

            # Separate front & backing slightly, then fuse tightly with warm gloss sweep!
            sep_t = 1.0 - smoothstep(min(1.0, t / 0.48))
            fuse_flash = sin(pi * smoothstep(max(0.0, min(1.0, (t - 0.36) / 0.34))))
            yaw = -46.0 + 88.0 * smoothstep(t)
            pitch = 12.0 - 8.0 * sin(pi * t)
            zoom = scene.size * (1.16 - 0.06 * sin(pi * t))
            scene.set_camera(scene.center, rot3d(yaw, pitch, 2.0 * sin(2 * pi * t)), zoom, w / h, sweep=-0.45 + 0.95 * t)

            for p in scene.parts:
                if p["is_metal"]:
                    mt = smoothstep(max(0.0, (t - 0.45) / 0.22))
                    if mt > 0.01:
                        scene.draw_part(p, shift=(0.0, (1.0 - mt) * scene.height * 0.16, 0.0))
                elif p["is_back"]:
                    scene.draw_part(p, shift=(0.0, 0.0, -sep_t * scene.height * 0.10), gloss=fuse_flash * 0.4)
                else:
                    scene.draw_part(p, shift=(0.0, 0.0, sep_t * scene.height * 0.10), gloss=fuse_flash * 0.85)

            pixels = fbo.read(components=3, alignment=1)
            if i == int(frames * 0.55):
                im = Image.frombytes("RGB", rsize, pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                im.resize(RES, Image.Resampling.LANCZOS).save(out_webp, quality=90)
            enc.stdin.write(pixels)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError(f"FFmpeg failed on {out_mp4}")
        temp.replace(out_mp4)
        print(f"Rendered {out_mp4.name}")
    finally:
        fbo.release()
        scene.release()
        temp.unlink(missing_ok=True)


def render_argola(ctx, prog):
    """Video 03: Macro chain & brushed-steel split keyring attachment + pull-back reveal on #FFFFFF."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / "processo-03-argola.mp4"
    out_webp = OUT_DIR / "processo-03-argola.webp"
    scene = AnimKeychain(DIR / "coracao.glb", ctx, prog)
    w, h = RES
    rsize = (w * 5 // 4, h * 5 // 4)
    fbo = ctx.simple_framebuffer(rsize, components=3)
    frames = 150  # 5.0s @ 30fps

    ring_focus = scene.center.copy()
    ring_focus[1] = scene.top_bead_y + scene.height * 0.14

    enc, temp = start_encoder(out_mp4, rsize, RES)
    try:
        for i in range(frames):
            t = i / (frames - 1)
            fbo.use()
            ctx.clear(1.0, 1.0, 1.0, depth=1.0)
            ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

            # Macro on top links first, then pull back for full charm hero spin
            pull = smoothstep(max(0.0, (t - 0.48) / 0.42))
            target = ring_focus * (1.0 - pull) + scene.center * pull
            zoom = scene.size * (0.48 + 0.56 * pull)
            yaw = -28.0 + 388.0 * smoothstep(max(0.0, (t - 0.52) / 0.48)) + 34.0 * smoothstep(min(1.0, t / 0.52))
            pitch = 16.0 - 12.0 * pull
            scene.set_camera(target, rot3d(yaw, pitch, 2.0 * sin(2 * pi * t)), zoom, w / h, sweep=0.35 * sin(2 * pi * t))

            for p in scene.beads:
                scene.draw_part(p)

            for m_idx, mp in enumerate(scene.metals):
                mt = (t - (0.08 + m_idx * 0.11)) / 0.14
                if mt <= 0.0:
                    continue
                e = ease_out_back(min(1.0, mt))
                drop_y = (1.0 - e) * scene.height * 0.24
                scene.draw_part(mp, shift=(0.0, drop_y, 0.0))

            pixels = fbo.read(components=3, alignment=1)
            if i == int(frames * 0.46):
                im = Image.frombytes("RGB", rsize, pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                im.resize(RES, Image.Resampling.LANCZOS).save(out_webp, quality=90)
            enc.stdin.write(pixels)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError(f"FFmpeg failed on {out_mp4}")
        temp.replace(out_mp4)
        print(f"Rendered {out_mp4.name}")
    finally:
        fbo.release()
        scene.release()
        temp.unlink(missing_ok=True)


def render_lote(ctx, prog):
    """Video 04: Pure-white studio batch showcase (inspired by Forma Studio producao-em-lote)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = OUT_DIR / "processo-04-lote.mp4"
    out_webp = OUT_DIR / "processo-04-lote.webp"
    models = [
        DIR / "raposa.glb",
        DIR / "coracao.glb",
        DIR / "controle.glb",
        DIR / "ghost-byte.glb",
        ROOT / "assets/selecao/1-pixel/pokemon-menu/pikachu.glb",
        ROOT / "assets/selecao/downloads/dragon-ball/goku-ssj.glb",
        ROOT / "assets/selecao/downloads/ben-10/ben-10-classico.glb",
        ROOT / "assets/selecao/downloads/tartarugas-ninja/leonardo.glb",
        ROOT / "assets/selecao/downloads/scooby-doo/scooby-doo.glb",
        ROOT / "assets/selecao/4-acrilico/sanrio/hello-kitty.glb",
    ]
    scenes = [AnimKeychain(p, ctx, prog) for p in models]
    w, h = RES
    rsize = (w * 5 // 4, h * 5 // 4)
    fbo = ctx.simple_framebuffer(rsize, components=3)
    frames = 150  # 5.0s @ 30fps

    # Arrange 10 keychains in 2 clean non-overlapping diagonal rows in world space
    spacing_x = 0.132
    spacing_z = 0.175
    positions = []
    for idx in range(len(scenes)):
        row = idx // 5
        col = idx % 5
        px = (col - 2.0) * spacing_x + (0.042 if row == 1 else -0.042)
        pz = (0.5 - row) * spacing_z
        positions.append((px, 0.0, pz))

    enc, temp = start_encoder(out_mp4, rsize, RES)
    try:
        for i in range(frames):
            t = i / (frames - 1)
            fbo.use()
            ctx.clear(1.0, 1.0, 1.0, depth=1.0)
            ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

            # Smooth diagonal dolly glide across the pure white studio showcase
            cam_x = -0.13 + 0.26 * smoothstep(t)
            yaw = -20.0 + 16.0 * smoothstep(t)
            pitch = 40.0 - 5.0 * sin(pi * t)
            cam_rot = rot3d(yaw, pitch, 0.0)
            zoom = 0.185

            for idx, (sc, (px, py, pz)) in enumerate(zip(scenes, positions)):
                bob = 0.0025 * sin(2 * pi * t + idx * 0.7)
                sc.set_camera((cam_x - px, -py - bob, -pz), cam_rot, zoom, w / h, sweep=0.3 * sin(2 * pi * t))
                for p in sc.parts:
                    sc.draw_part(p, shift=(-sc.center[0], -sc.center[1], -sc.center[2]))

            pixels = fbo.read(components=3, alignment=1)
            if i == int(frames * 0.5):
                im = Image.frombytes("RGB", rsize, pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                im.resize(RES, Image.Resampling.LANCZOS).save(out_webp, quality=90)
            enc.stdin.write(pixels)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError(f"FFmpeg failed on {out_mp4}")
        temp.replace(out_mp4)
        print(f"Rendered {out_mp4.name}")
    finally:
        fbo.release()
        for sc in scenes:
            sc.release()
        temp.unlink(missing_ok=True)


def main():
    ctx = moderngl.create_standalone_context()
    prog = ctx.program(vertex_shader=WHITE_VERTEX, fragment_shader=WHITE_FRAGMENT)
    render_montagem(ctx, prog)
    render_fusao(ctx, prog)
    render_argola(ctx, prog)
    render_lote(ctx, prog)
    prog.release()
    ctx.release()
    print("All 4 white-background process videos rendered!")


if __name__ == "__main__":
    main()

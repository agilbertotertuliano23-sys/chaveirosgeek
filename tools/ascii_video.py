"""Converte um vídeo em arte ASCII colorida (caracteres na cor da imagem, fundo preto).

uso: python ascii_video.py entrada.mp4 saida.mp4 --ss 6.3 --to 17 --cols 90 [--frame 3.0 teste.png]
"""
import argparse, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

RAMP = " .'`,:;-~=+*cxoe#%&@"
FONT = "C:/Windows/Fonts/consolab.ttf"
BG = 0.18
CW, CH = 6, 11  # tamanho de cada célula (pixels no vídeo final)
SIZE, DY = 11, -1  # corpo da fonte e ajuste vertical da letra na célula (outros scripts podem trocar FONT/CW/CH/SIZE/DY)


def atlas():
    font = ImageFont.truetype(FONT, SIZE)
    masks = []
    for ch in RAMP:
        im = Image.new("L", (CW, CH), 0)
        d = ImageDraw.Draw(im)
        l, t, r, b = d.textbbox((0, 0), ch, font=font)
        d.text(((CW - (r - l)) / 2 - l, DY), ch, fill=255, font=font)
        masks.append(np.asarray(im, np.float32) / 255)
    return np.stack(masks)  # (n, CH, CW)


def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                   "-show_entries", "stream=width,height", "-of", "csv=p=0", path])
    w, h = map(int, out.decode().strip().split(",")[:2])
    return w, h


class Tone:
    """estica o contraste pelos percentis da luminância, suavizado entre quadros (sem piscar)"""
    def __init__(self, rate=0.08):
        self.lo = self.hi = None
        self.rate = rate  # 0 = contraste fixo pelo 1º quadro (bom para loop sem emenda)

    def __call__(self, lum):
        lo, hi = np.percentile(lum, 3), np.percentile(lum, 99)
        if self.lo is None:
            self.lo, self.hi = lo, hi
        self.lo += (lo - self.lo) * self.rate
        self.hi += (hi - self.hi) * self.rate
        return np.clip((lum - self.lo) / max(self.hi - self.lo, 1e-3), 0, 1)


class Key:
    """Troca o fundo chapado da cena pelo fundo da página (cor de base + textura ASCII na mesma grade).
    O fundo é reconhecido pela cor: perto do segmento entre duas cores (ex.: azul e roxo do céu)."""
    def __init__(self, spec, tile, base, W, H, thr=18.0, anchor="right"):
        self.auto = spec == "auto"
        if not self.auto:
            a, b = [np.array([float(v) for v in c.split(",")], np.float32) for c in spec.split(";")]
            self.a, self.ab = a, b - a
        self.thr = thr
        t = np.asarray(Image.open(tile).convert("RGBA"), np.float32)
        base = np.array([int(base.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
        al = t[..., 3:] / 255
        tile_rgb = t[..., :3] * al + base * (1 - al)
        th, tw = tile_rgb.shape[:2]
        # textura ancorada no canto inferior (direito ou esquerdo), como o vídeo na página
        ys = (np.arange(H) - H) % th
        xs = (np.arange(W) - W) % tw if anchor == "right" else np.arange(W) % tw
        self.plate = tile_rgb[ys][:, xs]

    def learn(self, smalls, step=26.0, still=5.0, row_tol=20.0):
        """modo auto: céu = células paradas, de cor contínua, ligadas à borda de cima.
        'parada' = movimento medido PIXEL A PIXEL e levado para a célula (cachoeira com listras descendo
        tem média de célula constante, mas pixels mexendo; o céu não mexe nem pixel a pixel)."""
        smalls, pix_std = smalls
        st = np.stack(smalls)
        self.med = np.median(st, axis=0)
        std = np.maximum(st.std(axis=0).mean(axis=2), pix_std)
        rows, cols = std.shape
        sky = np.zeros((rows, cols), bool)
        fila = [(0, c) for c in range(cols) if std[0, c] < still]
        for p in fila:
            sky[p] = True
        while fila:
            r, c = fila.pop()
            for rr, cc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if 0 <= rr < rows and 0 <= cc < cols and not sky[rr, cc] and std[rr, cc] < still \
                        and np.abs(self.med[rr, cc] - self.med[r, c]).max() < step:
                    sky[rr, cc] = True
                    fila.append((rr, cc))
        # o céu de uma linha tem uma cor só: tira o que foge da cor típica da linha (ex.: cachoeira parada)
        for r in range(rows):
            if sky[r].sum() >= 6:
                ref = np.median(self.med[r][sky[r]], axis=0)
                sky[r] &= np.abs(self.med[r] - ref).max(axis=1) < row_tol
        self.sky = sky
        return sky

    def mask(self, small):
        if self.auto:  # só troca o céu que ainda está igual ao fundo (o personagem passando por cima fica)
            return self.sky & (np.abs(small - self.med).max(axis=2) < self.thr)
        t = np.clip(((small - self.a) @ self.ab) / (self.ab @ self.ab), 0, 1)
        d = np.linalg.norm(small - (self.a + t[..., None] * self.ab), axis=2)
        return d < self.thr


def render(rgb, cols, rows, glyphs, tone, key=None, mascara=False):
    small = np.asarray(Image.fromarray(rgb).resize((cols, rows), Image.BOX), np.float32)
    img = render_cells(small, glyphs, tone)
    bg = None
    if key is not None:  # céu da cena -> fundo da página, célula a célula
        bg = np.repeat(np.repeat(key.mask(small), CH, 0), CW, 1)
        img = np.where(bg[..., None], key.plate, img)
    img = np.clip(img, 0, 255).astype(np.uint8)
    return (img, bg) if mascara else img


def render_cells(small, glyphs, tone):
    """células (rows, cols, 3) -> imagem em letras (float), sem troca de fundo"""
    rows, cols = small.shape[:2]
    lum = (0.2126 * small[..., 0] + 0.7152 * small[..., 1] + 0.0722 * small[..., 2]) / 255
    val = small.max(axis=2) / 255
    # densidade: brilho + intensidade da cor (vermelho/azul puros contam como "cheios")
    lum = tone(0.45 * lum + 0.55 * val) ** 1.25
    idx = np.clip((lum * (len(RAMP) - 1)).round().astype(int), 0, len(RAMP) - 1)
    # cor do caractere: o matiz da imagem, saturado e levado perto do brilho máximo
    mx = small.max(axis=2, keepdims=True)
    mn = small.min(axis=2, keepdims=True)
    sat = np.clip(mn + (small - mn) * 1.35, 0, 255)
    v = mx / 255
    col = np.clip(sat / np.maximum(sat.max(axis=2, keepdims=True), 1) * 255 * (0.7 + 0.3 * v), 0, 255)
    m = glyphs[idx]  # (rows, cols, CH, CW)
    img = m[..., None] * col[:, :, None, None, :]
    if BG > 0:  # fundo fraco na cor original, para a forma do personagem continuar legível
        img = img + (1 - m[..., None]) * (small * BG)[:, :, None, None, :]
    return img.transpose(0, 2, 1, 3, 4).reshape(rows * CH, cols * CW, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--ss", type=float, default=0); ap.add_argument("--to", type=float, default=None)
    ap.add_argument("--cols", type=int, default=90)
    ap.add_argument("--fade", type=float, default=0.35)
    ap.add_argument("--crf", type=int, default=28)
    ap.add_argument("--tone-rate", type=float, default=0.08)
    ap.add_argument("--frames", type=int, default=None, help="número exato de quadros (corta o resto)")
    ap.add_argument("--frame", nargs=2, default=None)
    ap.add_argument("--key", default=None, help='cores do fundo da cena, "r,g,b;r,g,b"')
    ap.add_argument("--key-thr", type=float, default=18.0)
    ap.add_argument("--tile", default=None, help="textura PNG do fundo da página")
    ap.add_argument("--base", default="#0d0f1b", help="cor de base do fundo da página")
    ap.add_argument("--anchor", default="right", choices=["right", "left"], help="canto inferior onde o vídeo fica")
    ap.add_argument("--crop", default=None, help='corta bordas da gravação antes, "w:h:x:y"')
    ap.add_argument("--sky-step", type=float, default=26.0, help="modo auto: salto de cor máximo entre células vizinhas do céu")
    ap.add_argument("--alfa", default=None, help="grava também um WebM VP9 com alfa: céu (--key) transparente")
    ap.add_argument("--mask-out", default=None, help="salva a máscara do céu (modo --key auto) em PNG")
    a = ap.parse_args()

    w, h = probe(a.src)
    cropf = []
    if a.crop:
        w, h = [int(v) for v in a.crop.split(":")[:2]]
        cropf = ["-vf", "crop=" + a.crop]
    cols = a.cols
    rows = max(2, round(cols * CW * h / w / CH / 2) * 2)  # par: o H.264 exige altura par
    glyphs = atlas()
    key = Key(a.key, a.tile, a.base, cols * CW, rows * CH, a.key_thr, a.anchor) if a.key else None
    cut = ["-ss", str(a.ss)] + (["-to", str(a.to)] if a.to else [])

    def frames():
        dec = subprocess.Popen(["ffmpeg", "-v", "error"] + cut + ["-i", a.src] + cropf +
                               ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        k = 0
        while True:
            b = dec.stdout.read(w * h * 3)
            if len(b) < w * h * 3 or (a.frames and k >= a.frames):
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
            k += 1
        dec.stdout.close(); dec.wait()

    if key is not None and key.auto:  # 1ª passada: aprende o fundo parado da cena
        smalls, soma, soma2, k = [], 0, 0, 0
        for f in frames():
            smalls.append(np.asarray(Image.fromarray(f).resize((cols, rows), Image.BOX), np.float32))
            g = f.astype(np.float64)
            soma, soma2, k = soma + g, soma2 + g * g, k + 1
        desvio = np.sqrt(np.maximum(soma2 / k - (soma / k) ** 2, 0)).mean(axis=2)  # movimento por pixel
        pix_std = np.asarray(Image.fromarray(desvio.astype(np.float32)).resize((cols, rows), Image.BOX))
        sky = key.learn((smalls, pix_std), step=a.sky_step)
        print("céu:", int(sky.sum()), "de", sky.size, "células")
        if a.mask_out:
            Image.fromarray((sky * 255).astype(np.uint8)).resize((cols * CW, rows * CH), Image.NEAREST).save(a.mask_out)

    if a.frame:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", a.frame[0], "-i", a.src, "-frames:v", "1"]
                                      + cropf + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        rgb = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
        Image.fromarray(render(rgb, cols, rows, glyphs, Tone(), key)).save(a.frame[1])
        print("quadro", cols, "x", rows, "->", cols * CW, "x", rows * CH)
        return

    W, H = cols * CW, rows * CH
    dur = (a.to or 1e9) - a.ss
    filtros = []
    if a.fade > 0 and a.to:
        filtros.append(f"fade=t=in:st=0:d={a.fade},fade=t=out:st={dur - a.fade:.3f}:d={a.fade}")
    # cor exata: converte e marca como BT.709, para o navegador mostrar o mesmo tom do CSS
    filtros.append("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
    vf = ["-vf", ",".join(filtros)]
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", "30", "-i", "-"] + vf + ["-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                            "-color_range", "tv", "-movflags", "+faststart", "-an", a.dst], stdin=subprocess.PIPE)
    alfa = None
    if a.alfa and key is not None:
        alfa = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                                 "-r", "30", "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0",
                                 "-crf", "42", "-row-mt", "1", "-auto-alt-ref", "0", "-an", a.alfa], stdin=subprocess.PIPE)
    n = 0
    tone = Tone(a.tone_rate)
    for f in frames():
        img, bg = render(f, cols, rows, glyphs, tone, key, mascara=True)
        enc.stdin.write(img.tobytes())
        if alfa:
            alfa.stdin.write(np.dstack([img, np.where(bg, 0, 255).astype(np.uint8)]).tobytes())
        n += 1
    enc.stdin.close(); enc.wait()
    if alfa:
        alfa.stdin.close(); alfa.wait()
        print(a.alfa, "(com alfa)")
    print(a.dst, n, "quadros", W, "x", H)


if __name__ == "__main__":
    main()

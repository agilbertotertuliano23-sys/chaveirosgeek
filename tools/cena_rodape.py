"""Rodapé em ASCII: a cena original animada no centro + o cenário dela desenhado para os dois lados.

As laterais são montadas com pedaços da própria cena (image quilting, Efros & Freeman): bloco a bloco,
de dentro para fora, cada bloco é o trecho da cena que melhor encaixa no que já foi colocado à esquerda e
em cima (o primeiro encaixa na borda da cena). Cada bloco só pode vir da MESMA FAIXA DE ALTURA da cena
(--janela-y), então a composição vertical continua: sombra da árvore em cima, gramado claro com flores
embaixo. Personagens e objetos únicos (--excluir) nunca entram. O mapa de blocos é escolhido uma vez
sobre a cena parada (mediana) e remontado em CADA quadro a partir do quadro do vídeo: as laterais
balançam junto com a cena. Lado esquerdo = mesmo processo sobre a cena espelhada, desespelhado no fim.

uso: python tools/cena_rodape.py entrada.mp4 saida.mp4 --ss 6.3 --frames 180 --cols 66 --lado 257
         --excluir "92,122,150,180;70,165,200,285;..." [--frame 2 teste.png]
"""
import argparse, subprocess, numpy as np, cv2
from PIL import Image
import ascii_video as av

# traço fino: Consolas regular, célula 5x9
av.FONT, av.CW, av.CH, av.SIZE, av.DY = "C:/Windows/Fonts/consola.ttf", 5, 9, 9, -1


def caixas(spec, h, w, folga):
    m = np.zeros((h, w), bool)
    for c in filter(None, (spec or "").split(";")):
        x0, y0, x1, y1 = [int(v) for v in c.split(",")]
        m[max(0, y0 - folga):y1 + folga, max(0, x0 - folga):x1 + folga] = True
    return m


def lum(img, sigma=10):
    l = (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
    return cv2.GaussianBlur(l, (0, 0), sigma)


def guia_lateral(Ls, largura, rng, transicao=220):
    """desenho de luz da lateral DIREITA: começa igual à borda da cena e vira, para fora, sombras de copas
    (escuro vindo de cima, contorno irregular) sobre gramado claro embaixo"""
    h, w = Ls.shape
    escuro, claro = np.percentile(Ls, 28), np.percentile(Ls, 85)
    x = np.arange(largura, dtype=np.float32)
    ruido = np.zeros(largura, np.float32)
    for comp, amp in ((520, 1.0), (230, 0.55), (90, 0.25)):  # soma de ondas suaves = contorno de copa
        ruido += amp * np.sin(2 * np.pi * x / comp + rng.uniform(0, 2 * np.pi))
    prof = np.clip(h * 0.42 + h * 0.2 * ruido / 1.8, h * 0.12, h * 0.8)  # até onde a sombra desce
    y = np.arange(h, dtype=np.float32)[:, None]
    proc = escuro + (claro - escuro) / (1 + np.exp(-(y - prof[None, :]) / 22))
    borda = np.repeat(Ls[:, -12:].mean(axis=1, keepdims=True), largura, axis=1)
    t = np.clip(x / transicao, 0, 1)
    t = t * t * (3 - 2 * t)
    return (borda * (1 - t) + proc * t).astype(np.float32)


def costura(src, proibido, largura, B, ov, janela, rng, guia, peso, uso_peso=400.0):
    """mapa de blocos para estender `src` (h, w, 3) para a DIREITA em `largura` px.
    Devolve [(ty, tx, sy, sx, alfa)] em coordenadas da tela [faixa de ov px da borda da cena | lateral];
    alfa (BxB) = onde o bloco novo aparece, recortado pelo caminho de menor diferença com o vizinho."""
    h, w = src.shape[:2]
    step = B - ov
    tela, pint = tela_nova(src, largura, B, ov)
    Ls = lum(src)
    gtela = np.zeros(tela.shape[:2], np.float32)
    gtela[:, :ov] = Ls[:, w - ov:]
    gtela[:, ov:ov + largura] = guia
    gtela[:, ov + largura:] = guia[:, -1:]
    # posição (sy, sx) válida = bloco BxB inteiro fora das áreas proibidas
    ii = cv2.integral(proibido.astype(np.uint8))
    ruim = (ii[B:, B:] - ii[:-B, B:] - ii[B:, :-B] + ii[:-B, :-B]) > 0  # (h-B+1, w-B+1)
    uso = np.zeros(ruim.shape, np.float32)  # trecho já usado fica mais caro: evita listras repetidas
    ys = list(range(0, h - B + 1, step))
    if ys[-1] != h - B:
        ys.append(h - B)
    mapa = []
    for tx in range(0, largura, step):
        for ty in ys:
            alvo = tela[ty:ty + B, tx:tx + B]
            msk = pint[ty:ty + B, tx:tx + B]
            y0, y1 = max(0, ty - janela), min(h - B, ty + janela)
            m3 = np.repeat(msk[..., None], 3, 2).astype(np.float32)
            err = cv2.matchTemplate(src[y0:y1 + B], alvo, cv2.TM_SQDIFF, mask=m3) / max(msk.sum(), 1)
            err = err + peso * cv2.matchTemplate(Ls[y0:y1 + B], gtela[ty:ty + B, tx:tx + B], cv2.TM_SQDIFF) / (B * B)
            err = err + uso_peso * uso[y0:y1 + 1]
            err[ruim[y0:y1 + 1]] = np.inf
            ok = np.isfinite(err)
            if not ok.any():
                raise SystemExit(f"sem bloco livre na altura {ty}: diminua --excluir ou aumente --janela-y")
            lim = err[ok].min() * 1.1 + 1e-3  # sorteia entre os que encaixam quase tão bem quanto o melhor
            cy, cx = np.nonzero(err <= lim)
            k = rng.integers(len(cy))
            sy, sx = y0 + int(cy[k]), int(cx[k])
            uso[max(0, sy - 10):sy + 11, max(0, sx - 10):sx + 11] += 1
            alfa = recorte(src[sy:sy + B, sx:sx + B], alvo, msk)
            mapa.append((ty, tx, sy, sx, alfa))
            pinta(tela, pint, src, ty, tx, sy, sx, alfa)
    return mapa


def caminho(e):
    """caminho de cima para baixo de menor soma em e (linhas, colunas): coluna por linha"""
    c = e.copy()
    for i in range(1, len(c)):
        esq = np.r_[np.inf, c[i - 1, :-1]]
        dir_ = np.r_[c[i - 1, 1:], np.inf]
        c[i] += np.minimum(np.minimum(esq, c[i - 1]), dir_)
    p = np.zeros(len(c), int)
    p[-1] = int(np.argmin(c[-1]))
    for i in range(len(c) - 2, -1, -1):
        j = p[i + 1]
        lo, hi = max(0, j - 1), min(c.shape[1], j + 2)
        p[i] = lo + int(np.argmin(c[i, lo:hi]))
    return p


def recorte(novo, velho, msk):
    """alfa do bloco: 0 antes do corte de menor diferença (fica o que já estava), 1 depois; borda suavizada"""
    B = len(msk)
    a = np.ones((B, B), np.float32)
    d = ((novo - velho) ** 2).sum(2)
    ovx = int(np.argmin(np.r_[msk[-1], False]))  # sobreposição à esquerda (colunas já pintadas)
    ovy = int(np.argmin(np.r_[msk[:, -1], False]))  # sobreposição em cima (linhas já pintadas)
    if ovx:
        for y, x in enumerate(caminho(d[:, :ovx])):
            a[y, :x] = 0
    if ovy:
        for x, y in enumerate(caminho(d[:ovy, :].T)):
            a[:y, x] = 0
    a = cv2.GaussianBlur(a, (0, 0), 1.2)
    return np.where(msk, a, 1.0).astype(np.float32)


def tela_nova(src, largura, B, ov):
    h, w = src.shape[:2]
    tela = np.zeros((h, ov + largura + B, 3), np.float32)
    pint = np.zeros(tela.shape[:2], bool)
    tela[:, :ov] = src[:, w - ov:]
    pint[:, :ov] = True
    return tela, pint


def pinta(tela, pint, src, ty, tx, sy, sx, alfa):
    B = len(alfa)
    a = alfa[..., None]
    tela[ty:ty + B, tx:tx + B] = src[sy:sy + B, sx:sx + B] * a + tela[ty:ty + B, tx:tx + B] * (1 - a)
    pint[ty:ty + B, tx:tx + B] = True


def monta(src, mapa, largura, B, ov):
    tela, pint = tela_nova(src, largura, B, ov)
    for ty, tx, sy, sx, alfa in mapa:
        pinta(tela, pint, src, ty, tx, sy, sx, alfa)
    return tela[:, :ov + largura]  # inclui a faixa da borda da cena, já com o corte aplicado


def larga(f, mapa_d, mapa_e, largura, B, ov):
    """cena + laterais, em px da cena: as faixas recortadas entram por cima das bordas da cena"""
    dir_ = monta(f, mapa_d, largura, B, ov)
    esq = monta(f[:, ::-1].copy(), mapa_e, largura, B, ov)[:, ::-1]
    meio = f.copy()
    meio[:, :ov] = esq[:, largura:]
    meio[:, -ov:] = dir_[:, :ov]
    return np.concatenate([esq[:, :largura], meio, dir_[:, ov:]], axis=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--ss", type=float, default=0); ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--crop", default=None)
    ap.add_argument("--cols", type=int, default=66, help="colunas de letras da cena do centro")
    ap.add_argument("--rows", type=int, default=48)
    ap.add_argument("--lado", type=int, default=257, help="colunas de letras de cada lateral")
    ap.add_argument("--excluir", default="", help="caixas x0,y0,x1,y1;... (px da cena) que não podem ir para as laterais")
    ap.add_argument("--bloco", type=int, default=48); ap.add_argument("--sobra", type=int, default=16)
    ap.add_argument("--janela-y", type=int, default=140)
    ap.add_argument("--peso-guia", type=float, default=4.0, help="quanto o desenho de luz/sombra pesa contra o encaixe")
    ap.add_argument("--debug", default=None, help="salva a tela larga montada (antes das letras) neste png")
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--bg", type=float, default=0.18, help="fundo de cada letra na cor original (0 = preto)")
    ap.add_argument("--nitidez", type=float, default=0.0, help="realce de contorno nas células antes das letras")
    ap.add_argument("--gama", type=float, default=1.25, help="densidade das letras: maior = menos letras cheias")
    ap.add_argument("--crf", type=int, default=28)
    ap.add_argument("--frame", nargs=2, default=None, help="só um quadro: segundo saida.png")
    a = ap.parse_args()

    w, h = av.probe(a.src)
    cropf = []
    if a.crop:
        w, h = [int(v) for v in a.crop.split(":")[:2]]
        cropf = ["-vf", "crop=" + a.crop]
    B, ov = a.bloco, a.sobra
    largura = round(a.lado * w / a.cols)  # px da cena por lateral
    COLS = a.cols + 2 * a.lado
    W, H = COLS * av.CW, a.rows * av.CH

    def frames(n=None, ss=None):
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(a.ss if ss is None else ss), "-i", a.src] + cropf +
                               ["-frames:v", str(n or a.frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               stdout=subprocess.PIPE)
        while True:
            b = dec.stdout.read(w * h * 3)
            if len(b) < w * h * 3:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3).astype(np.float32)
        dec.stdout.close(); dec.wait()

    # cena parada (mediana de 1 quadro a cada 5) para escolher os blocos
    med = np.median(np.stack(list(frames())[::5]), 0).astype(np.float32)
    proib = caixas(a.excluir, h, w, 4)
    rng = np.random.default_rng(a.seed)
    med_e = med[:, ::-1].copy()
    guia_d, guia_e = guia_lateral(lum(med), largura, rng), guia_lateral(lum(med_e), largura, rng)
    mapa_d = costura(med, proib, largura, B, ov, a.janela_y, rng, guia_d, a.peso_guia)
    mapa_e = costura(med_e, proib[:, ::-1].copy(), largura, B, ov, a.janela_y, rng, guia_e, a.peso_guia)
    if a.debug:
        lg = larga(med, mapa_d, mapa_e, largura, B, ov)
        gg = np.concatenate([guia_e[:, ::-1], lum(med), guia_d], 1)
        Image.fromarray(np.clip(np.concatenate([lg, np.repeat(gg[..., None], 3, 2)], 0), 0, 255).astype(np.uint8)).save(a.debug)
    print("blocos por lateral:", len(mapa_d), "| lateral", largura, "px da cena ->", a.lado, "colunas")

    av.BG = a.bg
    glyphs, tone = av.atlas(), av.Tone(0)
    curva = lambda v: np.clip(v, 0, 1) ** (a.gama / 1.25)  # render_cells já eleva a 1.25

    def celulas(img, cols):
        c = np.asarray(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((cols, a.rows), Image.BOX), np.float32)
        if a.nitidez:
            c = np.clip(c + a.nitidez * (c - cv2.GaussianBlur(c, (0, 0), 1.0)), 0, 255)
        return c

    def quadro(f):
        cel = celulas(larga(f, mapa_d, mapa_e, largura, B, ov), COLS)
        return np.clip(av.render_cells(cel, glyphs, lambda v: curva(tone(v))), 0, 255).astype(np.uint8)

    if a.frame:
        f = next(frames(1, a.frame[0]))
        Image.fromarray(quadro(f)).save(a.frame[1])
        print("quadro", W, "x", H)
        return

    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", "30", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                            "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                            "-color_range", "tv", "-movflags", "+faststart", "-an", a.dst], stdin=subprocess.PIPE)
    n = 0
    for f in frames():
        enc.stdin.write(quadro(f).tobytes())
        n += 1
    enc.stdin.close(); enc.wait()
    print(a.dst, n, "quadros", W, "x", H)


if __name__ == "__main__":
    main()

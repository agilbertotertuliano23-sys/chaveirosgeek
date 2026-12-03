"""Vídeos das quebras do Mostruário: gravação -> ASCII colorido (igual ao do Mario) com o FUNDO RECORTADO.

O fundo de cada vídeo é achado pela borda: pixels com "cor de fundo" (regra por vídeo) LIGADOS à borda do quadro.
O que está contornado por outra cor fica (o contorno preto dos personagens segura o vermelho do Homem-Aranha,
por exemplo). Depois, por célula de 6x11: célula com pouca figura vira transparente; manchas soltas pequenas
(partículas, marca d'água) somem. A cor de cada célula vem só dos pixels da figura (sem halo do fundo).

Saída em assets/ascii: quebra-<nome>.webm (VP9 com alfa), quebra-<nome>.mp4 (sobre #0d0f1b, Safari) e
quebra-<nome>.webp (pôster com alfa). O trecho é escolhido para emendar em loop (par de quadros mais parecido).

uso (Python312, raiz do projeto):
  python tools/ascii_recorte.py --previa SAIDA.png [nome ...]   # máscara + ASCII de um quadro de cada
  python tools/ascii_recorte.py [nome ...]                      # gera os vídeos
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ascii_video as av  # noqa: E402  (atlas de letras, render_cells, Tone: mesmos do vídeo do Mario)

RAIZ = Path(__file__).resolve().parent.parent
GRAV = Path("C:/Users/agilb/Videos/Gravações de Tela")
SAIDA = RAIZ / "assets" / "ascii"
BASE = np.array([13, 15, 27], np.float32)  # #0d0f1b, fundo do Mostruário (MP4 do Safari)

# traço fino: letras menores e sem negrito (célula 4x7 em vez de 6x11 do Mario), para o personagem ficar nítido
# no tamanho em que aparece (bloco de 2 cards de altura ~330 px). ALTO = altura alvo do vídeo em pixels.
av.FONT, av.CW, av.CH, av.SIZE, av.DY = "C:/Windows/Fonts/consola.ttf", 4, 7, 7, -1
av.BG = 0.7  # fundo da célula na cor da cena (Mario: 0.18): com letra fina, é ele que desenha o personagem
ALTO = 336


def f32(a):
    return a.astype(np.float32)


# ---- "cor de fundo" de cada vídeo (rgb float HxWx3 -> bool HxW) ----
def fundo_inosuke(c):  # verde-petróleo chapado + brilhos da mesma cor
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    return (r < 60) & (g > 26) & (b > 30) & (g < 120) & (b < 125) & (np.abs(g - b) < 30) & (g - r > 18)


def fundo_coragem(c):  # roxos do palco: claro (holofote, chão) e escuro (fora do holofote), rotulados à parte:
    r, g, b = c[..., 0], c[..., 1], c[..., 2]  # a sombra do monstro, roxo escuro sem tocar a borda, fica
    roxo = (b - g > 66) & (r < b) & (r > g - 10)
    return [roxo & (b > 165), roxo & (b <= 165)]


def fundo_kiki(c):  # azul do céu + círculo azul-claro
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    return (b > 105) & (b - r > 40) & (g > r) & (b > g + 12)


def fundo_hollow(c):  # roxo quase preto em volta da ilha
    return c.max(axis=2) < 44


# caixas (x0, y0, x1, y1 no quadro recortado 656x560) dos 5 homens-aranha: a cena quase não se mexe
ARANHAS = [(200, 0, 320, 160),    # o do topo do vagão
           # o Miles não precisa: o vermelho dele é escuro (~18,0,1) e a regra do vermelho só pega r > 110
           (495, 384, 578, 560),  # o da direita, no chão
           (235, 250, 475, 560),  # o do meio
           (70, 325, 305, 560)]   # o da esquerda


def fundo_aranha(c):  # rajadas rosa/vermelhas/brancas + chão cinza
    # raios do fundo: rosa e vermelho-framboesa (mediana 231,24,66, azul >= ~58); uniformes: vermelho puro (220,0,28).
    # A regra antiga (r-g > 40 em todo lugar) apagava os uniformes junto com os raios e levava o Miles e o aranha
    # da direita. Agora: fora das caixas dos personagens, qualquer vermelho é fundo; dentro delas, só o rosa.
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    # azul/vermelho: raios ~.27-.38, uniformes ~.13-.22
    rosa = (r > 110) & (r - g > 55) & (b > r * .25) & (b > g + 12)
    vermelho = (r > 60) & (r - g > 40) & (r - b > 20)  # fora das caixas: também os raios vermelho-escuros
    dentro = np.zeros(c.shape[:2], bool)
    for x0, y0, x1, y1 in ARANHAS:
        dentro[y0:y1, x0:x1] = True
    claro = (r > 185) & (g > 140) & (b > 140) & (r >= g - 6)
    # chão cinza neutro (azul ~ vermelho); o azul acinzentado do uniforme (b bem acima de r) fica
    cinza = (c.max(axis=2) - c.min(axis=2) < 20) & (r > 45) & (b - r < 12)  # inclui as sombras do chão
    return rosa | (vermelho & ~dentro) | claro | cinza


# nome: gravação, início (s), duração máx (s), recorte "w:h:x:y" ou None, colunas, regra do fundo,
#       caixas apagadas (x0,y0,x1,y1 no quadro recortado: interface da página gravada, marca d'água)
VIDEOS = {
    "inosuke": dict(arq="Gravação de Tela 2026-12-03 135030.mp4", ss=0.0, dur=5.3, crop="300:250:40:40",
                    cols=82, fundo=fundo_inosuke, apagar=[(196, 96, 300, 118)]),
    "coragem": dict(arq="Gravação de Tela 2026-12-03 135141.mp4", ss=0.0, dur=6.0, crop="520:430:20:20",
                    cols=96, fundo=fundo_coragem, apagar=[(0, 0, 62, 62), (470, 380, 520, 430)]),
    "kiki": dict(arq="Gravação de Tela 2026-12-03 135229.mp4", ss=2.0, dur=10.0, crop="520:300:60:150",
                 cols=100, fundo=fundo_kiki, apagar=[]),
    "hollow": dict(arq="Gravação de Tela 2026-12-03 135438.mp4", ss=0.5, dur=10.0, crop=None,
                   cols=104, fundo=fundo_hollow, apagar=[], escuro=46),  # arcos escuros fechados = fundo
    "aranha": dict(arq="Gravação de Tela 2026-12-03 110230.mp4", ss=4.5, dur=5.8, crop="656:560:0:0",
                   cols=104, fundo=fundo_aranha, apagar=[(582, 470, 656, 560)], abertura=2,  # sombra do chão à direita
                   # cena cheia de detalhe (5 personagens + vagão): 1,5x mais linhas e compressão mais leve
                   alto=504, crf_webm=34, crf_mp4=23),  # depois de 10,5 s a gravação fica preta
}
COBERTURA = 0.38   # fração mínima de figura numa célula para ela aparecer
MANCHA = 0.04      # mancha solta (em células) menor que isso x a maior some


def tamanho(cfg):
    if cfg["crop"]:
        return [int(v) for v in cfg["crop"].split(":")[:2]]
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height", "-of", "csv=p=0", str(GRAV / cfg["arq"])])
    return [int(v) for v in out.decode().split(",")[:2]]


def quadros(cfg, ss=None, n=None):
    w, h = tamanho(cfg)
    vf = ["-vf", "crop=" + cfg["crop"]] if cfg["crop"] else []
    cmd = ["ffmpeg", "-v", "error", "-ss", str(cfg["ss"] if ss is None else ss), "-t", str(cfg["dur"]),
           "-i", str(GRAV / cfg["arq"])] + vf + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    dec = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    k = 0
    while n is None or k < n:
        b = dec.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
        k += 1
    dec.stdout.close()
    dec.wait()


def figura(rgb, cfg):
    """máscara da figura (pixel): tudo menos o fundo ligado à borda"""
    c = f32(rgb)
    classes = cfg["fundo"](c)
    fora = np.zeros(c.shape[:2], bool)
    for fundo in classes if isinstance(classes, list) else [classes]:  # cada classe de cor ligada à borda sai
        fundo = ndimage.binary_opening(fundo, iterations=cfg.get("abertura", 1))  # fios de 1 px não atravessam contornos
        rot, n = ndimage.label(fundo)
        borda = np.unique(np.concatenate([rot[0], rot[-1], rot[:, 0], rot[:, -1]]))
        fora |= np.isin(rot, borda[borda > 0])
    fig = ~fora
    for x0, y0, x1, y1 in cfg["apagar"]:
        fig[y0:y1, x0:x1] = False
    return fig


def celulas(rgb, fig, cols, rows):
    """cor média SÓ da figura por célula + fração de figura por célula"""
    h, w = fig.shape
    ys = (np.arange(rows + 1) * h / rows).astype(int)
    xs = (np.arange(cols + 1) * w / cols).astype(int)
    m = f32(fig)
    soma = np.add.reduceat(np.add.reduceat(f32(rgb) * m[..., None], ys[:-1], 0), xs[:-1], 1)
    cont = np.add.reduceat(np.add.reduceat(m, ys[:-1], 0), xs[:-1], 1)
    area = np.outer(np.diff(ys), np.diff(xs))
    cor = soma / np.maximum(cont, 1)[..., None]
    return cor, cont / area


def limpa(on):
    """some com manchas soltas pequenas (partículas, pedaços de marca d'água)"""
    rot, n = ndimage.label(on)
    if n <= 1:
        return on
    tam = ndimage.sum(on, rot, range(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = tam >= tam.max() * MANCHA
    return keep[rot]


def ascii_quadro(rgb, cfg, cols, rows, glyphs, tone):
    fig = figura(rgb, cfg)
    cor, frac = celulas(rgb, fig, cols, rows)
    on = limpa((frac >= COBERTURA) & (cor.max(axis=2) >= cfg.get("escuro", 0)))
    img = av.render_cells(cor, glyphs, tone)
    alfa = np.repeat(np.repeat(on, av.CH, 0), av.CW, 1)
    return np.clip(img, 0, 255).astype(np.uint8), alfa, fig


def grade(cfg):
    """linhas pela altura alvo (ALTO), colunas pela proporção do recorte"""
    w, h = tamanho(cfg)
    rows = max(2, round(cfg.get("alto", ALTO) / av.CH / 2) * 2)
    cols = max(2, round(rows * av.CH * w / h / av.CW / 2) * 2)
    return cols, rows


def laco(cfg):
    """melhor par (início, fim) para o loop: quadros mais parecidos, com pelo menos 60% do trecho"""
    peq = [np.asarray(Image.fromarray(q).resize((48, 48), Image.BOX), np.float32) for q in quadros(cfg)]
    n = len(peq)
    melhor = (1e9, 0, n)
    for s in range(0, max(1, n // 5), 2):
        for e in range(s + int(n * .6), n):
            d = np.abs(peq[s] - peq[e]).mean()
            if d < melhor[0]:
                melhor = (d, s, e)
    vizinho = np.mean([np.abs(peq[i] - peq[i + 1]).mean() for i in range(n - 1)])
    return melhor[1], melhor[2], melhor[0], vizinho, n


def previa(nomes, destino):
    glyphs = av.atlas()
    linhas = []
    for nome in nomes:
        cfg = VIDEOS[nome]
        cols, rows = grade(cfg)
        q = next(quadros(cfg, ss=cfg["ss"] + 1.0, n=1))
        img, alfa, fig = ascii_quadro(q, cfg, cols, rows, glyphs, av.Tone(0))
        H = 300
        orig = Image.fromarray(q).resize((round(q.shape[1] * H / q.shape[0]), H))
        mk = Image.fromarray(np.where(fig[..., None], q, (q * .15).astype(np.uint8))).resize(orig.size)
        cena = np.where(alfa[..., None], img, BASE.astype(np.uint8))
        asc = Image.fromarray(cena).resize((round(cena.shape[1] * H / cena.shape[0]), H))
        lin = Image.new("RGB", (orig.width * 2 + asc.width + 20, H), (255, 255, 255))
        lin.paste(orig, (0, 0)); lin.paste(mk, (orig.width + 10, 0)); lin.paste(asc, (orig.width * 2 + 20, 0))
        linhas.append(lin)
        print(nome, "grade", cols, "x", rows, "->", cols * av.CW, "x", rows * av.CH)
    W = max(l.width for l in linhas)
    folha = Image.new("RGB", (W, sum(l.height + 10 for l in linhas)), (255, 255, 255))
    y = 0
    for l in linhas:
        folha.paste(l, (0, y)); y += l.height + 10
    folha.save(destino)


def gera(nome):
    cfg = VIDEOS[nome]
    cols, rows = grade(cfg)
    W, H = cols * av.CW, rows * av.CH
    s, e, d, viz, n = laco(cfg)
    print(f"{nome}: loop {s}..{e} de {n} quadros (emenda {d:.1f} x vizinhos {viz:.1f})")
    glyphs = av.atlas()
    tone = av.Tone(0)
    webm = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                             "-r", "30", "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0",
                             "-crf", str(cfg.get("crf_webm", 40)), "-row-mt", "1", "-auto-alt-ref", "0", "-an",
                             str(SAIDA / f"quebra-{nome}.webm")], stdin=subprocess.PIPE)
    mp4 = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", "30", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                            "-c:v", "libx264", "-preset", "slow", "-crf", str(cfg.get("crf_mp4", 26)), "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                            "-movflags", "+faststart", "-an", str(SAIDA / f"quebra-{nome}.mp4")], stdin=subprocess.PIPE)
    k = 0
    for i, q in enumerate(quadros(cfg)):
        if i < s:
            continue
        if i >= e:
            break
        img, alfa, _ = ascii_quadro(q, cfg, cols, rows, glyphs, tone)
        a8 = np.where(alfa, 255, 0).astype(np.uint8)
        webm.stdin.write(np.dstack([img, a8]).tobytes())
        mp4.stdin.write(np.where(alfa[..., None], img, BASE.astype(np.uint8)).tobytes())
        if k == 0:
            Image.fromarray(np.dstack([img, a8]), "RGBA").save(SAIDA / f"quebra-{nome}.webp", "WEBP",
                                                                  quality=88, method=6)
        k += 1
    for p in (webm, mp4):
        p.stdin.close()
        p.wait()
    kb = [(SAIDA / f"quebra-{nome}.{x}").stat().st_size // 1024 for x in ("webm", "mp4", "webp")]
    print(f"  {k} quadros {W}x{H} | webm {kb[0]} KB, mp4 {kb[1]} KB, pôster {kb[2]} KB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("nomes", nargs="*")
    ap.add_argument("--previa", default=None)
    a = ap.parse_args()
    nomes = a.nomes or list(VIDEOS)
    if a.previa:
        previa(nomes, a.previa)
    else:
        for nome in nomes:
            gera(nome)

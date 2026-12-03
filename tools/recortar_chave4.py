"""Recorta o fundo chapado (ciano ou magenta) dos vídeos da 4ª leva (videos-flow/brutos4).

A ilha tem cachoeira turquesa, por isso foi gerada em magenta; as etapas, em ciano.
Saída em assets/sessoes: <nome>.webm (VP9 com alfa) + <nome>-poster.webp. Duas passadas, pouca RAM.
Uso: python tools/recortar_chave4.py [nome ...]  (Python312, na raiz do projeto)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "videos-flow" / "brutos4"
SAIDA = RAIZ / "assets" / "sessoes"
# nome: (chave, largura final, faixa x fixa ou None). Na montagem a conta voa até a borda: corta e esmaece.
VIDEOS = {
    "ilha": ("magenta", 960, None),
    "desenho": ("ciano", 360, None),
    "montagem": ("ciano", 360, (540, 1460)),
    "fusao": ("ciano", 360, None),
    "acabamento": ("ciano", 360, None),
}
MIN_PONTO = 150     # manchas menores que isso (brilhinhos soltos) somem
MIN_PECA = 1500     # só peças maiores que isso definem a caixa
ESMAECER = 70       # px de esmaecimento na borda de uma faixa fixa
FUNDOS = {"ciano": np.array([255.0, 255.0, 0.0]), "magenta": np.array([255.0, 0.0, 255.0])}  # BGR


def recortar(bgr, chave):
    """BGRA: alfa pelo quanto o pixel é da cor do fundo, cor sem o vazamento do fundo."""
    f = bgr.astype(np.float32)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    k = np.minimum(g, b) - r if chave == "ciano" else np.minimum(r, b) - g
    alfa = np.clip(1.0 - (k - 70.0) / 120.0, 0.0, 1.0)
    a = np.maximum(alfa, 1e-3)[..., None]
    cor = np.clip((f - (1.0 - alfa)[..., None] * FUNDOS[chave]) / a, 0, 255)
    cor[alfa < 0.02] = 0
    return np.dstack([cor, alfa * 255.0]).astype(np.uint8)


def limpar(bgra):
    """Apaga manchas pequenas soltas e devolve as caixas das peças grandes."""
    n, rot, st, _ = cv2.connectedComponentsWithStats((bgra[..., 3] > 20).astype(np.uint8))
    pequenas = np.where(st[:, 4] < MIN_PONTO)[0]
    pequenas = pequenas[pequenas > 0]
    if len(pequenas):
        bgra[np.isin(rot, pequenas), 3] = 0
    return [s for s in st[1:] if s[4] >= MIN_PECA]


def caixa(pecas, forma, margem=16):
    h, w = forma
    return (max(min(s[0] for s in pecas) - margem, 0), max(min(s[1] for s in pecas) - margem, 0),
            min(max(s[0] + s[2] for s in pecas) + margem, w), min(max(s[1] + s[3] for s in pecas) + margem, h))


def quadros(nome, chave):
    cap = cv2.VideoCapture(str(BRUTOS / f"{nome}.mp4"))
    while True:
        ok, q = cap.read()
        if not ok:
            break
        bgra = recortar(q, chave)
        yield bgra, limpar(bgra)
    cap.release()


def video(nome, chave, largura, faixa):
    fps = cv2.VideoCapture(str(BRUTOS / f"{nome}.mp4")).get(cv2.CAP_PROP_FPS) or 24
    caixas = np.array([caixa(p, q.shape[:2]) for q, p in quadros(nome, chave) if p])
    x0, y0 = caixas[:, 0].min(), caixas[:, 1].min()
    x1, y1 = caixas[:, 2].max(), caixas[:, 3].max()
    rampa = None
    if faixa:
        x0, x1 = faixa
        rampa = np.clip(np.minimum(np.arange(x1 - x0), np.arange(x1 - x0)[::-1]) / ESMAECER, 0, 1)
    tmp = Path(tempfile.mkdtemp())
    try:
        for i, (q, _) in enumerate(quadros(nome, chave)):
            q = q[y0:y1, x0:x1].copy()
            if rampa is not None:
                q[..., 3] = (q[..., 3] * rampa[None, :]).astype(np.uint8)
            img = Image.fromarray(cv2.cvtColor(q, cv2.COLOR_BGRA2RGBA))
            alto = round(img.height * largura / img.width / 2) * 2
            img = img.resize((largura, alto), Image.LANCZOS)
            img.save(tmp / f"q{i:04d}.png")
            if i == 0:
                img.save(SAIDA / f"{nome}-poster.webp", "WEBP", quality=86, method=6)
        destino = SAIDA / f"{nome}.webm"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(tmp / "q%04d.png"),
                        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "33",
                        "-row-mt", "1", "-an", str(destino)], check=True)
        print(destino.name, (largura, alto), i + 1, "quadros", destino.stat().st_size // 1024, "KB")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    SAIDA.mkdir(parents=True, exist_ok=True)
    for nome in sys.argv[1:] or VIDEOS:
        video(nome, *VIDEOS[nome])

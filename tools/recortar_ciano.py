"""Recorta o fundo ciano (#00FFFF) dos assets do Flow.

Imagens -> WebP com transparência. Vídeos -> WebM VP9 com transparência + pôster WebP.
Uso: python tools/recortar_ciano.py  (rodar na raiz do projeto, com o Python312)
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "videos-flow" / "brutos2"
SAIDA = RAIZ / "assets" / "divertido"
FUNDO = np.array([255.0, 255.0, 0.0])  # ciano em BGR

IMAGENS = {"controle": 900, "arvore": 900, "portatil": 1100, "trofeu": 600, "itens": 1100, "bonecos": 900}
VIDEOS = {"controle": 720, "portatil": 820}


def recortar(bgr):
    """Devolve BGRA: alfa pelo quanto o pixel é ciano, cor sem o vazamento do fundo."""
    f = bgr.astype(np.float32)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    chave = np.minimum(g, b) - r
    alfa = np.clip(1.0 - (chave - 70.0) / 120.0, 0.0, 1.0)
    a = np.maximum(alfa, 1e-3)[..., None]
    cor = (f - (1.0 - alfa)[..., None] * FUNDO) / a
    cor = np.clip(cor, 0, 255)
    cor[alfa < 0.02] = 0
    return np.dstack([cor, alfa * 255.0]).astype(np.uint8)


def caixa(alfa, margem=16):
    ys, xs = np.where(alfa > 20)
    h, w = alfa.shape
    return (max(xs.min() - margem, 0), max(ys.min() - margem, 0),
            min(xs.max() + margem, w), min(ys.max() + margem, h))


def imagens():
    for nome, lado in IMAGENS.items():
        bgra = recortar(cv2.imread(str(BRUTOS / f"{nome}.jpg")))
        x0, y0, x1, y1 = caixa(bgra[..., 3])
        img = Image.fromarray(cv2.cvtColor(bgra[y0:y1, x0:x1], cv2.COLOR_BGRA2RGBA))
        img.thumbnail((lado, lado), Image.LANCZOS)
        destino = SAIDA / f"{nome}.webp"
        img.save(destino, "WEBP", quality=86, method=6)
        print(destino.name, img.size, destino.stat().st_size // 1024, "KB")


def videos():
    for nome, largura in VIDEOS.items():
        cap = cv2.VideoCapture(str(BRUTOS / f"{nome}.mp4"))
        fps = cap.get(cv2.CAP_PROP_FPS) or 24
        quadros = []
        while True:
            ok, q = cap.read()
            if not ok:
                break
            quadros.append(recortar(q))
        cap.release()
        # Uma só caixa para o vídeo inteiro, para o objeto não "pular".
        caixas = np.array([caixa(q[..., 3]) for q in quadros])
        x0, y0 = caixas[:, 0].min(), caixas[:, 1].min()
        x1, y1 = caixas[:, 2].max(), caixas[:, 3].max()
        tmp = Path(tempfile.mkdtemp())
        try:
            for i, q in enumerate(quadros):
                rgba = cv2.cvtColor(q[y0:y1, x0:x1], cv2.COLOR_BGRA2RGBA)
                img = Image.fromarray(rgba)
                alto = round(img.height * largura / img.width / 2) * 2
                img = img.resize((largura, alto), Image.LANCZOS)
                img.save(tmp / f"q{i:04d}.png")
                if i == 0:
                    img.save(SAIDA / f"{nome}-poster.webp", "WEBP", quality=86, method=6)
            destino = SAIDA / f"{nome}.webm"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(tmp / "q%04d.png"),
                            "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "33",
                            "-row-mt", "1", "-an", str(destino)], check=True)
            print(destino.name, (largura, alto), len(quadros), "quadros", destino.stat().st_size // 1024, "KB")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    SAIDA.mkdir(parents=True, exist_ok=True)
    imagens()
    videos()

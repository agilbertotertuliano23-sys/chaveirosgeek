"""Recorta o ciano dos vídeos da 3ª leva (videos-flow/brutos3) em duas passadas, sem guardar todos os quadros.

Saída em assets/sessoes: <nome>.webm (VP9 com alfa) + <nome>-poster.webp.
Uso: python tools/recortar_ciano3.py  (Python312, na raiz do projeto)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recortar_ciano import caixa, recortar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "videos-flow" / "brutos3"
SAIDA = RAIZ / "assets" / "sessoes"
VIDEOS = {"chaveiros": 720, "console": 900}


def quadros(nome):
    cap = cv2.VideoCapture(str(BRUTOS / f"{nome}.mp4"))
    while True:
        ok, q = cap.read()
        if not ok:
            break
        yield recortar(q)
    cap.release()


def video(nome, largura):
    fps = cv2.VideoCapture(str(BRUTOS / f"{nome}.mp4")).get(cv2.CAP_PROP_FPS) or 24
    caixas = np.array([caixa(q[..., 3]) for q in quadros(nome)])
    x0, y0 = caixas[:, 0].min(), caixas[:, 1].min()
    x1, y1 = caixas[:, 2].max(), caixas[:, 3].max()
    tmp = Path(tempfile.mkdtemp())
    try:
        for i, q in enumerate(quadros(nome)):
            img = Image.fromarray(cv2.cvtColor(q[y0:y1, x0:x1], cv2.COLOR_BGRA2RGBA))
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
    for nome, largura in VIDEOS.items():
        video(nome, largura)

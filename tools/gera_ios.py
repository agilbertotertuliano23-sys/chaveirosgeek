"""Versões para Safari/iPhone dos vídeos com fundo transparente (WebM VP9 com alfa, que o Safari não mostra).

Cada WebM vira um MP4 H.264 comum com o quadro EMPILHADO: em cima a cor, embaixo a transparência em tons de
cinza. assets/alfa-safari.js junta as duas metades num <canvas> WebGL, por cima do lugar do <video>.
Saída: mesmo nome com "-ios.mp4" (ilha.webm -> ilha-ios.mp4).

Uso: python tools/gera_ios.py            (todos)
     python tools/gera_ios.py quebra-aranha ilha
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LARGURA_MAX = 540  # vídeos grandes das seções: a mesma largura da ilha do celular

VIDEOS = sorted(
    list((RAIZ / "assets/sessoes").glob("*.webm"))
    + list((RAIZ / "assets/ascii").glob("quebra-*.webm"))
    + [RAIZ / "assets/ascii/mostruario-alfa.webm"]
)


def largura(arq):
    w = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width",
                        "-of", "csv=p=0", str(arq)], capture_output=True, text=True).stdout.strip()
    return int(w)


def gera(arq):
    w = min(largura(arq), LARGURA_MAX if "sessoes" in arq.parts else 10_000)
    w -= w % 2
    saida = arq.with_name(arq.stem + "-ios.mp4")
    filtro = (f"[0:v]scale={w}:-2:flags=lanczos,format=rgba,split[c][m];"
              "[m]alphaextract,format=rgb24[a];[c]format=rgb24[cc];[cc][a]vstack,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-c:v", "libvpx-vp9", "-i", str(arq), "-filter_complex", filtro,
                    "-map", "[v]", "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "26" if "celular" in arq.stem else "23",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-movflags", "+faststart", "-an", str(saida)], check=True)
    print(f"{saida.relative_to(RAIZ)}  {w}px  {saida.stat().st_size // 1024} KB")


if __name__ == "__main__":
    nomes = set(sys.argv[1:])
    for arq in VIDEOS:
        if arq.stem.endswith("-ios"):
            continue
        if nomes and arq.stem not in nomes:
            continue
        gera(arq)

"""Stills com fundo transparente para a tabela de tamanhos (#como-e-feito .size-chart).

Um chaveiro por tamanho, cada um num ângulo: de frente, inclinado e de lado.
Usa o mesmo renderizador dos vídeos do expositor (KeychainScene, moderngl).
Uso (Python312, na raiz do projeto): python tools/render_tabela_tamanhos.py
"""
from pathlib import Path
import sys

import moderngl
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_keychains import DIR, VERTEX, FRAGMENT, KeychainScene  # noqa: E402
from render_expositor_videos import rotation_3d  # noqa: E402

SAIDA = DIR.parent / "tabela"
LADO = 1100  # framebuffer quadrado; recorta pelo alfa no fim
# arquivo: (modelo, yaw, pitch, roll)
VISTAS = {
    "p-frente": ("coracao", 0, 3, 0),
    "m-inclinado": ("raposa", -34, 7, 2),
    "g-lado": ("dragao", -68, 4, 0),
}


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    ctx = moderngl.create_standalone_context()
    prog = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    frame = ctx.simple_framebuffer((LADO, LADO), components=4)
    try:
        for nome, (modelo, yaw, pitch, roll) in VISTAS.items():
            cena = KeychainScene(DIR / f"{modelo}.glb", ctx, prog)
            try:
                frame.use()
                ctx.clear(0, 0, 0, 0, depth=1)
                ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
                cena.draw(cena.center.copy(), rotation_3d(yaw, pitch, roll), cena.size * 1.08, 1, (1, 1, 1), sweep=.1)
                img = Image.frombytes("RGBA", (LADO, LADO), frame.read(components=4, alignment=1))
                img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                caixa = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
                img = img.crop(caixa)
                img.thumbnail((620, 620), Image.Resampling.LANCZOS)
                img.save(SAIDA / f"{nome}.webp", "WEBP", quality=90, method=6)
                print(nome, modelo, img.size)
            finally:
                cena.release()
    finally:
        frame.release()


if __name__ == "__main__":
    main()

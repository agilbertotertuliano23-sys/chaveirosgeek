"""Export anime bead patterns, site models and the corresponding reference index."""
import json
import shutil

import moderngl
from PIL import Image

from anime_patterns import portrait
from build_icon_keychains import build, ROOT
from build_keychains import finish_maps
from build_layer_showcase import enquadramento, thumbnail
from render_keychains import FRAGMENT, VERTEX


def write_reference_index(kit, rows):
    index = ["# Chaveiros de anime", "",
             "Cada molde usa um pixel por conta. A frente repete o desenho em duas camadas coloridas. O verso repete a silhueta em duas camadas pretas.", "",
             "Referências de formato · [Chaveiro de contas da Perler](https://perler.com/blogs/projects/alien-keychain) · [Montagem de um Pikachu em contas 3D](https://www.youtube.com/watch?v=W0mOYJ8Ms3A)", ""]
    for item in rows:
        key = item["id"]
        links = [f"[Referência de produto]({item['fonte']})"]
        if (kit / key / "produto.jpg").is_file():
            links.append(f"[Foto consultada]({key}/produto.jpg)")
        links.extend([f"[Molde PNG]({key}/molde.png)", f"[Modelo 3D]({key}/chaveiro.glb)",
                      f"[Giro em vídeo]({key}/chaveiro.giro.mp4)"])
        index.extend([f"## {item['serie']} · {item['nome']}", "", item["desenho"], "", " · ".join(links), ""])
    (kit / "LEIA-ME.md").write_text("\n".join(index), encoding="utf8")


def main():
    kit = ROOT / "kit-referencias/animes"
    rows = json.loads((kit / "referencias.json").read_text(encoding="utf8"))
    ctx = moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    frame = ctx.simple_framebuffer((576, 576), components=4)
    finishes = finish_maps()
    catalog = []
    for item in rows:
        key = item["id"]
        source = kit / key
        source.mkdir(exist_ok=True)
        site = ROOT / "assets/animes" / key
        site.mkdir(parents=True, exist_ok=True)
        pattern = portrait(key)
        width, height = pattern.size
        large = pattern.resize((width * 8, height * 8), Image.Resampling.NEAREST)
        large.save(source / "molde.png")
        large.save(site / "chaveiro.webp", lossless=True)
        beads = [(x, y, pattern.getpixel((x, y))[:3]) for y in range(height)
                 for x in range(width) if pattern.getpixel((x, y))[3]]
        model = site / "chaveiro.glb"
        build(model, item["nome"], beads, finishes)
        shutil.copy2(model, source / model.name)
        thumbnail(model, ctx, program, frame)
        catalog.append(dict(id=key, nome=item["nome"], serie=item["serie"],
                            modelo=model.relative_to(ROOT).as_posix(),
                            src=(site / "chaveiro.webp").relative_to(ROOT).as_posix(),
                            w=large.width, h=large.height, quadro=enquadramento(model)))
    frame.release()
    program.release()
    ctx.release()
    write_reference_index(kit, rows)
    (ROOT / "assets/animes/catalogo.js").write_text(
        "window.ANIMES_CHAVEIROS = " + json.dumps(catalog, ensure_ascii=False) + ";\n", encoding="utf8")
    print(f"{len(catalog)} universos exportados")


if __name__ == "__main__":
    main()

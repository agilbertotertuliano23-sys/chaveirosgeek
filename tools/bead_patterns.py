"""Convert the catalog fronts into discrete fuse-bead patterns, excluding hardware."""

import numpy as np
from PIL import Image
from scipy import ndimage

# Vertical start of the motif (fraction of opaque bounds), bead pitch in source pixels.
SAMPLING = {
    "fantasma": (.455, 13), "gema": (.167, 35), "aventureiro": (.151, 25),
    "esfera": (.455, 14), "cogumelo": (.19, 39), "estrela": (.17, 39),
    "pocao": (.17, 34), "coracao": (.14, 37),
    "controle": (.48, 12), "fliperama": (.38, 10), "joystick": (.39, 10),
    "folha": (.38, 11), "girassol": (.38, 11), "cacto": (.38, 11),
    "fones": (.40, 10), "guitarra": (.295, 9), "vinil": (.39, 11),
    "basquete": (.40, 11), "raquete": (.365, 9), "skate": (.42, 10),
    "sorvete": (.35, 10), "cupcake": (.38, 10), "pirulito": (.39, 10),
    "mala": (.375, 10), "aviao": (.415, 9), "bussola": (.365, 10),
    "panda": (.406, 21), "raposa": (.394, 20), "guaxinim": (.396, 20),
    "astronauta": (.402, 21), "visitante": (.402, 20), "robo": (.397, 19),
    "dragao": (.371, 19), "gato": (.359, 19), "guardiao": (.38, 20),
}

# The acrylic collection is redrawn on the same grid as the fuse-bead pieces.
PIXEL_ART = {
    "pocket-player": [
        "...##############...", "..#llllllllllllll#..", "..#ll##########ll#..",
        "..#l#dddddddddd#l#..", "..#l#ddhhddhhdd#l#..", "..#l#dhhhhhhhhd#l#..",
        "..#l#ddhhhhhhdd#l#..", "..#l#dddhhhhddd#l#..", "..#l#ddddhhdddd#l#..",
        "..#l#dddddddddd#l#..", "..#ll##########ll#..", "..#llllllllllllll#..",
        "..#lll##llllllppl#..", "..#ll####lllppppl#..", "..#lll##llllpplll#..",
        "..#llllllllllllll#..", "..#llllllllllgggl#..", "..#llllllllllgggl#..",
        "...#llllllllllll#...", "....############...."],
    "ghost-byte": [
        "......#######......", "....##ppppppp##....", "...#ppppppppppp#...",
        "..#ppppppppppppp#..", ".#ppppppppppppppp#.", ".#ppwwwwppwwwwppp#.",
        ".#ppww##ppww##ppp#.", ".#ppww##ppww##ppp#.", ".#ppwwwwppwwwwppp#.",
        ".#ppppppppppppppp#.", ".#ppppppppppppppp#.", ".#ppppppppppppppp#.",
        ".#ppp##ppp##ppppp#.", ".#pp#..#p#..#pppp#.", "..##....#....####.."],
    "cherry-combo": [
        "...........#####....", ".........##gggg#....", "........#ggggg#.....",
        ".......#gg####......", "......#gg#g#........", ".....#gg#.#g#.......",
        "....#gg#...#g#......", "...#####...#gg#.....", "..#rrrrr#...###.....",
        ".#rwwrrrr#.##rrr##..", "#rrwrrrrrr#rrrrrrr#.", "#rrrrrrrrr#rwwrrrrr#",
        "#rrrrrrbbr#rwrrrrrr#", ".#rrrbbbb#rrrrrrrbr#", "..#rbbbb#.#rrrrbbbr#",
        "...#####...#rrbbbb#.", "............######.."],
}

INK = {"#": (27, 25, 35), "l": (162, 228, 42), "h": (191, 252, 78),
       "d": (28, 55, 43), "g": (52, 137, 59), "p": (143, 70, 226),
       "w": (255, 241, 211), "r": (232, 51, 49), "b": (156, 30, 51)}


def pattern(key, path):
    if key in PIXEL_ART:
        return [(x, y, INK[c]) for y, row in enumerate(PIXEL_ART[key])
                for x, c in enumerate(row) if c != "."]
    rgba = np.array(Image.open(path).convert("RGBA"))
    yy, xx = np.where(rgba[:, :, 3] > 128)
    rgba = rgba[yy.min():yy.max()+1, xx.min():xx.max()+1]
    start, pitch = SAMPLING[key]
    body = rgba[round(len(rgba) * start):]
    rgb, mask = body[:, :, :3], body[:, :, 3] > 105
    # Close the holes in the photograph for silhouette sampling. The mesh
    # supplies true holes after quantization, including on dark beads.
    solid = ndimage.binary_closing(np.pad(mask, pitch), iterations=max(2, round(pitch*.19)))
    solid = solid[pitch:-pitch, pitch:-pitch]
    points = []
    colors = []
    for y in range(0, body.shape[0], pitch):
        for x in range(0, body.shape[1], pitch):
            region = np.s_[y:y+pitch, x:x+pitch]
            if solid[region].sum() < pitch*pitch*.34:
                continue
            samples = rgb[region][mask[region]]
            if not len(samples):
                continue
            # Avoid dark hole interiors and small white specular glints.
            samples = samples[np.argsort(samples.max(axis=1))]
            color = np.median(samples[len(samples)//2:max(len(samples)//2+1, len(samples)*4//5)], axis=0)
            points.append((x//pitch, y//pitch))
            colors.append(color)
    swatches = Image.fromarray(np.uint8(colors).reshape(1, -1, 3))
    limited = np.asarray(swatches.quantize(colors=22, dither=Image.Dither.NONE).convert("RGB"))[0]
    connected = set(points)
    beads = []
    for (x, y), color in zip(points, limited):
        # A dark bead outline is part of the style of the reference.
        edge = any(p not in connected for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
        if edge:
            color = np.uint8(np.clip(np.array(color)*.19 + [11, 9, 12], 0, 255))
        beads.append((x, y, tuple(int(v) for v in color)))
    return beads

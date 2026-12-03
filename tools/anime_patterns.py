"""Small, hand-drawn anime portraits. Coordinates are individual fuse beads."""
from PIL import Image, ImageDraw, ImageFilter


def portrait(key):
    art = Image.new("RGBA", (36, 36))
    d = ImageDraw.Draw(art)
    ink = "#282538"
    white = "#fff6de"
    gold = "#ffcc3a"
    cream = "#ffe5a5"
    pink = "#f786a7"
    skin = "#ffbe89"

    def oval(box, color):
        d.ellipse(box, fill=color)

    def poly(points, color):
        d.polygon(points, fill=color)

    def line(points, color=ink, width=1):
        d.line(points, fill=color, width=width)

    def rect(box, color):
        d.rectangle(box, fill=color)

    def eyes(x1, x2, y, size=3):
        for x in (x1, x2):
            oval((x, y, x+size-1, y+size), ink)
            d.point((x+1, y), fill="white")

    def muzzle(x, y):
        poly([(x-2,y),(x+2,y),(x,y+2)], ink)
        line([(x-3,y+3),(x-1,y+4),(x,y+2),(x+2,y+4),(x+4,y+3)])

    def ears(color, left, right, mid=15):
        poly([(4,mid+4),left,(15,mid)],color)
        poly([(21,mid),right,(32,mid+4)],color)

    if key == "pokemon":
        ears(gold,(2,2),(33,1))
        poly([(2,2),(5,9),(9,7)],ink)
        poly([(33,1),(27,6),(31,9)],ink)
        oval((4,11,31,32),gold); eyes(9,23,17,4)
        oval((5,23,10,27),"#ed4e43"); oval((26,23,31,27),"#ed4e43"); muzzle(18,23)
    elif key == "dragon-ball":
        oval((5,8,31,34), "#e24e76")
        oval((7,7,29,29), skin)
        poly([(2,14),(7,10),(2,8),(10,7),(6,3),(14,5),(15,0),(19,5),(26,1),(24,6),(33,4),(29,10),(34,11),(28,18),(25,12),(22,15),(22,10),(17,19),(17,11),(12,15),(13,10),(8,17)],ink)
        for x in (9,20):
            poly([(x,18),(x+6,19),(x+5,22),(x,21)],"#a12448")
            rect((x+1,19,x+4,20),gold);d.point((x+3,20),fill=ink)
        line([(15,25),(18,26),(21,24)]);poly([(11,30),(17,35),(23,29)],"#f0af7d")
    elif key == "one-piece":
        for x,sgn in [(7,-1),(28,1)]:
            line([(x,16),(x+4*sgn,11),(x+4*sgn,5)],"#775035",3)
            line([(x+4*sgn,10),(x+6*sgn,8)],"#775035",2)
        oval((7,14,28,33),"#c88b50");oval((10,24,26,32),cream)
        rect((9,6,26,18),"#ef719a");oval((5,15,31,20),pink)
        line([(15,8),(21,14)],white,2);line([(21,8),(15,14)],white,2)
        eyes(11,23,21);oval((16,24,20,27),"#408cbe");line([(16,29),(19,30),(22,28)])
    elif key == "naruto":
        ears("#e8692c",(2,1),(33,1));ears(ink,(5,6),(30,6),17)
        poly([(2,17),(9,12),(16,11),(24,11),(33,16),(29,18),(34,20),(28,23),(31,24),(18,33),(4,25),(8,22),(2,20),(7,18)],"#ee782d")
        for pts in [[(5,14),(13,18),(14,21),(8,20)],[(30,14),(22,18),(21,21),(28,20)]]:poly(pts,ink)
        line([(9,18),(12,19)],gold);line([(26,18),(23,19)],gold)
        poly([(10,24),(15,22),(21,22),(25,24),(18,31)],"#ffd28c");muzzle(18,24)
    elif key == "chainsaw-man":
        line([(15,14),(16,5),(24,5),(26,13)],ink,3)
        oval((5,10,30,30),"#ef812e");rect((8,27,11,32),"#b84c26");rect((24,27,27,32),"#b84c26")
        poly([(1,17),(12,13),(15,15),(12,18),(3,22),(1,21)],"#a8bcc4")
        line([(2,18),(11,14)],ink);line([(3,21),(5,19),(6,20),(8,17),(9,18),(12,16)],ink)
        eyes(13,23,18);line([(16,24),(19,26),(23,24)])
        line([(29,21),(33,20),(33,16)],"#5e4538",2)
    elif key == "bleach":
        poly([(5,33),(6,27),(11,24),(24,24),(30,29),(31,34)],"#292d43")
        poly([(10,27),(15,27),(21,32),(24,26),(26,27),(21,35)],white)
        oval((7,5,28,28),skin)
        poly([(3,18),(4,10),(8,5),(16,2),(24,3),(29,7),(31,18),(28,27),(25,29),(25,17),(22,13),(17,22),(17,14),(13,13),(9,18),(8,26),(5,23)],"#282738")
        line([(8,10),(14,6),(20,5)],"#46445b");eyes(11,21,18);line([(15,24),(19,24)])
    elif key in ("sailor-moon","kiki","fairy-tail"):
        colors={"sailor-moon":"#343653","kiki":"#302d3d","fairy-tail":"#56bbdf"}
        fur=colors[key];ears(fur,(4,2),(31,1));ears("#ca849e",(6,5),(29,5),14)
        oval((3,11,32,31),fur)
        for x in (8,21):
            oval((x,16,x+6,23),white);oval((x+2,17,x+5,22),ink);d.point((x+3,17),fill="white")
        if key=="sailor-moon":
            oval((14,11,21,16),gold);oval((14,9,21,13),fur)
        if key=="fairy-tail":oval((12,23,24,30),white)
        if key=="kiki":
            poly([(6,29),(13,31),(18,29),(24,31),(29,29),(26,35),(18,33),(11,35)],"#d84a55")
        poly([(15,23),(20,23),(17,25)],pink);line([(14,27),(17,28),(20,26)])
    elif key in ("cardcaptor-sakura","hamtaro"):
        hamster=key=="hamtaro"; fur="#ec9a42" if hamster else gold
        if not hamster:
            for x,k in [(3,1),(32,-1)]:poly([(x,25),(x-2*k,19),(x+3*k,20),(x+2*k,16),(x+7*k,24)],white)
        for x in (3,22):
            oval((x,4,x+10,14),fur);oval((x+3,7,x+7,12),pink if hamster else cream)
        oval((4,9,31,32),white if hamster else fur)
        if hamster:
            oval((5,10,17,21),fur);poly([(8,13),(13,9),(23,9),(20,13)],fur)
        eyes(9,22,17,4);muzzle(18,23)
        if hamster:
            line([(3,23),(8,24)]);line([(28,24),(33,22)])
    elif key == "magic-knight-rayearth":
        oval((3,3,11,24),white);oval((22,0,29,22),white)
        oval((6,6,9,18),"#e9c7c0");oval((25,3,27,16),"#e9c7c0")
        oval((4,11,31,33),white);oval((15,12,21,18),"#bd2846");d.point((17,14),fill="white")
        line([(8,22),(10,20),(13,22)]);line([(22,22),(25,20),(27,22)]);muzzle(18,24)
    elif key == "totoro":
        oval((7,1,12,15),"#838783");oval((22,1,27,15),"#838783");oval((3,8,31,34),"#8e938d")
        oval((7,17,27,34),"#f5e3bf")
        for x,y in [(10,21),(17,20),(22,22),(13,25),(19,25)]:
            line([(x-1,y+1),(x,y),(x+2,y+1)],"#888777")
        for x in [8,23]:oval((x,12,x+4,16),white);d.point((x+2,14),fill=ink)
        oval((15,15,20,17),ink);line([(1,14),(7,16)]);line([(28,16),(34,14)])
    elif key == "chihiro":
        oval((5,1,29,36),"#302b3c");rect((5,24,29,34),"#302b3c")
        oval((9,4,25,28),"#f6eddd")
        for x in (11,20):
            rect((x,13,x+3,14),ink)
            poly([(x,11),(x+2,7),(x+3,11)],"#9e88ae")
            poly([(x,16),(x+3,16),(x+2,21)],"#9e88ae")
        oval((15,23,19,24),ink)
    elif key == "doraemon":
        oval((2,2,33,31),"#269fd0");oval((5,10,30,30),white)
        for x in (12,18):oval((x,5,x+6,14),"white");oval((x+2,9,x+3,12),ink)
        oval((15,13,21,18),"#e44e44");line([(18,18),(18,24)])
        line([(10,22),(13,25),(18,26),(23,25),(26,22)])
        for y in (17,20):line([(4,y-1),(11,y+1)]);line([(25,y+1),(32,y-1)])
        rect((8,29,27,31),"#cf4233");oval((15,29,21,35),gold);line([(16,32),(20,32)])
    elif key == "digimon":
        poly([(3,16),(7,8),(12,5),(22,4),(27,7),(28,13),(33,16),(33,22),(29,25),(22,26),(22,31),(12,31),(7,25),(4,24)],"#f1a843")
        oval((11,9,17,18),white);oval((13,11,16,17),"#3e916c");line([(15,12),(15,15)])
        d.point((30,17),fill=ink);line([(13,21),(20,23),(30,21)])
        poly([(20,23),(23,23),(22,25)],white);poly([(25,22),(28,22),(26,24)],white)
        poly([(6,25),(9,26),(12,31),(8,32),(3,29)],"#f3bf58")
    elif key == "spy-family":
        oval((7,4,29,30),"#f1e9d7");oval((1,9,10,25),"#d4cdbb");oval((25,8,34,25),"#d4cdbb")
        oval((8,2,21,13),"#fff8e8");oval((15,3,27,12),"#fff8e8")
        line([(11,16),(15,16)],ink,2);line([(20,16),(24,16)],ink,2)
        oval((10,18,25,28),"#fff8e8");oval((15,19,21,23),ink);line([(18,23),(17,25),(14,24)])
        poly([(7,27),(16,30),(18,28),(21,30),(28,27),(27,34),(19,32),(9,34)],"#303038")
    elif key == "evangelion":
        oval((7,6,28,34),"#304660");oval((11,15,24,32),white)
        poly([(9,9),(7,2),(14,7),(16,1),(19,7),(25,2),(23,11)],"#ce4941")
        eyes(12,20,12);poly([(12,17),(18,15),(25,18),(17,21)],"#f4a546")
        oval((7,31,15,34),gold);oval((20,31,28,34),gold)
    elif key == "gintama":
        oval((6,3,28,33),white);poly([(7,16),(3,23),(7,26),(10,21)],white)
        poly([(26,14),(32,10),(31,17),(27,21)],white)
        for x in (10,18):
            oval((x,8,x+7,16),ink);oval((x+1,9,x+6,15),"white");oval((x+3,11,x+4,13),ink)
        oval((13,17,23,21),gold);line([(14,19),(22,19)],"#9d602e")
        rect((9,31,14,33),"#dfad58");rect((21,31,26,33),"#dfad58")
    elif key == "assassination-classroom":
        oval((2,6,33,33),"#f1c52c");eyes(10,23,15,2)
        poly([(5,20),(11,23),(18,24),(25,23),(31,19),(29,25),(24,28),(17,29),(10,27)],ink)
        line([(8,22),(13,25),(19,26),(25,24),(29,22)],white,2)
        for x,y in [(12,24),(16,25),(20,25),(24,24)]:line([(x,y),(x,y+2)])
        rect((13,5,24,8),ink);poly([(8,4),(18,1),(29,4),(18,7)],"#39374a")
        line([(26,5),(28,6),(28,10)],"#d69c26")
    else:
        raise KeyError(key)
    alpha = art.getchannel("A").filter(ImageFilter.MaxFilter(3))
    border = Image.new("RGBA", art.size, ink)
    border.putalpha(alpha)
    border.alpha_composite(art)
    return border.crop(border.getchannel("A").getbbox())

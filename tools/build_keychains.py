"""Build self-contained GLBs from the catalog and pack the offline viewer fallback."""

from pathlib import Path
import base64
import gzip
import json
import struct
import io
from collections import defaultdict

from bs4 import BeautifulSoup
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from bead_patterns import pattern

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets" / "3d"
PITCH = .0026  # glTF units are metres. Nominal dimensions for visualization.


class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.doc = {
            "asset": {"version": "2.0", "generator": "Chaveiros Geek"},
            "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [],
            "accessors": [], "bufferViews": [], "materials": [],
            "extensionsUsed": ["EXT_mesh_gpu_instancing"],
            "extensionsRequired": ["EXT_mesh_gpu_instancing"],
        }

    def buffer_view(self, data):
        self.bin.extend(bytes(-len(self.bin) % 4))
        view = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        self.bin.extend(data)
        self.doc["bufferViews"].append(view)
        return len(self.doc["bufferViews"])-1

    def array(self, data, is_index=False):
        a = np.ascontiguousarray(data, dtype="<u2" if is_index else "<f4")
        accessor = {"bufferView": self.buffer_view(a.tobytes()), "count": len(a),
                    "componentType": 5123 if is_index else 5126,
                    "type": "SCALAR" if is_index else "VEC"+str(a.shape[1]),
                    "min": np.atleast_1d(a.min(axis=0)).tolist(),
                    "max": np.atleast_1d(a.max(axis=0)).tolist()}
        self.doc["accessors"].append(accessor)
        return len(self.doc["accessors"]) - 1

    def geometry(self, vertices, normals, uv, indices):
        return {"attributes": {"POSITION": self.array(vertices), "NORMAL": self.array(normals),
                               "TEXCOORD_0": self.array(uv)},
                "indices": self.array(np.asarray(indices).ravel(), True)}

    def add_finishes(self, textures):
        self.doc.update(images=[], textures=[], samplers=[{"magFilter":9729,"minFilter":9987,
                                                         "wrapS":10497,"wrapT":10497}])
        for name,data in textures:
            idx=len(self.doc["images"])
            self.doc["images"].append({"name":name,"mimeType":"image/png","bufferView":self.buffer_view(data)})
            self.doc["textures"].append({"source":idx,"sampler":0})

    def material(self, name, rgb, metal, rough):
        srgb = np.array(rgb) / 255
        linear = np.where(srgb <= .04045, srgb / 12.92, ((srgb+.055)/1.055)**2.4)
        self.doc["materials"].append({"name": name, "normalTexture":{"index": 2 if metal else 0,
                                      "scale": .29 if metal else .36}, "pbrMetallicRoughness": {
            "baseColorFactor": [*linear.tolist(), 1.0],
            "metallicFactor": metal, "roughnessFactor": rough,
            "metallicRoughnessTexture":{"index":3 if metal else 1}}})
        return len(self.doc["materials"]) - 1

    def part(self, name, geometry, material, offsets=None):
        node = {"name": name, "mesh": len(self.doc["meshes"])}
        if offsets is not None:
            node["extensions"] = {"EXT_mesh_gpu_instancing": {
                "attributes": {"TRANSLATION": self.array(offsets)}}}
        self.doc["meshes"].append({"name": name, "primitives": [dict(geometry, material=material)]})
        self.doc["scenes"][0]["nodes"].append(len(self.doc["nodes"]))
        self.doc["nodes"].append(node)

    def save(self, path):
        self.bin.extend(bytes(-len(self.bin) % 4))
        self.doc["buffers"] = [{"byteLength": len(self.bin)}]
        j = json.dumps(self.doc, ensure_ascii=False, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        total = 28 + len(j) + len(self.bin)
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, total) +
                         struct.pack("<I4s", len(j), b"JSON") + j +
                         struct.pack("<I4s", len(self.bin), b"BIN\0") + self.bin)


def bead_geometry(glb, *, whole=False):
    # Lathed through-hole with radiused rims. Slight contact between adjacent beads.
    profile = np.array([(.508,0),(.508,.31),(.493,.39),(.45,.425),
                        (.207,.425),(.162,.392),(.143,.32),(.143,0),(.143,-.32),
                        (.162,-.392),(.207,-.425),(.45,-.425),(.493,-.39),(.508,-.31)])
    sides = 12 if whole else 18
    phase = 2*np.pi*np.arange(sides+1)/sides
    unit = np.c_[np.cos(phase), np.sin(phase)]
    pos, normals, uvs = [], [], []
    for i,(radius,z) in enumerate(profile):
        prev = profile[i] - profile[i-1]
        following = profile[(i+1)%len(profile)] - profile[i]
        tangent = prev/np.linalg.norm(prev) + following/np.linalg.norm(following)
        dr,dz = tangent/np.linalg.norm(tangent)
        # Ironed plastic spreads towards the corners; the bore stays circular.
        contour = unit
        outward = unit
        if radius >= .45:
            contour = unit / (np.abs(unit)**3.15).sum(axis=1)[:,None]**(1/3.15)
            outward = np.sign(unit)*np.abs(unit)**2.15
            outward = outward/np.linalg.norm(outward,axis=1)[:,None]
        pos.extend(np.c_[contour*radius, np.full(sides+1,z)]*PITCH)
        normals.extend(np.c_[outward*dz, np.full(sides+1,-dr)])
        uvs.extend(np.c_[phase/(2*np.pi),np.full(sides+1,i/len(profile))])
    # Duplicate the UV seams. The front and rear share the exact midline.
    pos.extend(pos[:sides+1]); normals.extend(normals[:sides+1])
    uvs.extend(np.c_[phase/(2*np.pi),np.ones(sides+1)])
    halves=[[],[]]
    for i in range(len(profile)):
        for j in range(sides):
            a=i*(sides+1)+j; d=a+sides+1
            halves[int(i>=7)].extend(((a,a+1,d+1),(a,d+1,d)))
    if whole:
        return glb.geometry(pos, normals, uvs, halves[0] + halves[1])
    upper=glb.geometry(pos,normals,uvs,halves[0])
    lower=dict(upper,indices=glb.array(np.ravel(halves[1]),True))
    return upper,lower


def wire(glb, name, center, radius_x, radius_y, thickness, angle, metal, split=False, straight=0):
    # Dimensions in bead pitches. For the split ring, sweep a two-turn helix
    # with capped ends; neighbouring oval links alternate planes.
    steps = 144 if split else 40
    t = np.linspace(-np.pi/2, -np.pi/2 + 2*np.pi*(1.89 if split else 1),
                    steps, endpoint=split)
    if straight:
        # Two half-ellipses joined by straight rails. The bottom rail threads
        # the aligned bores of all four beads without cutting into the plastic.
        t = np.r_[np.linspace(-np.pi/2, np.pi/2, steps//2),
                  np.linspace(np.pi/2, 3*np.pi/2, steps//2)]
    lift = thickness*2.12/(2*np.pi) if split else 0
    depth = lift*(t-t.mean())
    centerline = np.c_[radius_x*np.cos(t), radius_y*np.sin(t), depth]
    if straight:
        centerline[:steps//2, 0] += straight
        centerline[steps//2:, 0] -= straight
    tangent = np.c_[-radius_x*np.sin(t), radius_y*np.cos(t), np.full_like(t,lift)]
    tangent /= np.linalg.norm(tangent,axis=1)[:,None]
    radial = np.c_[np.cos(t)/radius_x, np.sin(t)/radius_y, np.zeros_like(t)]
    radial /= np.linalg.norm(radial,axis=1)[:,None]
    across = np.cross(tangent,radial)
    phi = 2*np.pi*np.arange(11)/10
    n = radial[:,None,:]*np.cos(phi)[None,:,None] + across[:,None,:]*np.sin(phi)[None,:,None]
    v = centerline[:,None,:] + thickness*n
    v, n = v.reshape(-1,3), n.reshape(-1,3)
    uv = np.array([(i/(steps-1)*5,j/10) for i in range(steps) for j in range(11)])
    faces = []
    for i in range(steps-1 if split else steps):
        for j in range(10):
            a=i*11+j; d=((i+1)%steps)*11+j
            faces.extend(((a,a+1,d+1),(a,d+1,d)))
    if split:
        for i,normal in ((0,-tangent[0]), (steps-1,tangent[-1])):
            first = len(v)
            v = np.vstack([v,v[11*i:11*i+10],centerline[i]])
            n = np.vstack([n,np.tile(normal,(11,1))])
            uv = np.vstack([uv,np.c_[.5+.45*np.cos(phi[:10]),.5+.45*np.sin(phi[:10])],[.5,.5]])
            for j in range(10):
                a,b = first+j,first+(j+1)%10
                faces.append((first+10,b,a) if i==0 else (first+10,a,b))
    angle = np.deg2rad(angle)
    rot = np.array([[np.cos(angle),0,np.sin(angle)],[0,1,0],[-np.sin(angle),0,np.cos(angle)]])
    glb.part(name,glb.geometry((v@rot.T+center)*PITCH,n@rot.T,uv,faces),metal)


def finish_maps():
    """Seamless micro-relief and roughness maps for pressed plastic and brushed steel."""
    rng=np.random.default_rng(24191)
    result=[]
    for metal in (False,True):
        noise=rng.standard_normal((128,128))
        grain=gaussian_filter(noise,(.65,9) if metal else (.95,1.45),mode="wrap")
        broad=gaussian_filter(noise,(2.5,14) if metal else (4,5),mode="wrap")
        height=.7*grain/grain.std()+.3*broad/broad.std()
        dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.25
        dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.25
        n=np.dstack((-dx,dy,np.ones_like(dx))); n/=np.linalg.norm(n,axis=2)[:,:,None]
        normal=np.uint8(np.clip((n*.5+.5)*255,0,255))
        rm=np.full((128,128,3),255,np.uint8)
        rm[:,:,1]=np.uint8(np.clip(213+15*height,150,254))
        material="Aço escovado" if metal else "Polímero prensado"
        for typ,arr in (("micro-relevo",normal),("rugosidade",rm)):
            out=io.BytesIO()
            Image.fromarray(arr).save(out,format="PNG",optimize=True)
            result.append((material+" / "+typ,out.getvalue()))
    return result


def build(key, label, beads, textures):
    glb = GLB()
    glb.add_finishes(textures)
    glb.doc["scenes"][0]["name"] = label
    front,back = bead_geometry(glb)
    width = max(x for x,y,c in beads)+1
    height = max(y for x,y,c in beads)+1
    # Hang the charm from an actual bead near its centre of mass.
    attach = min(beads, key=lambda b: b[1] + .40*abs(b[0]-(width-1)/2))
    ax,ay = attach[0]-(width-1)/2, height-attach[1]
    groups = defaultdict(list)
    for x,y,color in beads:
        groups[color].append([(x-(width-1)/2)*PITCH, (height-y)*PITCH, 0])
    for rgb,offsets in groups.items():
        hexcolor = "%02x%02x%02x" % tuple(rgb)
        material = glb.material("Polímero #"+hexcolor,rgb,0,.44)
        glb.part("Frente "+hexcolor,front,material,offsets)
    backing = glb.material("Verso preto acetinado",(22,22,24),0,.56)
    glb.part("Verso preto",back,backing,[v for group in groups.values() for v in group])
    metal = glb.material("Aço escovado",(212,217,224),.97,.265)
    for i,angle in enumerate((86,8,81)):
        wire(glb,"Elo "+str(i+1),(ax,ay+1+i*1.64,0),1.04,1.06,.119,angle,metal)
    ring_radius = np.clip(width*.245, 3.8, 5.5)
    wire(glb,"Argola dupla",(ax,ay+5.18+ring_radius,0),ring_radius,ring_radius,.22,-7,metal,True)
    glb.save(DEST/(key+".glb"))


if __name__ == "__main__":
    DEST.mkdir(parents=True,exist_ok=True)
    html = BeautifulSoup((ROOT/"index.html").read_text(encoding="utf8"), "html.parser")
    offline = {}
    finishes = finish_maps()
    for item in html.select("[data-product]"):
        key = item["data-product"]
        label = item.get("data-name") or item.select_one("h3").get_text(strip=True)
        beads = pattern(key,ROOT/item.img["src"])
        build(key,label,beads,finishes)
        data = (DEST/(key+".glb")).read_bytes()
        offline[key] = base64.b64encode(gzip.compress(data,mtime=0)).decode("ascii")
    # Browsers restrict file:// fetch. Load this compact fallback only on disk.
    (DEST/"offline.js").write_text("window.localKeychainModels="+json.dumps(offline,separators=(",",":"))+";\n",encoding="ascii")
    print(f"{len(offline)} GLBs — {DEST}")

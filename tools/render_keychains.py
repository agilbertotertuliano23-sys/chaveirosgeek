"""Render catalog views from the exported geometry with an offscreen OpenGL context."""

import json
import struct
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from bs4 import BeautifulSoup
import moderngl

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT/"assets"/"3d"
VERTEX = """
#version 330
in vec3 pos, normal, offset;
in vec2 uv;
uniform mat3 rotation;
uniform vec3 center;
uniform float size;
uniform float aspect;
out vec3 N;
out vec3 point;
out vec2 st;
void main() {
    vec3 p = rotation * (pos + offset - center) / size;
    gl_Position = vec4(p.x/aspect, p.y, -p.z * 0.12, 1.);
    N = rotation * normal;
    point=p; st=uv;
}
"""
FRAGMENT = """
#version 330
in vec3 N;
in vec3 point;
in vec2 st;
uniform vec3 base;
uniform float metal;
uniform vec3 keyTint;
uniform float sweep;
uniform float rough, strength;
uniform sampler2D micro, roughmap;
out vec4 color;
void main(){
    vec3 n = normalize(N);
    vec3 q1=dFdx(point),q2=dFdy(point);
    vec2 t1=dFdx(st),t2=dFdy(st);
    vec3 tx=cross(q2,n)*t1.x+cross(n,q1)*t2.x;
    vec3 ty=cross(q2,n)*t1.y+cross(n,q1)*t2.y;
    float inv=inversesqrt(max(0.000000001,max(dot(tx,tx),dot(ty,ty))));
    vec3 mapped=texture(micro,st).rgb*2.-1.;
    n=normalize(n*mapped.z+(tx*mapped.x+ty*mapped.y)*strength*inv);
    vec3 light = normalize(vec3(-0.55+sweep,0.72,1.0));
    float diff = max(dot(n,light),0.0);
    float rgh=rough*texture(roughmap,st).g;
    float spec = pow(max(dot(n,normalize(light+vec3(0,0,1))),0.0),mix(130.,18.,rgh));
    vec3 r = reflect(vec3(0,0,-1),n);
    float softbox = smoothstep(0.14,0.46,abs(r.x)-r.y*0.21);
    float rim=pow(1.-abs(n.z),3.);
    vec3 plastic = base * (0.46+0.65*diff) + vec3(.055*spec + .042*rim);
    vec3 steel = vec3(0.12,0.14,0.17) + softbox*vec3(0.75,0.78,0.83)
                 + vec3(0.13*max(n.y,0.0)) + spec*0.5 - .12*rgh;
    vec3 tint = mix(vec3(1.),keyTint,0.15+0.38*rim+0.28*metal);
    color = vec4(pow(max(mix(plastic,steel,metal)*tint,vec3(0.)), vec3(1.0/2.2)),1.0);
}
"""


def unpack(path,ctx):
    raw = path.read_bytes()
    jlen = struct.unpack_from("<I",raw,12)[0]
    doc = json.loads(raw[20:20+jlen])
    binary = raw[28+jlen:]

    def read(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        return np.frombuffer(binary, dtype="<u2" if a["type"]=="SCALAR" else "<f4",
                             count=a["count"]*{"SCALAR":1,"VEC2":2,"VEC3":3}[a["type"]],
                             offset=v["byteOffset"]).reshape(a["count"],-1)

    textures=[]
    for image in doc["images"]:
        view=doc["bufferViews"][image["bufferView"]]
        start=view["byteOffset"]
        im=Image.open(BytesIO(binary[start:start+view["byteLength"]])).convert("RGB")
        tex=ctx.texture(im.size,3,im.tobytes())
        tex.build_mipmaps()
        textures.append(tex)
    groups=[]
    for node in doc["nodes"]:
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        mat = doc["materials"][prim["material"]]
        attr = prim["attributes"]
        ext = node.get("extensions",{}).get("EXT_mesh_gpu_instancing")
        offsets = read(ext["attributes"]["TRANSLATION"]) if ext else np.zeros((1,3),"f4")
        if "translation" in node:
            offsets = offsets + np.asarray(node["translation"], dtype="f4")
        groups.append((read(attr["POSITION"]),read(attr["NORMAL"]),read(attr["TEXCOORD_0"]),read(prim["indices"]),offsets,mat))
    return groups,textures


def rotation(yaw, roll):
    a,b = np.deg2rad([yaw,roll])
    cy,sy,cz,sz=np.cos(a),np.sin(a),np.cos(b),np.sin(b)
    return np.array([[cz*cy,-sz,cz*sy],[sz*cy,cz,sz*sy],[-sy,0,cy]],"f4")


class KeychainScene:
    def __init__(self,path,ctx,prog):
        self.prog=prog
        self.groups=[]
        self.resources=[]
        parts,self.textures=unpack(path,ctx)
        minima,maxima=[],[]
        for pos,normals,uv,indices,offsets,mat in parts:
            vb=ctx.buffer(np.c_[pos,normals,uv].astype("f4").tobytes())
            ib=ctx.buffer(indices.tobytes())
            ob=ctx.buffer(offsets.astype("f4").tobytes())
            vao=ctx.vertex_array(prog,[(vb,"3f 3f 2f","pos","normal","uv"),(ob,"3f/i","offset")],ib,index_element_size=2)
            self.resources.extend([vao,vb,ib,ob])
            self.groups.append((vao,len(offsets),mat))
            minima.append(pos.min(axis=0)+offsets.min(axis=0))
            maxima.append(pos.max(axis=0)+offsets.max(axis=0))
        lo,hi=np.min(minima,axis=0),np.max(maxima,axis=0)
        self.center=(lo+hi)/2
        self.height=hi[1]-lo[1]
        self.size=max(hi-lo)*.545
        self.ring_center=(minima[-1]+maxima[-1])/2
        self.ring_radius=(maxima[-1][1]-minima[-1][1])/2
        prog["micro"].value=0
        prog["roughmap"].value=1

    def draw(self,target,rotation_matrix,size,aspect=1,tint=(1,1,1),sweep=0):
        prog=self.prog
        prog["center"].value=tuple(target)
        prog["rotation"].write(rotation_matrix.T.tobytes())
        prog["size"].value=size
        prog["aspect"].value=aspect
        prog["keyTint"].value=tuple(tint)
        prog["sweep"].value=sweep
        for vao,count,material in self.groups:
            m=material["pbrMetallicRoughness"]
            self.textures[material["normalTexture"]["index"]].use(0)
            self.textures[m["metallicRoughnessTexture"]["index"]].use(1)
            prog["strength"].value=material["normalTexture"]["scale"]
            prog["rough"].value=m["roughnessFactor"]
            prog["base"].value=tuple(m["baseColorFactor"][:3])
            prog["metal"].value=m["metallicFactor"]
            vao.render(instances=count)

    def release(self):
        for resource in self.resources+self.textures: resource.release()


def render(path, ctx, prog, frame):
    scene=KeychainScene(path,ctx,prog)
    views=[]
    for yaw,roll,factor,focus in ((0,0,1,0),(-52,0,1,0),(52,0,1,0),(180,0,1,0),
                                  (12,0,.46,.30),(-15,0,.73,-.19)):
        frame.use()
        ctx.clear(0,0,0,0,depth=1)
        target=scene.center.copy()
        target[1]+=focus*scene.height
        if focus>0:
            target[0]=scene.ring_center[0]
        scene.draw(target,rotation(yaw,roll),scene.size*factor)
        img=Image.frombytes("RGBA",frame.size,frame.read(components=4,alignment=1))
        views.append(img.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize((256,256),Image.Resampling.LANCZOS))
    scene.release()
    return views


if __name__=="__main__":
    ctx=moderngl.create_standalone_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    prog=ctx.program(vertex_shader=VERTEX,fragment_shader=FRAGMENT)
    frame=ctx.simple_framebuffer((512,512),components=4)
    preview=DIR/"vistas"
    preview.mkdir(exist_ok=True)
    html=BeautifulSoup((ROOT/"index.html").read_text(encoding="utf8"),"html.parser")
    items=html.select("[data-product]")
    paper=Image.new("RGB",(1500,100+((len(items)+5)//6)*235),"#171519")
    draw=ImageDraw.Draw(paper)
    fonts=Path("C:/Windows/Fonts")
    title=ImageFont.truetype(str(fonts/"arialbd.ttf"),40)
    label=ImageFont.truetype(str(fonts/"arial.ttf"),19)
    draw.text((34,22),"Chaveiros Geek  /  Coleção 3D",font=title,fill="#e8e8dd")
    for i,link in enumerate(items):
        key=link["data-product"]
        name=link.get("data-name") or link.select_one("h3").get_text(strip=True)
        views=render(DIR/(key+".glb"),ctx,prog,frame)
        sheet=Image.new("RGBA",(768,512))
        for j,im in enumerate(views):
            sheet.paste(im,(j%3*256,j//3*256))
        sheet.save(preview/(key+".webp"),quality=88,method=5)
        x,y=i%6*250,88+i//6*235
        photo=views[0].resize((200,200),Image.Resampling.LANCZOS)
        paper.paste(photo,(x+25,y),photo)
        draw.text((x+125,y+202),name,anchor="mt",font=label,fill="#faf2e4")
    paper.save(DIR/"colecao-3d.jpg",quality=92)
    frame.release();prog.release();ctx.release()

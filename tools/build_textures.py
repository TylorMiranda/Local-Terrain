#!/usr/bin/env python3
"""Download CC0 scans and build Local Terrain 8K texture sets.
usage: build_textures.py [--size 8192] [--src DIR] [--out DIR] [--no-dds] [region ...]
Output per region: <id>.dds (BC7 sRGB), <id>_n.dds (BC7, DirectX normal, gloss in alpha), <id>_p.dds (BC4 height)."""
import argparse, json, os, struct, subprocess, time
import cv2, numpy as np
T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.1f}s]",*a,flush=True)
# region -> (Poly Haven scan, recipe). A recipe is a grading function below, or
# (chroma kept from the scan, tone ramp, layers). Ramps run dark to light in RGB.
# Layer: (mask, start, full, opacity, ramp). Masks are 0-255: low / high ground, red = where the scan is redder,
# streak = vertical runs, band = level beds, patch = broad noise.
SETS={
"karth_canyonlands":("cliff_side",(.12,[(0,(38,30,24)),(80,(104,85,66)),(160,(154,131,105)),(255,(204,184,154))],
    [("band",120,170,.62,[(0,(36,24,17)),(90,(84,62,46)),(255,(148,114,84))]),("band2",150,190,.5,[(0,(74,60,44)),(120,(186,164,128)),(255,(236,220,188))])])),
"redoran_escarpment":("marble_rock_03",(.05,[(0,(12,12,14)),(90,(50,51,54)),(170,(88,88,90)),(255,(138,137,135))],
    [("high",190,240,.3,[(0,(50,48,46)),(255,(156,150,142))])])),
"druadach_karst":("marble_rock_01",(.10,[(0,(38,38,35)),(80,(118,117,110)),(160,(152,150,142)),(255,(204,201,191))],
    [("low",170,225,.45,[(0,(30,33,28)),(255,(120,124,108))])])),
"reach_badlands":("quarry_wall_02",(.10,[(0,(34,22,15)),(90,(90,69,52)),(170,(132,104,79)),(255,(186,158,126))],
    [("patch",140,185,.45,[(0,(42,23,15)),(110,(116,68,43)),(255,(176,118,80))])])),
"whiterun_plain":("rock_face_03",(.10,[(0,(34,30,27)),(90,(92,85,77)),(170,(134,126,115)),(255,(186,178,165))],
    [("band",150,190,.3,[(0,(26,24,23)),(255,(136,130,122))])])),
"ilinalta_basin":("rock_wall_02",(.04,[(0,(18,21,20)),(90,(66,71,67)),(170,(101,107,100)),(255,(156,161,150))],
    [("low",165,215,.45,[(0,(18,24,15)),(130,(62,72,46)),(255,(108,118,80))])])),
"jerall_piedmont":("rock_pitted_mossy",(.0,[(0,(24,25,26)),(80,(72,73,75)),(160,(108,109,110)),(255,(162,161,158))],
    [("low",166,186,.85,[(0,(14,19,9)),(120,(50,62,28)),(255,(98,108,58))])])),
"throat_nunatak":("marble_cliff_01",(.05,[(0,(30,34,40)),(80,(90,97,106)),(160,(130,138,147)),(255,(186,194,201))],
    [("high",205,245,.4,[(0,(180,190,200)),(255,(228,234,238))])])),
"rift_graben":("rock_face_04",(.14,[(0,(16,14,11)),(90,(62,55,45)),(170,(100,90,74)),(255,(154,142,120))],
    [("streak",145,195,.55,[(0,(9,8,6)),(120,(38,31,22)),(255,(92,78,56))])])),
"velothi_scarp":("marble_cliff_06",(.02,[(0,(22,23,26)),(80,(66,68,72)),(160,(99,101,104)),(255,(152,152,151))],
    [("streak",158,186,.62,[(0,(40,25,17)),(110,(118,78,50)),(255,(182,142,104))]),("streak2",165,200,.6,[(0,(20,32,28)),(120,(70,100,86)),(255,(148,172,156))])])),
"aalto_travertine":("marble_cliff_04","travertine"),
"yorgrim_basalt":("dark_rock_02","basalt"),
"haafingar_coast":("rock_2",(.06,[(0,(34,34,30)),(80,(110,107,96)),(160,(138,134,120)),(255,(186,181,165))],
    [("low",185,235,.5,[(0,(22,28,26)),(255,(98,106,96))])])),
"hjaalmarch_delta":("rock_face",(.08,[(0,(15,14,11)),(90,(52,48,39)),(170,(82,77,64)),(255,(128,121,102))],
    [("streak",140,190,.6,[(0,(10,8,5)),(120,(40,29,18)),(255,(84,64,42))]),("low",185,230,.4,[(0,(22,26,14)),(255,(84,90,54))])])),
"winterhold_shelf":("marble_cliff_05",(.05,[(0,(20,28,39)),(80,(58,74,93)),(160,(88,107,128)),(255,(148,168,187))],
    [("patch",160,195,.75,[(0,(98,130,154)),(120,(164,196,216)),(255,(232,245,251))])])),
"pale_moraine":("rocks_ground_06",(.03,[(0,(30,30,31)),(90,(80,79,78)),(170,(118,117,114)),(255,(170,168,164))],
    [("high",180,225,.7,[(0,(160,168,176)),(120,(210,216,222)),(255,(246,249,251))])])),
"dawnstar_orebelt":("marble_cliff_02",(.0,[(0,(13,15,19)),(90,(50,55,62)),(170,(80,87,95)),(255,(140,147,154))],
    [("streak",162,190,.65,[(0,(36,20,13)),(110,(104,61,38)),(255,(160,108,72))]),("vein",0,255,.85,[(0,(120,124,128)),(255,(234,237,239))])])),
"solstheim_ashlands":("sandstone_cracks",(.02,[(0,(20,19,19)),(90,(56,54,53)),(170,(76,73,71)),(255,(114,109,103))],
    [("low",150,215,.7,[(0,(74,68,62)),(120,(104,98,91)),(255,(146,138,128))])])),
"moesring_range":("dark_rock",(.04,[(0,(12,15,21)),(90,(44,52,65)),(170,(72,82,98)),(255,(124,136,152))],
    [("high",150,220,.55,[(0,(110,130,146)),(120,(172,190,203)),(255,(234,243,248))])])),
"vale_glacial_trough":("marble_rock_02",(.04,[(0,(62,74,87)),(80,(134,147,158)),(160,(160,171,180)),(255,(208,216,222))],
    [("band",125,155,.8,[(0,(34,42,54)),(120,(86,99,114)),(255,(146,160,173))])])),
}
UA=["curl","-fsSL","--retry","3","-A","LocalTerrain/0.1"]
def res(size): return {1024:"1k",2048:"2k",4096:"4k",8192:"8k"}[size]
def fetch(asset,size,src):
    info=json.loads(subprocess.run(UA+[f"https://api.polyhaven.com/files/{asset}"],capture_output=True,check=True).stdout)
    out={}
    for key,fmt in(("Diffuse","jpg"),("nor_dx","jpg"),("Displacement","png"),("Rough","jpg")):
        u=info[key][res(size)][fmt]["url"]; p=os.path.join(src,os.path.basename(u))
        if not os.path.exists(p):
            log("download",os.path.basename(p)); subprocess.run(UA+["-o",p+".part",u],check=True); os.replace(p+".part",p)
        out[key]=p
    return out
def noise(size,cells,seed):
    """tileable smooth noise, uint8"""
    cy,cx=cells if isinstance(cells,tuple) else (cells,cells)
    n=np.random.default_rng(seed).random((cy,cx),np.float32)
    n=np.pad(n,4,mode="wrap"); ky,kx=256//cy,256//cx
    n=cv2.resize(n,None,fx=kx,fy=ky,interpolation=cv2.INTER_CUBIC)[4*ky:-4*ky,4*kx:-4*kx]
    n=cv2.normalize(n,None,0,255,cv2.NORM_MINMAX).astype(np.uint8)
    n=np.pad(n,2,mode="wrap"); f=size//256
    return cv2.resize(n,None,fx=f,fy=f,interpolation=cv2.INTER_CUBIC)[2*f:-2*f,2*f:-2*f]
def fractal(size,seed):
    """tileable multi-octave noise, uint8"""
    o=[noise(size,c,seed+i) for i,c in enumerate((8,16,32,64))]
    # finer octaves: shrink and repeat a tile, which stays tileable
    for r in(4,8): o.append(np.tile(cv2.resize(o[3],(size//r,size//r),interpolation=cv2.INTER_AREA),(r,r)))
    acc=np.zeros((size,size),np.uint16)
    for w,x in zip((60,55,50,40,30,20),o): acc=cv2.add(acc,cv2.multiply(x,1,scale=w,dtype=cv2.CV_16U))
    lo,hi=np.percentile(acc[::8,::8],(1,99)); return cv2.convertScaleAbs(cv2.subtract(acc,float(lo)),alpha=255/(hi-lo))
def detail(h):
    """height minus its broad shape, centred on 128: cracks and edges only"""
    s=h.shape[0]//16; b=cv2.resize(cv2.blur(cv2.resize(h,(s,s),interpolation=cv2.INTER_AREA),(9,9)),h.shape[::-1],interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(h,3,b,-3,128)
def ramp(stops):
    x=np.arange(256); xs=[s[0] for s in stops]
    v=np.stack([np.interp(x,xs,[s[1][c] for s in stops]) for c in(2,1,0)],1)
    return (v+16*np.exp(-v/28)).astype(np.uint8).reshape(256,1,3)   # lift the darkest tones: near-zero albedo turns cracks solid black in game
def lerp(a,b,m):
    m3=cv2.merge([m,m,m]); return cv2.add(cv2.multiply(a,cv2.bitwise_not(m3),scale=1/255),cv2.multiply(b,m3,scale=1/255))
def lut(img,x,y): return cv2.LUT(img,np.interp(np.arange(256),x,y).astype(np.uint8))
def norm(x,lo=1,hi=99):
    a,b=np.percentile(x[::16,::16],(lo,hi)); return lut(x,(a,max(b,a+1)),(0,255))
def warp(m,seed,amt):
    """bend a mask with tileable noise so nothing runs ruler-straight"""
    s=m.shape[0]; q=min(s,2048); m=cv2.resize(m,(q,q),interpolation=cv2.INTER_AREA)
    y,x=np.mgrid[0:q,0:q].astype(np.float32); f=lambda k:(fractal(q,k).astype(np.float32)/255-.5)*amt*q
    m=cv2.remap(m,(x+f(seed)*.6)%q,(y+f(seed+9))%q,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    f=s//q; m=np.pad(m,2,mode="wrap")
    return cv2.resize(m,None,fx=f,fy=f,interpolation=cv2.INTER_CUBIC)[2*f:-2*f or None,2*f:-2*f or None]
def mask(kind,d,h,seed):
    s=d.shape[0]
    if kind=="low": m=cv2.bitwise_not(norm(h))
    elif kind=="high": m=norm(h)
    elif kind=="red": m=norm(cv2.cvtColor(d,cv2.COLOR_BGR2LAB)[:,:,1],5,99)
    elif kind.startswith("streak"): m=warp(norm(cv2.addWeighted(noise(s,(4,32),seed),.6,noise(s,(8,128),seed+1),.4,0)),seed,.05)
    elif kind.startswith("band"): m=warp(norm(cv2.addWeighted(noise(s,(16,2),seed),.6,noise(s,(64,2),seed+1),.4,0)),seed,.05)
    elif kind=="patch": m=fractal(s,seed)
    elif kind=="vein":  # thin lines where warped noise crosses its middle value, broken up along their length
        v=warp(noise(s,(8,4),seed),seed,.12); line=lut(cv2.absdiff(v,128),(0,2.2,5),(255,190,0))
        return cv2.multiply(line,lut(fractal(s,seed+3),(110,165),(0,255)),scale=1/255)
    # rock detail and noise break up the edge
    g=cv2.cvtColor(d,cv2.COLOR_BGR2GRAY); grain=cv2.addWeighted(g,3,cv2.blur(g,(s//64+1,)*2),-3,128)
    return cv2.addWeighted(cv2.addWeighted(m,.72,fractal(s,seed+5),.28,0),.8,grain,.2,0)
def grade(d,h,recipe,seed):
    keep,base,layers=recipe; s=d.shape[0]; g=cv2.cvtColor(d,cv2.COLOR_BGR2GRAY)
    b=cv2.blur(np.pad(cv2.resize(g,(256,256),interpolation=cv2.INTER_AREA),40,mode="wrap"),(65,65))[36:-36,36:-36]; f=s//256
    b=cv2.resize(b,None,fx=f,fy=f,interpolation=cv2.INTER_LINEAR)[4*f:-4*f,4*f:-4*f]   # wrap the edges, or the tile shows a seam
    g=norm(cv2.addWeighted(g,1,b,-.5,64)); g3=cv2.merge([g,g,g])   # evens out broad light and dark, which would show as repeats
    out=cv2.LUT(g3,ramp(base))
    if keep:
        o=cv2.cvtColor(out,cv2.COLOR_BGR2LAB); q=cv2.cvtColor(d,cv2.COLOR_BGR2LAB)
        o[:,:,1:]=cv2.addWeighted(o[:,:,1:],1-keep,q[:,:,1:],keep,0); out=cv2.cvtColor(o,cv2.COLOR_LAB2BGR)
    for i,(kind,lo,hi,op,r) in enumerate(layers):
        m=lut(mask(kind,d,h,seed*31+i*7),(lo,hi),(0,255*op)); out=lerp(out,cv2.LUT(g3,ramp(r)),m)
    return out
def travertine(d,h):
    g=cv2.cvtColor(d,cv2.COLOR_BGR2GRAY); s=d.shape[0]
    lo,hi=np.percentile(g[::16,::16],(1,99)); g=lut(g,(lo,hi),(0,255))
    g3=cv2.merge([g,g,g])
    white=cv2.LUT(g3,ramp([(0,(70,56,42)),(70,(150,132,108)),(150,(184,173,153)),(255,(220,213,197))]))
    ochre=cv2.LUT(g3,ramp([(0,(60,38,20)),(70,(138,92,48)),(150,(190,140,82)),(255,(226,190,136))]))
    # iron stain: where the scan itself is redder, broken up by noise
    lab=cv2.cvtColor(d,cv2.COLOR_BGR2LAB); a=lab[:,:,1]; lo,hi=np.percentile(a[::16,::16],(55,99))
    m=cv2.multiply(lut(a,(lo,hi),(0,255)),lut(noise(s,8,1),(70,190),(50,255)),scale=1/255)
    return lerp(white,ochre,m)
def basalt(d,h):
    s=d.shape[0]; d=lerp(d,cv2.cvtColor(cv2.cvtColor(d,cv2.COLOR_BGR2GRAY),cv2.COLOR_GRAY2BGR),np.full((s,s),150,np.uint8))
    d=lut(d,(0,255),(4,215))
    # sulfur collects in low spots
    lo,hi=np.percentile(h[::16,::16],(1,45)); low=lut(h,(lo,hi),(255,0))
    g=cv2.cvtColor(d,cv2.COLOR_BGR2GRAY); grain=cv2.addWeighted(g,4,cv2.blur(g,(s//64+1,)*2),-4,128)
    k=cv2.addWeighted(cv2.addWeighted(fractal(s,2),.75,grain,.25,0),.55,low,.45,0)
    m=lut(k,(158,192),(0,165))   # sharp threshold gives crusty, broken edges
    g=cv2.cvtColor(d,cv2.COLOR_BGR2GRAY)
    return lerp(d,cv2.LUT(cv2.merge([g,g,g]),ramp([(0,(66,58,30)),(70,(150,136,74)),(255,(222,212,150))])),m)
def height8(p):
    h=cv2.imread(p,cv2.IMREAD_UNCHANGED); h=h if h.ndim==2 else h[:,:,0]
    lo,hi=np.percentile(h[::16,::16],(.2,99.8)); return cv2.convertScaleAbs(cv2.subtract(h,float(lo)),alpha=255/(hi-lo))
def write_dds(path,img,fmt):
    import etcpak
    size=img.shape[0]; data=[]; m=img; prm=None
    if fmt==98:   # the default weights favour green, as for color. Normals need both axes equal
        prm=etcpak.BC7CompressBlockParams(); prm.init_linear_weights(); prm.m_weights=[4,4,2,1]
    while True:
        n=m.shape[0]; q=m
        if n<4: q=np.ascontiguousarray(cv2.resize(m,(4,4),interpolation=cv2.INTER_NEAREST))
        b,n4=q.tobytes(),q.shape[0]
        data.append(etcpak.compress_bc4(b,n4,n4) if fmt==80 else etcpak.compress_bc3(b,n4,n4) if fmt==77 else etcpak.compress_bc7(b,n4,n4,prm))
        if n==1: break
        m=cv2.resize(m,(n//2,n//2),interpolation=cv2.INTER_AREA)
    bs=8 if fmt==80 else 16
    hdr=struct.pack("<4s7I44x",b"DDS ",124,0xA1007,size,size,size*size*bs//16,1,len(data))
    hdr+=struct.pack("<2I4s5I",32,4,b"DX10",0,0,0,0,0)+struct.pack("<5I",0x401008,0,0,0,0)+struct.pack("<5I",fmt,3,0,1,0)
    assert len(hdr)==148
    with open(path,"wb") as f: f.write(hdr); [f.write(b) for b in data]
def write_black_cube(path):
    """1x1 black cube map: the engine needs something in the reflection slot"""
    hdr=struct.pack("<4s7I44x",b"DDS ",124,0x100F,1,1,4,0,1)+struct.pack("<8I",32,0x41,0,32,0xFF0000,0xFF00,0xFF,0xFF000000)+struct.pack("<5I",0x1008,0xFE00,0,0,0)
    assert len(hdr)==128
    with open(path,"wb") as f: f.write(hdr+b"\0\0\0\xff"*6)
def build(rid,a):
    asset,fn=SETS[rid]; f=fetch(asset,a.size,a.src); log(rid,"grade")
    h=height8(f["Displacement"]); d=cv2.imread(f["Diffuse"])
    d=globals()[fn](d,h) if isinstance(fn,str) else grade(d,h,fn,1+list(SETS).index(rid))
    n=cv2.imread(f["nor_dx"]); gl=cv2.bitwise_not(cv2.imread(f["Rough"],0))
    for x in(h,n,gl): assert x.shape[:2]==d.shape[:2]==(a.size,a.size),x.shape
    if a.no_dds: return d,n,h
    rgba=lambda bgr,al: cv2.merge([bgr[:,:,2],bgr[:,:,1],bgr[:,:,0],al])
    o=os.path.join(a.out,rid)
    log(rid,"compress diffuse"); write_dds(o+".dds",rgba(d,np.full_like(h,255)),99)
    log(rid,"compress normal"); write_dds(o+"_n.dds",rgba(n,gl),98)
    # complex material mask: black with height in alpha. 0 and 255 would switch depth off for that pixel. Height is smooth, so half size loses nothing
    log(rid,"compress height"); m=np.clip(cv2.resize(h,(a.size//2,)*2,interpolation=cv2.INTER_AREA),6,249); z=np.zeros_like(m)
    write_dds(o+"_m.dds",cv2.merge([z,z,z,m]),77)
    return d,n,h
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("regions",nargs="*"); p.add_argument("--size",type=int,default=8192)
    p.add_argument("--src",default="source"); p.add_argument("--out",default="build/textures/LocalTerrain"); p.add_argument("--no-dds",action="store_true")
    a=p.parse_args(); os.makedirs(a.src,exist_ok=True); os.makedirs(a.out,exist_ok=True)
    if not a.no_dds: write_black_cube(os.path.join(a.out,"black_cube.dds"))
    for r in a.regions or SETS: build(r,a)
    log("done")

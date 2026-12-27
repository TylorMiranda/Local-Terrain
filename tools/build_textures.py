#!/usr/bin/env python3
"""Download CC0 scans and build Local Terrain 8K texture sets.
usage: build_textures.py [--size 8192] [--src DIR] [--out DIR] [--no-dds] [region ...]
Output per region: <id>.dds (BC7 sRGB), <id>_n.dds (BC7, DirectX normal, gloss in alpha), <id>_p.dds (BC4 height)."""
import argparse, json, os, struct, subprocess, time
import cv2, numpy as np
T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.1f}s]",*a,flush=True)
SETS={"aalto_travertine":("cliff_side","travertine"),"yorgrim_basalt":("dark_rock_02","basalt")}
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
    n=np.random.default_rng(seed).random((cells,cells),np.float32)
    n=np.pad(n,4,mode="wrap"); k=256//cells
    n=cv2.resize(n,None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)[4*k:-4*k,4*k:-4*k]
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
    return np.stack([np.interp(x,xs,[s[1][c] for s in stops]) for c in(2,1,0)],1).astype(np.uint8).reshape(256,1,3)
def lerp(a,b,m):
    m3=cv2.merge([m,m,m]); return cv2.add(cv2.multiply(a,cv2.bitwise_not(m3),scale=1/255),cv2.multiply(b,m3,scale=1/255))
def lut(img,x,y): return cv2.LUT(img,np.interp(np.arange(256),x,y).astype(np.uint8))
def travertine(d,h):
    g=cv2.cvtColor(d,cv2.COLOR_BGR2GRAY); s=d.shape[0]
    lo,hi=np.percentile(g[::16,::16],(1,99)); g=lut(g,(lo,hi),(0,255))
    g3=cv2.merge([g,g,g])
    white=cv2.LUT(g3,ramp([(0,(70,56,42)),(70,(150,132,108)),(150,(208,197,178)),(255,(240,235,222))]))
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
    size=img.shape[0]; data=[]; m=img
    while True:
        n=m.shape[0]; q=m
        if n<4: q=np.ascontiguousarray(cv2.resize(m,(4,4),interpolation=cv2.INTER_NEAREST))
        data.append(etcpak.compress_bc7(q.tobytes(),q.shape[1],q.shape[0],None) if fmt!=80 else etcpak.compress_bc4(q.tobytes(),q.shape[1],q.shape[0]))
        if n==1: break
        m=cv2.resize(m,(n//2,n//2),interpolation=cv2.INTER_AREA)
    bs=8 if fmt==80 else 16
    hdr=struct.pack("<4s7I44x",b"DDS ",124,0xA1007,size,size,size*size*bs//16,1,len(data))
    hdr+=struct.pack("<2I4s5I",32,4,b"DX10",0,0,0,0,0)+struct.pack("<5I",0x401008,0,0,0,0)+struct.pack("<5I",fmt,3,0,1,0)
    assert len(hdr)==148
    with open(path,"wb") as f: f.write(hdr); [f.write(b) for b in data]
def build(rid,a):
    asset,fn=SETS[rid]; f=fetch(asset,a.size,a.src); log(rid,"grade")
    h=height8(f["Displacement"]); d=globals()[fn](cv2.imread(f["Diffuse"]),h)
    n=cv2.imread(f["nor_dx"]); gl=cv2.bitwise_not(cv2.imread(f["Rough"],0))
    for x in(h,n,gl): assert x.shape[:2]==d.shape[:2]==(a.size,a.size),x.shape
    if a.no_dds: return d,n,h
    rgba=lambda bgr,al: cv2.merge([bgr[:,:,2],bgr[:,:,1],bgr[:,:,0],al])
    o=os.path.join(a.out,rid)
    log(rid,"compress diffuse"); write_dds(o+".dds",rgba(d,np.full_like(h,255)),99)
    log(rid,"compress normal"); write_dds(o+"_n.dds",rgba(n,gl),98)
    log(rid,"compress height"); write_dds(o+"_p.dds",cv2.merge([h,h,h,h]),80)
    return d,n,h
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("regions",nargs="*"); p.add_argument("--size",type=int,default=8192)
    p.add_argument("--src",default="source"); p.add_argument("--out",default="build/textures/LocalTerrain"); p.add_argument("--no-dds",action="store_true")
    a=p.parse_args(); os.makedirs(a.src,exist_ok=True); os.makedirs(a.out,exist_ok=True)
    for r in a.regions or SETS: build(r,a)
    log("done")

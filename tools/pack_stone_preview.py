#!/usr/bin/env python3
"""Pack built stone into the offline 3D viewer, wrapped on Skyrim's own mountain meshes.
usage: pack_stone_preview.py "Skyrim - Meshes1.bsa" three.min.js OUT_DIR [--size 4096] [--src DIR] [--images] [region ...]
The meshes are read from your own game files. OUT_DIR holds Bethesda geometry: keep it local, never commit or upload it."""
import argparse,base64,json,os,shutil,struct,sys,types
import cv2,numpy as np,lz4.frame
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import build_textures as bt
# mesh, label, share of its height buried in the ground, camera side
MODELS=[("mountains\\mountainpeak01","Sharp peak",.06,-1.57),("mountains\\mountainpeak02","Full peak",.2,3.9),("mountains\\mountaincliff01","Long cliff wall",.06,1.57),
        ("mountains\\mountaincliff02","Crag",.3,-1.57),("mountains\\mountainridge01","Ridge",.2,-1.57),("rocks\\rockcliff04","Small rock cliff",.05,-1.57)]
def bsa(path,want):
    with open(path,"rb") as f:
        _,v,_,fl,nd,nf,_,lf,_=struct.unpack("<4s8I",f.read(36)); assert v==105,"not a Skyrim SE archive"
        dirs=[struct.unpack("<QIIQ",f.read(24))[1] for _ in range(nd)]; e=[]
        for n in dirs:
            d=f.read(f.read(1)[0])[:-1].decode("cp1252"); e+=[(d,)+struct.unpack("<QII",f.read(16))[1:] for _ in range(n)]
        out={}
        for (d,sz,off),n in zip(e,f.read(lf).split(b"\0")):
            k=(d+"\\"+n.decode("cp1252")).lower()
            if k not in want: continue
            c=bool(fl&4)^bool(sz&0x40000000); sz&=0x3FFFFFFF; back=f.tell(); f.seek(off)
            if fl&0x100: l=f.read(1)[0]; f.read(l); sz-=l+1
            if c: f.read(4); b=lz4.frame.decompress(f.read(sz-4))
            else: b=f.read(sz)
            out[k]=b; f.seek(back)
    return out
class Rd:
    def __init__(s,b,p=0): s.b,s.p=b,p
    def g(s,f): v=struct.unpack_from("<"+f,s.b,s.p); s.p+=struct.calcsize("<"+f); return v if len(v)>1 else v[0]
    def s4(s): n=s.g("I"); v=s.b[s.p:s.p+n]; s.p+=n; return v.decode("cp1252")
def nif(d):
    """BSTriShapes that use the mountain slab textures"""
    r=Rd(d,d.index(b"\n")+1); r.g("I"); r.g("B"); r.g("I"); nb=r.g("I"); assert r.g("I")==100
    for _ in range(3): n=r.g("B"); r.p+=n
    ty=[r.s4() for _ in range(r.g("H"))]; bt_=[ty[r.g("H")&0x7FFF] for _ in range(nb)]; sz=[r.g("I") for _ in range(nb)]
    n=r.g("I"); r.g("I"); [r.s4() for _ in range(n)]; [r.g("I") for _ in range(r.g("I"))]
    off=[r.p+sum(sz[:i]) for i in range(nb)]; out=[]
    def av(q):
        q.g("i"); [q.g("i") for _ in range(q.g("I"))]; q.g("i"); q.g("I"); t=np.array(q.g("3f")); R=np.array(q.g("9f")).reshape(3,3); s=q.g("f"); q.g("i"); return R,t,s
    def vis(i,R0,t0,s0):
        if i<0: return
        q=Rd(d,off[i])
        if bt_[i].endswith("Node"):
            R,t,s=av(q); [vis(k,R0@R,R0@t*s0+t0,s0*s) for k in [q.g("i") for _ in range(q.g("I"))]]
        elif bt_[i]=="BSTriShape":
            R,t,s=av(q); R1=R0@R; t1=R0@t*s0+t0; q.g("4f"); q.g("i"); sh=q.g("i"); q.g("i"); desc=q.g("Q"); nt,nv=q.g("2H"); q.g("I")
            w=Rd(d,off[sh]); w.g("I"); w.g("i"); [w.g("i") for _ in range(w.g("I"))]; w.g("i"); w.g("2I"); uo=w.g("2f"); us=w.g("2f"); w=Rd(d,off[w.g("i")]); w.g("I")
            if "mountainslab" not in w.s4().lower(): return
            vs=(desc&15)*4; o=lambda k:((desc>>(4*k))&15)*4; raw=np.frombuffer(d,np.uint8,nv*vs,q.p).reshape(nv,vs); g=lambda a,n:raw[:,a:a+n].copy()
            out.append((g(0,12).view("<f4")@R1.T*s0*s+t1,(g(o(4),3)/127.5-1)@R1.T,g(o(2),4).view("<f2")*np.array(us)+np.array(uo),g(o(6),3)/255.,np.frombuffer(d,np.uint16,nt*3,q.p+nv*vs)))
    vis(0,np.eye(3),np.zeros(3),1.); k=np.cumsum([0]+[len(x[0]) for x in out])
    return [np.concatenate([x[j] for x in out]).astype("<f4") for j in range(4)]+[np.concatenate([x[4].astype(int)+a for x,a in zip(out,k)]).astype("<u2")]
def borders():
    """real blend widths in meters, per pair of regions"""
    b=json.load(open(os.path.join(HERE,"../data/map/borders.json"))); return [dict(a=e["a"],b=e["b"],w=e["width_m"][1]) for w in b.values() for e in w]
b64=lambda b:base64.b64encode(b).decode()
def jpg(img,q=90):
    return cv2.imencode(".jpg",img,[1,q])[1].tobytes()
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("bsa"); p.add_argument("three"); p.add_argument("out"); p.add_argument("regions",nargs="*")
    p.add_argument("--size",type=int,default=4096); p.add_argument("--src",default="source"); p.add_argument("--no-stone",action="store_true",help="only refresh the page and meshes"); p.add_argument("--images",action="store_true",help="also write 8K images per region")
    a=p.parse_args(); D=os.path.join(a.out,"data"); os.makedirs(D,exist_ok=True); os.makedirs(a.src,exist_ok=True)
    shutil.copy(os.path.join(HERE,"../stone/index.html"),os.path.join(a.out,"Stone Preview 3D.html")); shutil.copy(a.three,os.path.join(D,"three.min.js"))
    key=lambda m:"meshes\\landscape\\"+m+".nif"; files=bsa(a.bsa,{key(m[0]) for m in MODELS}); M={}
    for m,name,cut,az in MODELS:
        v,n,u,c,i=nif(files[key(m)]); M[m.split("\\")[1]]=dict(name=f"{name} ({(v[:,2].max()-v[:,2].min())/70.03:.0f} m tall)",cut=cut,az=az,p=b64(v),n=b64(n),u=b64(u),c=b64(c),i=b64(i))
    reg=[dict(id=r["id"],name=r["name"],prov=q["name"],rock=r["rock"],surface=r["surface"],color=r["color"]) for q in json.load(open(os.path.join(HERE,"../data/regions.json")))["provinces"] for r in q["regions"]]
    for r in reg: r["rock"]=r["rock"].capitalize(); r["surface"]=r["surface"].capitalize()
    bor=borders()
    open(os.path.join(D,"meshes.js"),"w").write("MESHES="+json.dumps(M)+";STONES="+json.dumps(reg)+";BORDERS="+json.dumps(bor))
    for rid in [] if a.no_stone else a.regions or bt.SETS:
        o=types.SimpleNamespace(size=8192 if a.images else a.size,no_dds=True,src=a.src); d,n,h=bt.build(rid,o)
        rough=cv2.imread(bt.fetch(bt.SETS[rid][0],o.size,a.src)["Rough"],0)
        if a.images:
            t=os.path.join(a.out,"Textures",next(r["name"] for r in reg if r["id"]==rid).replace("&","and")); os.makedirs(t,exist_ok=True)
            for f,x in(("Color 8K",d),("Normal 8K",n),("Height 8K",h)):
                for q in(92,88,84,78,70,60):
                    b=jpg(x,q)
                    if len(b)<24e6: break
                open(os.path.join(t,f+".jpg"),"wb").write(b); bt.log(f,q,len(b)//10**6,"MB")
        s=lambda x:x if x.shape[0]==a.size else cv2.resize(x,(a.size,a.size),interpolation=cv2.INTER_AREA)
        d,n,h,rough=map(s,(d,n,h,rough))
        for q in(90,86,82,76,70,60):   # colour, normal, then height in R with roughness in G
            j=[b64(jpg(x,q)) for x in(d,n,cv2.merge([h,rough,h]))]
            if sum(map(len,j))<23.5e6: break
        open(os.path.join(D,rid+".js"),"w").write("STONE="+json.dumps(j))
    bt.log("done")

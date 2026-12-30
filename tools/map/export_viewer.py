#!/usr/bin/env python3
"""Pack the 3D viewer's data. usage: export_viewer.py SURFACE_DIR   (written by build_regions.py --viewer)"""
import sys,os,json,csv,cv2,numpy as np
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."); D=R+"/data/map/"; O=R+"/viewer/data/"; m=json.load(open(D+"map.json"))
crop={"Tamriel":(-50,-34,53,42),"DLC2SolstheimWorld":(1,1,24,26),"DLC01FalmerValley":(-16,-13,10,13)}
short={"Tamriel":"skyrim","DLC2SolstheimWorld":"solstheim","DLC01FalmerValley":"vale"}; V={"Tamriel":4,"DLC2SolstheimWorld":12,"DLC01FalmerValley":12}; out={}
for w,(x0,y0,x1,y1) in crop.items():
    q=np.load(f"{sys.argv[1]}/{w}.npz"); wx0,wy0,wx1,wy1=q["win"]; c=lambda a,p:a[(wy1-y1)*p:(wy1-y0+1)*p,(x0-wx0)*p:(x1-wx0+1)*p]
    z=c(q["z"],32); ok=c(q["ok"].astype(np.float32),32); sea=m["worlds"][w]["sea"]; z=np.maximum(z,sea) if sea is not None else z
    W,H=x1-x0+1,y1-y0+1; v=V[w]; lo,hi=float(z.min()),float(z.max())
    h=cv2.resize(z,(W*v+1,H*v+1),interpolation=cv2.INTER_AREA); u=((h-lo)/(hi-lo)*65535).round().astype(np.uint16)
    cv2.imwrite(O+short[w]+"_height.png",np.dstack([np.zeros_like(u,np.uint8),(u&255).astype(np.uint8),(u>>8).astype(np.uint8)]))   # R=high byte, G=low byte
    s=16 if w=="Tamriel" else 32; gx=cv2.Sobel(z,cv2.CV_32F,1,0)/8/128; gy=cv2.Sobel(z,cv2.CV_32F,0,1)/8/128
    l=np.clip((gx*.55+gy*.55+.8)/np.sqrt(gx*gx+gy*gy+1),.12,1.25)/1.25; l*=.45+.55*cv2.GaussianBlur(ok,(0,0),20)
    sm=cv2.resize(l.astype(np.float32),(W*s,H*s),interpolation=cv2.INTER_AREA); ms=cv2.resize((z<=(sea if sea is not None else -1e9)+200).astype(np.float32),(W*s,H*s),interpolation=cv2.INTER_AREA)
    cv2.imwrite(O+short[w]+"_shade.jpg",np.dstack([np.zeros_like(sm),ms*255,sm*255]).clip(0,255).astype(np.uint8),[1,88])    # R=light, G=sea
    for k in("index","weight"):
        a=c(cv2.imread(D+f"{w}_{k}.png",-1),8)
        # three strongest, opaque: browsers damage colour under low alpha
        if k=="weight": a=a.copy(); a[...,2]=np.clip(a[...,2].astype(int)+a[...,3],0,255)
        cv2.imwrite(O+f"{short[w]}_{k}.png",a[...,:3])
    names={f"{r['x']},{r['y']}":r["cell_name"] for r in csv.DictReader(open(D+"cells.csv")) if r["world"]==w and r["cell_name"]}
    out[short[w]]=dict(cells=[x0,y0,x1,y1],v=v,lo=lo,hi=hi,sea=sea,names=names)
for r,t in(("aalto_travertine","a"),("yorgrim_basalt","y")):
    p=f"{R}/build/{r}.jpg"
    if os.path.exists(p): cv2.imwrite(O+f"tile_{t}.jpg",cv2.resize(cv2.imread(p),(512,512),interpolation=cv2.INTER_AREA),[1,85])
reg=json.load(open(R+"/data/regions.json"))["provinces"]
out["regions"]=[dict(r,province=p["name"]) for p in reg for r in p["regions"]]
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from build_regions import CONTACT
out["borders"]={short[w]:b for w,b in json.load(open(D+"borders.json")).items()}; out["contacts"]={k:v[1][0].upper()+v[1][1:] for k,v in CONTACT.items()}
json.dump(out,open(O+"map.json","w"))

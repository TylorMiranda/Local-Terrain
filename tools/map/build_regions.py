#!/usr/bin/env python3
"""Build Local Terrain's region map from Skyrim's topography.
usage: build_regions.py --data "DIR with Skyrim.esm, Dawnguard.esm, Dragonborn.esm" --cells Occlusion.esp [--out data/map] [--viewer DIR]

Borders are geologic, not political. CORES mark landform units read off the elevation, relief and drainage maps.
Ground between cores is split where the landform changes: mountain feet, canyon rims, valley axes, divides.
Each border then gets its own blend width from how sharply the ground changes there and what kind of contact it is."""
import argparse, csv, json, os, sys, time
import cv2, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import cellheights
T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.1f}s]",*a,flush=True)
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","..")
PX=8; CELL_M=58.5          # map pixels per cell; metres per cell
NARROW,WIDE=0.6,5.0        # blend width limits in cells (about 35 m to 290 m)
WORLDS={
"Tamriel":dict(esm="Skyrim.esm",window=(-57,-43,61,50),sea=-14000,cores={
 # canyon: the river, its two headwater arms and the straight fault valley running south-east
 "karth_canyonlands":[("line",.55,[(-40.5,1.6),(-38,2.2),(-36,1.6),(-35.2,4.5),(-33,7),(-29,9.8),(-30.5,12.5),(-31,14),(-28.5,16.5),(-26,18.2)]),("line",.45,[(-36,1.6),(-33,0),(-30,-2),(-26,-4),(-22,-5.6),(-18,-7)]),("line",.4,[(-34.5,4.2),(-31,2.2),(-28,.2)])],
 "druadach_karst":[[(-57,-4),(-47,-4),(-43,-3),(-42.5,0),(-43,4),(-39,5),(-36.5,8),(-34,12),(-34,16),(-37,18),(-42,17),(-46,20),(-57,20)]],
 "reach_badlands":[[(-57,-9),(-44,-7),(-38,-4),(-33,-4),(-28,-7),(-23,-8.5),(-20,-11),(-24,-14),(-31,-17),(-40,-30),(-57,-30)]],
 "whiterun_plain":[[(-18,-2),(-19,3),(-15,5),(-9,3.6),(-3,4),(4,5.5),(8,4.5),(9,1),(7,-3),(1,-4),(-6,-4.6),(-12,-4)]],
 # tilted fault blocks that rim the plain: the western block above the Karth, and the northern massif
 "redoran_escarpment":[[(-31,5),(-28,7.5),(-24,8.5),(-22,6),(-22,1),(-23,-3),(-27,-2),(-29,1.5)],[(-15,8),(-11,11.5),(-6,10),(-1,12),(3,16),(4,14),(3,9.5),(-1,7),(-7,7),(-12,7)]],
 "ilinalta_basin":[[(-13,-11),(-8,-11),(-3,-12.2),(1,-13),(2,-16),(-3,-18),(-9,-18),(-13,-15)]],
 "jerall_piedmont":[[(-11,-24),(-6,-22),(0,-20.5),(5,-21),(11,-22),(16,-24),(21,-26),(28,-29),(36,-31),(41,-32),(41,-43),(-19,-43),(-20,-20)]],
 "throat_nunatak":[[(9,-2),(13,-1.2),(19,-1.5),(20,-6),(23,-8),(21,-11),(17,-18),(12,-18),(8,-15),(8,-9)],[(-6,-7.5),(-2,-7),(4,-6.2),(5,-7.5),(1,-10),(-5,-10)]],
 "rift_graben":[[(21,-16),(26,-15.5),(33,-15),(38,-14.5),(41,-17),(42,-22),(38,-25.5),(31,-25),(27,-20),(22,-19)]],
 # one continuous scarp: the eastern wall, turning west along the drop from the Rift shelf to Eastmarch
 "velothi_scarp":[[(38,6),(42,7),(47,4),(50,0),(48,-6),(48,-12),(49,-20),(49,-28),(61,-30),(61,5),(50,9)],[(26,-11.5),(31,-10.8),(36,-9),(39,-8.2),(39,-10.5),(35,-12.3),(30,-13),(26,-13)],[(42.5,-26),(45,-24.5),(46,-28),(43,-29)],[(40.3,1.5),(45,1.5),(47,-3),(43,-5.6),(40.8,-3)],[(38,8),(41,12),(46,15),(61,15),(61,5),(42,6)]],
 "aalto_travertine":[[(25,-3),(28,0),(32,1),(37,0),(38,-3),(37,-5.8),(32,-7.4),(28,-6.5),(26,-5)]],
 "yorgrim_basalt":[[(12,5),(16,7.6),(21,7.6),(27,6.8),(29,4),(27,.8),(23,-.5),(19,1),(14,2)]],
 "haafingar_coast":[[(-41,23.5),(-35,28),(-29,31),(-20,32),(-16,36),(-13,33),(-14,27),(-19,25),(-25,22.5),(-31,20.5),(-36,20)],[(-50,27),(-52,44),(-14,46),(-14,38),(-22,34.5),(-32,33),(-42,27)]],
 "hjaalmarch_delta":[[(-22,16),(-20,20),(-12,22),(-5,21),(-3,18.5),(-8,15.5),(-13,14),(-19,13)]],
 "winterhold_shelf":[[(10,22),(10,28),(18,26),(26,29),(33,25),(37,18),(33,13.5),(32,10),(28,10),(27,13),(19,15),(12,15.5),(11,18)],[(20,33),(35,40),(40,32),(31,29)]],
 # low glacial ground: the valley between the northern massif and the Winterhold block, and the Yorgrim valley
 "pale_moraine":[[(7,17),(9,14),(14,12.2),(21,10.8),(25,10),(18,10),(11,9),(7,8.5),(6.5,12),(5.5,16)]],
 "dawnstar_orebelt":[[(-6,25),(-3,29),(3,28.5),(7.5,27),(7.5,22),(4,20.5),(-1,21)]]}),
"DLC2SolstheimWorld":dict(esm="Dragonborn.esm",window=(0,0,25,28),sea=300,cores={
 "solstheim_ashlands":[[(3,5),(3,11),(8,11.6),(12,10),(16,10),(20,9),(18,4),(9,4)]],
 "moesring_range":[[(5,16),(5,22),(9,23),(14,21),(17,17),(15,14.5),(11,14.5),(8,14.5)],[(0,21),(0,28),(25,28),(25,14),(21,15),(20,23),(3,25)]]}),
"DLC01FalmerValley":dict(esm="Dawnguard.esm",window=(-16,-13,10,13),sea=None,cores={"vale_glacial_trough":[[(-14,-11),(-14,12),(9,12),(9,-11)]]})}
# What the two rocks do where they meet. The factor scales the width measured from the ground.
CONTACT={"fault":(.6,"fault: rock changes across a break"),"incision":(.65,"river cut: canyon rim"),"foot":(1.,"mountain foot: talus over lower ground"),
 "deposit":(1.45,"loose cover: till, silt or ash feathering over bedrock"),"spring":(1.2,"mineral crust spreading over rock")}
LOOSE={"hjaalmarch_delta","pale_moraine","ilinalta_basin","rift_graben","solstheim_ashlands","whiterun_plain"}
STEEP={"throat_nunatak","jerall_piedmont","velothi_scarp","winterhold_shelf","druadach_karst","haafingar_coast","redoran_escarpment","yorgrim_basalt","moesring_range","reach_badlands"}
def contact(a,b):
    s={a,b}
    if "karth_canyonlands" in s: return "incision"
    if "velothi_scarp" in s: return "fault"
    if s=={"redoran_escarpment","whiterun_plain"}: return "foot"
    if "aalto_travertine" in s: return "spring"
    if s<=LOOSE: return "deposit"
    if s&LOOSE and s&STEEP: return "foot"
    return "deposit" if s&LOOSE else "foot"
BLACKREACH=dict(window=(-7,-8,7,12),seeds={"pale_moraine":[(-2,4),(-1,-1)],"yorgrim_basalt":[(2,-1),(3,0)],"winterhold_shelf":[(5,3),(5,4)]})
def surface(ground,cells,win,sea):
    """ground everywhere, plus mountains and cliffs (cell max heights) where recorded"""
    x0,y0,x1,y1=win; g=np.full(((y1-y0+1)*32,(x1-x0+1)*32),np.nan,np.float32); f=g.copy()
    for src,dst in((ground,g),({k:v[0] for k,v in cells.items() if v[0] is not None and v[0].min()>-60000},f)):
        for (x,y),a in src.items():
            if x0<=x<=x1 and y0<=y<=y1: dst[(y1-y)*32:(y1-y+1)*32,(x-x0)*32:(x-x0+1)*32]=a[::-1]
    g=np.where(np.isfinite(g),g,np.nanmin(g)); g=np.maximum(g,sea-1) if sea is not None else g; ok=np.isfinite(f); f0=np.where(ok,f,g).astype(np.float32)
    op=cv2.morphologyEx(f0,cv2.MORPH_OPEN,np.ones((5,5))); f1=np.maximum(cv2.medianBlur(np.where(f0-op>500,op,f0),5),g)
    return g.astype(np.float32),cv2.GaussianBlur(f1,(0,0),.8),ok
def terrain(s,win,sea):
    """landform measures at map resolution"""
    x0,y0,x1,y1=win; W,H=(x1-x0+1)*PX,(y1-y0+1)*PX; s=cv2.resize(s,(W,H),interpolation=cv2.INTER_AREA); s=np.maximum(s,sea) if sea is not None else s
    def relief(c): k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(int(PX*c)*2+1,)*2); return cv2.GaussianBlur(cv2.dilate(s,k)-cv2.erode(s,k),(0,0),PX*c*.4)
    g=cv2.GaussianBlur(s,(0,0),PX*.3); gx,gy=[cv2.Sobel(g,cv2.CV_32F,*d)/8/(4096/PX) for d in((1,0),(0,1))]
    m=relief(1.2); mg=np.hypot(cv2.Sobel(m,cv2.CV_32F,1,0),cv2.Sobel(m,cv2.CV_32F,0,1))
    return dict(z=s,slope=np.degrees(np.arctan(np.hypot(gx,gy))),bend=np.abs(cv2.Laplacian(cv2.GaussianBlur(s,(0,0),PX*.4),cv2.CV_32F,ksize=3)),edge=mg,relief=relief(2))
def split(t,win,cores):
    x0,y0,x1,y1=win; H,W=t["z"].shape; n=lambda a:np.clip(a/np.percentile(a,96),0,1)
    r=cv2.resize(np.random.default_rng(7).random((H//10,W//10),np.float32),(W,H),interpolation=cv2.INTER_CUBIC)
    img=cv2.GaussianBlur((np.clip(n(t["edge"])*.45+n(t["bend"])*.4+r*.15,0,1)*255).astype(np.uint8),(0,0),1.2); m=np.zeros((H,W),np.int32)
    P=lambda q:np.array([((x-x0+.5)*PX,(y1-y+.5)*PX) for x,y in q]).round().astype(np.int32)
    for i,ps in enumerate(cores.values()):
        for p in ps:
            if p[0]=="line": cv2.polylines(m,[P(p[2])],False,i+1,max(1,round(p[1]*2*PX)))
            else: cv2.fillPoly(m,[P(p)],i+1)
    cv2.watershed(cv2.merge([img]*3),m); bad=(m<1).astype(np.uint8); _,near=cv2.distanceTransformWithLabels(bad,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    lut=np.zeros(near.max()+1,np.int32); lut[near[bad==0]]=m[bad==0]; return lut[near]-1
def smooth(lab,n):
    return np.stack([cv2.GaussianBlur((lab==i).astype(np.float32),(0,0),PX*.18) for i in range(n)],-1).argmax(-1)
def widths(t,lab,names,sea):
    """blend width in cells along every border, the higher side of each border, and a report per pair"""
    H,W=lab.shape; bw=np.zeros((H,W),np.float32); up=np.full((H,W),-1,np.int32); rep=[]
    land=t["z"]>(sea+60 if sea is not None else -1e9); q=lambda a:np.interp(a,np.percentile(a[land],[10,30,50,70,85,95]),[0,.2,.45,.7,.88,1])
    sharp=cv2.GaussianBlur((q(t["slope"])*.45+q(t["edge"])*.35+q(t["bend"])*.2).astype(np.float32),(0,0),PX*.5)
    k=np.ones((3,3),np.uint8); D=[cv2.dilate((lab==i).astype(np.uint8),k) for i in range(len(names))]; E=[cv2.erode((lab==i).astype(np.uint8),np.ones((3*PX+1,)*2)) for i in range(len(names))]
    for i in range(len(names)):
        for j in range(i+1,len(names)):
            b=(D[i]&D[j]).astype(bool)
            if b.sum()<6: continue
            c=contact(names[i],names[j]); fac=CONTACT[c][0]; w=np.clip(NARROW*(WIDE/NARROW)**(1-sharp)*fac,NARROW,WIDE); w=np.where(land,w,2.5)
            near=cv2.dilate(b.astype(np.uint8),np.ones((5*PX+1,)*2)).astype(bool)&land; zi,zj=[t["z"][near&(lab==x)].mean() if (near&(lab==x)).any() else 0 for x in(i,j)]
            bw[b]=w[b]; up[b]=(i if zi>zj else j) if abs(zi-zj)>1200 else -1
            on=b&land
            if on.sum()>=12: v=w[on]; rep.append(dict(a=names[i],b=names[j],contact=c,length_m=int(on.sum()/2/PX*CELL_M),slope=round(float(t["slope"][on].mean()),1),step_m=int(abs(zi-zj)*.0142875),width_m=[int(x*CELL_M) for x in(np.percentile(v,10),np.median(v),np.percentile(v,90))]))
    return bw,up,rep
def weights(lab,bw,up,n):
    """each border fades over its own width; on a slope the fade sits downhill, where debris collects"""
    H,W=lab.shape
    if n==1: return np.ones((H,W,1),np.float32)
    on=bw>0; _,near=cv2.distanceTransformWithLabels((~on).astype(np.uint8),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    def spread(a): l=np.zeros(near.max()+1,a.dtype); l[near[on]]=a[on]; return l[near]
    ys,xs=np.nonzero(on); v=bw[on]; s=cv2.GaussianBlur(np.where(on,bw,0),(0,0),PX*.8)/np.maximum(cv2.GaussianBlur(on.astype(np.float32),(0,0),PX*.8),1e-6)   # no sudden width changes along a border
    w=cv2.GaussianBlur(spread(np.where(on,s,0).astype(np.float32)),(0,0),PX*.7)*PX; hi=spread(up); out=np.zeros((H,W,n),np.float32)
    for i in range(n):
        a=(lab==i).astype(np.uint8)
        if not a.any(): continue
        d=np.where(a,cv2.distanceTransform(a,cv2.DIST_L2,5)-.5,-(cv2.distanceTransform(1-a,cv2.DIST_L2,5)-.5))
        sh=cv2.GaussianBlur(np.where(hi<0,0,np.where(hi==i,.2,-.2)).astype(np.float32),(0,0),PX*.7); u=np.clip(d/w+.5+sh,0,1); out[...,i]=u*u*(3-2*u)
    z=out.sum(-1)<1e-3; out[z]=np.eye(n,dtype=np.float32)[lab[z]]; out/=out.sum(-1,keepdims=True)
    out=np.stack([cv2.GaussianBlur(out[...,i],(0,0),1.) for i in range(n)],-1); out[out<.012]=0; return out/out.sum(-1,keepdims=True)
def main():
    p=argparse.ArgumentParser(); p.add_argument("--data",required=True); p.add_argument("--cells",required=True); p.add_argument("--out",default=os.path.join(ROOT,"data","map")); p.add_argument("--viewer")
    a=p.parse_args(); os.makedirs(a.out,exist_ok=True)
    reg=[r for q in json.load(open(os.path.join(ROOT,"data","regions.json")))["provinces"] for r in q["regions"]]; ids=[r["id"] for r in reg]
    log("read cell heights"); C=cellheights.read(a.cells,WORLDS); meta={"px_per_cell":PX,"north_up":True,"regions":ids,"worlds":{}}; rows=[]; seen=set(); borders={}
    for w,d in WORLDS.items():
        log(w,"ground"); g,z,ok=surface(cellheights.ground(os.path.join(a.data,d["esm"]),[w])[w],C[w],d["window"],d["sea"]); names=list(d["cores"]); seen|=set(names)
        log(w,"landforms"); t=terrain(z,d["window"],d["sea"]); lab=smooth(split(t,d["window"],d["cores"]),len(names)); bw,up,rep=widths(t,lab,names,d["sea"]); wt=weights(lab,bw,up,len(names)); borders[w]=rep
        emit(a,w,d["window"],names,wt,ids,meta,rows,C[w]); meta["worlds"][w]["sea"]=d["sea"]
        for r in sorted(rep,key=lambda r:r["width_m"][1]): log("  %-20s %-20s %-9s %5d m long  slope %4.1f  step %4d m  blend %3d-%3d-%3d m"%(r["a"],r["b"],r["contact"],r["length_m"],r["slope"],r["step_m"],*r["width_m"]))
        if a.viewer: np.savez_compressed(os.path.join(a.viewer,w+".npz"),z=z,ok=np.ones_like(ok),win=d["window"],lab=lab,bw=bw)
    x0,y0,x1,y1=BLACKREACH["window"]; yy,xx=np.mgrid[0:(y1-y0+1)*PX,0:(x1-x0+1)*PX]; names=list(BLACKREACH["seeds"])
    ds=np.stack([np.min([np.hypot((xx+.5)/PX+x0-(sx+.5),y1+1-(yy+.5)/PX-(sy+.5)) for sx,sy in v],0) for v in BLACKREACH["seeds"].values()],-1).argmin(-1)
    b=np.stack([cv2.GaussianBlur((ds==i).astype(np.float32),(0,0),PX*.8) for i in range(3)],-1); emit(a,"Blackreach",BLACKREACH["window"],names,b/b.sum(-1,keepdims=True),ids,meta,rows,{})
    assert seen==set(ids),set(ids)^seen
    json.dump(meta,open(os.path.join(a.out,"map.json"),"w"),indent=1); json.dump(borders,open(os.path.join(a.out,"borders.json"),"w"),indent=1)
    with open(os.path.join(a.out,"cells.csv"),"w",newline="") as f: c=csv.writer(f); c.writerow(["world","x","y","cell_name","region_1","weight_1","region_2","weight_2","region_3","weight_3"]); c.writerows(rows)
    log("done,",len(rows),"cells")
def emit(a,w,win,names,wt,ids,meta,rows,cells):
    """<world>_index.png: RGBA = region ids of the 4 strongest regions (255 = none). <world>_weight.png: their weights, sum 255."""
    H,W,n=wt.shape; o=np.argsort(-wt,-1)[...,:4]; v=np.take_along_axis(wt,o,-1); gid=np.array([ids.index(x) for x in names],np.uint8)[o]
    if n<4: v=np.concatenate([v,np.zeros((H,W,4-n),np.float32)],-1); gid=np.concatenate([gid,np.full((H,W,4-n),255,np.uint8)],-1)
    v=v/v.sum(-1,keepdims=True); q=np.floor(v*255).astype(np.int32); q[...,0]+=255-q.sum(-1); gid=np.where(q>0,gid,255).astype(np.uint8)
    for s,i in(("index",gid),("weight",q.astype(np.uint8))): cv2.imwrite(os.path.join(a.out,f"{w}_{s}.png"),i[...,[2,1,0,3]])
    x0,y0,x1,y1=win; meta["worlds"][w]={"cells":[x0,y0,x1,y1],"size":[W,H]}
    cw=wt.reshape(y1-y0+1,PX,x1-x0+1,PX,n).mean((1,3))
    for y in range(y0,y1+1):
        for x in range(x0,x1+1):
            if w in WORLDS and (x,y) not in cells: continue
            k=cw[y1-y,x-x0]; r=[]
            for i in np.argsort(-k)[:3]: r+=[names[i],round(float(k[i]),3)] if k[i]>.005 else ["",0]
            rows.append([w,x,y,cells.get((x,y),(0,""))[1]]+r+["",0]*(3-len(r)//2))
if __name__=="__main__": main()

#!/usr/bin/env python3
"""Build Local Terrain's region map from Skyrim's own height data.
usage: build_regions.py --heightmaps DIR --cells Occlusion.esp [--out data/map] [--viewer DIR]
CORES are hand-placed in cell coordinates. Everything between cores is split by watershed along ridges, rivers
and cliff bases, then blurred into weights that always add up to 1."""
import argparse, csv, json, os, sys, time
import cv2, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import heights, cellheights
T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.1f}s]",*a,flush=True)
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","..")
PX=8                 # map pixels per cell (512 game units, about 7.3 m)
BAND=0.8             # blur in cells; a border fades over roughly 2.6 cells (about 150 m)
WORLDS={
"Tamriel":dict(window=(-57,-43,61,50),sea=-14000,cores={
 "karth_canyonlands":[[(-45,-2),(-43,3),(-38,3),(-35,6),(-31,8),(-29,12),(-27,16),(-26,20),(-23,20),(-24,15),(-26,10),(-30,7),(-32,3),(-29,-1),(-24,-4),(-19,-6.5),(-20,-8),(-26,-6),(-32,-2),(-37,-1.5)]],
 "druadach_karst":[[(-57,5),(-47,5),(-41,6),(-37,8),(-34,11),(-32,15),(-32,18),(-38,21),(-44,21),(-57,20)]],
 "reach_badlands":[[(-48,-5),(-40,-4),(-35,-4),(-30,-6),(-26,-9),(-22,-10),(-22,-13),(-30,-16),(-48,-16)],[(-31,5),(-27,8),(-25,6),(-25,1),(-27,0),(-30,3)]],
 "whiterun_plain":[[(-14,-3),(-13,1),(-6,-1),(-1,0),(0,5),(5,7),(10,6),(10,2),(9,-3),(4,-5),(-2,-5),(-8,-5)]],
 "redoran_escarpment":[[(-21,-3),(-22,4),(-22,9),(-18,9),(-15,6),(-10,7),(-6,6),(-3,4),(-3,1.5),(-8,2.5),(-15,3),(-18,0),(-18,-4)]],
 "ilinalta_basin":[[(-14,-9),(-9,-10),(-3,-10),(1,-12),(1,-15),(-3,-16),(-9,-16),(-14,-14)]],
 "jerall_piedmont":[[(-19,-19),(-8,-19),(-1,-19),(5,-20),(12,-23),(17,-26),(17,-43),(-19,-43)]],
 "throat_nunatak":[[(9,-5),(14,-3),(18,-4),(19,-8),(17,-13),(14,-16),(9,-14),(7,-10)]],
 "rift_graben":[[(20,-17),(26,-14),(33,-14),(38,-16),(42,-20),(43,-24),(37,-27),(28,-26),(21,-22)]],
 "velothi_scarp":[[(43,2),(42,-4),(43,-9),(45,-14),(47,-20),(48,-27),(61,-30),(61,5),(50,6)]],
 "aalto_travertine":[[(26,-4),(29,-2),(34,-1),(37,-3),(36,-7),(31,-8),(26,-7)]],
 "yorgrim_basalt":[[(18,8),(20,10),(27,10),(32,10),(36,8),(37,5),(32,3),(27,4),(23,2),(20,2),(18,5)]],
 "haafingar_coast":[[(-40,26),(-32,31),(-25,31),(-17,35),(-13,33),(-13,27),(-17,24),(-24,22),(-31,22),(-37,23)]],
 "hjaalmarch_delta":[[(-20,19),(-15,21),(-9,22),(-5,21),(-5,16),(-9,14),(-16,14),(-20,16)]],
 "winterhold_shelf":[[(18,23),(24,28),(30,27),(35,23),(37,17),(32,14),(28,16),(24,18),(20,18)],[(20,33),(35,40),(40,32),(31,29)]],
 "pale_moraine":[[(-2,11),(-1,17),(4,18),(9,17),(14,17),(16,12),(12,9),(4,10)]],
 "dawnstar_orebelt":[[(-4,25),(1,28),(7,28),(12,27),(15,25),(12,22),(6,22),(0,22)]]}),
"DLC2SolstheimWorld":dict(window=(0,0,25,28),sea=300,cores={
 "solstheim_ashlands":[[(3,5),(3,12),(8,12),(13,10),(18,10),(20,7),(18,4),(9,4)]],
 "moesring_range":[[(5,16),(5,22),(9,23),(14,21),(17,17),(16,14),(11,14),(8,14)],[(0,21),(0,28),(25,28),(25,14),(21,15),(20,23),(3,25)]]}),
"DLC01FalmerValley":dict(window=(-16,-13,10,13),sea=None,cores={
 "vale_glacial_trough":[[(-14,-11),(-14,12),(9,12),(9,-11)]]})}
BLACKREACH=dict(window=(-7,-8,7,12),seeds={   # Blackreach cell -> region above the matching surface entrance
 "pale_moraine":[(-2,4),(-1,-1)],"yorgrim_basalt":[(2,-1),(3,0)],"winterhold_shelf":[(5,3),(5,4)]})
def surface(hm,cells,w,win):
    x0,y0,x1,y1=win; z,(hx0,hy0,hx1,hy1)=heights.load(hm,w)
    z=z[(hy1-y1)*32:(hy1-y0+1)*32,(x0-hx0)*32:(x1-hx0+1)*32]; f=np.full(z.shape,np.nan,np.float32)
    for (x,y),(g,_) in cells.items():
        if g is not None and x0<=x<=x1 and y0<=y<=y1 and g.min()>-60000: f[(y1-y)*32:(y1-y+1)*32,(x-x0)*32:(x-x0+1)*32]=g[::-1]
    ok=np.isfinite(f); f0=np.where(ok,f,z).astype(np.float32)
    op=cv2.morphologyEx(f0,cv2.MORPH_OPEN,np.ones((5,5))); f1=cv2.medianBlur(np.where(f0-op>500,op,f0),5)   # drops trees and masts
    k=ok.astype(np.uint8); a=np.clip(cv2.distanceTransform(k,cv2.DIST_L2,5)/48,0,1) if not ok.all() else k
    s=lambda i:cv2.GaussianBlur(cv2.resize(i.astype(np.float32),None,fx=1/16,fy=1/16,interpolation=cv2.INTER_AREA),(0,0),6)
    kk=s(k); lift=cv2.resize(s(np.where(ok,f1-z,0))/(kk+1e-3)*np.clip(kk*4,0,1),z.shape[::-1],interpolation=cv2.INTER_CUBIC)
    sea=WORLDS[w]["sea"]; c=z+lift
    if sea is not None: c=np.where(z<sea+900,np.minimum(c,sea),c)
    return cv2.GaussianBlur((f1*a+c*(1-a)).astype(np.float32),(0,0),.8),ok
def split(z,win,cores,sea):
    """watershed between cores; returns label image (index into list(cores))"""
    x0,y0,x1,y1=win; W,H=(x1-x0+1)*PX,(y1-y0+1)*PX; s=cv2.resize(z,(W,H),interpolation=cv2.INTER_AREA)
    if sea is not None: s=np.maximum(s,sea)
    g=cv2.GaussianBlur(s,(0,0),PX*.35); bend=np.abs(cv2.Laplacian(g,cv2.CV_32F,ksize=3))        # ridges, valley floors, cliff bases
    bend=np.clip(bend/np.percentile(bend,97),0,1); rng=np.random.default_rng(7)
    n=cv2.resize(rng.random((H//10,W//10),np.float32),(W,H),interpolation=cv2.INTER_CUBIC)        # keeps flat-ground borders from running straight
    img=cv2.GaussianBlur((np.clip(bend*.75+n*.25,0,1)*255).astype(np.uint8),(0,0),1.5)
    m=np.zeros((H,W),np.int32)
    for i,polys in enumerate(cores.values()):
        for p in polys: cv2.fillPoly(m,[np.array([((x-x0+.5)*PX,(y1-y+.5)*PX) for x,y in p]).round().astype(np.int32)],i+1)
    cv2.watershed(cv2.merge([img]*3),m); lab=m.copy()
    bad=(lab<1).astype(np.uint8); _,near=cv2.distanceTransformWithLabels(bad,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)   # fill watershed lines
    lut=np.zeros(near.max()+1,np.int32); lut[near[bad==0]]=lab[bad==0]; return lut[near]-1
def weights(lab,n):
    w=np.stack([cv2.GaussianBlur((lab==i).astype(np.float32),(0,0),PX*BAND) for i in range(n)],-1); w[w<.02]=0; return w/w.sum(-1,keepdims=True)
def main():
    p=argparse.ArgumentParser(); p.add_argument("--heightmaps",required=True); p.add_argument("--cells",required=True); p.add_argument("--out",default=os.path.join(ROOT,"data","map")); p.add_argument("--viewer")
    a=p.parse_args(); os.makedirs(a.out,exist_ok=True)
    reg=[r for q in json.load(open(os.path.join(ROOT,"data","regions.json")))["provinces"] for r in q["regions"]]; ids=[r["id"] for r in reg]
    log("read cell heights"); C=cellheights.read(a.cells,WORLDS); meta={"px_per_cell":PX,"north_up":True,"regions":ids,"worlds":{}}; rows=[]
    seen=set()
    for w,d in WORLDS.items():
        log(w,"surface"); z,ok=surface(a.heightmaps,C[w],w,d["window"]); log(w,"regions"); names=list(d["cores"]); seen|=set(names)
        lab=split(z,d["window"],d["cores"],d["sea"]); wt=weights(lab,len(names)); emit(a,w,d["window"],names,wt,ids,meta,rows,C[w])
        for i,nm in enumerate(names): log("   %-22s %5.0f cells, %3.0f%% in blend"%(nm,(lab==i).sum()/PX**2,100*((wt[...,i]>0)&(wt[...,i]<.95)&(lab==i)).sum()/max(1,(lab==i).sum())))
        meta["worlds"][w]["sea"]=d["sea"]; 
        if a.viewer: np.savez_compressed(os.path.join(a.viewer,w+".npz"),z=z,ok=ok,win=d["window"])
    x0,y0,x1,y1=BLACKREACH["window"]; yy,xx=np.mgrid[0:(y1-y0+1)*PX,0:(x1-x0+1)*PX]; names=list(BLACKREACH["seeds"])
    ds=np.stack([np.min([np.hypot((xx+.5)/PX+x0-(sx+.5),y1+1-(yy+.5)/PX-(sy+.5)) for sx,sy in v],0) for v in BLACKREACH["seeds"].values()],-1)
    emit(a,"Blackreach",BLACKREACH["window"],names,weights(ds.argmin(-1),len(names)),ids,meta,rows,{}); 
    assert seen==set(ids),set(ids)^seen
    json.dump(meta,open(os.path.join(a.out,"map.json"),"w"),indent=1)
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

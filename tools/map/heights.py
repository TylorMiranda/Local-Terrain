"""Read Open Shaders terrain height maps (BC4 DDS) at full precision.
These files store one step per 2,056 game units (about 29 m), so they only fill in areas that cellheights.py lacks."""
import glob, os, struct, numpy as np, cv2
def bc4(path):
    b=open(path,"rb").read(); h,w=struct.unpack_from("<II",b,12); assert b[84:88]==b"BC4U"
    d=np.frombuffer(b,np.uint8,count=w*h//2,offset=128).reshape(-1,8)
    a,c=d[:,0].astype(np.float32),d[:,1].astype(np.float32); six=(a<=c)
    pal=np.empty((len(d),8),np.float32); pal[:,0]=a; pal[:,1]=c
    for i in range(6): pal[:,i+2]=((6-i)*a+(i+1)*c)/7
    for i in range(4): pal[six,i+2]=((4-i)*a[six]+(i+1)*c[six])/5
    pal[six,6]=0; pal[six,7]=255
    bits=np.zeros(len(d),np.uint64)
    for i in range(6): bits|=d[:,2+i].astype(np.uint64)<<np.uint64(8*i)
    idx=np.stack([(bits>>np.uint64(3*i))&np.uint64(7) for i in range(16)],1).astype(np.int64)
    px=np.take_along_axis(pal,idx,1).reshape(h//4,w//4,4,4).transpose(0,2,1,3).reshape(h,w)
    return px/255
def load(folder,world):
    """heights in game units, north up, 32 px per cell, plus cell bounds (x0,y0,x1,y1)"""
    f=glob.glob(os.path.join(folder,world+".Terrain.HeightMap.*.dds"))[0]
    x0,y0,x1,y1,lo,hi=map(int,f.rsplit("HeightMap.",1)[1].split(".")[:6])
    z=bc4(f)*2*32767*8-32767*8
    q=cv2.medianBlur(z.astype(np.float32),3); r=2*32767*8/255*.55; h,w=q.shape; z=None
    # Smoothest surface that stays inside the band each stored step allows, solved coarse to fine.
    for k,n in ((16,400),(8,200),(4,80),(2,25),(1,8)):
        qk=cv2.resize(q,(w//k,h//k),interpolation=cv2.INTER_AREA) if k>1 else q
        z=qk.copy() if z is None else np.clip(cv2.resize(z,(w//k,h//k),interpolation=cv2.INTER_CUBIC),qk-r,qk+r)
        for _ in range(n): z=np.clip(cv2.GaussianBlur(z,(5,5),1.1),qk-r,qk+r)
    z=cv2.GaussianBlur(z,(0,0),1.5)
    return np.clip(z,lo*8,hi*8),(x0,y0,x1,y1)

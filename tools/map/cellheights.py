"""Max-height grids (CELL MHDT) from any plugin that copies exterior cells, such as DynDOLOD's Occlusion.esp.
Each cell: float offset, then 32x32 bytes, column-major, 128 game units per step in x, y and z.
Heights include placed objects (mountains, cliffs, walls), not just the ground."""
import struct, zlib, numpy as np
def subrecords(d):
    i,big=0,None
    while i+6<=len(d):
        t=d[i:i+4]; n=struct.unpack_from("<H",d,i+4)[0]; i+=6
        if t==b"XXXX": big=struct.unpack_from("<I",d,i)[0]; i+=n; continue
        if big is not None: n,big=big,None
        yield t,d[i:i+n]; i+=n
def read(path,worlds):
    """-> {world: {(x,y): (heights 32x32 south->north, editor id)}}"""
    b=open(path,"rb").read(); out={w:{} for w in worlds}
    def walk(p,e,w):
        while p<e:
            t=b[p:p+4]; n=struct.unpack_from("<I",b,p+4)[0]
            if t==b"GRUP": walk(p+24,p+n,w); p+=n; continue
            if t in(b"WRLD",b"CELL"):
                d=b[p+24:p+24+n]
                if struct.unpack_from("<I",b,p+8)[0]&0x40000: d=zlib.decompress(d[4:])
                r=dict(subrecords(d)); ed=r.get(b"EDID",b"").rstrip(b"\0").decode("cp1252")
                if t==b"WRLD": w=ed
                elif w in out and b"XCLC" in r:
                    m=r.get(b"MHDT",b""); g=None
                    if len(m)==1028: g=struct.unpack_from("<f",m)[0]+128*np.frombuffer(m[4:],np.uint8).reshape(32,32).T.astype(np.float32)
                    out[w][struct.unpack_from("<ii",r[b"XCLC"])]=(g,ed)
            p+=24+n
    walk(24+struct.unpack_from("<I",b,4)[0],len(b),""); return out

def ground(path,worlds):
    """True ground from LAND records -> {world: {(x,y): 32x32 south->north, game units}}"""
    b=open(path,"rb").read(); out={w:{} for w in worlds}; cur=[None]
    def walk(p,e,w):
        while p<e:
            t=b[p:p+4]; n=struct.unpack_from("<I",b,p+4)[0]
            if t==b"GRUP":
                if struct.unpack_from("<i",b,p+12)[0]!=0 or b[p+8:p+12]==b"WRLD": walk(p+24,p+n,w)
                p+=n; continue
            if t in(b"WRLD",b"CELL",b"LAND"):
                d=b[p+24:p+24+n]
                if struct.unpack_from("<I",b,p+8)[0]&0x40000: d=zlib.decompress(d[4:])
                r=dict(subrecords(d))
                if t==b"WRLD": w=r.get(b"EDID",b"").rstrip(b"\0").decode("cp1252")
                elif t==b"CELL": cur[0]=struct.unpack_from("<ii",r[b"XCLC"]) if b"XCLC" in r else None
                elif w in out and cur[0] is not None and b"VHGT" in r:
                    v=r[b"VHGT"]; a=np.frombuffer(v[4:4+1089],np.int8).reshape(33,33).astype(np.float32)
                    a[:,0]=np.cumsum(a[:,0])+struct.unpack_from("<f",v)[0]; out[w][cur[0]]=(np.cumsum(a,1)*8)[:32,:32]
            p+=24+n
    walk(24+struct.unpack_from("<I",b,4)[0],len(b),""); return out

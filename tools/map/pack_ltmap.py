#!/usr/bin/env python3
"""Pack data/map/Tamriel_*.png into the .ltmap file the plugin reads."""
import json,os,struct,cv2,numpy as np
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."); m=json.load(open(R+"/data/map/map.json")); w="Tamriel"
i,v=[cv2.imread(f"{R}/data/map/{w}_{k}.png",-1)[...,[2,1,0,3]] for k in("index","weight")]
out=R+f"/dist/SKSE/Plugins/LocalTerrain/{w}.ltmap"; ids=m["regions"]; assert all(len(n)<32 for n in ids)
with open(out,"wb") as f:
    f.write(b"LTM1"+struct.pack("<7i",*m["worlds"][w]["cells"],i.shape[1],i.shape[0],len(ids))+b"".join(n.encode().ljust(32,b"\0") for n in ids)+np.dstack([i,v]).astype(np.uint8).tobytes())
print(out,os.path.getsize(out))

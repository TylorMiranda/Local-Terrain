#!/usr/bin/env python3
"""Build the installable archive. usage: package.py PLUGIN_ZIP OUT.zip region [region ...]"""
import sys,os,zipfile
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),".."); T=R+"/build/textures/LocalTerrain/"
plug,out,*reg=sys.argv[1:]
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in os.listdir(R+"/fomod"): z.write(f"{R}/fomod/{f}","fomod/"+f)
    with zipfile.ZipFile(plug) as p:
        for i in p.infolist():
            if not i.is_dir(): z.writestr("Core/"+i.filename.replace("\\","/"),p.read(i))
    for f in["black_cube.dds"]+[r+s+".dds" for r in reg for s in("","_n","_m")]: z.write(T+f,"Core/textures/landscape/rocks/LocalTerrain/"+f)
    for d,_,fs in os.walk(R+"/aetherius"):
        for f in fs: p=os.path.join(d,f); z.write(p,"Aetherius/"+os.path.relpath(p,R+"/aetherius").replace(os.sep,"/"))
    print(len(z.namelist()),"files")

#!/usr/bin/env python3
"""Compile the patched Lighting.hlsl against an Aetherius checkout with fxc, for every shader variant the blend can reach. Windows only.
usage: test_shader.py AETHERIUS_CHECKOUT [all]"""
import sys,os,shutil,glob,subprocess,yaml,concurrent.futures as cf
repo=sys.argv[1]; here=os.path.join(os.path.dirname(os.path.abspath(__file__)),".."); W=os.path.abspath("shadertest")
shutil.rmtree(W,ignore_errors=True); shutil.copytree(repo+"/package/Shaders",W)
for d in glob.glob(repo+"/features/*/Shaders"): shutil.copytree(d,W,dirs_exist_ok=True)
base=W+"/Lighting_original.hlsl"; shutil.copy(W+"/Lighting.hlsl",base); shutil.copytree(here+"/aetherius/Shaders",W,dirs_exist_ok=True)
fxc=shutil.which("fxc") or sorted(glob.glob(r"C:\Program Files (x86)\Windows Kits\10\bin\*\x64\fxc.exe"))[-1]
c=yaml.safe_load(open(repo+"/.github/configs/shader-validation.yaml"))
ps=next(f for f in c["shaders"] if f["file"].startswith("Lighting"))["configs"]["PSHADER"]
skip={"D3DCOMPILE_DEBUG","D3DCOMPILE_SKIP_OPTIMIZATION"}; common=[d for d in ps["common_defines"] if d not in skip]
E=[e for e in ps["entries"] if len(sys.argv)>2 or "ENVMAP" in e["defines"]]
def run(src,e,extra=()):
    a=[fxc,"/nologo","/T","ps_5_0","/E","main","/O3","/I",W,"/Fo",os.path.join(W,e["entry"].replace(":","_")+os.path.basename(src)+".o"),"/Fc",os.path.join(W,e["entry"].replace(":","_")+os.path.basename(src)+".asm")]
    for d in common+[x for x in e["defines"] if x not in common]+list(extra): a+=["/D",d if "=" in d else d+"=1"]
    r=subprocess.run(a+[src],capture_output=True,text=True,cwd=W); n=""
    try: n=[l for l in open(a[a.index("/Fc")+1]) if "instruction slots" in l][0].split()[2:4]
    except Exception: pass
    return e,r.returncode,n,(r.stdout+r.stderr)
bad=0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for e,rc,n,log in ex.map(lambda t:run(*t),[(s,e) for e in E for s in(base,W+"/Lighting.hlsl")]):
        print(e["entry"]," ".join(e["defines"]),"OK" if rc==0 else "FAILED",n,flush=True)
        if rc: bad+=1; print(log[-1500:])
        elif "LocalTerrain" in log: print("\n".join(l for l in log.splitlines() if "LocalTerrain" in l)[:1500])
print(len(E),"variants,",bad,"failures"); sys.exit(bad>0)

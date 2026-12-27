#!/usr/bin/env python3
"""Lit preview of two regions: hard seam on top, height-aware blend below."""
import argparse,cv2,numpy as np,build_textures as b
p=argparse.ArgumentParser(); p.add_argument("--src",default="source"); p.add_argument("--out",default="build/blend.jpg")
a=p.parse_args(); a.size=2048; a.no_dds=True
import os; os.makedirs(a.src,exist_ok=True)
A,B=[b.build(r,a) for r in("aalto_travertine","yorgrim_basalt")]
S=2048; W=S*2; H=S*3//4
tile=lambda t:[np.hstack([x,x])[:H] for x in t]
A,B=tile(A),tile(B)
L=np.array([-.55,.5,.67],np.float32); L/=np.linalg.norm(L)
def lit(d,n):
    n=n[:,:,::-1].astype(np.float32)/127.5-1; n/=np.linalg.norm(n,axis=2,keepdims=True)
    s=np.clip(n@np.array([L[0],-L[1],L[2]],np.float32),0,1)*1.15+.28
    c=(d.astype(np.float32)/255)**2.2*s[...,None]*1.35
    return (np.clip(c,0,1)**(1/2.2)*255).astype(np.uint8)
def mix(w):
    w=w[...,None]; return lit((A[0]*(1-w)+B[0]*w).astype(np.uint8),(A[1]*(1-w)+B[1]*w).astype(np.uint8))
x=np.linspace(0,1,W,dtype=np.float32)[None].repeat(H,0)
hard=mix((x>.5).astype(np.float32))
two=lambda t: np.hstack([t,t])[:H].astype(np.float32)/255
g=np.clip((x-.12)/.76,0,1)                      # region weight
brk=two(cv2.addWeighted(cv2.blur(b.fractal(S,5),(41,41),borderType=cv2.BORDER_REFLECT),.85,b.fractal(S,5),.15,0))-.5                      # breaks the border into outcrops
da,db=two(b.detail(A[2][:S] if A[2].shape[0]==S else cv2.copyMakeBorder(A[2],0,S-H,0,0,cv2.BORDER_WRAP)[:, :S]))-.5,0
ha,hb=da*1.0,(g-.5)*1.5+brk*1.1                 # weight, outcrop noise and rock edges decide which shows
# tone convergence: each rock drifts toward a shared weathered grey-brown before the other appears
lum=lambda d:(cv2.cvtColor(d,cv2.COLOR_BGR2GRAY).astype(np.float32)/255)[...,None]
sm=lambda t:(t*t*(3-2*t))[...,None]
mid=np.array([88,102,112],np.float32)            # BGR
ta,tb=sm(np.clip(g/.75,0,1))*.8,sm(np.clip((1-g)/.75,0,1))*.8
ca=A[0]*(1-ta)+mid*(lum(A[0])/lum(A[0]).mean())*ta
cb=B[0]*(1-tb)+mid*(lum(B[0])/lum(B[0]).mean())**.6*tb
A[0],B[0]=[np.clip(c,0,255).astype(np.uint8) for c in(ca,cb)]
w=np.clip((hb-ha)/.16*.5+.5,0,1).astype(np.float32); w[g<=0]=0; w[g>=1]=1
out=np.vstack([hard,np.zeros((24,W,3),np.uint8),mix(w)])
cv2.imwrite(a.out,cv2.resize(out,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA),[1,90])

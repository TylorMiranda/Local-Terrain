#!/usr/bin/env python3
"""One-file offline 3D map and a flat labelled picture. usage: pack_preview.py OUT_DIR three.min.js"""
import base64,json,re,sys,os,cv2,numpy as np
from glob import glob
from PIL import Image,ImageDraw,ImageFont
O=sys.argv[1]+'/'; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','viewer')); src=open('index.html').read(); s=src
def rep(a,b):
    global s
    assert s.count(a)==1,a; s=s.replace(a,b)
D={f:('data:image/%s;base64,'%('png' if f.endswith('png') else 'jpeg'))+base64.b64encode(open('data/'+f,'rb').read()).decode() for f in os.listdir('data') if not f.endswith('json')}
rep("i.src='data/'+s","i.src=DATA[s]"); rep("M=await(await fetch('data/map.json')).json()","M=MAP")
rep('<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>','<script>'+open(sys.argv[2]).read().replace('</script','<\\/script')+'</script><script>const DATA='+json.dumps(D)+',MAP='+open('data/map.json').read().replace('</','<\\/')+'</script>')
s=re.sub(r'<link href="https://fonts[^>]*>\n','',s); open(O+'Region Map 3D.html','w').write(s)
C=dict(re.findall(r"(\w+):\['(#\w+)'",src)); m=json.load(open('data/map.json')); R=m['regions']; col=np.array([[int(C[r['id']][i:i+2],16) for i in(1,3,5)] for r in R]+[[0,0,0]]*(256-len(R)),np.float32)
F=lambda n:ImageFont.truetype([f for f in glob('/usr/share/fonts/**/*.ttf',recursive=True) if 'LiberationSans-Bold.ttf' in f or 'DejaVuSans-Bold.ttf' in f][0],n)
def pic(w,S):
    x0,y0,x1,y1=m[w]['cells']; W,H=x1-x0+1,y1-y0+1; T=(S,round(S*H/W)); g=lambda f:cv2.imread(f'data/{w}_{f}',-1)[...,::-1]
    ix,wt,sh=g('index.png'),g('weight.png')/255.,cv2.resize(g('shade.jpg'),T,interpolation=cv2.INTER_AREA)/255.
    c=cv2.resize((col[ix]*wt[...,None]).sum(2).astype(np.float32),T); top=cv2.resize(wt[...,0].astype(np.float32),T)
    im=c*(sh[...,:1]*1.2+.12); yy,xx=np.mgrid[:T[1],:T[0]]; im=np.where(((top<.92)&(((xx+yy)//6)%2==0))[...,None],im*.4+153,im); sea=sh[...,1:2]; im=im*(1-sea)+(np.array([26,43,56])+im*.12)*sea
    P=Image.fromarray(im.clip(0,255).astype(np.uint8)); d=ImageDraw.Draw(P)
    for i,r in enumerate(R):
        k=(cv2.resize(np.where(ix[...,0]==i,wt[...,0],0).astype(np.float32),T)>.9)*(1-sea[...,0])
        if k.sum()<50: continue
        k=cv2.distanceTransform(cv2.copyMakeBorder((k>.5).astype(np.uint8),1,1,1,1,cv2.BORDER_CONSTANT,value=0),cv2.DIST_L2,5)[1:-1,1:-1] if k.sum()<S*S/90 else cv2.GaussianBlur(k.astype(np.float32),(0,0),S/38); y,x=np.unravel_index(k.argmax(),k.shape); L=[]
        for q in r['name'].split():
            if L and len(L[-1]+q)<19: L[-1]+=' '+q
            else: L.append(q)
        t='\n'.join(L); f=F(max(20,S//95)); b=d.multiline_textbbox((0,0),t,font=f,align='center'); hw,hh=b[2]/2+8,b[3]/2+8
        d.multiline_text((min(max(x,hw),T[0]-hw),min(max(y,hh),T[1]-hh)),t,font=f,anchor='mm',align='center',fill='white',stroke_width=4,stroke_fill='black')
    return P
a,b,c=pic('skyrim',2700),pic('solstheim',900),pic('vale',900); G,hd=20,70
J=Image.new('RGB',(2700+G+900,max(a.height,b.height+c.height+hd)+hd),(20,23,25)); d=ImageDraw.Draw(J)
for t,x,y,p in(('Skyrim (striped = blend zone)',0,0,a),('Solstheim',2700+G,0,b),('Forgotten Vale',2700+G,b.height+hd,c)): d.text((x+14,y+16),t,font=F(34),fill='white'); J.paste(p,(x,y+hd))
J.save(O+'Region Map.jpg',quality=88)

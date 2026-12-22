import json,struct,io,numpy as np
from PIL import Image
exec(open('guntex.py').read().split("j,B=load")[0])
j,B=load('../meshy1/robot.glb'); A=j['meshes'][0]['primitives'][0]['attributes']; P=acc(j,B,A['POSITION']); uv=acc(j,B,A['TEXCOORD_0'])
im=np.asarray(img(j,B,j['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index'])).astype(int)
c=im[np.clip((uv[:,1]*4096).astype(int),0,4095),np.clip((uv[:,0]*4096).astype(int),0,4095)]
b=(c.sum(1)>420)&(c[:,0]-c[:,2]>18)
Q=np.c_[P[:,0],-P[:,2],P[:,1]]
E=np.array([.497,-.005,.245]);W=np.array([.553,-.10,-.062])
for s in (1,-1):
    q=Q*[s,1,1]; a=(W-E)/np.linalg.norm(W-E); d=q-W; h=d@a; r=np.linalg.norm(d-h[:,None]*a,axis=1); m=(q[:,0]>.36)&(q[:,2]<.1)&(q[:,1]<.1)
    print('side',s)
    for lo in np.arange(-.05,.09,.01):
        k=m&(h>=lo)&(h<lo+.01); kb=k&b; print(f'{lo:+.2f} all {k.sum():4d} beige {kb.sum():4d} r beige {np.percentile(r[kb],[5,50,95]).round(3) if kb.sum()>3 else ""} r dark {np.percentile(r[k&~b],[5,50,95]).round(3) if (k&~b).sum()>3 else ""} beige x-W {np.percentile(d[kb,0],[5,95]).round(3) if kb.sum()>3 else ""}')

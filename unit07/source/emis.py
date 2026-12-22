"""噴射口とセンサーの発光テクスチャを、3D の位置から作る"""
import json,struct,io,numpy as np
from PIL import Image,ImageFilter
exec(open('guntex.py').read().split("j,B=load")[0])
j,B=load('../meshy1/robot.glb'); print(json.dumps(j['materials']))
mm=j['materials'][0]; col=np.asarray(img(j,B,mm['pbrMetallicRoughness']['baseColorTexture']['index'])).astype(np.float32)/255
img(j,B,mm['pbrMetallicRoughness']['metallicRoughnessTexture']['index']).save('tex/rob_mr.png'); img(j,B,mm['normalTexture']['index']).save('tex/rob_n.png')
pr=j['meshes'][0]['primitives'][0]; A=pr['attributes']; uv=acc(j,B,A['TEXCOORD_0']); P=acc(j,B,A['POSITION']); I=acc(j,B,pr['indices']).reshape(-1,3)
S=4096; print(P.min(0),P.max(0))  # x 左+, y 上, z 前
c=P[I].mean(1); n=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
# 噴射口: 後ろ下向きの縁を探す
em=np.zeros((S,S,3),np.float32); out=col.copy()
def raster(tri,fn):
    for t in tri:
        q=uv[I[t]]*S; p=P[I[t]]; x0,y0=np.floor(q.min(0)-1).astype(int); x1,y1=np.ceil(q.max(0)+1).astype(int)
        gx,gy=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1)); a,b,cc=q; D=(b[0]-a[0])*(cc[1]-a[1])-(cc[0]-a[0])*(b[1]-a[1])
        if abs(D)<1e-9: continue
        X,Y=gx+.5-a[0],gy+.5-a[1]; u=(X*(cc[1]-a[1])-(cc[0]-a[0])*Y)/D; v=((b[0]-a[0])*Y-X*(b[1]-a[1]))/D
        k=(u>-.15)&(v>-.15)&(u+v<1.15)
        if not k.any(): continue
        w=a[None]*0; pos=p[0]+u[k][:,None]*(p[1]-p[0])+v[k][:,None]*(p[2]-p[0]); fn(gy[k]%S,gx[k]%S,pos)
for s in (1,-1):
    m=(c[:,0]*s>.06)&(c[:,0]*s<.32)&(c[:,2]<-.22)&(c[:,1]>-.1)&(c[:,1]<.3)
    pts=c[m]; # 軸の推定: 後端の輪
    ax=np.array([0,-.70,-.714]); t=pts@ax; end=pts[t>np.percentile(t,99.9)-.02]
    ctr=(end.min(0)+end.max(0))/2; r=np.linalg.norm((end-ctr)-((end-ctr)@ax)[:,None]*ax,axis=1); print('nozzle',s,ctr.round(3),'R',r.max().round(3),r.min().round(3))
    R=np.percentile(r,95); d=c-ctr; h=d@ax; rad=np.linalg.norm(d-h[:,None]*ax,axis=1)
    sel=np.where((rad<R*.86)&(h<.02)&(h>-.09)&(n@ax>-.35))[0]; print(len(sel),'faces')
    def fn(y,x,p,ctr=ctr,R=R):
        d=p-ctr; h=d@ax; q=np.linalg.norm(d-h[:,None]*ax,axis=1)/(R*.86); w=np.clip((1-q)/.12,0,1)
        l=col[y,x].mean(1); l=np.clip(l/.30,.25,1.6)
        hot=np.clip(1-q,0,1)[:,None]; c0=np.array([1,.27,.03])*(1-hot)+np.array([1,.68,.25])*hot
        e=c0*(l*w*(.45+.75*np.clip(1-abs(q-.35)/.6,0,1)))[:,None]; em[y,x]=np.maximum(em[y,x],e); out[y,x]=out[y,x]*(1-w[:,None]*.6)+np.array([.55,.2,.04])*w[:,None]*.6
    raster(sel,fn)
# 正面のセンサー: 溝の中の橙の帯
sel=np.where((abs(c[:,0])<.10)&(c[:,1]>.48)&(c[:,1]<.56)&(c[:,2]>.1))[0]; print('slit',len(sel))
def fs(y,x,p):
    k=col[y,x]; w=np.clip((k[:,0]-k[:,2]-.18)/.15,0,1)*(k.max(1)<.95)*(abs(p[:,0])<.075)*(p[:,1]>.497)*(p[:,1]<.535); em[y,x]=np.maximum(em[y,x],np.array([1,.55,.12])*w[:,None])
raster(sel,fs); print('slit em',(em.sum(2)>0).sum())
Image.fromarray((np.clip(em,0,1)*255).astype('u1')).resize((2048,2048)).save('tex/rob_em.png'); Image.fromarray((np.clip(out,0,1)*255).astype('u1')).save('tex/rob_col.png')

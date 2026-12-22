"""下塗り: 位置と向きの地図から、色・模様・剥げ・汚れを計算で塗る。 python3 tex.py A|B → tex/<atlas>_base.png"""
import sys,numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy.ndimage import map_coordinates
at=sys.argv[1]; S=4096; import os; os.makedirs('tex',exist_ok=True)
MATS=['beige','dark','steel','grey','orange','rubber','black','glow','white']
ID=np.rint(np.load(f'maps/{at}_id.npy').astype(np.float32)*16).astype(np.int8)-1
P0=np.load(f'maps/{at}_pos.npy'); ok=P0[...,3]>0
if True: # 余白にも材質を広げる
    from scipy.ndimage import distance_transform_edt
    i=distance_transform_edt(ID<0,return_distances=False,return_indices=True); ID=ID[i[0],i[1]]; del i
v=np.flatnonzero(ok); P=P0.reshape(-1,4)[v,:3]; del P0
N=np.load(f'maps/{at}_nrm.npy').reshape(-1,3)[v].astype(np.float32); N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-6)
import cv2
_a=np.load(f'maps/{at}_ao.npy').astype(np.float32); _k=ok.astype(np.float32); _m=cv2.medianBlur(np.where(ok,_a,.7).astype(np.float32),5); _g=lambda x: cv2.GaussianBlur(x,(0,0),2.6)
_a=np.where(ok,_g(_m*_k)/np.maximum(_g(_k),.05),0); np.save(f'maps/{at}_aos.npy',_a.astype(np.float16)); ao=_a.reshape(-1)[v]; del _a,_m,_k; ed=np.load(f'maps/{at}_edge.npy').reshape(-1)[v].astype(np.float32); m=ID.reshape(-1)[v]
X=P[:,0]*575; Y=P[:,1]*575; py=1094-(P[:,2]+.95)*575; aX=np.abs(X); fr=N[:,1]<0
rng=np.random.default_rng(7); grid=rng.random((64,64,64)).astype(np.float32)
def noise(px,sz=1,b=0):   # px: 模様の大きさ（三面図の画素）
    return map_coordinates(grid,[X/px+b*7.3,Y/px+b*3.1+9,py/(px*sz)+b*5.7],order=1,mode='grid-wrap')
fbm=lambda px,b=0,sz=1:(noise(px,sz,b)*.5+noise(px/2.1,sz,b+1)*.3+noise(px/4.3,sz,b+2)*.2)
I=lambda n: m==MATS.index(n)
PAL=dict(beige=(.775,.70,.585),dark=(.27,.255,.24),steel=(.43,.405,.375),grey=(.315,.325,.33),orange=(.81,.445,.11),rubber=(.23,.19,.16),black=(.06,.055,.05),glow=(.95,.42,.06),white=(.86,.83,.77))
out=np.zeros((len(v),3),np.float32)
for k,n in enumerate(MATS): out[m==k]=PAL[n]
def poly(pts,x,y):
    r=np.zeros(len(x),bool); q=pts
    for (x1,y1),(x2,y2) in zip(q,q[1:]+q[:1]):
        if y1==y2: continue
        c=((y1>y)!=(y2>y)); r^=c&(x<(x2-x1)*(y-y1)/(y2-y1)+x1)
    return r
wob=(noise(9)-.5)*1.6
ORA,WHI,GRE=[np.array(PAL[k],np.float32) for k in('orange','white','grey')]
paint=np.zeros(len(v),bool)
if at=='A':
    big=I('beige')&(aX<190)&(py<345)&(py>150)
    f=big&fr&(Y<-20)&poly([(583,190),(622,190),(652,232),(682,325),(660,325),(640,250),(612,228)],X+572+wob,py); b=big&~fr&(Y>20)&poly([(540,190),(568,190),(512,312),(482,312)],580-X+wob,py); out[f|b]=ORA
    pad=(aX>195)&(py<330)&(py>130)
    bd=np.where(fr,345+(py-160)*.14,308+(py-160)*.20)+wob; pf=pad&(X>0)&(I('grey')|I('orange'))&(np.abs(N[:,1])>.2); out[pf&(X<bd)]=GRE; out[pf&(X>=bd)]=ORA
    w=pad&(X<0)&I('orange')&poly([(262,165),(303,176),(223,288),(178,268)],aX+wob,py); out[w]=WHI
    im=Image.open('front1.png').convert('RGB').crop((804,216,908,296)); a=np.asarray(im).astype(np.float32); lum=a.min(2); mk=Image.fromarray(np.where(lum>135,255,0).astype(np.uint8)).filter(ImageFilter.MedianFilter(3)); mk=np.array(mk)
    # 数字以外の端の光を消す
    mk[:, :6]=0; mk[:, -8:]=0; mk[:6]=0; mk[-8:]=0; Image.fromarray(mk).save('tex/m07.png')
    side=pad&(X>0)&(I('grey')|I('orange'))&(np.abs(N[:,1])>.45)
    u=np.where(fr,X+572-804,(580-X)-305+52); vv=py-216-4; num=map_coordinates(mk.astype(np.float32)/255,[np.clip(vv,0,79),np.clip(u,0,103)],order=1)>.5; num&=side&(u>0)&(u<103)&(vv>0)&(vv<79); out[num]=WHI
else:
    c=803+.62*(np.clip(aX,140,285)-150); band=I('beige')&(aX>138)&(np.abs(py-c+wob)<20)&(py<900)&(np.abs(N[:,2])<.75)&~((aX>256)&(np.abs(Y-10)<68)); out[band]=ORA
painted=I('beige')|I('orange')|I('grey')|I('white'); metal=I('dark')|I('steel')|I('rubber')
# 色むら・雨だれ
g=fbm(70); st=fbm(7,3,9); vert=np.clip(1-np.abs(N[:,2])*1.6,0,1)
out*=(.86+.28*g)[:,None]; out*=(1-.22*np.clip((st-.55)/.2,0,1)*vert*painted)[:,None]
warm=np.clip((fbm(45,5)-.52)/.18,0,1)*painted; out*=1-warm[:,None]*np.array([.06,.12,.2],np.float32)
# 奥まった所の汚れ
gr=np.clip((.86-ao)/.6,0,1)*(.6+.6*fbm(20,8)); out*=(1-np.clip(gr,0,1)*.72)[:,None]*np.array([1,.97,.92],np.float32)**(gr[:,None])
low=np.clip((py-930)/160,0,1)*(.4+.8*fbm(26,4)); dust=np.array([.55,.40,.27],np.float32); q=np.clip(low*.5+(N[:,2]>.6)*.13*fbm(30,6),0,.6)[:,None]*~I('glow')[:,None]; out=out*(1-q)+dust*(.6+.4*ao)[:,None]*q
# 角の剥げ
e=np.clip((.985-ed)/.10,0,1)*np.clip((ao-.5)/.3,0,1); wear=e*np.clip((fbm(14,9)-.40)/.12,0,1)
dk=np.array([.24,.205,.175],np.float32); br=np.array([.62,.585,.53],np.float32)
w=(wear*painted*.85)[:,None]; out=out*(1-w)+dk*w
w=(e*np.clip((fbm(11,2)-.36)/.2,0,1)*metal*.6)[:,None]; out=out*(1-w)+br*w
# 面の欠け（ふちを明るく）
ch=noise(6.5,1,11)*.6+noise(3.1,1,12)*.4; dens=.84-.10*np.clip((fbm(60,13)-.45)/.2,0,1); hal=painted&(ch>dens-.035); cc=painted&(ch>dens); out[hal]*=1.10; out[cc]=dk*(.8+.5*g[cc])[:,None]
rust=np.clip((fbm(18,30)-.60)/.1,0,1)*metal*np.clip(1.1-ao,0,1); out=out*(1-.5*rust[:,None])+np.array([.42,.22,.10],np.float32)*.5*rust[:,None]
out[I('glow')]=PAL['glow']
o=np.zeros((S*S,3),np.uint8); o[v]=(np.clip(out,0,1)*255); Image.fromarray(o.reshape(S,S,3)[::-1]).save(f'tex/{at}_base.png',compress_level=1); print(at,'ok')

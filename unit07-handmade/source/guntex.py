"""銃の塗装（Meshy 不使用）: 焼いた地図と 3D の模様だけで塗る → tex/G_col.png, G_mr.png, G_em.png"""
import json,numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
S=4096; names=json.load(open('maps/G_names.json')); P0=np.load('maps/G_pos.npy'); ok=P0[...,3]>0; v=np.flatnonzero(ok); P=P0.reshape(-1,4)[v,:3]; del P0
from scipy.ndimage import distance_transform_edt
ID=np.rint(np.load('maps/G_id.npy').astype(np.float32)*16).astype(np.int8)-1; i=distance_transform_edt(ID<0,return_distances=False,return_indices=True); m=ID[i[0],i[1]].reshape(-1)[v]; del i
N=np.load('maps/G_nrm.npy').reshape(-1,3)[v].astype(np.float32); ao=np.load('maps/G_ao.npy').reshape(-1)[v].astype(np.float32); ed=np.load('maps/G_edge.npy').reshape(-1)[v].astype(np.float32)
P=P*.091*575  # 本体と同じ画素の大きさにそろえる
rng=np.random.default_rng(11); grid=rng.random((64,64,64)).astype(np.float32); ax=int(np.argmax(np.ptp(P,axis=0))); print('長い向き',ax,np.ptp(P,axis=0),names)
def noise(px,b=0,st=None):
    q=[P[:,k]/(px*(st if st and k==ax else 1))+b*(3.1+2*k) for k in range(3)]; return map_coordinates(grid,q,order=1,mode='grid-wrap')
fbm=lambda px,b=0,st=None: noise(px,b,st)*.5+noise(px/2.1,b+1,st)*.3+noise(px/4.3,b+2,st)*.2
PAL={'steel':(.37,.345,.315),'dark':(.235,.22,.205),'mid':(.50,.46,.40),'orange':(.81,.435,.11),'rubber':(.18,.16,.15),'glow':(1,.62,.2)}
out=np.zeros((len(v),3),np.float32)
for k,n in enumerate(names): out[m==k]=PAL[n.split('.')[0]]
I=lambda *q: np.isin(m,[names.index(n) for n in q if n in names]); paint=I('orange','mid'); metal=I('steel','dark','rubber')
g=fbm(38); out*=(.78+.44*g)[:,None]; br=noise(2.2,5,14); out*=(1+(br-.5)*.16*metal)[:,None]
warm=np.clip((fbm(26,7)-.5)/.2,0,1); out*=1-warm[:,None]*np.array([.02,.09,.17],np.float32)
gr=np.clip((.9-ao)/.65,0,1)*(.65+.6*fbm(12,9)); out*=(1-np.clip(gr,0,1)*.75)[:,None]
rust=np.clip((fbm(11,12)-.57)/.12,0,1)*np.clip(1.15-ao,.1,1); out=out*(1-.55*rust[:,None])+np.array([.40,.21,.10],np.float32)*.55*rust[:,None]
e=np.clip((.985-ed)/.09,0,1)*np.clip((ao-.45)/.3,0,1); wm=(e*np.clip((fbm(8,14)-.36)/.16,0,1))
w=(wm*metal*.8)[:,None]; out=out*(1-w)+np.array([.68,.63,.55],np.float32)*w; w=(wm*paint*.85)[:,None]; out=out*(1-w)+np.array([.22,.19,.165],np.float32)*w
ch=noise(4.2,20)*.6+noise(2.0,21)*.4; hal=paint&(ch>.79); cc=paint&(ch>.825); out[hal]*=1.12; out[cc]=np.array([.21,.18,.155]); sp=metal&(noise(3.4,23)*.6+noise(1.7,24)*.4>.83); out[sp]*=.5
sc=metal&(np.abs(noise(15,26,5)-.5)<.007)&(noise(22,27)>.6); out[sc]=out[sc]*.4+np.array([.62,.58,.5])*.6
def save(a,f,ch=3): o=np.zeros((S*S,ch),np.uint8); o[v]=np.clip(a,0,1)*255; Image.fromarray(o.reshape(S,S,ch)[::-1]).save(f,compress_level=1)
gl=I('glow'); out[gl]=PAL['glow']; save(out,'tex/G_col.png')
ro=np.where(paint,.62,.46)+.22*(fbm(16,30)-.5)+.25*gr+.2*rust-.14*wm; me=np.where(paint,.05,.75)*(1-.8*rust)*(1-.4*gr); me=np.where(paint,np.maximum(me,wm*.7),me); save(np.c_[np.ones(len(v)),ro,me],'tex/G_mr.png')
save(np.where(gl[:,None],np.array([1,.55,.15]),0),'tex/G_em.png'); print('gun ok')

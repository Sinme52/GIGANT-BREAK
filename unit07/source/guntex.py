import json,struct,io,numpy as np
from PIL import Image,ImageDraw,ImageFilter
def load(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; return json.loads(b[20:20+n]),b[28+n:]
def acc(j,B,i):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; T={5126:'f4',5125:'u4',5123:'u2'}[a['componentType']]; k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
    return np.frombuffer(B,T,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
def img(j,B,i): v=j['bufferViews'][j['images'][j['textures'][i]['source']]['bufferView']]; return Image.open(io.BytesIO(B[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']])).convert('RGB')
j,B=load('gun_raw.glb'); m,MB=load('../meshy1/gun.glb'); mm=m['materials'][0]; print(json.dumps(mm))
S=4096; col=img(m,MB,mm['pbrMetallicRoughness']['baseColorTexture']['index']).resize((S,S))
img(m,MB,mm['pbrMetallicRoughness']['metallicRoughnessTexture']['index']).save('tex/gun_mr0.png'); img(m,MB,mm['normalTexture']['index']).save('tex/gun_n.png')
names=[x['name'] for x in j['materials']]; idm=Image.new('L',(S,S),255); d=ImageDraw.Draw(idm)
for pr in j['meshes'][0]['primitives']:
    uv=acc(j,B,pr['attributes']['TEXCOORD_0'])*S; I=acc(j,B,pr['indices']).reshape(-1,3)
    for t in uv[I]: d.polygon([tuple(q) for q in t],fill=pr['material'],outline=pr['material'])
col=np.asarray(col).astype(np.float32)/255; ids=np.asarray(idm)
lum=col.mean(2); L=Image.fromarray((lum*255).astype('u1')); bl=np.asarray(L.resize((512,512)).filter(ImageFilter.GaussianBlur(10)).resize((S,S),2)).astype(np.float32)/255
det=np.clip(lum/np.maximum(bl,.05),.4,1.9)
edge=np.clip((col[...,0]-col[...,2]-.10)/.18,0,1)     # Meshy が赤錆で塗った角 = 剥げる場所
rng=np.random.default_rng(7)
from scipy.ndimage import map_coordinates
pos=np.zeros((S,S,3),np.float32)
for pr in j['meshes'][0]['primitives']:
    U=acc(j,B,pr['attributes']['TEXCOORD_0'])*S; PP=acc(j,B,pr['attributes']['POSITION']); I=acc(j,B,pr['indices']).reshape(-1,3)
    for t in I:
        a,b,c=U[t]; D=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(D)<1e-6: continue
        q=U[t]; x0,y0=np.maximum(np.floor(q.min(0)-2),0).astype(int); x1,y1=np.minimum(np.ceil(q.max(0)+2),S).astype(int)
        gx,gy=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1)); X,Y=gx+.5-a[0],gy+.5-a[1]; u=(X*(c[1]-a[1])-(c[0]-a[0])*Y)/D; v=((b[0]-a[0])*Y-X*(b[1]-a[1]))/D
        e1=2.0/max(np.sqrt(abs(D)),2); k=(u>-e1)&(v>-e1)&(u+v<1+e1); p=PP[t]; pos[gy[k],gx[k]]=p[0]+u[k][:,None]*(p[1]-p[0])+v[k][:,None]*(p[2]-p[0])
grid=rng.random((64,64,64)).astype(np.float32); cache={}
half=pos[::2,::2]
def noise(c,b=0):   # c: 1 単位あたりの細かさ。3D の位置で決めるので面ごとの大きさが揃う
    f=c/60.; n=map_coordinates(grid,[(half[...,a]*f+7*a+c*.13).ravel() for a in range(3)],order=1,mode='grid-wrap').reshape(half.shape[:2])
    return np.asarray(Image.fromarray(n.astype(np.float32)).resize((S,S),2))
T={'steel':(.36,.325,.285),'dark':(.25,.225,.205),'mid':(.45,.41,.355),'orange':(.90,.40,.07),'rubber':(.17,.15,.14),'glow':(1,.62,.2)}
out=np.zeros((S,S,3),np.float32)+.2
for i,n in enumerate(names): out[ids==i]=T[n]
big=noise(24)*.6+noise(90)*.4; fine=noise(400)*.5+noise(1100)*.5
out*=(det**.8*(.82+.36*big)*(.93+.14*fine))[...,None]
wide=np.asarray(Image.fromarray((edge*255).astype('u1')).resize((512,512)).filter(ImageFilter.GaussianBlur(7)).resize((S,S),2)).astype(np.float32)/255; edge=edge*np.clip((.5-wide)/.15,0,1)
e=(edge*np.isin(ids,[names.index(n) for n in('steel','dark','rubber')]))
e=e*(noise(300)>.42); out=out*(1-.75*e[...,None])+np.array([.70,.62,.52])*.75*e[...,None]*det[...,None]
paint=np.isin(ids,[names.index('orange'),names.index('mid')])
chips=(noise(420)*.55+noise(900)*.45); ch=paint&(chips>.80); hal=paint&(chips>.765)&~ch
out[hal]*=.75; out[ch]=np.array([.20,.17,.15])
ao=np.asarray(Image.open('gun_ao.png').convert('L').resize((S,S),2)).astype(np.float32)/255; out*=(.35+.65*np.clip(ao*1.15,0,1))[...,None]
spots=(noise(480)*.5+noise(1000)*.5>.775)&(ids==names.index('steel')); out[spots]*=.42
Image.fromarray((np.clip(out,0,1)*255).astype('u1')).save('tex/gun_col.png')
gl=np.zeros((S,S,3),np.float32); gl[ids==names.index('glow')]=(1,.55,.15); Image.fromarray((gl*255).astype('u1')).resize((1024,1024)).save('tex/gun_em.png')

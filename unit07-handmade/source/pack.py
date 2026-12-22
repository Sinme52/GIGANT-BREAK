"""gltf+bin → 小さくした 1 つの json（法線 int8, UV uint16, 骨の重み uint8）"""
import json,base64,numpy as np,os,glob
D='../viewer2/k/'; j=json.load(open(D+'unit07.gltf')); B=open(D+j['buffers'][0]['uri'],'rb').read(); T={5126:'f4',5125:'u4',5123:'u2',5121:'u1'}; K={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def get(i): a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; return np.frombuffer(B,T[a['componentType']],a['count']*K[a['type']],v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,K[a['type']])
out=[]; views=[]; off=0; use={}
for m in j['meshes']:
    for p in m['primitives']:
        for k,i in p['attributes'].items(): use[i]=k
        use[p['indices']]='IDX'
for i,a in enumerate(j['accessors']):
    x=get(i); k=use.get(i,''); ex={}
    if k=='NORMAL': x=np.c_[np.rint(x*127),np.zeros(len(x))].astype('i1'); a.update(componentType=5120,normalized=True); ex=dict(byteStride=4)
    elif k=='TEXCOORD_0': assert x.min()>=-1e-3 and x.max()<=1.001,(x.min(),x.max()); x=np.rint(np.clip(x,0,1)*65535).astype('u2'); a.update(componentType=5123,normalized=True); a.pop('min',0); a.pop('max',0)
    elif k=='WEIGHTS_0': x=np.rint(x*255).astype('u1'); a.update(componentType=5121,normalized=True)
    b=x.tobytes(); b+=b'\0'*(-len(b)%4); v=dict(buffer=0,byteOffset=off,byteLength=len(b),**ex)
    if k: v['target']=34963 if k=='IDX' else 34962
    a['bufferView']=len(views); a.pop('byteOffset',0); views.append(v); out.append(b); off+=len(b)
j['bufferViews']=views; b=b''.join(out); j['buffers']=[dict(byteLength=len(b),uri='data:application/octet-stream;base64,'+base64.b64encode(b).decode())]; j.setdefault('extensionsUsed',[]).append('KHR_mesh_quantization'); j.setdefault('extensionsRequired',[]).append('KHR_mesh_quantization')
for n,im in enumerate(j['images']): e=im['uri'].rsplit('.',1)[1]; os.rename(D+im['uri'].replace('%20',' '),f'{D}t{n}.{e}'); im['uri']=f't{n}.{e}'
s=json.dumps(j,separators=(',',':')); open(D+'unit07.json','w').write(s); [os.remove(f) for f in glob.glob(D+'*.gltf')+glob.glob(D+'*.bin')]
h=open('../viewer2/index.tpl.html').read().replace('__KS__',str(len(s))); open('../viewer2/index.html','w').write(h); print(len(s)/1e6,'MB',{f:os.path.getsize(D+f)//1024 for f in os.listdir(D)})

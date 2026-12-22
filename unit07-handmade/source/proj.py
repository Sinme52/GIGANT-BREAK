"""描き込んだ絵を立体へ写す: python3 proj.py A|B view=paint.png ... → tex/<atlas>_full.png"""
import os; os.environ['OPENCV_IO_ENABLE_OPENEXR']='1'
import sys,json,numpy as np,cv2
at=sys.argv[1]; S=4096
P0=np.load(f'maps/{at}_pos.npy',mmap_mode='r'); ok=np.asarray(P0[...,3])>0; v=np.flatnonzero(ok); P=np.asarray(P0).reshape(-1,4)[v,:3].copy(); N=np.load(f'maps/{at}_nrm.npy').reshape(-1,3)[v].astype(np.float32); N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-6)
R2=os.environ.get('R2'); base=cv2.imread(f'tex/{at}_{"full" if R2 else "base"}.png')[::-1].reshape(-1,3)[v].astype(np.float32)/255
acc=np.zeros_like(base); W=np.zeros(len(v),np.float32)
def prep(n,f):
    c=f'v/{n}_est.npy'
    if os.path.exists(c) and os.path.getmtime(c)>max(os.path.getmtime(f),os.path.getmtime(f'v/{n}_alb.png')): return np.load(c)
    fl=cv2.imread(f'v/{n}_flat.png'); al=cv2.imread(f'v/{n}_alb.png'); h,w=fl.shape[:2]; pt=cv2.resize(cv2.imread(f),(w,h),interpolation=cv2.INTER_AREA)
    # 絵のわずかなずれを戻す
    d=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); d.setFinestScale(2); g=lambda i: cv2.GaussianBlur(cv2.createCLAHE(2,(8,8)).apply(cv2.cvtColor(i,cv2.COLOR_BGR2GRAY)),(0,0),1.5)
    F=d.calc(g(fl),g(pt),None); fg=np.load(f'v/{n}_pos.npy')[...,3]>.5; gw=fg*(np.linalg.norm(F,axis=2)<12).astype(np.float32); F=cv2.GaussianBlur(F*gw[...,None],(0,0),12)/np.maximum(cv2.GaussianBlur(gw,(0,0),12),.05)[...,None]; mag=np.linalg.norm(F,axis=2); print(n,'ずれ px 中央',np.median(mag[fg]),'95%',np.percentile(mag[fg],95),flush=True)
    F*=np.minimum(1,8/np.maximum(mag,1e-3))[...,None]; yy,xx=np.mgrid[0:h,0:w].astype(np.float32); pt=cv2.remap(pt,xx+F[...,0],yy+F[...,1],cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    fg=np.load(f'v/{n}_pos.npy')[...,3]>.5
    a,b,c3=[x.astype(np.float32)/255 for x in(pt,fl,al)]; k=lambda x: cv2.GaussianBlur(x*fg,(0,0),3)/np.maximum(cv2.GaussianBlur(fg.astype(np.float32),(0,0),3),.05)
    sh=np.clip(k(b.mean(2))/np.maximum(k(c3.mean(2)),.02),.35,1.8); e=a/sh[...,None]
    # 全体の明るさ・色を下塗りにそろえる（広い範囲で）
    B=lambda x: np.dstack([cv2.GaussianBlur(x[...,i]*fg,(0,0),60)/np.maximum(cv2.GaussianBlur(fg.astype(np.float32),(0,0),60),.02) for i in range(3)])
    e=np.clip(e*np.clip(B(c3)/np.maximum(B(e),.02),.6,1.6)**.7,0,1).astype(np.float32); np.save(f'v/{n}_est.npy',e); cv2.imwrite(f'v/{n}_est.jpg',(e*255).astype(np.uint8)); return e
for q in sys.argv[2:]:
    n,f=q.split('='); J=json.load(open(f'v/{n}.json')); e=prep(n,f); h,w=e.shape[:2]; o,r,u,d=[np.array(J[k],np.float32) for k in'orud']; s=575*J['k']
    pe=np.load(f'v/{n}_pos.npy'); fg=pe[...,3]>.5; dep=(pe[...,:3]-o)@d; dep[~fg]=-9; big=cv2.dilate(dep.astype(np.float32),np.ones((3,3))); sm=cv2.erode(dep.astype(np.float32),np.ones((5,5))); edge=((big-sm)>.03).astype(np.uint8); fe=np.clip(cv2.distanceTransform(1-edge,cv2.DIST_L2,3)/4,0,1).astype(np.float32)
    f_=N@d; k=np.flatnonzero(f_>.18); R=P[k]-o; px=(R@r)*s+w/2; py=h/2-(R@u)*s; dp=R@d; mx=px.astype(np.float32)[None]-.5; my=py.astype(np.float32)[None]-.5
    def rm(im,it): 
        L=32000; m=len(k); pad=(-m)%L; X=np.pad(mx[0],(0,pad),constant_values=-9).reshape(-1,L); Y=np.pad(my[0],(0,pad),constant_values=-9).reshape(-1,L); t=cv2.remap(im,X,Y,it,borderMode=cv2.BORDER_CONSTANT); return t.reshape((-1,)+t.shape[2:])[:m]
    vis=np.clip(1-(rm(big,cv2.INTER_NEAREST)-dp-.006)/.006,0,1)*rm(fe,cv2.INTER_LINEAR); wt=(np.clip((f_[k]-.18)/.5,0,1)**3)*vis*1
    acc[k]+=rm(e,cv2.INTER_CUBIC)*wt[:,None]; W[k]+=wt
est=acc/np.maximum(W,1e-5)[:,None]; c=np.clip(W/.05,0,1)[:,None]; c=c*c*(3-2*c)
if R2: c0=np.load(f'maps/{at}_conf.npy').astype(np.float32)[:,None]; c=c*(1-c0)
out=base*(1-c)+est*c; print(at,'描き込みが届いた割合',float((c>.5).mean()))
o=np.zeros((S*S,3),np.uint8); o[v]=np.clip(out,0,1)*255; cv2.imwrite(f'tex/{at}_{"full2" if R2 else "full"}.png',o.reshape(S,S,3)[::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])
if not R2: np.save(f'maps/{at}_conf.npy',c[:,0].astype(np.float16))

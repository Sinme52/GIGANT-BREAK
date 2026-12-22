"""粗さ・金属・発光・細かい凹凸: python3 maps2.py A|B → tex/<at>_col.png _mr.png _em.png _n.png"""
import sys,numpy as np,cv2
at=sys.argv[1]; S=4096; ID=np.rint(np.load(f'maps/{at}_id.npy')[::-1].astype(np.float32)*16).astype(np.int8)-1; ao=np.load(f'maps/{at}_aos.npy')[::-1].astype(np.float32); ok=np.load(f'maps/{at}_pos.npy',mmap_mode='r')[::-1][...,3]>0
from scipy.ndimage import distance_transform_edt
ii=distance_transform_edt(ID<0,return_distances=False,return_indices=True); ID=ID[ii[0],ii[1]]
c=cv2.imread(f'tex/{at}_full2.png').astype(np.float32)/255; M=['beige','dark','steel','grey','orange','rubber','black','glow','white']; I=lambda *q: np.isin(ID,[M.index(n) for n in q])
lum=c.mean(2); sat=c.max(2)-c.min(2); hsv_o=(c[...,2]-c[...,0])
paint=I('beige','grey','orange','white'); metal=I('dark','steel'); glow=I('glow')
chip=np.where(I('grey'),0,paint*np.clip((.36-lum)/.10,0,1)*np.clip((.22-sat)/.08,0,1)); rust=np.clip((hsv_o-.13)/.12,0,1)*~I('orange')*np.clip((.55-lum)/.1,0,1)
fine=lum-cv2.GaussianBlur(lum,(0,0),6)
ro=np.where(paint,.66,np.where(metal,.44,.7))-.9*fine*np.where(metal,.7,.25); ro=ro-.18*chip+.25*rust*metal+.15*(1-np.clip(ao,0,1)); me=np.where(metal,.72,0)*(1-.7*rust)+.6*chip
me[glow]=0; ro[glow]=.6; mr=np.dstack([np.clip(me,0,1),np.clip(ro,.2,1),np.ones_like(me)]); cv2.imwrite(f'tex/{at}_mr.png',(cv2.resize(mr,(2048,2048),interpolation=cv2.INTER_AREA)*255).astype(np.uint8))
L=np.clip(c.max(2)*1.15,0,1); em=np.dstack([L**2.2*.10,L**1.25*.60,L])*glow[...,None]; cv2.imwrite(f'tex/{at}_em.png',(cv2.resize(em.astype(np.float32),(2048,2048),interpolation=cv2.INTER_AREA)*255).astype(np.uint8))
c[glow]=em[glow]*.6
# 余白を色で埋める（縮小したとき端に黒が出ないように）
j=distance_transform_edt(~ok,return_distances=False,return_indices=True); c=c[j[0],j[1]]; cv2.imwrite(f'tex/{at}_col.png',(np.clip(c,0,1)*255).astype(np.uint8),[cv2.IMWRITE_PNG_COMPRESSION,1])
# 剥げは低く、傷は細く
h=cv2.GaussianBlur(np.clip(lum[j[0],j[1]],0,1),(0,0),1.1); h=np.clip(h-cv2.GaussianBlur(h,(0,0),9),-.25,.12)*~glow
gx=cv2.Sobel(h,cv2.CV_32F,1,0,ksize=3)/8; gy=cv2.Sobel(h,cv2.CV_32F,0,1,ksize=3)/8; g=cv2.erode(ok.astype(np.uint8),np.ones((5,5)))*4.5; n=np.dstack([np.ones_like(h),gy*g,-gx*g]); n/=np.linalg.norm(n,axis=2,keepdims=True)
cv2.imwrite(f'tex/{at}_n.png',(cv2.resize(n,(2048,2048),interpolation=cv2.INTER_AREA)*127.5+127.5).astype(np.uint8)); print(at,'ok')

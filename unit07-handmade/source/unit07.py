import bpy,sys,os,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from kit import *
bpy.ops.wm.read_factory_settings(use_empty=True)
K=Kit(); PI=math.pi
F,BK,LT,UP,DN=(0,-1,0),(0,1,0),(1,0,0),(0,0,1),(0,0,-1)
def ring(pts): return [P(*p) for p in pts]
def quad(R,k,i): n=len(R[0]); j=(i+1)%n; return (R[k+1][i],R[k+1][j],R[k][j],R[k][i])   # 下2点, 上2点（輪は上から並べる）
def outw(R,k,i): c=sum(R[k],V())/len(R[k]); q=quad(R,k,i); o=sum(q,V())/4-c; o.z=0; return o
def dress(R,k,i,**kw): K.rivets(quad(R,k,i),outw(R,k,i),**kw)
def face(R,k,i): return K.at(K.basis(quad(R,k,i),outw(R,k,i)))
# ================= 胴体 =================
K.bone='Torso'
def tring(w,f,b,zs,hx=1.0):
    """胴の 16 角の輪。w: 横幅の半分, f/b: 前後の面の Y"""
    m=(f+b)/2; d=(b-f)/2
    pts=[(-.42,-1),(0,-1),(.42,-1),(.80,-.76),(1,-.34),(1,0),(1,.34),(.80,.76),(.45,1),(0,1),(-.45,1),(-.80,.76),(-1,.34),(-1,0),(-1,-.34),(-.80,-.76)]
    return [V((x*w,m+y*d,1094-z)) for (x,y),z in zip(pts,zs)]
sym=lambda a:[a[2],a[1],a[2],a[3],a[4],a[5],a[6],a[7],a[8],a[9],a[8],a[7],a[6],a[5],a[4],a[3]]
z0=sym([0,196,196,192,188,184,181,178,175,175]); z1=sym([0,214,214,209,203,198,195,191,187,187]); z2=sym([0,270,270,272,275,280,280,268,262,262]); z3=sym([0,326,326,340,368,392,388,350,306,292])
TR=[tring(133,-155,112,z0),tring(168,-172,126,z1),tring(182,-184,138,z2),tring(192,-190,140,z3)]
K.loft(TR,'beige',th=12,bevel=2.2)
for i in range(16):
    dress(TR,1,i,step=26,r=2.4); dress(TR,2,i,step=28,r=2.4); dress(TR,0,i,step=22,r=1.8,ins=5)
for i in (2,3,7,8,10,11,14,15): f=face(TR,1,i); f.latch(K.rng.uniform(-12,12),20,9,15); 
for i in (3,4,14,15,6,7,11,12): f=face(TR,2,i); f.handle(K.rng.uniform(-14,14),-8,16); f.latch(K.rng.uniform(-20,20),14,6,10)
for i in range(16): K.seam(quad(TR,2,i),outw(TR,2,i),.5,.02,.5,.96)
K.box((0,-22,1094-280),(290,220,110),'black',bevel=30)
# ハッチ（前へ傾く円盤）
K.T=frame((0,-17,1094-172),rx=9.5)
K.lathe([(-22,122),(-6,122),(-6,116),(0,116)],(0,0,0),UP,'dark',48,1.5)
K.lathe([(-1,126),(12,126),(15,122),(19,60),(20,0)],(0,0,0),UP,'beige',56,1.2)
for a in range(12):
    t=2*PI*(a+.5)/12; c,s=math.cos(t),math.sin(t); K.box((c*76,s*76,17.6),(88,1.6,1.4),'black',rot=(0,2.6,math.degrees(t)),bevel=0)
    K.bolt((c*114,s*114,16),UP,3); K.bolt((c*70,s*70,19),UP,2.2)
    t=2*PI*a/12; c,s=math.cos(t),math.sin(t); K.bolt((c*104,s*104,16.6),UP,2)
    if a%2==0: K.box((c*127,s*127,3),(11,15,26),'steel',rot=(0,0,math.degrees(t)),bevel=2); K.box((c*132,s*132,-2),(7,9,12),'dark',rot=(0,0,math.degrees(t)),bevel=1.5)
K.lathe([(17,32),(22,32),(25,28),(25,22),(23,20)],(0,0,0),UP,'steel',8,1); K.lathe([(18,14),(27,14),(30,10)],(0,0,0),UP,'dark',8,1)
for a in range(8): t=2*PI*a/8; K.bolt((27*math.cos(t),27*math.sin(t),24),UP,2)
K.T=M.Identity(4)
# 胸のブロックとセンサー
CH=[[V((x*sx,y,1094-z)) for sx,(x,y,z) in zip((-1,1,1,1,-1,-1),((a,yf,z),(a,yf,z),(c,yb,z),(c,-120,z),(c,-120,z),(c,yb,z)))] for a,c,yf,yb,z in ((66,78,-190,-170,262),(74,92,-198,-172,290),(80,100,-199,-168,322),(76,92,-192,-160,362),(66,80,-172,-150,392))]
K.loft(CH,'beige',th=0,bevel=2.5)
for k in range(4):
    for i in (0,1,5): dress(CH,k,i,step=24,r=2.2,skip=.35)
    K.seam(quad(CH,k,0),F,.5,0,.5,1)
face(CH,3,0).handle(-24,0,20); face(CH,3,0).handle(24,0,20); face(CH,2,1).latch(0,6,8,13); face(CH,2,5).latch(0,6,8,13)
SR=K.at(M(((1,0,0,2),(0,0,-1,-186),(0,1,0,1094-246),(0,0,0,1))))   # x 右, y 上, z 前へ
SR.box((0,0,0),(136,54,14),'beige',bevel=3)
SR.box((0,0,3),(116,40,11),'dark',bevel=5,seg=3); SR.box((0,1,7),(104,27,6),'black',bevel=5,seg=3)
SR.box((0,1,8.6),(92,9,4.5),'glow',bevel=2,seg=2)
for i in range(6): SR.box((-40+i*16,1,10.4),(2,11,3),'dark',bevel=.5,seg=1)
SR.box((0,-18,9),(96,3,3),'steel',bevel=1); SR.box((0,19,9),(100,3,3),'steel',bevel=1)
for x in (-63,63):
    for y in (-20,-7,7,20): SR.bolt((x,y,7),UP,2.2)
# 背中の放熱口と灯り
bq=K.at(K.basis((V((-45,133,820)),V((-95,133,820)),V((-95,128,868)),V((-45,128,868))),BK))
for X,w in ((-42,40),(-90,36)):
    y=137 if X>-60 else 134; g=K.at(M(((-1,0,0,X),(0,-.16,.987,y),(0,.987,.16,1094-256),(0,0,0,1)))); g.box((0,0,-6),(w+13,73,12),'steel',bevel=3); g.grille(w-2,58,6,4,5,7,'steel')
for X in (84,-88): K.box((X,136,1094-306),(16,8,7),'dark',bevel=1.5); K.box((X,139.5,1094-306),(11,4,4),'glow',bevel=1)
for X in (150,-150):   # 前の斜め面の小さな放熱口
    s=1 if X>0 else -1; q=quad(TR,1,3 if s>0 else 14); g=K.at(K.basis(q,(s,-1,0))); g.grille(24,34,4,2,4,5,'beige',x=0,y=-4)
# アンテナ
def mast(X,Y):
    K.lathe([(0,17),(8,17),(9,13),(22,13),(23,16),(28,16)],(X,Y,1094-190),UP,'dark',14); K.cyl((X,Y,1094-168),(X,Y,1094-146),9,'dark',12); K.lathe([(-3,13),(3,13)],(X,Y,1094-157),UP,'steel',12,1); K.box((X,Y,1094-137),(33,24,26),'steel',bevel=2.5); K.box((X,Y,1094-112),(24,20,40),'steel',bevel=2.5)
    for z in (100,118,132): K.bolt((X-5,Y-11,1094-z),F,1.8); K.bolt((X+5,Y+11,1094-z),BK,1.8)
    K.lathe([(0,4),(10,3),(30,2.2),(31,3),(34,3),(35,1.5),(88,1.2)],(X,Y,1094-93),UP,'dark',8,.3)
mast(180,45)
K.lathe([(0,8),(12,8),(13,5),(28,5),(30,8.5),(52,8.5),(54,4),(66,4),(67,5),(72,5),(73,3),(100,2),(101,3),(104,3),(105,1.4),(166,1.1)],(152,42,1094-188),UP,'dark',10,.5)
K.lathe([(0,12),(8,12),(10,8),(30,8),(32,10),(50,10),(52,6),(60,6),(62,9),(72,9),(73,6.5),(98,6),(99,4),(120,3.4),(121,1.8),(165,1.2)],(-174,40,1094-196),UP,'dark',12,.6)
K.box((-168,66,1094-158),(16,26,18),'steel',bevel=2)
K.tube([(180,38,1094-170),(166,24,1094-160),(154,34,1094-172)],2.2,'rubber',8)
# 肩の受け（左右）
for fl in (False,True):
    K.flip=fl
    K.lathe([(0,106),(14,106),(18,101),(18,92),(6,90)],(172,-8,1094-288),LT,'beige',36,1.5)
    for a in range(14): t=2*PI*a/14; K.bolt((190,-8+97*math.cos(t),1094-288+97*math.sin(t)),LT,2.6)
    K.lathe([(0,94),(10,94),(11,86),(17,86),(18,92),(25,92),(26,80),(33,80),(34,86),(42,86),(43,70),(75,66)],(178,-8,1094-290),LT,'dark',36,1.2)
    K.box((192,10,1094-198),(34,60,34),'beige',bevel=5,rot=(0,18,0)); K.bolt((206,-6,1094-190),LT,3); K.bolt((206,24,1094-190),LT,3)
    for i in range(5): K.tube([(188+i*4,-50+i*22,1094-370),(196+i*5,-46+i*22,1094-400-6*(i%3)),(190,-20+i*16,1094-380)],2.2,'rubber',7)
K.flip=False
# 腹の機械
K.box((0,-20,1094-420),(170,160,130),'black',bevel=16,taper=(1.35,1.2)); K.box((0,-5,1094-498),(110,120,60),'dark',bevel=6)
R=random.Random(11)
for fl in (False,True):
    K.flip=fl
    for i in range(46):   # 奥の細かい機械
        a=R.uniform(-2.0,2.0); z=R.uniform(372,470); k=1-(z-372)/260; r=R.uniform(.9,1.03); X=abs(math.cos(a))*118*k*r+8; Y=-20+math.sin(a)*106*k*r
        if R.random()<.55: K.box((X,Y,1094-z),(R.uniform(12,30),R.uniform(12,30),R.uniform(10,26)),R.choice(['dark','dark','steel','rubber']),rot=(0,0,math.degrees(a)+R.choice([0,0,20])),bevel=1.8)
        else: K.cyl((X,Y,1094-z-R.uniform(8,20)),(X+R.uniform(-6,6),Y,1094-z+R.uniform(8,20)),R.uniform(4,9),R.choice(['steel','dark']),12)
    O=['orange','dark','steel']
    K.tube([(104,-112,1094-352),(120,-122,1094-385),(142,-112,1094-425),(168,-88,1094-448),(190,-52,1094-428),(190,-30,1094-372)],9.5,'rubber',12,7,O,3)
    K.tube([(80,-120,1094-385),(98,-128,1094-410),(120,-112,1094-432),(140,-70,1094-440),(150,-20,1094-420)],6.5,'rubber',10,7,['orange','dark'],4)
    for i in range(9):
        x=R.uniform(70,130); y=R.uniform(-118,-60); K.tube([(x,y,1094-R.uniform(355,375)),(x+R.uniform(-10,24),y-R.uniform(2,14),1094-R.uniform(400,425)),(x-R.uniform(0,45),y+R.uniform(0,16),1094-R.uniform(425,468))],R.uniform(2,4.2),R.choice(['rubber','orange','rubber']),8,6,['dark'] if R.random()<.4 else None,5)
    for i in range(6):
        y=R.uniform(-60,60); K.tube([(R.uniform(110,140),y,1094-372),(R.uniform(125,150),y+R.uniform(-18,18),1094-405),(R.uniform(80,110),y+R.uniform(-20,20),1094-455)],R.uniform(3,5.5),R.choice(['rubber','orange']),9,6,['dark','steel'],5)
    # 前の箱と垂れ下がる筒
    K.box((52,-134,1094-400),(29,30,40),'steel',bevel=3,taper=(.85,.9)); K.box((52,-151,1094-400),(18,4,22),'dark',bevel=1)
    for x in (43,61): K.bolt((x,-149,1094-386),F,2); K.bolt((x,-149,1094-414),F,2)
    K.tube([(52,-134,1094-418),(51,-138,1094-438),(50,-136,1094-462)],6,'dark',10,6,['orange','steel'],3)
    K.lathe([(0,8),(6,14),(30,14),(42,9),(46,9)],(50,-132,1094-455),DN,'steel',14,1); K.lathe([(0,18),(14,18)],(66,-126,1094-478),(1,0,0),'dark',14,1.5)
    K.box((100,-60,1094-452),(40,60,28),'dark',bevel=4); K.box((74,40,1094-455),(60,60,40),'dark',bevel=4)
K.flip=False
K.box((2,-140,1094-408),(68,34,62),'steel',bevel=4); K.box((2,-159,1094-404),(50,5,40),'steel',bevel=1.5)
for x in (-28,32):
    for z in (384,432): K.bolt((x,-157,1094-z),F,2.4)
K.box((2,-157,1094-431),(40,5,7),'orange',bevel=1.2); K.box((2,-128,1094-452),(56,30,22),'dark',bevel=3)
K.box((2,-134,1094-486),(66,40,40),'steel',bevel=3)
for i in range(5): K.box((2,-155,1094-472-i*7),(56,4,3.4),'dark',bevel=.8,seg=1)
# 背中の箱・配管・推進器
K.box((0,92,1094-330),(110,70,70),'dark',bevel=5)
for i in range(26): K.box((R.uniform(-56,56),R.uniform(118,132),1094-R.uniform(296,332)),(R.uniform(8,24),R.uniform(8,18),R.uniform(5,14)),R.choice(['dark','steel','dark']),bevel=1.4)
for i in range(8): x=-52+i*15; K.tube([(x,126,1094-296),(x+R.uniform(-6,6),138,1094-310),(x+R.uniform(-10,10),128,1094-328)],2.4,'steel',7)
for X in (17,-29):
    K.box((X,132,1094-362),(37,34,66),'steel',bevel=3.5); K.box((X,150,1094-358),(27,4,44),'steel',bevel=1.4)
    for x in (-14,14):
        for z in (336,388): K.bolt((X+x,149,1094-z),BK,2.6)
    K.box((X,150,1094-386),(24,4,5),'orange',bevel=1)
    q=1 if X>0 else -1; K.tube([(X,128,1094-392),(X-2*q,126,1094-430),(X+3*q-6,122,1094-466)],6,'dark',10,7,['steel','orange'],3); K.lathe([(0,8),(4,13),(28,13),(38,8)],(X+3*q-6,122,1094-464),DN,'steel',14,1)
K.box((0,86,1094-440),(64,50,110),'dark',bevel=5)
for i in range(14): K.box((R.uniform(-28,28),R.uniform(108,114),1094-R.uniform(395,500)),(R.uniform(10,22),10,R.uniform(6,16)),R.choice(['dark','steel']),bevel=1.2)
for fl in (False,True):
    K.flip=fl; ax=V((0,.717,-.697)); o=V((95,145,1094-519))-ax*150
    pr=[(-52,40),(-46,52),(-20,56),(-19,60),(-6,60),(-5,57),(20,60),(21,65),(33,65),(34,62),(70,64),(71,67),(80,67),(81,62),(104,60),(105,63),(114,63),(115,57),(130,56),(131,59),(140,58),(150,54),(150,47),(128,42)]
    K.lathe(pr,o,ax,'steel',44,.9,mats=['dark']*4+['steel']*7+['dark']+['steel']*4+['dark']*2+['steel']*3+['dark']*3)
    K.lathe([(122,43),(118,16),(119,0)],o,ax,'glow',44,0)
    q=V((0,0,1)).rotation_difference(ax).to_matrix()
    for a in range(30):
        t=2*PI*a/30; d=q@V((math.cos(t),math.sin(t),0)); n=q@V((-math.sin(t),math.cos(t),0)); c=o+ax*131+d*30; B=M(((d.x,n.x,ax.x,c.x),(d.y,n.y,ax.y,c.y),(d.z,n.z,ax.z,c.z),(0,0,0,1))); K.at(B).box((0,0,0),(30,1.5,15),'glow',bevel=0)
    K.lathe([(116,15),(130,13),(133,8)],o,ax,'glow',16,.6)
    for a in range(16):
        t=2*PI*a/16; d=q@V((math.cos(t),math.sin(t),0)); K.bolt(o+ax*76+d*67,d,2.4); K.bolt(o+ax*110+d*63,d,2); K.bolt(o+ax*0+d*60,d,2.2)
        if a%4==1: c=o+ax*52+d*64; n=q@V((-math.sin(t),math.cos(t),0)); B=M(((n.x,ax.x,d.x,c.x),(n.y,ax.y,d.y,c.y),(n.z,ax.z,d.z,c.z),(0,0,0,1))); K.at(B).box((0,0,0),(20,28,5),'dark',bevel=1.5); K.at(B).box((0,0,3),(12,8,3),'steel',bevel=1)
        if a%4==3: c=o+ax*92+d*62; B=M(((n.x,ax.x,d.x,c.x),(n.y,ax.y,d.y,c.y),(n.z,ax.z,d.z,c.z),(0,0,0,1)))
    K.tube([(150,60,1094-352),(168,78,1094-400),(172,60,1094-448),(156,52,1094-440),(148,48,1094-390)],8.5,'rubber',12,7,['orange','dark'],3)
    K.cyl((95,50,1094-360),(95,70,1094-400),34,'dark',20)
K.flip=False
# ================= 腰 =================
K.bone='Root'
CR=[[V((x*sx,y,1094-z)) for sx,x,y in ((-1,w-8,f),(1,w-8,f),(1,w,f+9),(1,w,b-9),(1,w-8,b),(-1,w-8,b),(-1,w,b-9),(-1,w,f+9))] for w,f,b,z in ((30,-118,64,512),(33,-126,72,526),(33,-126,72,574),(29,-124,70,582),(31,-122,70,590),(30,-112,66,626),(24,-104,58,636))]
K.loft(CR,'beige',th=0,bevel=2)
for k in (1,4):
    for i in (0,4): dress(CR,k,i,step=16,r=2,ins=5)
face(CR,1,0).slot(0,12,22,8); face(CR,1,4).slot(0,12,22,8); face(CR,1,0).latch(-14,-14,6,10); face(CR,1,0).latch(14,-14,6,10)
K.box((0,-20,1094-540),(150,90,56),'black',bevel=8)
for fl in (False,True):
    K.flip=fl; K.lathe([(0,30),(8,30),(9,36),(18,36),(19,30),(30,30),(31,38),(46,38)],(30,-22,1094-560),LT,'dark',24,1.5)
    for i in range(4): K.tube([(34+i*5,-92+i*36,1094-560),(44+i*3,-96+i*36,1094-606-8*(i%2)),(56,-80+i*32,1094-628)],3,'rubber',8,6,['dark'],5)
K.flip=False
# ================= 腕 =================
def pad(R):
    """肩の装甲。R=True で右（橙に白帯）"""
    lv=[[(806,560,166),(848,556,164),(860,562,164),(869,574,163),(869,640,163),(860,650,164),(848,654,164),(806,650,166)],
        [(779,532,182),(860,512,192),(893,535,192),(912,572,190),(912,646,190),(893,682,192),(860,700,192),(779,692,182)],
        [(782,505,218),(878,490,240),(918,524,240),(940,570,240),(940,648,240),(918,690,240),(878,710,240),(782,712,218)],
        [(804,486,302),(924,494,312),(944,532,292),(959,570,326),(959,648,326),(944,682,292),(924,706,312),(804,714,302)]]
    A=[ring(r) for r in lv]; c='orange' if R else 'grey'; cm=[c,'orange','orange','orange','orange','orange',c,c]
    K.loft(A,c,th=12,bevel=2.4,cap=(True,False),colmats=cm,inner='black'); K.hull([p+V((0,0,-1)) for p in A[0]]+[p+V((0,0,3)) for p in A[0]],'grey' if not R else 'orange',2)
    for k in range(3):
        for i in range(7): dress(A,k,i,step=34,r=2.3,skip=.35)
    g=K.at(K.basis(quad(A,2,3),LT)); g.box((0,8,0),(78,76,6),'orange',bevel=3); g.at(M.Translation((0,8,4))).grille(58,58,5,4,7,9,'steel')
    f=face(A,1,3); f.box((0,8,3),(40,13,8),'dark',bevel=3); f.box((0,8,8),(18,9,5),'steel',bevel=2); f.handle(0,22,12)
    K.lathe([(0,15),(8,13),(9,9)],P(858,606,164),UP,'steel',8,1.2)
    for i in (0,6): f=face(A,1,i); f.box((-22 if i==0 else 22,6,-1),(38,15,6),'dark',bevel=5,seg=3); f.box((-22 if i==0 else 22,6,2.2),(30,9,2),'black',bevel=3,seg=2); f.handle(30 if i==0 else -30,-8,18)
    for i in (1,2,4,5): f=face(A,2,i); f.latch(0,12,8,16)
    if R:
        for i,sx in ((5,-1),(1,1)): g=K.at(K.basis(quad(A,2,i),outw(A,2,i))); g.grille(26,42,5,3,5,7,'steel',y=6)
    return A
def drum(k,x0,x1,r,o=(0,0,0)):
    """関節の円盤つき軸（x 向き）"""
    ox,oy,oz=o; w=x1-x0
    k.lathe([(0,r*.55),(w,r*.55)],(x0,oy,oz),LT,'dark',28); c=(x0+x1)/2; q=w*.27
    k.lathe([(-q,r*.90),(-q*.45,r*.90),(-q*.4,r*.80),(q*.4,r*.80),(q*.45,r*.90),(q,r*.90)],(c,oy,oz),LT,'dark',30,1)
    for a in range(10): t=2*PI*a/10; k.box((c,oy+math.cos(t)*r*.84,oz+math.sin(t)*r*.84),(q*.8,9,6),'steel',rot=(math.degrees(t)-90,0,0),bevel=1.2)
    for s,x in ((-1,x0),(1,x1)):
        k.lathe([(-w*.21,r*.96),(-w*.13,r),(-2,r),(0,r*.95),(0,r*.74),(-3.5,r*.71),(-3.5,r*.52),(-1,r*.5),(-1,r*.26),(2.5,r*.24),(2.5,r*.12),(-1,r*.1),(-1,0)],(x,oy,oz),(s,0,0),'steel',40,.8,mats=['dark','steel','steel','steel','dark','dark','dark','steel','dark','steel','dark','dark'])
        for a in range(12): t=2*PI*a/12; k.bolt((x,oy+math.cos(t)*r*.84,oz+math.sin(t)*r*.84),(s,0,0),r*.05)
        for a in range(3): t=2*PI*a/3+.5; k.box((x-s*2.5,oy+math.cos(t)*r*.62,oz+math.sin(t)*r*.62),(3,r*.2,4),'steel',rot=(math.degrees(t),0,0),bevel=.6,seg=1)
def oct_(hx,hy,z,c=.55,dx=0,dy=0,zs=None):
    q=[(-hx*c,-hy),(hx*c,-hy),(hx,-hy*c),(hx,hy*c),(hx*c,hy),(-hx*c,hy),(-hx,hy*c),(-hx,-hy*c)]; return [V((x+dx,y+dy,z+(zs[i] if zs else 0))) for i,(x,y) in enumerate(q)]
def arm(side):
    K.flip=side=='R'; K.bone='UpperArm.'+side; K.T=M.Identity(4); pad(side=='R')
    K.T=frame(P(870,585,419),ry=-15)
    K.lathe([(70,40),(98,42),(99,50),(108,50),(109,44),(118,44),(119,52),(130,52),(131,46),(160,46)],(0,0,0),UP,'dark',28,1.5)
    U=[oct_(44,48,98,.62,dy=-4),oct_(50,58,84,.62,dy=-4),oct_(51,60,58,.62,dy=-4),oct_(49,57,40,.62,dy=-4)]
    K.loft(U,'beige',th=0,bevel=2.4)
    for k in (1,2):
        for i in range(8): dress(U,k,i,step=20,r=2,ins=5)
    face(U,1,0).handle(0,0,24); face(U,1,4).handle(0,0,24); face(U,1,2).latch(0,0,9,14)
    for y in (-1,1): K.box((0,-4+y*46,30),(62,22,44),'beige',bevel=4); K.box((0,-4+y*56,24),(30,6,20),'beige',bevel=2); K.bolt((-20,-4+y*58,30),(0,y,0),3); K.bolt((20,-4+y*58,30),(0,y,0),3)
    K.box((36,-26,66),(34,22,54),'dark',bevel=3,rot=(0,-10,0)); K.box((0,0,42),(56,60,18),'dark',bevel=2)
    drum(K,-46,48,45)
    # 前腕
    K.bone='Forearm.'+side; K.T=frame(P(870,585,419),rx=-20)@frame((0,0,0),ry=-13)
    up=[-6,-6,4,4,-4,-4,2,2]
    A=[oct_(46,60,-36,.60,dx=2,zs=[0,0,16,16,2,2,8,8]),oct_(56,66,-74,.60,dx=2),oct_(57,66,-102,.60,dx=3),oct_(51,60,-120,.60,dx=3),oct_(46,54,-184,.62,dx=4)]
    K.loft(A,'beige',th=10,bevel=2.6,cap=(True,True),inner='black')
    for k in range(4):
        for i in range(8): dress(A,k,i,step=26,r=2.3,ins=6,skip=.3)
    for i in (0,4): f=face(A,1,i); f.slot(0,0,26,9); f=face(A,3,i); f.latch(-14,-14,8,12); f.latch(16,14,7,12); K.seam(quad(A,3,i),outw(A,3,i),0,.45,1,.45); K.seam(quad(A,3,i),outw(A,3,i),.3,.45,.3,1)
    for i in (1,3,5,7,2,6): K.seam(quad(A,3,i),outw(A,3,i),0,.5,1,.5)
    K.hull([V(p) for p in ((44,-26,-46),(56,-26,-46),(44,26,-46),(56,26,-46),(40,-16,4),(48,-16,4),(40,16,4),(48,16,4))],'beige',2.5); K.bolt((52,0,-12),LT,3)
    K.hull([V(p) for p in ((-44,-34,-52),(-56,-34,-52),(-44,30,-52),(-57,30,-52),(-50,-24,-14),(-58,-24,-16),(-50,18,-14),(-58,18,-16))],'beige',2.5)
    K.box((64,-6,-80),(16,48,70),'steel',bevel=4); K.box((72,-6,-72),(5,34,34),'dark',bevel=1.5); K.box((72,-6,-104),(5,26,9),'dark',bevel=1.5)
    for y in (-24,12): K.bolt((72,y,-50),LT,2.6); K.bolt((72,y,-110),LT,2.6)
    K.tube([(66,14,-112),(70,18,-126),(60,18,-134)],3,'dark',8)
    K.lathe([(0,30),(38,30)],(0,0,0),DN,'black',20)
    # 手首と手
    K.bone='Hand.'+side; K.T=frame(P(870,585,419),rx=-20)@frame((0,0,0),ry=-13)@M.Translation((3,0,0))
    K.lathe([(176,33),(188,33),(189,37),(196,37),(197,33),(202,33),(203,36),(209,36),(210,30),(216,28)],(0,0,0),DN,'dark',26,1.2)
    K.T=K.T@frame((0,0,-210),rx=9,ry=8)@M.Scale(1.12,4)
    K.hull([V(p) for p in ((-14,-38,-2),(26,-38,-2),(-14,38,-2),(26,38,-2),(-8,-44,-28),(30,-44,-28),(-8,44,-28),(30,44,-28),(4,-42,-54),(30,-42,-54),(4,42,-54),(30,42,-54))],'dark',3.5)
    K.hull([V(p) for p in ((28,-36,2),(40,-34,2),(28,36,2),(40,34,2),(28,-46,-20),(46,-44,-20),(28,46,-20),(46,44,-20),(26,-40,-70),(40,-38,-72),(26,40,-70),(40,38,-72))],'beige',2.6)
    for y in (-32,32): K.bolt((45,y,-24),LT,2.8); K.bolt((41,y,-62),LT,2.8)
    K.box((44,0,-8),(6,40,9),'black',bevel=1.5); K.box((45,0,-8),(5,30,4),'steel',bevel=1)
    for i in range(4):
        y=-33+i*22; b=-2*abs(i-1.3)
        def seg(a,b_,w,h,m='dark'):
            a,b_=V(a),V(b_); d=b_-a; ang=math.degrees(math.atan2(d.x,-d.z)); K.box((a+b_)/2,(h,w,d.length+4),m,rot=(0,-ang,0),bevel=4,seg=2)
        seg((25,y,-54),(23,y,-80+b),20.5,25); K.cyl((25,y-10.5,-84+b),(25,y+10.5,-84+b),10.5,'steel',16,bevel=1.5)
        seg((19,y,-86+b),(-8,y,-90+b),20,25); K.cyl((-9,y-10,-91+b),(-9,y+10,-91+b),9.5,'steel',16,bevel=1.5)
        seg((-13,y,-84+b),(-17,y,-60+b),19,22)
        K.box((35,y,-78+b),(5,15,13),'steel',bevel=1.6); K.box((6,y,-103+b),(17,14,5),'steel',bevel=1.4)
    # 親指
    K.cyl((-14,-34,-18),(-14,-10,-18),13,'steel',18,bevel=2)
    K.hull([V(p) for p in ((-8,-36,-8),(-8,-14,-8),(-38,-37,-26),(-36,-15,-24),(-14,-36,-28),(-14,-14,-28),(-30,-37,-42),(-28,-15,-40))],'dark',3.5)
    K.cyl((-38,-38,-36),(-38,-14,-36),11,'steel',16,bevel=2)
    K.box((-40,-26,-54),(23,24,30),'dark',rot=(0,-4,0),bevel=4); K.box((-30,-26,-74),(22,23,24),'dark',rot=(0,-38,0),bevel=4)
    K.T=M.Identity(4)
# ================= 脚 =================
def leg(side):
    K.flip=side=='R'; K.T=M.Identity(4); K.bone='Thigh.'+side
    # 股の機械
    K.box(P(692,560,488),(76,90,28),'dark',bevel=3,rot=(0,-6,0)); K.box(P(692,508,488),(60,8,14),'steel',bevel=2); K.box(P(692,508,488),(48,10,6),'black',bevel=1)
    K.box(P(690,560,508),(64,80,22),'steel',bevel=3); K.cyl(P(722,520,505),P(722,600,505),14,'steel',18)
    K.box(P(700,560,560),(80,110,90),'black',bevel=8)
    T=[ring(r) for r in (
      [(664,480,520),(742,480,515),(758,500,522),(764,530,528),(764,600,528),(756,622,522),(740,638,515),(666,638,520),(650,622,528),(646,600,532),(646,530,532),(650,500,528)],
      [(652,448,552),(764,446,546),(784,472,556),(794,518,564),(794,608,564),(784,640,556),(762,656,546),(654,656,552),(634,640,562),(626,608,570),(626,518,570),(634,474,562)],
      [(664,434,600),(772,432,594),(796,462,606),(808,518,614),(808,608,614),(796,646,606),(770,662,594),(666,664,600),(632,648,610),(616,608,618),(616,518,618),(632,466,610)],
      [(676,430,632),(768,429,624),(800,466,656),(807,530,678),(807,596,678),(800,644,656),(768,662,624),(676,664,632),(642,646,672),(634,596,698),(634,530,698),(642,468,672)])]
    K.loft(T,'beige',th=12,bevel=2.6,cap=(True,False))
    for k in range(3):
        for i in range(12): dress(T,k,i,step=26,r=2.4,skip=.3)
    for i in (0,6):
        f=face(T,2,i); f.box((4,4,2),(64,25,7),'orange',bevel=2.5); [f.bolt((4+x,4+y,5.5),UP,1.8) for x in (-27,27) for y in (-8,8)]; f.box((4,-15,0),(56,12,4),'black',bevel=1.5)
        f=face(T,0,i); f.handle(4,-2,40); f.latch(-26,-4,8,16); f.latch(32,-4,8,16); K.seam(quad(T,1,i),outw(T,1,i),0,.3,1,.3); K.seam(quad(T,0,i),outw(T,0,i),.04,.12,.96,.12)
    for i in (2,3,8,9,4,10): f=face(T,1,i); f.latch(0,0,8,15); K.seam(quad(T,2,i),outw(T,2,i),.5,0,.5,1)
    # 腰の外の板
    pth=[(752,474,30,30),(782,488,44,46),(806,536,54,54),(822,592,54,54),(831,622,48,48),(822,660,30,30)]; S=[]
    for i,(x,z,a,b) in enumerate(pth):
        n=pth[min(i+1,5)]; m=pth[max(i-1,0)]; d=V((n[0]-m[0],0,-(n[1]-m[1]))).normalized(); o=V((d.z*-1,0,d.x)); c=P(x,585,z)
        S.append([c+V((0,-a,0)),c+o*11+V((0,-a+9,0)),c+o*11+V((0,b-9,0)),c+V((0,b,0)),c-o*9+V((0,b-3,0)),c-o*9+V((0,-a+3,0))])
    K.loft(S,'beige',th=0,bevel=2,colmats=['beige','beige','beige','beige','dark','beige'])
    for k in range(5):
        dress(S,k,1,step=24,r=2.3,ins=8)
    f=face(S,2,1); f.box((0,0,2),(44,34,6),'dark',bevel=2.5); f.box((0,0,5),(30,20,4),'steel',bevel=1.5)
    S2=[]
    for i,(x,z,a,b) in enumerate(pth[:5]):
        n=pth[min(i+1,5)]; m=pth[max(i-1,0)]; d=V((n[0]-m[0],0,-(n[1]-m[1]))).normalized(); o=V((d.z*-1,0,d.x)); c=P(x,585,z)-o*13
        S2.append([c+V((0,-a+8,0)),c+o*6+V((0,-a+8,0)),c+o*6+V((0,b-8,0)),c+V((0,b-8,0)),c-o*8+V((0,b-16,0)),c-o*8+V((0,-a+16,0))])
    K.loft(S2,'dark',th=0,bevel=2)
    for i in range(1,5):
        for sy in (-1,1): K.box(P(pth[i][0]-26,585+sy*24,pth[i][1]+4),(14,26,20),'steel' if i%2 else 'dark',bevel=2.5,rot=(0,20,0))
    K.cyl(P(770,585,545),P(812,585,545),20,'dark',18)
    # 膝の上の機械
    K.box(P(735,585,676),(70,60,80),'black',bevel=8)
    for i in range(8):
        t=i/7; m=V((22*t,0,0)); K.box(P(724+t*24,585,634+t*100),(48-6*(i%2),112-8*(i%2),12.5),'steel' if i%2 else 'dark',bevel=2.6)
        if i%2==0:
            for sy in (-1,1): K.box(P(724+t*24,585+sy*57,634+t*100),(26,6,7),'steel',bevel=1.4); K.bolt(P(708+t*24,585+sy*57,634+t*100),(0,sy,0),2.4); K.bolt(P(741+t*24,585+sy*57,634+t*100),(0,sy,0),2.4)
    for q in (-1,1):
        for sy in (-1,1):
            K.cyl(P(727+q*36,585+sy*40,628),P(749+q*36,585+sy*34,738),13,'steel',18); K.cyl(P(728+q*53,585+sy*18,632),P(749+q*50,585+sy*18,735),10,'dark',14)
            for z in (648,664,680,696,712): t=(z-628)/110; K.lathe([(-3.5,16.5),(3.5,16.5)],P(727+t*22+q*36,585+sy*(40-t*6),z),(.2,0,-1),'dark',18,1)
            K.tube([P(700+(q+1)*30,585+sy*62,622),P(696+(q+1)*36,585+sy*70,655),P(712+(q+1)*30,585+sy*62,700)],3.4,'rubber',8,6,['orange','dark'],4)
    # 膝とすね
    K.bone='Shin.'+side; K.T=frame(P(740,587,735),ry=-5); drum(K,-84,84,46); K.T=M.Identity(4)
    S=[ring(r) for r in (
      [(704,472,724),(777,470,718),(792,490,722),(812,545,775),(812,618,775),(796,652,726),(778,664,718),(704,664,724),(690,652,732),(672,618,785),(672,545,785),(690,490,732)],
      [(713,464,792),(786,462,783),(816,492,800),(830,545,812),(832,625,812),(822,672,800),(786,696,786),(712,696,792),(682,682,806),(664,630,815),(664,545,815),(680,492,806)],
      [(724,458,870),(796,456,864),(838,492,876),(854,545,884),(856,632,884),(844,690,876),(798,713,866),(722,714,872),(680,700,884),(658,640,890),(658,545,890),(676,494,884)],
      [(736,452,944),(810,450,936),(858,494,950),(876,548,964),(878,640,964),(862,704,950),(812,730,940),(734,730,946),(682,712,958),(656,645,968),(656,548,968),(676,496,958)],
      [(738,454,964),(814,452,955),(862,498,990),(884,552,1012),(886,640,1012),(864,690,1004),(812,722,958),(736,722,966),(686,690,1004),(657,645,1012),(657,552,1012),(684,498,994)])]
    K.loft(S,'beige',th=13,bevel=2.8)
    for k in range(4):
        for i in range(12):
            if k==3 and i in (0,6): continue
            dress(S,k,i,step=30,r=2.4,skip=.35)
    for i in (0,6):
        f=face(S,0,i); f.slot(2,0,34,12); f.latch(-24,18,9,16); f.latch(24,18,9,16); f=face(S,2,i); f.at(M.Translation((4,-32,0))).slot(0,0,50,15)
        K.seam(quad(S,1,i),outw(S,1,i),0,.98,1,.98); K.seam(quad(S,2,i),outw(S,2,i),.0,.42,.62,.42); K.seam(quad(S,2,i),outw(S,2,i),.62,0,.62,1)
    for i in (1,2,5,8,9,10,11):
        K.seam(quad(S,1,i),outw(S,1,i),0,.97,1,.97); K.seam(quad(S,2,i),outw(S,2,i),0,.4,1,.4); K.seam(quad(S,2,i),outw(S,2,i),.5,0,.5,.4); K.seam(quad(S,1,i),outw(S,1,i),.5,0,.5,.97)
        f=face(S,2,i); f.latch(K.rng.uniform(-8,8),-24,7,16); f=face(S,1,i); f.latch(K.rng.uniform(-8,8),22,7,14)
    # ふくらはぎの放熱口（内側の後ろ）
    q=(S[3][7],S[3][8],S[1][8],S[1][7]); o=(-1,1.6,0); g=K.at(K.basis(q,o)); g.box((0,0,1),(46,150,8),'dark',bevel=3); g.at(M.Translation((0,0,5))).grille(34,136,12,3,5,8,'steel')
    # 内側の張り出し
    K.box(P(652,612,812),(22,56,82),'beige',bevel=4); K.box(P(648,612,912),(28,66,120),'beige',bevel=4,taper=(.9,.92))
    for z in (862,905,958): K.bolt(P(633,592,z),(-1,0,0),2.6); K.bolt(P(633,632,z),(-1,0,0),2.6)
    # 外側の箱
    B=[[P(x,y,z) for x,y in ((a,s0+12),(b-10,s0),(b,s0+14),(b,s1-14),(b-10,s1),(a,s1-12))] for a,b,s0,s1,z in ((826,868,592,650,770),(824,882,578,662,784),(836,894,578,668,866),(848,894,594,662,888),(856,884,608,652,900))]
    K.loft(B,'beige',th=0,bevel=2.8)
    for k in (0,1,2):
        for i in range(5): dress(B,k,i,step=26,r=2.2,skip=.3)
    f=face(B,1,2); f.box((0,0,1),(64,72,4),'beige',bevel=2); f.at(M.Translation((0,0,2))).grille(15,62,5,1,4,6,'steel',x=-21); f.at(M.Translation((0,0,2))).grille(15,62,5,1,4,6,'steel',x=21); f.handle(0,18,14); f.seam((V((-9,-30,3)),V((9,-30,3)),V((9,30,3)),V((-9,30,3))),UP,0,.5,1,.5)
    K.hull([P(*p) for p in ((830,606,778),(842,606,778),(830,630,778),(842,630,778),(829,612,736),(836,612,736),(829,624,736),(836,624,736))],'beige',2)
    # 外側の下の板
    D=[[P(x,y,z) for x,y in ((a,s0),(b,s0+6),(b,s1-6),(a,s1))] for a,b,s0,s1,z in ((848,872,602,668,908),(862,890,604,672,960),(870,896,606,672,1012),(872,890,612,668,1018))]
    K.loft(D,'beige',th=0,bevel=2.6); [dress(D,k,1,step=22,r=2.3) for k in (0,1)]; face(D,0,1).handle(0,18,16); face(D,1,1).slot(0,-12,24,9)
    # 足首
    K.bone='Foot.'+side
    K.box(P(782,520,990),(76,60,34),'dark',bevel=4,rot=(-20,0,0)); K.box(P(782,494,994),(60,20,16),'steel',bevel=3,rot=(-20,0,0)); K.box(P(780,586,1010),(130,90,60),'black',bevel=8); K.box(P(782,650,992),(76,46,32),'dark',bevel=4,rot=(18,0,0)); K.box(P(782,672,994),(60,16,15),'steel',bevel=3,rot=(18,0,0))
    for q in (-1,1):
        for sy in (-1,1): K.cyl(P(782+q*56,585+sy*42,950),P(782+q*60,585+sy*52,1030),11,'steel',16); K.lathe([(-5,14),(5,14)],P(782+q*58,585+sy*47,992),UP,'dark',16,1.2); K.lathe([(-5,14),(5,14)],P(782+q*59,585+sy*50,1012),UP,'dark',16,1.2)
    for i in range(4): K.box(P(782,498+i*14,978+i*4),(66,8,24),'steel' if i%2 else 'dark',bevel=2,rot=(-25,0,0))
    K.T=frame(P(780,586,1036)); drum(K,-104,104,27); K.T=M.Identity(4); K.box(P(790,580,1072),(190,130,40),'dark',bevel=5)
    # つま先
    G=[[P(x,y,z) for x,y in ((a,f0),(b,f0),(b+c,f0+22),(b+c,r0),(a-c,r0),(a-c,f0+22))] for a,b,c,f0,r0,z in ((752,850,6,440,500,1013),(738,866,14,412,522,1028),(722,874,18,394,540,1052),(716,876,20,388,546,1080))]
    K.loft(G,'beige',th=0,bevel=2.8)
    for k in range(3):
        for i in (0,1,2,4,5): dress(G,k,i,step=24,r=2.4,skip=.3)
    GB=[[P(x,y,z) for x,y in ((716,384),(876,384),(898,404),(898,548),(694,548),(694,404))] for z in (1078,1094)]; K.loft(GB,'dark',th=0,bevel=2.5)
    f=face(G,0,0); f.handle(0,0,40); f.latch(-34,-2,9,14); f.latch(34,-2,9,14)
    K.box(P(796,410,1064),(56,62,48),'black',bevel=3); K.cyl(P(772,396,1070),P(820,396,1070),17,'steel',22)
    for x in (772,790,802,820): K.lathe([(-3,20),(3,20)],P(x,396,1070),LT,'dark',22,1)
    for x in (764,828): K.box(P(x,398,1062),(11,44,50),'steel',bevel=2.5)
    # かかと（前後 2 つ、内と外）
    for a,b in ((634,700),(872,912)):
        H=[[P(x,y,z) for x,y in ((a+c,s0),(b-c,s0),(b-c,s1),(a+c,s1))] for c,s0,s1,z in ((10,624,672,1020),(3,606,684,1052),(0,600,690,1080))]; K.loft(H,'beige',th=0,bevel=2.6); [dress(H,1,i,step=22,r=2.3) for i in range(4)]
        for i in (1,3): face(H,1,i).slot(0,2,18,12)
    K.box(P(773,645,1087),(280,96,14),'dark',bevel=2.5)
    H=[[P(x,y,z) for x,y in ((a,s0),(b,s0),(b+c,s0+10),(b+c,s1-14),(b,s1),(a,s1),(a-c,s1-14),(a-c,s0+10))] for a,b,c,s0,s1,z in ((740,822,6,650,704,1014),(722,848,14,640,716,1034),(708,866,18,640,726,1056),(702,872,18,640,728,1080))]
    K.loft(H,'beige',th=0,bevel=2.8)
    for k in range(3):
        for i in range(2,7): dress(H,k,i,step=24,r=2.4,skip=.3)
    f=face(H,0,4); f.handle(0,0,34); f.latch(-30,0,8,12); f.latch(30,0,8,12)
    K.box(P(787,716,1068),(44,26,40),'dark',bevel=3); K.cyl(P(770,722,1066),P(804,722,1066),14,'steel',18); [K.box(P(x,722,1062),(8,28,42),'steel',bevel=2) for x in (764,810)]
    K.box(P(787,690,1087),(180,84,14),'dark',bevel=2.5)
for s in 'LR': arm(s); leg(s)
K.flip=False
obs=K.objects(); print('TRIS',sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in obs),{o.name:len(o.data.polygons) for o in obs})

exec(open('uv.py').read())
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('geo.blend'))

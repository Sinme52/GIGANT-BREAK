import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
d=np.load('mesh.npz'); P,E=d['P'],d['E']; n=len(P)
def comps(mask):
    k=mask[E[:,0]]&mask[E[:,1]]; e=E[k]
    c,l=connected_components(coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(n,n)),False); return l
def reach(mask,seed):
    l=comps(mask); i=np.where(mask)[0]; s=i[np.argmin(((P[i]-seed)**2).sum(1))]; return (l==l[s])&mask
x,y,z=P.T
for s in (1,-1):
    X=x*s
    for cut in (.33,.345,.36,.375):
        a=reach(~((X<cut)&(z>.05)),np.array([s*.55,-.1,-.2]))
        print('arm',s,cut,a.sum(),P[a].min(0).round(2),P[a].max(0).round(2))
    for c in (.0,.05,.1):
        l=reach(z<c,np.array([s*.3,0,-.9])); print('leg',s,c,l.sum(),P[l].min(0).round(2),P[l].max(0).round(2))

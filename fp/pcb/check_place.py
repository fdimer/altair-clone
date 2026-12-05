import sys; sys.argv=['x']
from board import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
cys={r: courtyard(r,*PLACE[r]) for r in PLACE}
bad=[(a,b) for i,a in enumerate(cys) for b in list(cys)[i+1:] if cys[a].intersection(cys[b]).area>0.05]
print('overlaps', bad[:30]); print('outside', [r for r in cys if not OUTLINE.contains(cys[r])])
fig,ax=plt.subplots(figsize=(W/10,H/10),dpi=80); ax.set_xlim(0,W); ax.set_ylim(H,0); ax.set_aspect('equal')
x,y=OUTLINE.exterior.xy; ax.plot(x,y,'k'); x,y=OUTLINE.interiors[0].xy; ax.plot(x,y,'k')
for r,c in cys.items():
    x,y=c.exterior.xy; col='r' if r.startswith('U') else 'b' if r.startswith('SW') else 'g'
    ax.fill(x,y,alpha=0.3,color=col); ax.text(c.centroid.x,c.centroid.y,r,fontsize=5,ha='center',va='center')
fig.savefig('place.png',bbox_inches='tight')

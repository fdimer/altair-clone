import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
import board
from board import PLACE, PADS, OUTLINE, courtyard
fig, ax = plt.subplots(figsize=(16, 9), dpi=90)
x, y = OUTLINE.exterior.xy; ax.plot(x, y, 'k-')
for r, (px, py, a) in PLACE.items():
    c = courtyard(r, px, py, a); xs, ys = c.exterior.xy; ax.plot(xs, ys, 'g-', lw=0.6)
    ax.text(c.centroid.x, c.centroid.y, r, fontsize=6, ha='center', va='center')
for p in PADS: ax.plot(p['x'], p['y'], 'r.', ms=1.5)
ax.set_aspect('equal'); ax.invert_yaxis(); fig.savefig('place.png', bbox_inches='tight')

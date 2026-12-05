# Draws a rough preview of the generated sheet (symbol bodies, pins, labels, notes) to check the layout.
import pathlib, sexpdata
from PIL import Image, ImageDraw, ImageFont
p = pathlib.Path(__file__).with_name('altair-backplane.kicad_sch'); tree = sexpdata.loads(p.read_text())
S = 4; W, H = (594, 420) if '(paper "A2")' in p.read_text() else (841, 594)
im = Image.new('RGB', (W * S, H * S), 'white'); d = ImageDraw.Draw(im)
try: fnt = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 5)
except Exception: fnt = ImageFont.load_default()
big = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 8)
def find(n, name): return [x for x in n if isinstance(x, list) and x and str(x[0]) == name]
libs = {s[1]: s for s in find(find(tree, 'lib_symbols')[0], 'symbol')}
for s in find(tree, 'symbol'):
    lib = libs[find(s, 'lib_id')[0][1]]; at = find(s, 'at')[0]; sx, sy = at[1], at[2]
    for sub in find(lib, 'symbol'):
        for r in find(sub, 'rectangle'):
            (_, x1, y1), (_, x2, y2) = find(r, 'start')[0], find(r, 'end')[0]
            d.rectangle([min(sx + x1, sx + x2) * S, min(sy - y1, sy - y2) * S, max(sx + x1, sx + x2) * S, max(sy - y1, sy - y2) * S], outline='#8b0000', width=2)
        for pl in find(sub, 'polyline'):
            pts = [(sx + q[1], sy - q[2]) for q in find(find(pl, 'pts')[0], 'xy')]
            d.line([(x * S, y * S) for x, y in pts], fill='#8b0000', width=2)
        for pn in find(sub, 'pin'):
            pat = find(pn, 'at')[0]; L = find(pn, 'length')[0][1]; ang = pat[3]
            x0, y0 = sx + pat[1], sy - pat[2]; dx, dy = {0: (L, 0), 180: (-L, 0), 90: (0, -L), 270: (0, L)}[ang]
            d.line([x0 * S, y0 * S, (x0 + dx) * S, (y0 + dy) * S], fill='#8b0000', width=2)
    ref = [x for x in find(s, 'property') if x[1] in ('Reference', 'Value')]
    for pr in ref: a = find(pr, 'at')[0]; d.text((a[1] * S, a[2] * S - 8), pr[2], fill='#555', font=fnt)
for l in find(tree, 'label'):
    a = find(l, 'at')[0]; t = l[1].replace('~{', '/').replace('}', ''); x, y, ang = a[1] * S, a[2] * S, a[3]
    w = d.textlength(t, font=fnt)
    if ang == 180: d.text((x - w - 2, y - 6), t, fill='#00008b', font=fnt)
    elif ang == 0: d.text((x + 2, y - 6), t, fill='#00008b', font=fnt)
    elif ang == 90: d.text((x + 1, y - 14), t, fill='#00008b', font=fnt)
    else: d.text((x + 1, y + 2), t, fill='#00008b', font=fnt)
for t in find(tree, 'text'):
    a = find(t, 'at')[0]; sz = find(find(find(t, 'effects')[0], 'font')[0], 'size')[0][1]
    d.text((a[1] * S, a[2] * S - 10), t[1], fill='#006400', font=big if sz > 1.4 else fnt)
im.save('/tmp/shots/backplane.png'); im.crop((0, 0, 1500, 420)).resize((1500, 420)).save('/tmp/shots/backplane-power.png')
im.resize((W * S // 2, H * S // 2)).save('/tmp/shots/backplane-half.png'); print(im.size)

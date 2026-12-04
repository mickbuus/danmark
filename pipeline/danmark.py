#!/usr/bin/env python3
"""Danmarkskortet på forsiden: web/danmark.json med kystlinjer og hver bys præcise omfang.

Kystlinjen er Natural Earth 1:10 mio. (fri brug), hentet som TopoJSON fra pakken world-atlas. Byerne er alle
mapper i web/ med en kort.json; deres omfang er kortets fire hjørner regnet tilbage til længde og bredde.
Køres igen, når der kommer en ny by. Bornholm vises i en boks for sig nederst til højre.
"""
import json, math, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KILDE = 'https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-10m.json'
DANMARK, NABOER = '208', {'752', '276', '578', '616'}     # Sverige, Tyskland, Norge, Polen
LON0, LAT0, K = 10.5, 56.0, 300.0                        # projektion: kortenheder pr. grad bredde
COS0 = math.cos(math.radians(LAT0))
UDSNIT = (7.75, 54.45, 13.15, 57.85)                      # lon/lat, der skal være med på kortet
BORNHOLM_FLYT = (-2.45, -0.5)
UDSNIT_TEKST = {'aalborg': 'hele byen og Nørresundby'}          # vises på forsiden under byens navn                             # Bornholm flyttes (grader) ind i boksen


def proj(lon, lat): return ((lon - LON0) * COS0 * K, -(lat - LAT0) * K)


def topo(d):
    sx, sy = d['transform']['scale']; tx, ty = d['transform']['translate']
    arcs = []
    for a in d['arcs']:
        x = y = 0; pts = []
        for dx, dy in a: x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    def ring(idx):
        ud = []
        for i in idx:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            ud.extend(a[1:] if ud else a)
        return ud
    lande = {}
    for g in d['objects']['countries']['geometries']:
        polys = g['arcs'] if g['type'] == 'MultiPolygon' else [g['arcs']] if g['type'] == 'Polygon' else []
        lande[g.get('id')] = [[ring(r) for r in p] for p in polys]
    return lande


def forenkl(pts, tol):
    """Douglas-Peucker på en lukket ring (i kortenheder)."""
    if len(pts) < 5: return pts
    def dp(a, b):
        (x1, y1), (x2, y2) = pts[a], pts[b]; dx, dy = x2 - x1, y2 - y1; n = math.hypot(dx, dy) or 1e-9
        i, dm = 0, -1
        for j in range(a + 1, b):
            d = abs(dy * (pts[j][0] - x1) - dx * (pts[j][1] - y1)) / n
            if d > dm: i, dm = j, d
        return dp(a, i)[:-1] + dp(i, b) if dm > tol else [pts[a], pts[b]]
    h = len(pts) // 2
    return dp(0, h)[:-1] + dp(h, len(pts) - 1)


def areal(r): return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2


def sti(ringe, tol, mindst):
    dele = []
    for r in ringe:
        p = forenkl([proj(*q) for q in r], tol)
        if len(p) < 3 or areal(p) < mindst: continue
        dele.append('M' + 'L'.join(f'{x:.1f},{y:.1f}' for x, y in p) + 'Z')
    return ''.join(dele)


lande = topo(json.loads(urllib.request.urlopen(KILDE, timeout=60).read()))
dk = [r for p in lande[DANMARK] for r in p]
bornholm = [r for r in dk if sum(q[0] for q in r) / len(r) > 14.4]
fastland = [r for r in dk if r not in bornholm]
i_udsnit = lambda r: any(UDSNIT[0] - 1 < q[0] < UDSNIT[2] + 1 and UDSNIT[1] - 1 < q[1] < UDSNIT[3] + 1 for q in r)
def klip(r, m=4):
    """Sutherland-Hodgman: skær en ring til udsnittet (plus en margen), så fjerne kyster ikke fylder."""
    graenser = [(0, UDSNIT[0] - m, 1), (0, UDSNIT[2] + m, -1), (1, UDSNIT[1] - m, 1), (1, UDSNIT[3] + m, -1)]
    for akse, g, fortegn in graenser:          # akse 0 = længde, 1 = bredde; fortegn: hvilken side er inde
        inde = lambda p: (p[akse] - g) * fortegn >= 0
        ud = []
        for i, b in enumerate(r):
            a = r[i - 1]
            if inde(a) != inde(b):
                t = (g - a[akse]) / (b[akse] - a[akse])
                ud.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if inde(b): ud.append(b)
        r = ud
        if not r: break
    return r


naboer = [k for land in NABOER for p in lande.get(land, []) for r in p if i_udsnit(r) for k in [klip(r)] if len(k) > 2]

x0, y0 = proj(UDSNIT[0], UDSNIT[3]); x1, y1 = proj(UDSNIT[2], UDSNIT[1])
flyttet = [[(lon + BORNHOLM_FLYT[0], lat + BORNHOLM_FLYT[1]) for lon, lat in r] for r in bornholm]
bx = [proj(*q) for r in flyttet for q in r]
boks = [min(p[0] for p in bx) - 10, min(p[1] for p in bx) - 10]
boks += [max(p[0] for p in bx) + 10 - boks[0], max(p[1] for p in bx) + 10 - boks[1]]

byer = []
for kf in sorted((ROOT / 'web').glob('*/kort.json')):
    k = json.loads(kf.read_text())
    (ax, bx_, cx), (ay, by_, cy) = k['px']['x'], k['px']['y']; o = k['px']['origo']
    det = ax * by_ - bx_ * ay
    def lonlat(x, y):
        x, y = x - cx, y - cy
        return o[0] + (by_ * x - bx_ * y) / det, o[1] + (-ay * x + ax * y) / det
    hj = [lonlat(0, 0), lonlat(k['bredde'], 0), lonlat(k['bredde'], k['hoejde']), lonlat(0, k['hoejde'])]
    omrids = [proj(*q) for q in hj]
    bredde_km = k['bredde'] * k['meterPrPixel'] / 1000
    hoejde_km = k['hoejde'] * k['meterPrPixel'] / math.sin(math.radians(k['elevationDeg'])) / 1000
    billede = 'forside.jpg' if (kf.parent / 'forside.jpg').exists() else None
    byer.append({'slug': k['by'], 'navn': k['navn'], 'udsnit': k.get('udsnit') or UDSNIT_TEKST.get(k['by'], 'midtby'),
                 'omrids': [[round(x, 2), round(y, 2)] for x, y in omrids],
                 'midt': [round(sum(p[0] for p in omrids) / 4, 2), round(sum(p[1] for p in omrids) / 4, 2)],
                 'km': [round(bredde_km, 2), round(hoejde_km, 2)], 'billede': f'{k["by"]}/{billede}' if billede else None})

ud = {'kilde': 'Natural Earth (1:10 mio.)', 'viewBox': [round(x0), round(y0), round(x1 - x0), round(y1 - y0)],
      'land': sti(fastland, .35, .4), 'nabo': sti(naboer, 1.6, 25),
      'bornholm': {'boks': [round(v, 1) for v in boks], 'land': sti(flyttet, .35, .4)}, 'byer': byer}
(ROOT / 'web' / 'danmark.json').write_text(json.dumps(ud, ensure_ascii=False, separators=(',', ':')))
print(f'{len(byer)} byer, {len(ud["land"]) // 1024} kB land, {len(ud["nabo"]) // 1024} kB naboer -> web/danmark.json')

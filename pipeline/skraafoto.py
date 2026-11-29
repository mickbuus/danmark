#!/usr/bin/env python3
"""Laver rå skråfliser ud fra Klimadatastyrelsens skråfotos (CC BY 4.0).

Hvert skråfoto har fuld kamerageometri. For hver flise i gitteret findes det foto, der ser flisen mest
centralt, og fotoet omregnes til flisens parallelprojektion (45 grader, set mod nord) under antagelse af
fladt terræn. Brug: python3 pipeline/skraafoto.py [--only col,row] [--force]
Token: DATAFORSYNINGEN_TOKEN i miljøet (eller en proxy der selv sætter headeren "token").
"""
import argparse, json, math, os, sys
from pathlib import Path
import numpy as np, cv2, requests
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
cfg = json.loads((ROOT / 'pipeline/config.json').read_text())
API = 'https://api.dataforsyningen.dk/rest/skraafoto_api/v2'
HEAD = {'token': os.environ.get('DATAFORSYNINGEN_TOKEN', 'proxy-injected')}
out_dir = ROOT / 'out' / cfg['name'] / 'raw'
cache = ROOT / 'out' / 'cache' / 'skraafoto'

ap = argparse.ArgumentParser()
ap.add_argument('--only'); ap.add_argument('--force', action='store_true')
args = ap.parse_args()

to_utm = Transformer.from_crs(4326, 25832, always_xy=True)
to_ll = Transformer.from_crs(25832, 4326, always_xy=True)
E0, N0 = to_utm.transform(cfg['center']['lon'], cfg['center']['lat'])
Z0 = cfg['center'].get('groundDvr90', 0)
W, S = cfg['tileGroundWidthM'], cfg['tileSizePx']
sin_e = math.sin(math.radians(cfg['elevationDeg']))
assert cfg['headingDeg'] == 0 and cfg['skraafoto']['direction'] == 'north', 'kun nordvendt gitter er understøttet'


def tile_ground(col, row, n):
    """Jordkoordinater (E, N) for et n x n net af punkter i flisen (col,row); (0,0) er øverst til venstre."""
    a = (col - cfg['cols'] / 2 + (np.arange(n) + .5) / n) * W           # mod højre = øst
    b = (cfg['rows'] / 2 - row - (np.arange(n) + .5) / n) * W           # opad i billedet = nord
    return np.meshgrid(E0 + a, N0 + b / sin_e)


def project(p, E, N, Z):
    """Jordpunkt -> (kolonne, række) i fotoet via kollinearitetsligningerne."""
    R = np.array(p['pers:rotation_matrix']).reshape(3, 3)
    C = p['pers:perspective_center']
    io = p['pers:interior_orientation']
    f, pix = io['focal_length'], io['pixel_spacing'][0]
    w, h = io['sensor_array_dimensions']
    x0, y0 = io['principal_point_offset']
    d = np.stack([E - C[0], N - C[1], np.full_like(E, Z - C[2], dtype=float)])
    cam = np.tensordot(R, d, axes=1)
    x = x0 - f * cam[0] / cam[2]
    y = y0 - f * cam[1] / cam[2]
    return w / 2 + x / pix - .5, h / 2 - y / pix - .5, (w, h)


def search():
    xs, ys = [], []
    for c, r in [(0, 0), (cfg['cols'] - 1, 0), (0, cfg['rows'] - 1), (cfg['cols'] - 1, cfg['rows'] - 1)]:
        E, N = tile_ground(c, r, 2); lon, lat = to_ll.transform(E, N); xs += list(lon.flat); ys += list(lat.flat)
    body = {'collections': [cfg['skraafoto']['collection']], 'limit': 500,
            'bbox': [min(xs), min(ys), max(xs), max(ys)],
            'filter-lang': 'cql-json', 'filter': {'eq': [{'property': 'direction'}, cfg['skraafoto']['direction']]}}
    items, url = [], f'{API}/search'
    while url:
        r = requests.post(url, json=body, headers=HEAD, timeout=120); r.raise_for_status(); j = r.json()
        items += j['features']
        nxt = [l for l in j.get('links', []) if l['rel'] == 'next']
        url, body = (nxt[0]['href'], nxt[0].get('body') or body) if nxt and j['features'] else (None, body)
    return [i for i in items if i['properties'].get('direction') == cfg['skraafoto']['direction']]


def fetch(item):
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / (item['id'] + '.tif')
    if not f.exists():
        print(f"  henter {item['id']} ...", flush=True)
        with requests.get(item['assets']['data']['href'], stream=True, timeout=600) as r:
            r.raise_for_status()
            tmp = f.with_suffix('.part')
            with open(tmp, 'wb') as o:
                for chunk in r.iter_content(1 << 20): o.write(chunk)
            tmp.rename(f)
    return f


items = search()
print(f"{len(items)} skråfotos ({cfg['skraafoto']['collection']}, {cfg['skraafoto']['direction']}) dækker området")
if not items: sys.exit('ingen skråfotos fundet')

# Vælg for hver flise det foto, hvor flisen ligger nærmest billedets midte og helt inden for billedet.
plan = {}
for row in range(cfg['rows']):
    for col in range(cfg['cols']):
        if args.only and args.only != f'{col},{row}': continue
        if (out_dir / f'{col}_{row}.png').exists() and not args.force: continue
        E, N = tile_ground(col, row, 3)
        best = None
        for it in items:
            c, r, (w, h) = project(it['properties'], E, N, Z0)
            margin = min(c.min(), r.min(), w - c.max(), h - r.max())
            if margin < 50: continue
            dist = math.hypot(c[1, 1] - w / 2, r[1, 1] - h / 2)
            if best is None or dist < best[0]: best = (dist, it)
        if best: plan.setdefault(best[1]['id'], (best[1], []))[1].append((col, row))
        else: print(f'flise {col},{row}: intet foto dækker hele flisen')

out_dir.mkdir(parents=True, exist_ok=True)
used = []
cv2.setNumThreads(4)
os.environ['OPENCV_IO_MAX_IMAGE_PIXELS'] = str(1 << 34)
for iid, (it, tiles) in plan.items():
    img = cv2.imread(str(fetch(it)), cv2.IMREAD_COLOR)
    if img is None: print(f'  kunne ikke læse {iid}'); continue
    used.append({'id': iid, 'datetime': it['properties']['datetime'], 'tiles': [f'{c},{r}' for c, r in tiles]})
    for col, row in tiles:
        n = S * 2  # dobbelt opløsning, derefter nedskalering, for at undgå flimmer
        E, N = tile_ground(col, row, n)
        c, r, _ = project(it['properties'], E, N, Z0)
        tile = cv2.remap(img, c.astype(np.float32), r.astype(np.float32), cv2.INTER_LINEAR)
        tile = cv2.resize(tile, (S, S), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(out_dir / f'{col}_{row}.png'), tile)
        print(f'flise {col},{row}: fra {iid}')
    del img
(ROOT / 'out' / cfg['name'] / 'attribution.json').write_text(json.dumps({
    'text': 'Indeholder data fra Klimadatastyrelsen, Skråfoto', 'license': 'CC BY 4.0', 'photos': used}, indent=2, ensure_ascii=False))

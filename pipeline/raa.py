#!/usr/bin/env python3
"""Trin 1: rå celler ud fra Klimadatastyrelsens skråfotos (CC BY 4.0).

Hvert skråfoto har fuld kamerageometri. For hver celle findes det foto, der ser cellen mest centralt, og
fotoet omregnes til mosaikkens parallelprojektion. Med "terraen" i byens config.json bruges terrænhøjderne
fra terraen.py (kør den først); ellers antages fladt terræn i kote terraenDvr90.
Token: DATAFORSYNINGEN_TOKEN i miljøet (eller en proxy der selv sætter headeren "token").
"""
import json, math, os, sys
os.environ['OPENCV_IO_MAX_IMAGE_PIXELS'] = str(1 << 34)
import numpy as np, cv2, requests
from pyproj import Transformer
from faelles import By, ROOT, argumenter

ap = argumenter(__doc__)
ap.add_argument('--ud', help='mappe til de rå celler i stedet for out/<by>/raa (til afprøvning)')
args = ap.parse_args()
by = By(args.by); cfg = by.cfg
if args.ud: by.raa = ROOT / args.ud
API = 'https://api.dataforsyningen.dk/rest/skraafoto_api/v2'
HEAD = {'token': os.environ.get('DATAFORSYNINGEN_TOKEN', 'proxy-injected')}
lager = ROOT / 'out' / 'lager' / 'skraafoto'
assert cfg['skraafoto']['direction'] == 'north', 'kun nordvendt mosaik er understøttet'

til_utm = Transformer.from_crs(4326, 25832, always_xy=True)
til_ll = Transformer.from_crs(25832, 4326, always_xy=True)
E0, N0 = til_utm.transform(cfg['center']['lon'], cfg['center']['lat'])
Z0 = cfg['center'].get('terraenDvr90', 0)
if cfg.get('terraen'):
    from terraen import Terraen
    TER = Terraen(by)
    print(f"terræn: {json.loads((by.ud / 'terraen.json').read_text())['kilde']}")
else:
    TER = None


def jord(x, y):
    """Mosaik-pixel -> jordkoordinater (E, N) i UTM32/ETRS89."""
    return E0 + (x - by.bredde / 2) * by.m, N0 + (by.hoejde / 2 - y) * by.m / by.sin_e


def celle_jord(k, r, n):
    x0, y0 = by.hjoerne(k, r)
    t = (np.arange(n) + .5) / n * by.celle
    x, y = np.meshgrid(x0 + t, y0 + t)
    if TER is None: return (*jord(x, y), Z0)
    # Kortpixel (x, y) viser jordpunktet (x, y_flad) i terrænhøjden z, hvor y = y_flad - (z - Z0) * cos(e) / m
    yf, z = TER.loes(x, y)
    return (*jord(x, yf), z.astype(np.float64))


def projicer(p, E, N, Z):
    """Jordpunkt -> (kolonne, række) i fotoet via kollinearitetsligningerne."""
    R = np.array(p['pers:rotation_matrix']).reshape(3, 3)
    C = p['pers:perspective_center']
    io = p['pers:interior_orientation']
    f, pix = io['focal_length'], io['pixel_spacing'][0]
    w, h = io['sensor_array_dimensions']
    x0, y0 = io['principal_point_offset']
    d = np.stack([E - C[0], N - C[1], np.broadcast_to(np.asarray(Z, float) - C[2], np.shape(E))])
    cam = np.tensordot(R, d, axes=1)
    return w / 2 + (x0 - f * cam[0] / cam[2]) / pix - .5, h / 2 - (y0 - f * cam[1] / cam[2]) / pix - .5, (w, h)


def soeg():
    E, N = jord(np.array([0, by.bredde, 0, by.bredde]), np.array([0, 0, by.hoejde, by.hoejde]))
    lon, lat = til_ll.transform(E, N)
    body = {'collections': [cfg['skraafoto']['collection']], 'limit': 500,
            'bbox': [lon.min(), lat.min(), lon.max(), lat.max()],
            'filter-lang': 'cql-json', 'filter': {'eq': [{'property': 'direction'}, cfg['skraafoto']['direction']]}}
    fotos, url = [], f'{API}/search'
    while url:
        r = requests.post(url, json=body, headers=HEAD, timeout=120); r.raise_for_status(); j = r.json()
        fotos += j['features']
        nxt = [l for l in j.get('links', []) if l['rel'] == 'next']
        url, body = (nxt[0]['href'], nxt[0].get('body') or body) if nxt and j['features'] else (None, body)
    return [i for i in fotos if i['properties'].get('direction') == cfg['skraafoto']['direction']]


def hent(foto):
    lager.mkdir(parents=True, exist_ok=True)
    f = lager / (foto['id'] + '.tif')
    if not f.exists():
        print(f"  henter {foto['id']} ...", flush=True)
        with requests.get(foto['assets']['data']['href'], stream=True, timeout=600) as r:
            r.raise_for_status()
            tmp = f.with_suffix('.part')
            with open(tmp, 'wb') as o:
                for bid in r.iter_content(1 << 20): o.write(bid)
            tmp.rename(f)
    return f


fotos = soeg()
print(f"{len(fotos)} skråfotos ({cfg['skraafoto']['collection']}, {cfg['skraafoto']['direction']}) dækker området")
if not fotos: sys.exit('ingen skråfotos fundet')

plan = {}
for k, r in by.celler():
    if args.kun and f'{k},{r}' not in args.kun.split(): continue
    if by.fil(by.raa, k, r).exists() and not args.forfra: continue
    E, N, Z = celle_jord(k, r, 3)
    bedst = None
    for foto in fotos:
        c, rr, (w, h) = projicer(foto['properties'], E, N, Z)
        if min(c.min(), rr.min(), w - c.max(), h - rr.max()) < 50: continue
        afstand = math.hypot(c[1, 1] - w / 2, rr[1, 1] - h / 2)
        if bedst is None or afstand < bedst[0]: bedst = (afstand, foto)
    if bedst: plan.setdefault(bedst[1]['id'], (bedst[1], []))[1].append((k, r))
    else: print(f'celle {k},{r}: intet foto dækker hele cellen')

by.raa.mkdir(parents=True, exist_ok=True)
kilder = by.raa / 'kilder.json' if args.ud else by.ud / 'kilder.json'
brugt = json.loads(kilder.read_text())['fotos'] if kilder.exists() else {}
for fid, (foto, celler) in plan.items():
    img = cv2.imread(str(hent(foto)), cv2.IMREAD_COLOR)
    if img is None: print(f'  kunne ikke læse {fid}'); continue
    for k, r in celler:
        E, N, Z = celle_jord(k, r, by.celle * 2)  # dobbelt opløsning og nedskalering, for at undgå flimmer
        c, rr, _ = projicer(foto['properties'], E, N, Z)
        ud = cv2.remap(img, c.astype(np.float32), rr.astype(np.float32), cv2.INTER_LINEAR)
        cv2.imwrite(str(by.fil(by.raa, k, r)), cv2.resize(ud, (by.celle, by.celle), interpolation=cv2.INTER_AREA))
        brugt[f'{k},{r}'] = {'foto': fid, 'tidspunkt': foto['properties']['datetime']}
        print(f'celle {k},{r}: fra {fid}')
    del img
kilder.write_text(json.dumps({'tekst': 'Indeholder data fra Klimadatastyrelsen, Skråfoto', 'licens': 'CC BY 4.0',
                              'fotos': brugt}, indent=2, ensure_ascii=False))

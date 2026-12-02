#!/usr/bin/env python3
"""Vejnet til den simulerede biltrafik: henter bilvejene fra OpenStreetMap og gemmer dem som en graf i kortets
pixelkoordinater i web/<by>/veje.json. Siden lader biler køre rundt på den; det er en simulation, ikke data
om rigtige biler.

Køres efter fliser.py (bruger kort.json) og igen, hvis kortets udsnit ændres. Kræver netadgang til Overpass.
Grafen: knuder er kryds og vejender, kanter er vejstykker imellem dem med punkterne langs vejen.
"""
import argparse, json, math, time, urllib.parse, urllib.request
from collections import Counter
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'live'))
from kort import Kort

ROOT = Path(__file__).resolve().parent.parent
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter',
            'https://overpass.kumi.systems/api/interpreter']
# Vejtype -> (hvor gerne bilerne vælger vejen, fart i km/t uden skiltning)
KLASSE = {'motorway': (8, 110), 'trunk': (7, 80), 'primary': (6, 50), 'secondary': (5, 50), 'tertiary': (3, 50),
          'motorway_link': (3, 60), 'trunk_link': (3, 50), 'primary_link': (3, 40), 'secondary_link': (3, 40),
          'tertiary_link': (2, 40), 'unclassified': (1.5, 50), 'residential': (1, 40), 'living_street': (.15, 15)}
FORBUDT = {'no', 'private', 'delivery', 'agricultural', 'forestry', 'emergency', 'psv', 'bus'}

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--by', default='aalborg')
ap.add_argument('--osm', help='brug en allerede hentet Overpass-fil (JSON med "out geom") i stedet for at hente')
ap.add_argument('--margen', type=float, default=400, help='kortpixels uden for kortet, der også tages med')
args = ap.parse_args()

mappe = ROOT / 'web' / args.by
k = json.loads((mappe / 'kort.json').read_text())
o, kx, ky, m = k['px']['origo'], k['px']['x'], k['px']['y'], k['meterPrPixel']
sin_e = math.sin(math.radians(k['elevationDeg']))


px = Kort(mappe / 'kort.json').px      # præcis omregning via UTM (samme kode som live-tjenesten)


def meter(p, q):
    """Afstand på jorden mellem to kortpunkter (kortet er forkortet mod nord med sin(elevation))."""
    return math.hypot((q[0] - p[0]) * m, (q[1] - p[1]) * m / sin_e)


def hent():
    if args.osm: return json.loads(Path(args.osm).read_text())
    v, s, oe, n = k['bbox']; dlon, dlat = (oe - v) * .1, (n - s) * .1
    q = (f'[out:json][timeout:90];way["highway"~"^({"|".join(KLASSE)})$"]'
         f'({s - dlat},{v - dlon},{n + dlat},{oe + dlon});out geom;')
    for forsoeg in range(6):
        for url in OVERPASS:
            try:
                req = urllib.request.Request(url, urllib.parse.urlencode({'data': q}).encode(), {'User-Agent': 'levendekort-vejnet/1.0'})
                return json.loads(urllib.request.urlopen(req, timeout=120).read())
            except Exception as fejl:
                print(f'{url}: {fejl}')
        time.sleep(15 * 2 ** forsoeg)
    raise SystemExit('Overpass svarer ikke; prøv igen senere eller brug --osm')


def tilladt(t):
    for noegle in ('motorcar', 'motor_vehicle', 'vehicle', 'access'):   # mest specifikke først
        if noegle in t:
            return t[noegle] not in FORBUDT
    return t.get('area') != 'yes'


def fart(t, standard):
    try: return float(t.get('maxspeed', '').split()[0])
    except (ValueError, IndexError): return standard


veje = [w for w in hent()['elements'] if w['type'] == 'way' and tilladt(w['tags']) and w['tags'].get('highway') in KLASSE]
brug = Counter(n for w in veje for n in w['nodes'])
for w in veje: brug[w['nodes'][0]] += 1; brug[w['nodes'][-1]] += 1   # vejender er altid knuder

inde = lambda p: -args.margen <= p[0] <= k['bredde'] + args.margen and -args.margen <= p[1] <= k['hoejde'] + args.margen
knuder, nr, kanter = [], {}, []


def knude(osm_id, p):
    if osm_id not in nr: nr[osm_id] = len(knuder); knuder.append([round(p[0], 1), round(p[1], 1)])
    return nr[osm_id]


for w in veje:
    t = w['tags']; vaegt, standard = KLASSE[t['highway']]
    if t.get('motor_vehicle') == 'destination' or t.get('access') == 'destination': vaegt *= .15
    ret = t.get('oneway', 'no')
    envejs = 1 if ret in ('yes', '1', 'true') or t.get('junction') in ('roundabout', 'circular') else -1 if ret == '-1' else 0
    punkter = [px(g['lon'], g['lat']) for g in w['geometry']]
    start = 0
    for i in range(1, len(punkter)):
        if brug[w['nodes'][i]] < 2 and i < len(punkter) - 1: continue
        stykke = punkter[start:i + 1]
        if any(inde(p) for p in stykke):
            a, b = knude(w['nodes'][start], stykke[0]), knude(w['nodes'][i], stykke[-1])
            if envejs == -1: a, b, stykke = b, a, stykke[::-1]
            laengde = sum(meter(stykke[j], stykke[j + 1]) for j in range(len(stykke) - 1))
            if a != b and laengde > .5:
                kanter.append({'a': a, 'b': b, 'pkt': [[round(x, 1), round(y, 1)] for x, y in stykke[1:-1]],
                               'm': round(laengde, 1), 'fart': fart(t, standard), 'vaegt': vaegt,
                               'envejs': bool(envejs), 'spor': int(t.get('lanes', 0) or 0) if t.get('lanes', '').isdigit() else 0,
                               'navn': t.get('name', '')})
        start = i

ud = {'kilde': '© OpenStreetMap-bidragydere, ODbL', 'hentet': time.strftime('%Y-%m-%d'), 'noder': knuder, 'kanter': kanter}
(mappe / 'veje.json').write_text(json.dumps(ud, ensure_ascii=False, separators=(',', ':')))
km = sum(e['m'] for e in kanter) / 1000
print(f'{len(veje)} veje -> {len(knuder)} knuder, {len(kanter)} vejstykker, {km:.1f} km. Gemt i {mappe / "veje.json"}')

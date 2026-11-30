#!/usr/bin/env python3
"""Maske over det, husene dækker på kortet: web/<by>/skjul.png, og over tagene alene: web/<by>/tage.png.

Kortet er set skråt fra syd, så et hus skjuler jorden lige nord for sig (ved 45° lige så langt, som huset er højt).
Gader mellem høje husrækker kan derfor slet ikke ses på kortet. Busser, tog og biler skal heller ikke ses dér:
siden tegner dem først og visker derefter det ud, der ligger under masken.

Masken er i kortets pixelkoordinater (halv opløsning) og er uigennemsigtig, hvor et hus står foran jorden: husets
grundrids løftet fra 2 m op til husets højde, som det ses i billedet. De nederste 2 m er udeladt, så en bus foran
en facade ikke bliver skåret over. Husenes grundrids og højder kommer fra OpenStreetMap; mangler højden, gættes
den ud fra bygningstypen.
"""
import argparse, json, math, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter',
            'https://overpass.kumi.systems/api/interpreter']
ETAGER = {'apartments': 4, 'residential': 4, 'yes': 3, 'commercial': 4, 'office': 4, 'retail': 3, 'hotel': 5, 'school': 3,
          'university': 4, 'public': 3, 'church': 6, 'cathedral': 8, 'civic': 3, 'hospital': 4, 'industrial': 2,
          'warehouse': 2, 'house': 2, 'terrace': 2, 'detached': 2, 'semidetached_house': 2, 'garage': 1, 'garages': 1,
          'shed': 1, 'kiosk': 1, 'service': 1, 'parking': 3}
SPRING = {'roof', 'carport', 'construction', 'ruins', 'bunker', 'no'}   # tage uden vægge o.l.: skjuler ikke jorden
NEDERST = 2.0         # meter: lavere end dette viskes intet ud (se ovenfor)
SKALA = .5            # maskens opløsning i forhold til kortet

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--by', default='aalborg')
ap.add_argument('--osm', help='brug en allerede hentet Overpass-fil (JSON med "out geom") i stedet for at hente')
args = ap.parse_args()

mappe = ROOT / 'web' / args.by
k = json.loads((mappe / 'kort.json').read_text())
o, kx, ky, m = k['px']['origo'], k['px']['x'], k['px']['y'], k['meterPrPixel']
loeft = math.cos(math.radians(k['elevationDeg'])) / m        # kortpixels opad pr. meter højde


def px(lon, lat):
    a, b = lon - o[0], lat - o[1]
    return kx[0] * a + kx[1] * b + kx[2], ky[0] * a + ky[1] * b + ky[2]


def hent():
    if args.osm: return json.loads(Path(args.osm).read_text())
    v, s, oe, n = k['bbox']; dlon, dlat = (oe - v) * .05, (n - s) * .1
    b = f'({s - dlat},{v - dlon},{n + dlat},{oe + dlon})'
    q = f'[out:json][timeout:120];(way["building"]{b};relation["building"]{b};);out geom;'
    for forsoeg in range(6):
        for url in OVERPASS:
            try:
                req = urllib.request.Request(url, urllib.parse.urlencode({'data': q}).encode(), {'User-Agent': 'levendekort-vejnet/1.0'})
                return json.loads(urllib.request.urlopen(req, timeout=180).read())
            except Exception as fejl:
                print(f'{url}: {fejl}')
        time.sleep(15 * 2 ** forsoeg)
    raise SystemExit('Overpass svarer ikke; prøv igen senere eller brug --osm')


def tal(v):
    try: return float(str(v).replace(',', '.').split()[0])
    except (ValueError, IndexError): return None


def hoejde(t):
    """(tagfod, top) i meter. Tagfoden er hvor facaden slutter og taget begynder."""
    if t.get('building') in SPRING or t.get('layer', '0').startswith('-') or t.get('location') == 'underground': return 0, 0
    fladt = t.get('roof:shape') == 'flat'
    h = tal(t.get('height'))
    if h: return (h - .5, h) if fladt else (h * .75, h)
    et = tal(t.get('building:levels')) or ETAGER.get(t.get('building'), 3)
    fod = et * 3.1
    return fod, fod + (.5 if fladt else (tal(t.get('roof:levels')) or 1) * 2.5)      # tagetagen og en saddeltag-top


def ringe(e):
    if e['type'] == 'way': return [e['geometry']]
    return [mb['geometry'] for mb in e.get('members', []) if mb.get('role') == 'outer' and mb.get('geometry')]


W, H = math.ceil(k['bredde'] * SKALA), math.ceil(k['hoejde'] * SKALA)
maske = Image.new('L', (W, H), 0)
tegn = ImageDraw.Draw(maske)
tag = Image.new('L', (W, H), 0)            # kun tagene: fra tagfoden til toppen (til sne, og så vinduer kun søges på facader)
tegnTag = ImageDraw.Draw(tag)
antal = 0
for e in hent()['elements']:
    fod, h = hoejde(e.get('tags', {}))
    if h <= NEDERST: continue
    for ring in ringe(e):
        pkt = [px(g['lon'], g['lat']) for g in ring]
        if len(pkt) < 3: continue
        if max(p[0] for p in pkt) < 0 or min(p[0] for p in pkt) > k['bredde'] or max(p[1] for p in pkt) < 0 or min(p[1] for p in pkt) > k['hoejde'] + h * loeft: continue
        lav, hoej = NEDERST * loeft, h * loeft
        flyt = lambda d: [((x) * SKALA, (y - d) * SKALA) for x, y in pkt]
        # Huset fejet opad fra 2 m til toppen: grundridset i begge højder og hver væg imellem dem.
        tegn.polygon(flyt(lav), fill=255); tegn.polygon(flyt(hoej), fill=255)
        a, b = flyt(lav), flyt(hoej)
        for i in range(len(pkt) - 1): tegn.polygon([a[i], a[i + 1], b[i + 1], b[i]], fill=255)
        c = flyt(max(fod, NEDERST) * loeft)
        tegnTag.polygon(b, fill=255)
        for i in range(len(pkt) - 1): tegnTag.polygon([c[i], c[i + 1], b[i + 1], b[i]], fill=255)
        antal += 1

ud = Image.new('LA', (W, H), 0); ud.putalpha(maske)
ud.save(mappe / 'skjul.png', optimize=True)
ud = Image.new('LA', (W, H), 0); ud.putalpha(tag)
ud.save(mappe / 'tage.png', optimize=True)
print(f'{antal} huse -> {mappe / "skjul.png"} ({W} x {H}, {(mappe / "skjul.png").stat().st_size // 1024} kB)')

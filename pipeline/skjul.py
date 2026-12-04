#!/usr/bin/env python3
"""Maske over det, husene dækker på kortet: web/<by>/skjul.png.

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
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'live'))
from kort import Kort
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
SKALA = .5            # maskens opløsning i forhold til kortet (små kort)
STOR = 64e6           # kort med en maske over så mange pixels gemmes i fliser (browsere kan ikke åbne ét kæmpebillede)
SKALA_STOR = .25      # ... i kvart opløsning (0,43 m pr. pixel i Aalborg)
FLISE = 2048          # maskepixels pr. flise
LILLE = 2048          # oversigtsmasken (til at afgøre, om et køretøj kan klikkes på) er højst så stor

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--by', default='aalborg')
ap.add_argument('--osm', help='brug en allerede hentet Overpass-fil (JSON med "out geom") i stedet for at hente')
args = ap.parse_args()

mappe = ROOT / 'web' / args.by
k = json.loads((mappe / 'kort.json').read_text())
o, kx, ky, m = k['px']['origo'], k['px']['x'], k['px']['y'], k['meterPrPixel']
loeft = math.cos(math.radians(k['elevationDeg'])) / m        # kortpixels opad pr. meter højde


px = Kort(mappe / 'kort.json').px      # præcis omregning via UTM (samme kode som live-tjenesten)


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


if k['bredde'] * k['hoejde'] * SKALA ** 2 > STOR: SKALA = SKALA_STOR
W, H = math.ceil(k['bredde'] * SKALA), math.ceil(k['hoejde'] * SKALA)
maske = Image.new('L', (W, H), 0)
tegn = ImageDraw.Draw(maske)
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
        antal += 1

import shutil
def gem(billede, fil):
    ud = Image.new('LA', billede.size, 0); ud.putalpha(billede); ud.save(fil, optimize=True)


for gammel in (mappe / 'skjul.png', mappe / 'skjul.json'): gammel.unlink(missing_ok=True)
shutil.rmtree(mappe / 'skjul', ignore_errors=True)
if W * H <= STOR:
    gem(maske, mappe / 'skjul.png')
    print(f'{antal} huse -> {mappe / "skjul.png"} ({W} x {H}, {(mappe / "skjul.png").stat().st_size // 1024} kB)')
else:
    # Fliser på FLISE x FLISE maskepixels (skjul/<kolonne>_<række>.png); fliser uden huse gemmes ikke.
    # skjul.json fortæller siden, hvilke der findes, og peger på en lille oversigtsmaske.
    (mappe / 'skjul').mkdir()
    har, stoerrelse = [], 0
    for j in range(math.ceil(H / FLISE)):
        for i in range(math.ceil(W / FLISE)):
            stk = maske.crop((i * FLISE, j * FLISE, min((i + 1) * FLISE, W), min((j + 1) * FLISE, H)))
            if stk.getbbox() is None: continue
            f = mappe / 'skjul' / f'{i}_{j}.png'; gem(stk, f); har.append(f'{i}_{j}'); stoerrelse += f.stat().st_size
    f_lille = LILLE / max(W, H)
    gem(maske.resize((max(1, round(W * f_lille)), max(1, round(H * f_lille))), Image.BOX), mappe / 'skjul-lille.png')
    (mappe / 'skjul.json').write_text(json.dumps({'skala': SKALA, 'flise': FLISE, 'bredde': W, 'hoejde': H, 'fliser': har,
                                                  'lille': 'skjul-lille.png', 'lilleSkala': SKALA * f_lille}))
    print(f'{antal} huse -> {mappe / "skjul"}/ ({W} x {H}, {len(har)} fliser, {stoerrelse // 1024} kB) og skjul.json')

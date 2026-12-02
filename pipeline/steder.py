#!/usr/bin/env python3
"""Seværdigheder på kortet: web/<by>/steder.json.

Steder fra OpenStreetMap (kirker, museer, slotte, mindesmærker, kendte gader og kunstværker med en
Wikipedia-artikel). Har stedet en artikel på dansk Wikipedia, hentes indledningen og et billede med fotograf og
licens fra Wikimedia Commons. Skiltet sættes på bygningens tag (stedets højde), så det ikke gemmer sig bag husene.
Køres igen, når kortets udsnit ændres, eller for at få nye tekster med.
"""
import argparse, html, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'live'))
from kort import Kort

ROOT = Path(__file__).resolve().parent.parent
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter']
UA = {'User-Agent': 'levendekort-steder/1.0 (https://levendekort.dk)'}
# OSM-mærke -> (type på dansk, højde i meter, hvor skiltet sidder, hvis OSM ikke siger andet)
TYPER = [('amenity', 'place_of_worship', 'Kirke', 22), ('building', 'cathedral', 'Kirke', 30), ('building', 'church', 'Kirke', 22),
         ('historic', 'castle', 'Slot', 12), ('tourism', 'museum', 'Museum', 12), ('historic', 'monument', 'Monument', 4),
         ('historic', 'memorial', 'Mindesmærke', 3), ('historic', 'ruins', 'Ruin', 2), ('historic', 'building', 'Historisk bygning', 12),
         ('tourism', 'viewpoint', 'Udsigt', 20), ('tourism', 'attraction', 'Seværdighed', 4), ('historic', 'milestone', 'Mindesten', 1),
         ('tourism', 'artwork', 'Kunstværk', 3), ('man_made', 'bridge', 'Bro', 8), ('leisure', 'park', 'Park', 2),
         ('historic', 'yes', 'Historisk sted', 6)]
KUN_MED_ARTIKEL = {'Kunstværk', 'Historisk sted', 'Mindesten', 'Bro', 'Park'}   # ellers drukner kortet i navnløse skulpturer
HOEJE = {'Budolfi Kirke': 45, 'Vor Frue Kirke': 35}             # tårne, der stikker op over taghøjden
ALTID = {"Kong Christian IX's Rytterstatue"}                    # med, selvom der ikke er en artikel

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--by', default='aalborg')
ap.add_argument('--osm', help='brug en allerede hentet Overpass-fil (JSON med "out center tags")')
args = ap.parse_args()
mappe = ROOT / 'web' / args.by
k = json.loads((mappe / 'kort.json').read_text())
o, kx, ky = k['px']['origo'], k['px']['x'], k['px']['y']
loeft = math.cos(math.radians(k['elevationDeg'])) / k['meterPrPixel']


KORT = Kort(mappe / 'kort.json'); px = KORT.px      # præcis omregning via UTM og terræn (samme kode som live-tjenesten)


def hent_json(url, data=None, forsoeg=4):
    for i in range(forsoeg):
        try:
            req = urllib.request.Request(url, urllib.parse.urlencode(data).encode() if data else None, UA)
            return json.loads(urllib.request.urlopen(req, timeout=90).read())
        except Exception as fejl:
            print(f'  {url[:70]}: {fejl}'); time.sleep(15 * 2 ** i)
    return None


def osm():
    if args.osm: return json.loads(Path(args.osm).read_text())
    v, s, oe, n = k['bbox']; b = f'({s},{v},{n},{oe})'
    q = (f'[out:json][timeout:90];(nwr["tourism"~"^(attraction|museum|viewpoint|artwork)$"]{b};nwr["historic"]{b};'
         f'nwr["amenity"="place_of_worship"]{b};nwr["building"~"^(church|cathedral|chapel)$"]{b};'
         f'nwr["man_made"="bridge"]["wikidata"]{b};nwr["leisure"="park"]["wikidata"]{b};);out center tags;')
    for url in OVERPASS:
        d = hent_json(url, {'data': q})
        if d: return d
    raise SystemExit('Overpass svarer ikke; prøv igen senere eller brug --osm')


def type_for(t):
    for noegle, vaerdi, navn, h in TYPER:
        if t.get(noegle) == vaerdi or (vaerdi == 'yes' and noegle in t): return navn, h
    return None, 0


def ren(tekst): return html.unescape(re.sub(r'<[^>]+>', '', tekst or '')).strip()


steder, set_navne = [], set()
for e in osm()['elements']:
    t = e.get('tags', {}); navn = t.get('name')
    pos = e.get('center') or ({'lon': e['lon'], 'lat': e['lat']} if 'lon' in e else None)
    if not navn or not pos or navn in set_navne: continue
    typ, h = type_for(t)
    if not typ or t.get('tourism') == 'gallery': continue
    artikel = t['wikipedia'][3:] if t.get('wikipedia', '').startswith('da:') else None
    if 'Rådhus' in navn or t.get('amenity') == 'townhall': typ, h = 'Rådhus', 14
    if typ in KUN_MED_ARTIKEL and not (artikel or t.get('wikidata')) and navn not in ALTID: continue
    try: h = float(t.get('height', '').split()[0])
    except (ValueError, IndexError):
        if t.get('building:levels', '').isdigit(): h = int(t['building:levels']) * 3.1 + 2
    h = HOEJE.get(navn, h)
    x, y = px(pos['lon'], pos['lat']); yf = KORT.px_flad(pos['lon'], pos['lat'])[1]   # yf: uden terræn (til stempelkortets afstand)
    if not (0 <= x <= k['bredde'] and 0 <= y <= k['hoejde']): continue
    set_navne.add(navn)
    steder.append({'id': f'{e["type"][0]}{e["id"]}', 'navn': navn, 'type': typ, 'x': round(x), 'y': round(y), 'yf': round(yf),
                   'op': round(h * loeft), '_artikel': artikel, '_wikidata': t.get('wikidata')})

# Artikler på dansk Wikipedia: via OSM's wikipedia-mærke, ellers via Wikidata.
mangler = [s['_wikidata'] for s in steder if not s['_artikel'] and s['_wikidata']]
for i in range(0, len(mangler), 40):
    d = hent_json('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(
        {'action': 'wbgetentities', 'ids': '|'.join(mangler[i:i + 40]), 'props': 'sitelinks', 'sitefilter': 'dawiki', 'format': 'json'}))
    for s in steder:
        titel = ((d or {}).get('entities', {}).get(s['_wikidata'] or '', {}).get('sitelinks', {}).get('dawiki') or {}).get('title')
        if titel and not s['_artikel']: s['_artikel'] = titel

for s in steder:
    a = s.pop('_artikel'); s.pop('_wikidata')
    if not a: continue
    d = hent_json('https://da.wikipedia.org/api/rest_v1/page/summary/' + urllib.parse.quote(a.replace(' ', '_')))
    if not d or d.get('type') == 'disambiguation': continue
    tekst = d.get('extract', '')
    if len(tekst) > 420: tekst = tekst[:tekst.rfind('. ', 0, 420) + 1] or tekst[:420] + ' …'
    s['tekst'] = tekst
    s['wiki'] = d.get('content_urls', {}).get('desktop', {}).get('page')
    billede = (d.get('thumbnail') or {}).get('source')
    if billede:
        fil = urllib.parse.unquote(billede.split('/thumb/')[-1].split('/')[2]) if '/thumb/' in billede else None
        info = fil and hent_json('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(
            {'action': 'query', 'titles': f'File:{fil}', 'prop': 'imageinfo', 'iiprop': 'extmetadata', 'format': 'json'}))
        meta = {}
        for side in ((info or {}).get('query', {}).get('pages', {}) or {}).values():
            meta = (side.get('imageinfo') or [{}])[0].get('extmetadata', {})
        licens = ren(meta.get('LicenseShortName', {}).get('value'))
        if licens:   # kun billeder, hvor fotograf og licens kan angives
            s['billede'] = billede.split('?')[0]
            s['foto'] = f'Foto: {ren(meta.get("Artist", {}).get("value"))[:80] or "ukendt"}, {licens}'
            s['fotoside'] = f'https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(fil)}'
    time.sleep(1.5)

steder.sort(key=lambda s: (s['type'] != 'Kirke', s['navn']))
ud = {'kilde': 'OpenStreetMap (ODbL); tekster fra dansk Wikipedia (CC BY-SA 4.0)', 'hentet': time.strftime('%Y-%m-%d'), 'steder': steder}
(mappe / 'steder.json').write_text(json.dumps(ud, ensure_ascii=False, indent=0))
print(f'{len(steder)} steder, {sum("tekst" in s for s in steder)} med Wikipedia-tekst, {sum("billede" in s for s in steder)} med billede')
for s in steder: print(f'  {s["type"]:16} {s["navn"]}' + ('  [wiki]' if 'tekst' in s else ''))

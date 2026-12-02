#!/usr/bin/env python3
"""Trin 2: find åbent vand i den rå mosaik og gem en maske (hvid = vand).

Vandet tegnes aldrig af billedmodellen, men fyldes med en fast vandflade (mosaik.py). Masken laves sådan:

1. Fotoet: vand er store, sammenhængende, mørke flader næsten uden struktur. Små flader (mørke tage, skygger på
   land) sorteres fra på størrelsen. Det fanger det meste, men ikke vand i et lysere foto (yderste stribe af
   Nørresundby), skygger af huse på vandet (for mørke) eller småstykker, der ikke hænger sammen med resten.
2. OpenStreetMap (standard, slås fra med --uden-osm): kystlinjen tegnes som grænser, og de områder mellem
   grænserne, som fotoet (trin 1) siger er vand, bliver vand helt ud til kysten. Søer og bassiner kommer med som
   polygoner. Fra fotoet trækkes kun det fra, der står i vandet og er tydeligt lysere eller uroligt (broer, både,
   moler); mørke skygger tæller som vand.

OSM-data gemmes i out/<by>/osm-vand.json, så en ny kørsel ikke behøver nettet (--hent igen for at hente på ny).
Kræver netadgang til Overpass første gang. Kortdata © OpenStreetMaps bidragydere (ODbL).
"""
import json, math, time, urllib.parse, urllib.request
import numpy as np, cv2
from pyproj import Transformer
from faelles import By, argumenter

ap = argumenter(__doc__)
ap.add_argument('--min-andel', type=float, default=.02)
ap.add_argument('--uden-osm', action='store_true', help='kun fotoet, som før')
ap.add_argument('--hent', action='store_true', help='hent OSM-data igen, selv om de ligger i out/<by>/')
args = ap.parse_args(); by = By(args.by)
OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter',
            'https://overpass.kumi.systems/api/interpreter']

# Den rå mosaik bygges direkte i kvart opløsning (hele Aalborg ville fylde 22 GB i fuld opløsning). Cellernes
# placering og størrelse går op i 4, så det giver præcis det samme som at nedskalere den fulde mosaik.
SMAA = 400e6                      # kort op til så mange pixels får også raa.jpg og vand.png i fuld opløsning
S = .25
lille = np.zeros((by.hoejde // 4, by.bredde // 4, 3), np.uint8)
mos = np.zeros((by.hoejde, by.bredde, 3), np.uint8) if by.bredde * by.hoejde <= SMAA else None
for k, r in by.celler():
    x, y = by.hjoerne(k, r); celle = cv2.imread(str(by.fil(by.raa, k, r)))
    if celle is None: continue
    lille[y // 4:(y + by.celle) // 4, x // 4:(x + by.celle) // 4] = cv2.resize(celle, (by.celle // 4, by.celle // 4), interpolation=cv2.INTER_AREA)
    if mos is not None: mos[y:y + by.celle, x:x + by.celle] = celle
if mos is not None: cv2.imwrite(str(by.ud / 'raa.jpg'), mos, [cv2.IMWRITE_JPEG_QUALITY, 88])
else: cv2.imwrite(str(by.ud / 'raa-kvart.jpg'), lille, [cv2.IMWRITE_JPEG_QUALITY, 88])
del mos

# --- 1. Fotoet (i kvart opløsning) ---
graa = cv2.cvtColor(lille, cv2.COLOR_BGR2GRAY).astype(np.float32)
b, g, rr = [lille[..., i].astype(np.float32) for i in range(3)]
middel = cv2.blur(graa, (9, 9)); spredning = np.sqrt(np.maximum(cv2.blur(graa * graa, (9, 9)) - middel ** 2, 0))
kandidat = ((middel > 30) & (middel < 115) & (spredning < 5) & (b >= rr - 2) & (g >= rr - 2)).astype(np.uint8)
kandidat = cv2.morphologyEx(kandidat, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
n, maerker, stat, _ = cv2.connectedComponentsWithStats(kandidat, connectivity=8)
foto_vand = np.zeros_like(kandidat)
for i in range(1, n):
    if stat[i, cv2.CC_STAT_AREA] >= args.min_andel * kandidat.size: foto_vand[maerker == i] = 255
foto_vand = cv2.morphologyEx(foto_vand, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))  # luk huller fra bølger og både


def hent_osm():
    fil = by.ud / 'osm-vand.json'
    if fil.exists() and not args.hent: return json.loads(fil.read_text())
    til_ll = Transformer.from_crs(25832, 4326, always_xy=True)
    xs, ys = np.array([0, by.bredde, 0, by.bredde]), np.array([0, 0, by.hoejde, by.hoejde])
    lon, lat = til_ll.transform(E0 + (xs - by.bredde / 2) * by.m, N0 + (by.hoejde / 2 - ys) * by.m / by.sin_e)
    dlon, dlat = (lon.max() - lon.min()) * .15, (lat.max() - lat.min()) * .15   # margen, så kystlinjen går ud over kanten
    bbox = f'{lat.min() - dlat},{lon.min() - dlon},{lat.max() + dlat},{lon.max() + dlon}'
    q = (f'[out:json][timeout:120];(way["natural"="coastline"]({bbox});way["natural"="water"]({bbox});'
         f'relation["natural"="water"]({bbox});way["waterway"="riverbank"]({bbox});way["landuse"="basin"]({bbox}););out geom;')
    for forsoeg in range(4):
        for url in OVERPASS:
            try:
                req = urllib.request.Request(url, urllib.parse.urlencode({'data': q}).encode(), {'User-Agent': 'levendekort-vand/1.0'})
                data = json.loads(urllib.request.urlopen(req, timeout=180).read())
                fil.write_text(json.dumps(data)); return data
            except Exception as fejl:
                print(f'{url}: {fejl}')
        time.sleep(15 * 2 ** forsoeg)
    raise SystemExit('Overpass svarer ikke; prøv igen senere, eller kør med --uden-osm')


til_utm = Transformer.from_crs(4326, 25832, always_xy=True)
E0, N0 = til_utm.transform(by.cfg['center']['lon'], by.cfg['center']['lat'])
Z0 = by.cfg['center'].get('terraenDvr90', 0)
# Kortets pixels viser jorden i højden Z0; vandfladen ligger ca. i kote 0. Set skråt mod nord ligger et punkt, der er
# Z0 meter lavere, Z0 / tan(elevation) meter længere mod syd i kortet (ca. 20 px ved 3 m).
SYD = Z0 / math.tan(math.radians(by.cfg['elevationDeg']))
M = 2000                                                   # margen i fuld opløsning rundt om kortet


def til_px(punkter):
    """[(lon, lat), ...] -> pixels i kvart opløsning på et lærred med margen."""
    lon, lat = np.array(punkter, float).T
    E, N = til_utm.transform(lon, lat)
    x = (E - E0) / by.m + by.bredde / 2 + M
    y = by.hoejde / 2 - (N - SYD - N0) * by.sin_e / by.m + M
    return np.round(np.c_[x, y] * S).astype(np.int32)


maske_foto = foto_vand
if not args.uden_osm:
    data = hent_osm()
    h, w = round((by.hoejde + 2 * M) * S), round((by.bredde + 2 * M) * S)
    graense = np.zeros((h, w), np.uint8); flader = np.zeros((h, w), np.uint8); huller = np.zeros((h, w), np.uint8)
    for e in data['elements']:
        tags = e.get('tags', {})
        if e['type'] == 'way' and tags.get('natural') == 'coastline':
            cv2.polylines(graense, [til_px([(p['lon'], p['lat']) for p in e['geometry']])], False, 255, 2)
        elif e['type'] == 'way' and len(e.get('geometry', [])) > 2:
            cv2.fillPoly(flader, [til_px([(p['lon'], p['lat']) for p in e['geometry']])], 255)
        elif e['type'] == 'relation':
            for medlem in e.get('members', []):
                if medlem.get('geometry') and len(medlem['geometry']) > 2:
                    cv2.fillPoly(huller if medlem.get('role') == 'inner' else flader,
                                 [til_px([(p['lon'], p['lat']) for p in medlem['geometry']])], 255)
    flader[huller > 0] = 0
    ramme = lambda a: a[round(M * S):round(M * S) + foto_vand.shape[0], round(M * S):round(M * S) + foto_vand.shape[1]]
    # Kystlinjen deler lærredet i områder. Et område er vand, hvis fotoet siger vand i mindst 30 % af den del, der
    # ligger inde på kortet (land har højst lidt "vand" fra mørke tage og skygger).
    n, omr = cv2.connectedComponents((graense == 0).astype(np.uint8), connectivity=4)
    omr_k, fv = ramme(omr), foto_vand > 0
    tael, i_vand = np.bincount(omr_k.ravel(), minlength=n), np.bincount(omr_k[fv], minlength=n)
    er_vand = (tael > 0) & (i_vand >= .3 * np.maximum(tael, 1)); er_vand[0] = False
    osm_vand = ramme(((er_vand[omr]) | (flader > 0)).astype(np.uint8) * 255)
    osm_vand[ramme(graense) > 0] = 0
    # Det, der står i vandet: tydeligt lysere end vandet omkring (broer, både, moler) eller uroligt. Vandets egen
    # lysstyrke måles lokalt, fordi fotoene er forskellige (den yderste stribe mod vest er lysere).
    # Målt kun hvor fotoet selv viser vand: ellers trækker broens kørebane eller en plads (fx et springvand i OSM)
    # "vandet" op, så de ikke ser lysere ud end det. Langt fra fotovand bruges vandets samlede middel.
    vm = (foto_vand > 0).astype(np.float32)
    vaegt = cv2.blur(vm, (121, 121))
    lokal = np.where(vaegt > .02, cv2.blur(graa * vm, (121, 121)) / np.maximum(vaegt, 1e-3), np.median(graa[vm > 0]))
    ikke_vand = (((graa > lokal + 28) | (spredning > 12)) & (osm_vand > 0)).astype(np.uint8)
    ikke_vand = cv2.morphologyEx(ikke_vand, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n2, m2, st2, _ = cv2.connectedComponentsWithStats(ikke_vand, connectivity=8)
    stor = np.zeros(n2, bool); stor[1:] = st2[1:, cv2.CC_STAT_AREA] >= 12     # små lyse pletter er bølger og skum
    ikke_vand = stor[m2]
    maske_foto = np.where(ikke_vand, 0, osm_vand).astype(np.uint8)
    maske_foto = cv2.morphologyEx(maske_foto, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    print(f'OSM: {sum(1 for e in data["elements"] if e.get("tags", {}).get("natural") == "coastline")} kystlinjestykker, '
          f'foto alene {foto_vand.mean() / 255:.1%}, med OSM {maske_foto.mean() / 255:.1%}')

# Masken gemmes i kvart opløsning (vand-kvart.png; mosaik.py bruger den til store kort) og for små kort også i fuld
# opløsning (vand.png, som tegn.py, kontrol.py og mosaik.py bruger).
cv2.imwrite(str(by.ud / 'vand-kvart.png'), maske_foto)
if by.bredde * by.hoejde <= SMAA:
    maske = cv2.resize(maske_foto, (by.bredde, by.hoejde), interpolation=cv2.INTER_LINEAR)
    maske = (cv2.GaussianBlur(maske, (0, 0), 2) > 127).astype(np.uint8) * 255
    cv2.imwrite(str(by.ud / 'vand.png'), maske); del maske
kontrol = lille.copy(); m = maske_foto > 127
kontrol[m] = (kontrol[m] * .4 + np.array([255, 0, 255]) * .6).astype(np.uint8)
cv2.imwrite(str(by.ud / 'vand-kontrol.jpg'), cv2.resize(kontrol, None, fx=min(1, 8000 / kontrol.shape[1]), fy=min(1, 8000 / kontrol.shape[1]), interpolation=cv2.INTER_AREA))
print(f'vand: {m.mean():.1%} af mosaikken -> {by.ud / "vand-kvart.png"}' + (' og vand.png' if by.bredde * by.hoejde <= SMAA else ''))

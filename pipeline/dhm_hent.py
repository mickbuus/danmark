#!/usr/bin/env python3
"""Hent Danmarks Højdemodel, DHM/Terræn (0,4 m), som GeoTIFF fra Datafordelerens rasterfildownload.

Henter de 10 x 10 km-blokke (Det Danske Kvadratnet, datasættet Terraen_10x10), der dækker byens kort plus en margen,
i den nyeste levering, til en mappe (standard out/dhm), som terraen.py læser med kilden "dhm-mappe".

Nøglen er Datafordelerens API-nøgle og læses fra en fil (standard out/noegler/datafordeler.txt) ved hver kørsel, fordi
nøgler udløber. Den sendes som parameteren apiKey og skrives aldrig ud. En ny nøgle virker først ca. 15 min. efter, den
er oprettet.

Datafordeleren sender en blok som én TIFF på ca. 2,5 GB (ikke zip, som dokumentationen siger), uden længde og uden
mulighed for at genoptage. Afbrudte hentninger opdages på størrelsen i fillisten og hentes forfra (op til 5 gange).
Data: Klimadatastyrelsen, DHM/Terræn (CC BY 4.0).
"""
import json, math, sys, time, zipfile, shutil
from pathlib import Path
import requests
from faelles import By, ROOT, argumenter

API = 'https://api.datafordeler.dk/FileDownloads'
ap = argumenter(__doc__)
ap.add_argument('--mappe', default='out/dhm')
ap.add_argument('--noegle', default='out/noegler/datafordeler.txt', help='fil med Datafordelerens API-nøgle')
ap.add_argument('--margen', type=float, default=1000, help='meter uden for kortet (højtliggende terræn vises højere)')
ap.add_argument('--vis', action='store_true', help='vis kun, hvilke blokke der skal bruges')
args = ap.parse_args(); by = By(args.by)
mappe = ROOT / args.mappe; mappe.mkdir(parents=True, exist_ok=True)


def noegle():
    return (ROOT / args.noegle).read_text().strip()


def kald(sti, **p):
    r = requests.get(f'{API}/{sti}', params={**p, 'apiKey': noegle()}, timeout=120)
    if r.status_code != 200:
        # svaret kan indeholde adressen; vis kun status og fejlkode, aldrig nøglen
        try: d = r.json(); besked = f"{d.get('title')}: {d.get('errorCode', '')} {d.get('detail', '')[:120]}"
        except Exception: besked = r.text[:120].replace(noegle(), '***')
        raise SystemExit(f'Datafordeleren svarede {r.status_code} ({besked})')
    return r.json()


from terraen import jord_flad, MARGEN
import numpy as np
E, N = jord_flad(by, np.array([-MARGEN, by.bredde + MARGEN]), np.array([by.hoejde + MARGEN, -MARGEN]))
boks = dict(MinX=int(E.min() - args.margen), MinY=int(N.min() - args.margen), MaxX=int(E.max() + args.margen), MaxY=int(N.max() + args.margen))
filer, side = [], 1
while True:
    d = kald('GetAvailableRasterFileDownloads', Register='DHM', DataSetName='Terraen_10x10', Version=1, FileFormat='tif',
             Pagenumber=side, **boks)
    filer += d['availableFileDownloads']
    if side >= d['paginationMetadata']['totalPages']: break
    side += 1
# Én blok pr. 10 km-felt: den nyeste levering
nyeste = {}
for f in filer:
    b = f['boundingBox']; felt = (b['minX'], b['minY'])
    if felt not in nyeste or f['dataDeliveryNumber'] > nyeste[felt]['dataDeliveryNumber']: nyeste[felt] = f
valgt = sorted(nyeste.values(), key=lambda f: (f['boundingBox']['minY'], f['boundingBox']['minX']))
print(f"kortet (med margen) dækker E {boks['MinX']}-{boks['MaxX']}, N {boks['MinY']}-{boks['MaxY']}: {len(valgt)} blokke, "
      f"{sum(f['fileSizeInBytes'] for f in valgt) / 1e9:.1f} GB")
for f in valgt: print(f"  {f['fileName']}  levering {f['dataDeliveryNumber']}  {f['fileSizeInBytes'] / 1e9:.2f} GB")
if args.vis: sys.exit()

for f in valgt:
    ud = mappe / f['fileName']
    if ud.exists() and ud.stat().st_size == f['fileSizeInBytes']:
        print(f"{f['fileName']}: findes"); continue
    for forsoeg in range(1, 6):
        tmp = ud.with_suffix('.part'); t = time.time()
        try:
            with requests.get(f'{API}/GetRasterFile', params={'Id': f['id'], 'apiKey': noegle()}, stream=True, timeout=(30, 300)) as r:
                if r.status_code != 200: raise IOError(f'status {r.status_code}')
                with open(tmp, 'wb') as o:
                    for bid in r.iter_content(1 << 22): o.write(bid)
        except Exception as fejl:
            print(f"{f['fileName']}: forsøg {forsoeg} fejlede ({type(fejl).__name__}: {str(fejl)[:80].replace(noegle(), '***')})")
            time.sleep(30); continue
        stoer = tmp.stat().st_size
        with open(tmp, 'rb') as fh: start = fh.read(4)
        if start[:2] == b'PK':                       # zip, som dokumentationen beskriver
            with zipfile.ZipFile(tmp) as z:
                navn = next(n for n in z.namelist() if n.lower().endswith(('.tif', '.tiff')))
                with z.open(navn) as kilde, open(ud, 'wb') as maal: shutil.copyfileobj(kilde, maal, 1 << 22)
            tmp.unlink(); print(f"{f['fileName']}: hentet (zip) på {time.time() - t:.0f} s"); break
        if start[:2] in (b'II', b'MM') and stoer == f['fileSizeInBytes']:
            tmp.replace(ud); print(f"{f['fileName']}: hentet, {stoer / 1e9:.2f} GB på {time.time() - t:.0f} s"); break
        print(f"{f['fileName']}: forsøg {forsoeg} gav {stoer} byte, forventede {f['fileSizeInBytes']}; prøver igen")
        tmp.unlink(); time.sleep(30)
    else:
        raise SystemExit(f"{f['fileName']}: kunne ikke hentes helt efter 5 forsøg")
print(f'færdig -> {mappe}')

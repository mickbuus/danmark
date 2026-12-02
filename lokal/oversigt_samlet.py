#!/usr/bin/env python3
"""Oversigt over et samlet kort med skellene tydeligt markeret.

Brug (fra pipeline/): python ../lokal/oversigt_samlet.py --by aalborg-samlet [--bredde 4000]
Laver out/<by>/oversigt_skel.jpg (hele kortet, skel tegnet ind) og oversigt_skel_udsnit.jpg (udsnit af skellene
over land i fuld opløsning, før og efter, så udblødningen kan ses).

Farver: rød ramme = kanten af det indlagte OpenAI-kort; orange bånd = hvor det er blødt ud mod den lokale tegning;
blå ramme = celler tegnet lokalt til det samlede kort (resten af det lokale er fra Nørresundby-kortet).
"""
import sys, argparse
from pathlib import Path
import numpy as np, cv2
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pipeline'))
from faelles import By

ap = argparse.ArgumentParser(); ap.add_argument('--by', default='aalborg-samlet'); ap.add_argument('--bredde', type=int, default=4000)
args = ap.parse_args(); by = By(args.by)
kort = cv2.imread(str(by.ud / 'kort.png')); skel = cv2.imread(str(by.ud / 'skel.png'), cv2.IMREAD_GRAYSCALE)
vand = cv2.imread(str(by.ud / 'vand-tegnet.png'), cv2.IMREAD_GRAYSCALE)
b = by.beskaer
s = args.bredde / (by.bredde - 2 * b)
lille = lambda im, ip=cv2.INTER_AREA: cv2.resize(im[b:-b, b:-b], None, fx=s, fy=s, interpolation=ip)
ud = lille(kort)
# udblødningsbånd over land: orange skravering; i vandet ses skellet ikke, så det tegnes kun stiplet
paa_land = (skel > 0) & ((vand == 0) if vand is not None else True)
land_l, skel_l = lille(paa_land.astype(np.uint8) * 255, cv2.INTER_NEAREST) > 0, lille(skel, cv2.INTER_NEAREST) > 0
ud[land_l] = (ud[land_l] * .45 + np.array([0, 140, 255]) * .55).astype(np.uint8)
ud[skel_l & ~land_l] = (ud[skel_l & ~land_l] * .8 + np.array([0, 140, 255]) * .2).astype(np.uint8)
P = lambda x, y: (int(round((x - b) * s)), int(round((y - b) * s)))
for navn, c in by.cfg.get('samlet', {}).items():
    if 'x' not in c: continue
    andet = By(c['by']); w, h = andet.bredde - 2 * andet.beskaer, andet.hoejde - 2 * andet.beskaer
    x0, y0 = c['x'] + b, c['y'] + b
    cv2.rectangle(ud, P(x0, y0), P(x0 + w, y0 + h), (0, 0, 230), 4)
    cv2.putText(ud, f'{andet.cfg["navn"]}: OpenAI-celler', (P(x0, y0)[0] + 20, P(x0, y0)[1] + 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 230), 4)
lokale = by.ud / 'lokale-celler.txt'
if lokale.exists():
    for c in lokale.read_text().split():
        k, r = map(int, c.split('_')); x, y = by.hjoerne(k, r)
        cv2.rectangle(ud, P(x + 64, y + 64), P(x + by.celle - 64, y + by.celle - 64), (230, 120, 0), 1)
    cv2.putText(ud, 'Blaa: nye lokale celler', (30, ud.shape[0] - 120), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (230, 120, 0), 4)
cv2.putText(ud, 'Roed: kant af OpenAI-kortet. Orange: udbloedt skel over land (150 px)', (30, ud.shape[0] - 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 230), 4)
cv2.putText(ud, 'Resten: lokal tegning fra Noerresundby-kortet', (30, ud.shape[0] - 180), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (40, 40, 40), 4)
cv2.imwrite(str(by.ud / 'oversigt_skel.jpg'), ud, [cv2.IMWRITE_JPEG_QUALITY, 88])

# Udsnit i fuld opløsning af skellet over land: vest- og østkanten midt på og et hjørne
udsnit = []
for navn, c in by.cfg.get('samlet', {}).items():
    if 'x' not in c: continue
    andet = By(c['by']); w, h = andet.bredde - 2 * andet.beskaer, andet.hoejde - 2 * andet.beskaer
    x0, y0 = c['x'] + b, c['y'] + b
    for cx, cy in [(x0, y0 + h * 2 // 3), (x0 + w, y0 + h // 2), (x0, y0 + h), (x0 + w // 2, y0 + h)]:
        a = kort[max(cy - 400, 0):cy + 400, max(cx - 400, 0):cx + 400].copy()
        m = skel[max(cy - 400, 0):cy + 400, max(cx - 400, 0):cx + 400]
        streg = a.copy(); kant = cv2.morphologyEx((m > 0).astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        streg[kant] = (0, 140, 255)
        if a.shape[:2] == (800, 800): udsnit.append(np.hstack([a, streg]))
if udsnit: cv2.imwrite(str(by.ud / 'oversigt_skel_udsnit.jpg'), cv2.resize(np.vstack(udsnit), None, fx=.6, fy=.6), [cv2.IMWRITE_JPEG_QUALITY, 88])
print('->', by.ud / 'oversigt_skel.jpg')

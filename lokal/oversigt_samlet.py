#!/usr/bin/env python3
"""Oversigt over et samlet kort med skellene tydeligt markeret.

Brug (fra pipeline/): python ../lokal/oversigt_samlet.py --by aalborg-samlet [--bredde 4000]
Laver out/<by>/oversigt_skel.jpg (hele kortet, skel tegnet ind) og oversigt_skel_udsnit.jpg (udsnit af skellene
over land i fuld opløsning, så udblødningen kan ses). Læser kortet fra out/<by>/kort-fliser/ (mosaik.py), så det
virker også for kort, der er for store til hukommelsen.

Farver: rød ramme = kanten af det indlagte OpenAI-kort; orange bånd = hvor det er blødt ud mod den lokale tegning;
blå ramme = celler tegnet lokalt til det samlede kort (resten af det lokale er fra Nørresundby-kortet).
"""
import sys, argparse
from pathlib import Path
import numpy as np, cv2
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pipeline'))
from faelles import By
from blokke import FliseLaeser

ap = argparse.ArgumentParser(); ap.add_argument('--by', default='aalborg-samlet'); ap.add_argument('--bredde', type=int, default=4000)
args = ap.parse_args(); by = By(args.by)
L = FliseLaeser(by.ud / 'kort-fliser')
b = by.beskaer
ud = L.lille(args.bredde); s = ud.shape[1] / L.w
# Masker i kvart opløsning (ubeskåret) -> oversigtens målestok (beskåret)
kvart = lambda f: cv2.imread(str(by.ud / f), cv2.IMREAD_GRAYSCALE)
skel, vand = kvart('skel-kvart.png'), kvart('vand-tegnet-kvart.png')
paa_kort = lambda m: cv2.resize(m[b // 4:m.shape[0] - b // 4, b // 4:m.shape[1] - b // 4], (ud.shape[1], ud.shape[0]), interpolation=cv2.INTER_NEAREST)
if skel is not None:
    skel_l = paa_kort(skel) > 0
    land_l = skel_l & ((paa_kort(vand) == 0) if vand is not None else True)
    # udblødningsbånd over land: orange; i vandet ses skellet ikke, så det tegnes kun svagt
    ud[land_l] = (ud[land_l] * .45 + np.array([0, 140, 255]) * .55).astype(np.uint8)
    ud[skel_l & ~land_l] = (ud[skel_l & ~land_l] * .8 + np.array([0, 140, 255]) * .2).astype(np.uint8)
P = lambda x, y: (int(round((x - b) * s)), int(round((y - b) * s)))
rammer = []
for navn, c in by.cfg.get('samlet', {}).items():
    if 'x' not in c: continue
    andet = By(c['by']); w, h = andet.bredde - 2 * andet.beskaer, andet.hoejde - 2 * andet.beskaer
    x0, y0 = c['x'] + b, c['y'] + b; rammer.append((x0, y0, w, h))
    cv2.rectangle(ud, P(x0, y0), P(x0 + w, y0 + h), (0, 0, 230), 4)
    cv2.putText(ud, f'{andet.cfg["navn"]}: OpenAI-celler', (P(x0, y0)[0] + 20, P(x0, y0)[1] + 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 230), 4)
lokale = by.ud / 'lokale-celler.txt'
if lokale.exists():
    for c in lokale.read_text().split():
        k, r = map(int, c.split('_')); x, y = by.hjoerne(k, r)
        cv2.rectangle(ud, P(x + 64, y + 64), P(x + by.celle - 64, y + by.celle - 64), (230, 120, 0), 1)
    cv2.putText(ud, 'Blaa: nye lokale celler', (30, ud.shape[0] - 120), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (230, 120, 0), 4)
cv2.putText(ud, 'Roed: kant af OpenAI-kortet. Orange: udbloedt skel over land (150 px)', (30, ud.shape[0] - 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 230), 4)
cv2.putText(ud, 'Resten: lokal tegning', (30, ud.shape[0] - 180), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (40, 40, 40), 4)
cv2.imwrite(str(by.ud / 'oversigt_skel.jpg'), ud, [cv2.IMWRITE_JPEG_QUALITY, 88])

# Udsnit i fuld opløsning af skellene: vest- og østkanten, sydkanten og nordvesthjørnet
udsnit = []
for x0, y0, w, h in rammer:
    for cx, cy in [(x0, y0 + h * 2 // 3), (x0 + w, y0 + h // 2), (x0 + w // 2, y0 + h - 100), (x0 + 100, y0 + 150)]:
        a = L.laes(cx - b - 400, cy - b - 400, cx - b + 400, cy - b + 400)
        m = np.zeros(a.shape[:2], np.uint8)
        if skel is not None:
            q = skel[max((cy - 400) // 4, 0):(cy + 400) // 4, max((cx - 400) // 4, 0):(cx + 400) // 4]
            m[:q.shape[0] * 4, :q.shape[1] * 4] = cv2.resize(q, (q.shape[1] * 4, q.shape[0] * 4), interpolation=cv2.INTER_NEAREST)[:800, :800]
        streg = a.copy(); streg[cv2.morphologyEx((m > 0).astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0] = (0, 140, 255)
        udsnit.append(np.hstack([a, streg]))
if udsnit: cv2.imwrite(str(by.ud / 'oversigt_skel_udsnit.jpg'), cv2.resize(np.vstack(udsnit), None, fx=.6, fy=.6), [cv2.IMWRITE_JPEG_QUALITY, 88])
print('->', by.ud / 'oversigt_skel.jpg')

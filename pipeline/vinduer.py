#!/usr/bin/env python3
"""Vinduerne i det tegnede kort: web/<by>/vinduer.json, så siden kan tænde lys i dem om aftenen.

Vinduerne findes i selve illustrationen (ikke gættet ud fra grundrids), så lyset sidder præcist i de tegnede
vinduer: små mørke felter (black-hat) på husene, dvs. inden for husmasken fra skjul.py. Køres efter fliser.py og
skjul.py. Uddata: fladt heltalsarray [x, y, b, h, ...] i kortpixels (midtpunkt og størrelse).
"""
import argparse, json, glob, math
from pathlib import Path
import cv2, numpy as np

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--by', default='aalborg')
ap.add_argument('--vis', help='gem et billede med de fundne vinduer markeret (til kontrol)')
args = ap.parse_args()
mappe = ROOT / 'web' / args.by
k = json.loads((mappe / 'kort.json').read_text())

# Kortet i fuld opløsning sat sammen af det dybeste flise-niveau.
flisemappe = mappe / Path(k['fliser']).parent / 'kort_files'
niveau = max(int(p.name) for p in flisemappe.iterdir() if p.name.isdigit())
W, H = k['bredde'], k['hoejde']
kort = np.zeros((H, W, 3), np.uint8)
for f in glob.glob(str(flisemappe / str(niveau) / '*')):
    c, r = map(int, Path(f).stem.split('_'))
    t = cv2.imread(f)
    x, y = c * 512 - (1 if c else 0), r * 512 - (1 if r else 0)
    h, w = min(t.shape[0], H - y), min(t.shape[1], W - x)
    kort[y:y + h, x:x + w] = t[:h, :w]

hus = cv2.imread(str(mappe / 'skjul.png'), cv2.IMREAD_UNCHANGED)[..., -1]
hus = cv2.resize(hus, (W, H), interpolation=cv2.INTER_NEAREST) > 0
graa = cv2.cvtColor(kort, cv2.COLOR_BGR2GRAY)
# Små mørke felter med lys omkring: forskellen mellem en lukning og billedet selv.
sort = cv2.morphologyEx(graa, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9)))
# Ikke i træer og græs: grønt (plus en kant) tæller ikke.
hsv = cv2.cvtColor(kort, cv2.COLOR_BGR2HSV)
groent = cv2.dilate(cv2.inRange(hsv, (30, 55, 30), (90, 255, 255)), np.ones((9, 9), np.uint8)) > 0
kandidat = ((sort > 28) & hus & ~groent).astype(np.uint8)
n, etiket, stat, midt = cv2.connectedComponentsWithStats(kandidat, connectivity=8)
ud = []
for i in range(1, n):
    x, y, b, h, a = stat[i]
    if not (5 <= a <= 70 and 2 <= b <= 10 and 2 <= h <= 12 and a >= .45 * b * h): continue
    ud += [int(round(midt[i][0])), int(round(midt[i][1])), int(b), int(h)]
# Vinduer sidder i rækker og søjler: behold kun felter med en lignende nabo i samme række eller søjle.
pkt = np.array(ud, dtype=np.int32).reshape(-1, 4)
celle = {}
for i, (x, y, _, _) in enumerate(pkt): celle.setdefault((x // 32, y // 32), []).append(i)
behold = []
for i, (x, y, b, h) in enumerate(pkt):
    raekke = soejle = 0
    for cx in range(x // 32 - 1, x // 32 + 2):
        for cy in range(y // 32 - 1, y // 32 + 2):
            for j in celle.get((cx, cy), []):
                if j == i: continue
                dx, dy = abs(pkt[j][0] - x), abs(pkt[j][1] - y)
                if dy <= 3 and 5 <= dx <= 30 and abs(pkt[j][3] - h) <= 3: raekke += 1
                elif dx <= 3 and 7 <= dy <= 32 and abs(pkt[j][2] - b) <= 3: soejle += 1
    if raekke >= 2 or (raekke >= 1 and soejle >= 1): behold.append(i)
ud = pkt[behold].reshape(-1).tolist()
(mappe / 'vinduer.json').write_text(json.dumps(ud, separators=(',', ':')))
print(f'{len(ud) // 4} vinduer -> {mappe / "vinduer.json"} ({(mappe / "vinduer.json").stat().st_size // 1024} kB)')

if args.vis:
    x0, y0, x1, y1 = 1300, 2500, 2500, 3400
    udsnit = kort[y0:y1, x0:x1].copy()
    for j in range(0, len(ud), 4):
        x, y = ud[j] - x0, ud[j + 1] - y0
        if 0 <= x < x1 - x0 and 0 <= y < y1 - y0: cv2.circle(udsnit, (x, y), 3, (0, 200, 255), -1)
    cv2.imwrite(args.vis, udsnit)

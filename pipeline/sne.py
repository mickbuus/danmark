#!/usr/bin/env python3
"""Sne på tagene: web/<by>/sne.png (halv opløsning, alfa = hvor sneen ligger).

Tagene findes i selve tegningen, så sneen ikke lægger sig på facaderne: inden for tagmasken fra skjul.py (som er
grov, fordi husenes højder i OpenStreetMap ofte er gættede) tages kun pixels, der ligner tag: røde/orange
teglsten eller grå skifer og zink. Lyse facader, vinduer og træer bliver fri. Køres efter fliser.py og skjul.py.
"""
import argparse, glob, json
from pathlib import Path
import cv2, numpy as np

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--by', default='aalborg')
ap.add_argument('--vis', help='gem et udsnit med sneen lagt på (til kontrol)')
args = ap.parse_args()
mappe = ROOT / 'web' / args.by
k = json.loads((mappe / 'kort.json').read_text())

flisemappe = mappe / Path(k['fliser']).parent / 'kort_files'
niveau = max(int(p.name) for p in flisemappe.iterdir() if p.name.isdigit())
W, H = k['bredde'], k['hoejde']
kort = np.zeros((H, W, 3), np.uint8)
for f in glob.glob(str(flisemappe / str(niveau) / '*')):
    c, r = map(int, Path(f).stem.split('_'))
    t = cv2.imread(f); x, y = c * 512 - (1 if c else 0), r * 512 - (1 if r else 0)
    h, w = min(t.shape[0], H - y), min(t.shape[1], W - x); kort[y:y + h, x:x + w] = t[:h, :w]

tag = cv2.imread(str(mappe / 'tage.png'), cv2.IMREAD_UNCHANGED)[..., -1]
hus = cv2.imread(str(mappe / 'skjul.png'), cv2.IMREAD_UNCHANGED)[..., -1]
# Tagmasken er grov; udvid den lidt, og lad farven afgøre resten.
omraade = cv2.resize(cv2.dilate(tag, np.ones((7, 7), np.uint8)), (W, H), interpolation=cv2.INTER_NEAREST) > 0
hsv = cv2.cvtColor(kort, cv2.COLOR_BGR2HSV).astype(np.int16)
hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
tegl = (((hue <= 14) | (hue >= 172)) & (sat >= 110) & (val >= 150))            # lyse røde og orange teglsten (ikke mørkere murværk)
skifer = (sat <= 35) & (val >= 60) & (val <= 125)                              # mørkegrå skifer og zink (ikke lyse facader og asfalt)
sne = (omraade & (tegl | skifer)).astype(np.uint8) * 255
# Rens: små pletter væk, huller lukket, bløde kanter.
sne = cv2.morphologyEx(sne, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
sne = cv2.morphologyEx(sne, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
n, etiket, stat, _ = cv2.connectedComponentsWithStats(sne, connectivity=8)
sne[np.isin(etiket, np.where(stat[:, cv2.CC_STAT_AREA] < 120)[0])] = 0
lille = (cv2.resize(sne, (W // 2, H // 2), interpolation=cv2.INTER_AREA) > 110).astype(np.uint8) * 255   # halv opløsning; browseren blødgør kanten
ud = np.zeros((H // 2, W // 2, 4), np.uint8); ud[..., :3] = 255; ud[..., 3] = lille
cv2.imwrite(str(mappe / 'sne.png'), ud, [cv2.IMWRITE_PNG_COMPRESSION, 9])
print(f'sne på {100 * (lille > 128).mean():.1f} % af kortet -> {mappe / "sne.png"} ({(mappe / "sne.png").stat().st_size // 1024} kB)')

if args.vis:
    x0, y0, x1, y1 = 1500, 2900, 2700, 3800
    u = kort[y0:y1, x0:x1].astype(np.float32); a = sne[y0:y1, x0:x1, None].astype(np.float32) / 255 * .85
    cv2.imwrite(args.vis, (u * (1 - a) + np.array([255, 250, 247]) * a).astype(np.uint8))

#!/usr/bin/env python3
"""Trin 2: find åbent vand i den rå mosaik og gem en maske (hvid = vand).

Vand er store, sammenhængende, mørke flader næsten uden struktur. Små flader (mørke tage, skygger) sorteres
fra på størrelsen. Vandet tegnes aldrig af billedmodellen, men fyldes med en fast vandflade.
"""
import numpy as np, cv2
from faelles import By, argumenter

ap = argumenter(__doc__); ap.add_argument('--min-andel', type=float, default=.02)
args = ap.parse_args(); by = By(args.by)
mos = np.zeros((by.hoejde, by.bredde, 3), np.uint8)
for k, r in by.celler():
    x, y = by.hjoerne(k, r); mos[y:y + by.celle, x:x + by.celle] = cv2.imread(str(by.fil(by.raa, k, r)))
cv2.imwrite(str(by.ud / 'raa.jpg'), mos, [cv2.IMWRITE_JPEG_QUALITY, 88])

lille = cv2.resize(mos, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
graa = cv2.cvtColor(lille, cv2.COLOR_BGR2GRAY).astype(np.float32)
b, g, rr = [lille[..., i].astype(np.float32) for i in range(3)]
middel = cv2.blur(graa, (9, 9)); spredning = np.sqrt(np.maximum(cv2.blur(graa * graa, (9, 9)) - middel ** 2, 0))
kandidat = ((middel > 30) & (middel < 115) & (spredning < 5) & (b >= rr - 2) & (g >= rr - 2)).astype(np.uint8)
kandidat = cv2.morphologyEx(kandidat, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
n, maerker, stat, _ = cv2.connectedComponentsWithStats(kandidat, connectivity=8)
maske = np.zeros_like(kandidat)
for i in range(1, n):
    if stat[i, cv2.CC_STAT_AREA] >= args.min_andel * kandidat.size: maske[maerker == i] = 255
maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))  # luk huller fra bølger og både
maske = cv2.resize(maske, (by.bredde, by.hoejde), interpolation=cv2.INTER_LINEAR)
maske = (cv2.GaussianBlur(maske, (0, 0), 2) > 127).astype(np.uint8) * 255
cv2.imwrite(str(by.ud / 'vand.png'), maske)
kontrol = mos.copy(); kontrol[maske > 0] = (kontrol[maske > 0] * .4 + np.array([255, 0, 255]) * .6).astype(np.uint8)
cv2.imwrite(str(by.ud / 'vand-kontrol.jpg'), cv2.resize(kontrol, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA))
print(f'vand: {maske.mean() / 255:.1%} af mosaikken -> {by.ud / "vand.png"}')

#!/usr/bin/env python3
"""Terrængitteret fra pipelinen (terraen.png + terraen.json, uint16, hver 16. kortpixel) -> web/<by>/terraen.bin
i grovere opløsning (standard hver 64. pixel, ca. 7 m) og et "terraen"-felt i web/<by>/kort.json.

    python3 drift/terraen_web.py <mappe med terraen.png og terraen.json> <by> [--skridt 64]

terraen.bin er rå uint16 (little endian), rækkevis; live/kort.py og siden læser den uden ekstra pakker.
Kræver OpenCV (kør den fx i imaget levendekort-lokal).
"""
import argparse, json
from pathlib import Path
import cv2, numpy as np

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('mappe'); ap.add_argument('by'); ap.add_argument('--skridt', type=int, default=64)
ap.add_argument('--web', default=str(Path(__file__).resolve().parent.parent / 'web'))
a = ap.parse_args()
meta = json.loads((Path(a.mappe) / 'terraen.json').read_text())
z = cv2.imread(str(Path(a.mappe) / 'terraen.png'), cv2.IMREAD_UNCHANGED)
assert z is not None and z.dtype == np.uint16 and z.shape == (meta['hoejde'], meta['bredde'])
f = a.skridt // meta['skridt']; assert f >= 1 and a.skridt % meta['skridt'] == 0
grov = z[::f, ::f]                                  # punkterne ligger præcis på det fine gitter, så intet flyttes
ud = Path(a.web) / a.by
(ud / 'terraen.bin').write_bytes(grov.astype('<u2').tobytes())
k = json.loads((ud / 'kort.json').read_text())
k['terraen'] = {'fil': 'terraen.bin', 'x0': meta['x0'], 'y0': meta['y0'], 'skridt': a.skridt, 'bredde': grov.shape[1],
                'hoejde': grov.shape[0], 'skala': meta['skala'], 'nul': meta['nul'], 'kilde': meta['kilde']}
(ud / 'kort.json').write_text(json.dumps(k, ensure_ascii=False, indent=1))
zz = grov.astype(np.float32) * meta['skala'] + meta['nul']
print(f"{a.by}: terræn {zz.min():.1f}-{zz.max():.1f} m, {grov.shape[1]} x {grov.shape[0]} punkter hver {a.skridt}. px "
      f"-> {ud / 'terraen.bin'} ({(ud / 'terraen.bin').stat().st_size // 1024} kB)")

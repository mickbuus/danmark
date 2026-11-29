#!/usr/bin/env python3
"""Trin 5: skær det færdige kort i zoomfliser (Deep Zoom) til hjemmesiden: web/<by>/kort.dzi + kort_files/."""
import json, math, shutil
import cv2
from faelles import By, ROOT, argumenter, kortdata

ap = argumenter(__doc__); ap.add_argument('--flise', type=int, default=512); ap.add_argument('--kvalitet', type=int, default=84)
args = ap.parse_args(); by = By(args.by)
kort = cv2.imread(str(by.ud / 'kort.png')); assert kort is not None, 'kør mosaik.py først'
h, w = kort.shape[:2]
maal = ROOT / 'web' / by.slug
filer = maal / 'kort_files'
if filer.exists(): shutil.rmtree(filer)
top = math.ceil(math.log2(max(w, h)))
antal = 0
for niveau in range(top, -1, -1):
    s = 2 ** (niveau - top)
    lw, lh = max(1, math.ceil(w * s)), max(1, math.ceil(h * s))
    img = kort if niveau == top else cv2.resize(kort, (lw, lh), interpolation=cv2.INTER_AREA)
    (filer / str(niveau)).mkdir(parents=True)
    for y in range(0, lh, args.flise):
        for x in range(0, lw, args.flise):
            cv2.imwrite(str(filer / str(niveau) / f'{x // args.flise}_{y // args.flise}.webp'),
                        img[y:y + args.flise, x:x + args.flise], [cv2.IMWRITE_WEBP_QUALITY, args.kvalitet])
            antal += 1
(maal / 'kort.dzi').write_text(
    f'<?xml version="1.0" encoding="UTF-8"?>\n<Image xmlns="http://schemas.microsoft.com/deepzoom/2008" '
    f'Format="webp" Overlap="0" TileSize="{args.flise}"><Size Width="{w}" Height="{h}"/></Image>\n')
cv2.imwrite(str(maal / 'forside.jpg'), cv2.resize(kort, (1200, round(1200 * h / w)), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
(maal / 'kort.json').write_text(json.dumps(kortdata(by), indent=1, ensure_ascii=False) + '\n')
print(f'{antal} fliser -> {maal}')

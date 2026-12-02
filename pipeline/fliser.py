#!/usr/bin/env python3
"""Trin 5: lav zoomfliser (Deep Zoom) til hjemmesiden af det færdige kort.

Kortet læses fra out/<by>/kort-fliser/ (tabsfri fliser fra mosaik.py), aldrig som ét billede, så det kan være meget
større end hukommelsen. Det øverste niveau skrives flise for flise; hvert niveau under laves af 2 x 2 fliser fra
niveauet over (gemt tabsfrit i en midlertidig mappe, så kvaliteten ikke falder fra niveau til niveau).
Har byen kun et gammelt out/<by>/kort.png, deles det først op i fliser.

Fliserne lægges i web/<by>/fliser/<udgave>/, hvor udgaven er et fingeraftryk af kortet. Et nyt kort får dermed nye
adresser, så browsere aldrig blander gemte fliser fra et gammelt kort ind i det nye. web/<by>/kort.json fortæller,
hvilken udgave der gælder. Findes out/<by>/terraen.png (terraen.py), kopieres det og terraen.json med og beskrives
i kort.json under "terraen".
"""
import json, math, shutil
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2
from faelles import By, ROOT, argumenter, kortdata
from blokke import FliseLaeser, FliseSkriver, FLISE

ap = argumenter(__doc__); ap.add_argument('--kvalitet', type=int, default=84)
ap.add_argument('--maal', help='mappe til fliserne i stedet for web/<by> (fx out/<by>/web til et prøvekort)')
ap.add_argument('--traade', type=int, default=8, help='så mange fliser kodes samtidig')
args = ap.parse_args(); by = By(args.by)
kilde = by.ud / 'kort-fliser'

if not (kilde / 'kort.json').exists():          # gammelt kort: del kort.png op
    kort = cv2.imread(str(by.ud / 'kort.png')); assert kort is not None, 'kør mosaik.py først'
    b = by.beskaer
    if b: kort = kort[b:-b, b:-b]
    s = FliseSkriver(kilde, kort.shape[1], kort.shape[0])
    for y in range(0, kort.shape[0], FLISE): s.baand(y, kort[y:y + FLISE])
    s.slut(); del kort
laeser = FliseLaeser(kilde)
w, h, udgave = laeser.w, laeser.h, laeser.udgave

maal = ROOT / args.maal if args.maal else ROOT / 'web' / by.cfg.get('web', by.slug)
for gammel in [maal / 'kort_files', maal / 'kort.dzi', maal / 'fliser']:      # ryd tidligere udgaver
    if gammel.is_dir(): shutil.rmtree(gammel)
    elif gammel.exists(): gammel.unlink()
filer = maal / 'fliser' / udgave / 'kort_files'
tmp = by.ud / 'fliser-tmp'
if tmp.exists(): shutil.rmtree(tmp)
top = math.ceil(math.log2(max(w, h)))
pool = ThreadPoolExecutor(args.traade)
antal = 0


def stoerrelse(niveau):
    s = 2 ** (niveau - top)
    return max(1, math.ceil(w * s)), max(1, math.ceil(h * s))


def tabsfri(niveau):
    """Funktion (tx, ty) -> niveauets flise, tabsfrit."""
    if niveau == top: return laeser.flise
    return lambda tx, ty: cv2.imread(str(tmp / str(niveau) / f'{tx}_{ty}.png'))


def lav_niveau(niveau):
    """Skriv niveauets WebP-fliser (og de tabsfri til niveauet under)."""
    lw, lh = stoerrelse(niveau)
    nx, ny = math.ceil(lw / FLISE), math.ceil(lh / FLISE)
    (filer / str(niveau)).mkdir(parents=True)
    if niveau < top: (tmp / str(niveau)).mkdir(parents=True, exist_ok=True)
    over = tabsfri(niveau + 1) if niveau < top else None
    ow, oh = stoerrelse(niveau + 1) if niveau < top else (0, 0)

    def en(tx, ty):
        if niveau == top:
            t = laeser.flise(tx, ty)
        else:
            # 2 x 2 fliser fra niveauet over, skaleret til halv størrelse
            bw, bh = min(2 * FLISE, ow - 2 * tx * FLISE), min(2 * FLISE, oh - 2 * ty * FLISE)
            stor = np.zeros((bh, bw, 3), np.uint8)
            for dy in range(2):
                for dx in range(2):
                    if (2 * tx + dx) * FLISE < ow and (2 * ty + dy) * FLISE < oh:
                        b = over(2 * tx + dx, 2 * ty + dy)
                        stor[dy * FLISE:dy * FLISE + b.shape[0], dx * FLISE:dx * FLISE + b.shape[1]] = b
            t = cv2.resize(stor, (min(FLISE, lw - tx * FLISE), min(FLISE, lh - ty * FLISE)), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(tmp / str(niveau) / f'{tx}_{ty}.png'), t, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        cv2.imwrite(str(filer / str(niveau) / f'{tx}_{ty}.webp'), t, [cv2.IMWRITE_WEBP_QUALITY, args.kvalitet])

    list(pool.map(lambda p: en(*p), [(tx, ty) for ty in range(ny) for tx in range(nx)]))
    if niveau + 1 < top and (tmp / str(niveau + 1)).exists(): shutil.rmtree(tmp / str(niveau + 1))   # bruges ikke mere
    return nx * ny


def hele_niveau(niveau):
    """Hele niveauet som ét billede (kun til små niveauer: forside og oversigt)."""
    lw, lh = stoerrelse(niveau); f = tabsfri(niveau)
    ud = np.zeros((lh, lw, 3), np.uint8)
    for ty in range(math.ceil(lh / FLISE)):
        for tx in range(math.ceil(lw / FLISE)):
            t = f(tx, ty); ud[ty * FLISE:ty * FLISE + t.shape[0], tx * FLISE:tx * FLISE + t.shape[1]] = t
    return ud


oversigt = forside = None
for niveau in range(top, -1, -1):
    antal += lav_niveau(niveau)
    lw, lh = stoerrelse(niveau)
    # Oversigtsbilleder fra det første niveau, der er smalt nok (før dets tabsfri fliser slettes)
    if oversigt is None and lw <= 8000 and niveau < top: oversigt = hele_niveau(niveau)
    if forside is None and lw <= 2400 and niveau < top: forside = hele_niveau(niveau)
pool.shutdown()
if tmp.exists(): shutil.rmtree(tmp)
(maal / 'fliser' / udgave / 'kort.dzi').write_text(
    f'<?xml version="1.0" encoding="UTF-8"?>\n<Image xmlns="http://schemas.microsoft.com/deepzoom/2008" '
    f'Format="webp" Overlap="0" TileSize="{FLISE}"><Size Width="{w}" Height="{h}"/></Image>\n')
cv2.imwrite(str(maal / 'forside.jpg'), cv2.resize(forside, (1200, round(1200 * h / w)), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
cv2.imwrite(str(by.ud / 'kort.jpg'), oversigt, [cv2.IMWRITE_JPEG_QUALITY, 88])

data = {**kortdata(by), 'fliser': f'fliser/{udgave}/kort.dzi'}
assert (data['bredde'], data['hoejde']) == (w, h), f'kortets størrelse ({w} x {h}) passer ikke med config.json'
if (by.ud / 'terraen.png').exists() and by.cfg.get('terraen'):
    t = json.loads((by.ud / 'terraen.json').read_text())
    shutil.copy(by.ud / 'terraen.png', maal / 'terraen.png')
    shutil.copy(by.ud / 'terraen.json', maal / 'terraen.json')
    # z (meter, DVR90) i det flade kortpunkt (x, y_flad) = terraen.png[(y_flad - y0) / skridt, (x - x0) / skridt]
    # * skala + nul; et køretøj i (E, N) vises i y = y_flad - (z - z0) * cos(elevation) / meterPrPixel.
    data['terraen'] = {'fil': 'terraen.png', 'skridt': t['skridt'], 'x0': t['x0'], 'y0': t['y0'], 'skala': t['skala'],
                       'nul': t['nul'], 'z0': t['z0'], 'kilde': t['kilde']}
(maal / 'kort.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
print(f'{antal} fliser -> {maal}')

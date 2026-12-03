#!/usr/bin/env python3
"""Del de nye celler i et stort kort i ringe ud fra et allerede tegnet område, i den rækkefølge de skal tegnes.

Brug (fra pipeline/): python ../lokal/ringe.py --by aalborg-stor
Laver out/<by>/ring1.txt, ring2.txt, ring3.txt (cellenavne som 40_12, til tegn_lokalt.py's ORDEN) og raa-ring1.txt ...
(samme celler som "40,12" til raa.py --kun). Inden for en ring står cellerne efter afstand (i celler) til det tegnede
område, så det, der er tegnet, altid er ét sammenhængende stykke kort, også hvis natten slutter midt i en ring.

Ringene for Aalborg (cellens midtpunkt, længde/bredde):
  1. Nørresundby ud til lufthavnen og Kvickly (bredde >= 57,054) samt Vestbyen og Hasseris (længde < 9,905 og bredde
     >= 57,025)
  3. Aalborg SV, Aalborg Øst, Tranders og universitetshospitalet (bredde < 57,015 eller længde > 9,99)
  2. resten: Vejgaard, Sofiendal, Frydendal, Grønlandshavnen
"""
import sys, argparse
from pathlib import Path
import numpy as np
from pyproj import Transformer
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pipeline'))
from faelles import By
from terraen import jord_flad

ap = argparse.ArgumentParser(); ap.add_argument('--by', default='aalborg-stor'); ap.add_argument('--fra', default='aalborg-samlet')
args = ap.parse_args(); by = By(args.by)
g = by.cfg['genbrug'][args.fra]; fra = By(args.fra)
k0, r0, k1, r1 = g['dk'], g['dr'], g['dk'] + fra.kol - 1, g['dr'] + fra.raek - 1      # det tegnede område i celler
til_ll = Transformer.from_crs(25832, 4326, always_xy=True)


def ring(lon, lat):
    if lat >= 57.054 or (lon < 9.905 and lat >= 57.025): return 1
    if lat < 57.015 or lon > 9.99: return 3
    return 2


celler = {1: [], 2: [], 3: []}
genbrug = []
for k, r in by.celler():
    if k0 <= k <= k1 and r0 <= r <= r1:                                     # allerede tegnet (det samlede kort), men
        genbrug.append(f'{k},{r}'); continue                                # skal have rå celler med terræn (mosaik.py)
    x, y = by.hjoerne(k, r)
    E, N = jord_flad(by, np.array(x + by.celle / 2), np.array(y + by.celle / 2))
    lon, lat = til_ll.transform(float(E), float(N))
    afstand = max(k0 - k, k - k1, r0 - r, r - r1, 0)                        # Chebyshev-afstand til det tegnede område
    celler[ring(lon, lat)].append((afstand, r, k))
(by.ud / 'raa-genbrug.txt').write_text(' '.join(genbrug) + '\n')
print(f'genbrugte celler: {len(genbrug)} (rå celler laves af nat.sh før ringene)')
for i, c in celler.items():
    c.sort()
    (by.ud / f'ring{i}.txt').write_text('\n'.join(f'{k}_{r}' for _, r, k in c) + '\n')
    (by.ud / f'raa-ring{i}.txt').write_text(' '.join(f'{k},{r}' for _, r, k in c) + '\n')
    print(f'ring {i}: {len(c)} celler, afstand {c[0][0]}-{c[-1][0]} celler fra det tegnede område')

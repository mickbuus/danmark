#!/usr/bin/env python3
"""Kvalitetskontrol af de tegnede celler: finder celler, hvor modellen har digtet eller skubbet indholdet for langt.
Målene er beskrevet i ret.maal. Skriver out/<by>/kontrol.json og viser de celler, der bør tegnes om
(fx med: python3 tegn.py --forfra --kun k,r)."""
import json
import cv2
from faelles import By, argumenter
from ret import maal, godkendt

args = argumenter(__doc__).parse_args(); by = By(args.by); C = by.celle
maske = cv2.imread(str(by.ud / 'vand.png'), cv2.IMREAD_GRAYSCALE)
rapport = {}
for k, r in by.celler():
    if args.kun and args.kun != f'{k},{r}': continue
    f = by.fil(by.tegnet, k, r)
    if not f.exists(): continue
    x, y = by.hjoerne(k, r)
    er_vand = maske[y:y + C, x:x + C] > 0
    if er_vand.mean() >= .97: continue
    m = maal(cv2.imread(str(by.fil(by.raa, k, r))), cv2.imread(str(f)), er_vand)
    rapport[f'{k},{r}'] = {**m, 'vand': round(float(er_vand.mean()), 3), 'godkendt': godkendt(m)}
(by.ud / 'kontrol.json').write_text(json.dumps(rapport, indent=1))
daarlige = {n: v for n, v in rapport.items() if not v['godkendt']}
print(f'{len(rapport)} celler kontrolleret, {len(daarlige)} dumper:')
for n, v in daarlige.items(): print(f"  {n}: lighed {v['lighed']}, flytning {v['flytning']} px, vand {v['vand']:.0%}")

#!/usr/bin/env python3
"""Genbrug tegnede celler fra et mindre kort, hvis gitter flugter med dette korts.

Nøglen "genbrug" i byens config.json siger, hvor det mindre korts celler ligger: {"aalborg-samlet": {"dk": 36,
"dr": 26}} betyder, at celle k_r i out/aalborg-samlet/tegnet er celle (k+dk)_(r+dr) her. Cellerne kopieres (de
koster tid eller penge at tegne). Rå celler kopieres kun med --raa og kun, når de to kort har samme terrænopsætning:
med terrænhøjder skal de rå celler laves igen af raa.py, og mosaik.py retter så de gamle tegninger ind efter dem.
Eksisterende celler overskrives ikke (brug --forfra for det).
"""
import json, shutil
from faelles import By, argumenter

ap = argumenter(__doc__); ap.add_argument('--raa', action='store_true', help='kopiér også de rå celler')
args = ap.parse_args(); by = By(args.by)
(by.ud / 'tegnet').mkdir(parents=True, exist_ok=True)
for navn, g in by.cfg.get('genbrug', {}).items():
    fra = By(navn); dk, dr = g['dk'], g['dr']
    if args.raa and bool(fra.cfg.get('terraen')) != bool(by.cfg.get('terraen')):
        raise SystemExit(f'{navn} og {by.slug} har forskellig terrænopsætning: lav de rå celler med raa.py i stedet')
    assert fra.skridt == by.skridt and fra.celle == by.celle and fra.m == by.m, 'gitrene flugter ikke'
    antal = {'tegnet': 0, 'raa': 0}
    for mappe in ['tegnet'] + (['raa'] if args.raa else []):
        (by.ud / mappe).mkdir(parents=True, exist_ok=True)
        for k, r in fra.celler():
            kilde, maal = fra.fil(fra.ud / mappe, k, r), by.fil(by.ud / mappe, k + dk, r + dr)
            if kilde.exists() and (args.forfra or not maal.exists()):
                shutil.copy2(kilde, maal); antal[mappe] += 1        # copy2 bevarer tiden, så mosaik.py kan genbruge rettede celler
    print(f'{navn}: {antal["tegnet"]} tegnede' + (f' og {antal["raa"]} rå' if args.raa else '') + f' celler kopieret (forskudt {dk}, {dr})')

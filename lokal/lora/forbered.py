#!/usr/bin/env python3
"""Læg de tegnede celler (/celler/*.webp|png) som PNG i /data/billeder med en tekstfil ved hver.

Alle celler får samme beskrivelse med et triggerord foran. ControlNet bestemmer indholdet, når LoRA'en bruges,
så LoRA'en skal kun lære stilen: farver, streg, træer, tage. Celler udenfor lister i UDELAD springes over.
"""
import os
from pathlib import Path
from PIL import Image

TRIGGER = os.environ.get('TRIGGER', 'lvkstil')
TEKST = (f'{TRIGGER}, isometric illustrated city map, hand-painted digital illustration of a danish city centre, '
         'oblique aerial view')
ind, ud = Path('/celler'), Path('/data/billeder')
ud.mkdir(parents=True, exist_ok=True)
udelad = set(os.environ.get('UDELAD', '').split())
n = 0
for f in sorted(list(ind.glob('*.webp')) + list(ind.glob('*.png'))):
    if f.stem in udelad: continue
    Image.open(f).convert('RGB').save(ud / f'{f.stem}.png')
    (ud / f'{f.stem}.txt').write_text(TEKST, encoding='utf-8')
    n += 1
print(f'{n} celler klar i {ud}')

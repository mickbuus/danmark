#!/usr/bin/env python3
"""Skriv en engelsk beskrivelse af hvert billede i en mappe (fx de tegnede celler til LoRA-træning).

Brug: python beskriv.py <mappe med billeder> <udmappe> [triggerord]
Laver <udmappe>/<navn>.txt med "triggerord, beskrivelse, indholdsord". Beskrivelsen siger, hvad der er på
billedet, så LoRA'en lærer stilen som det fælles (triggerordet) og indholdet som det, teksten forklarer.
BLIP (indbygget i transformers, ingen fremmed kode) giver en kort sætning; indholdsordene regnes ud fra farverne
(andel græs, vand, røde og grå tage, grå flader), som BLIP ikke er god til at nævne.
"""
import sys, re
from pathlib import Path
import numpy as np, cv2, torch
from PIL import Image
from transformers import BlipForConditionalGeneration, BlipProcessor

MODEL = 'Salesforce/blip-image-captioning-large'
proc = BlipProcessor.from_pretrained(MODEL)
model = BlipForConditionalGeneration.from_pretrained(MODEL, torch_dtype=torch.float16).to('cuda').eval()


def andele(rgb):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    h, s, v = (hsv[..., i].astype(int) for i in range(3))
    groen = (h >= 30) & (h <= 90) & (s > 60) & (v > 40)                 # græs og træer
    moerkgroen = groen & (v < 140)                                       # trækroner (skygget, mørkere end plæne)
    vand = (h >= 85) & (h <= 110) & (s > 80)                             # blågrønt havnevand
    roed = ((h <= 12) | (h >= 170)) & (s > 90) & (v > 90)                # tegltage
    graa = (s < 30) & (v > 60)                                           # skifertage, asfalt, fliser
    return {k: float(m.mean()) for k, m in dict(groen=groen, traer=moerkgroen, vand=vand, roed=roed, graa=graa).items()}


def indholdsord(a):
    ord_ = []
    if a['vand'] > 0.08: ord_.append('harbour water')
    if a['groen'] > 0.35: ord_.append('large green park with lawns')
    elif a['groen'] > 0.12: ord_.append('some lawns and gardens')
    if a['traer'] > 0.12: ord_.append('many round trees')
    elif a['traer'] > 0.04: ord_.append('scattered trees')
    if a['roed'] > 0.12: ord_.append('many red tile roofs')
    elif a['roed'] > 0.03: ord_.append('some red tile roofs')
    if a['graa'] > 0.45: ord_.append('grey slate and flat roofs, paved streets and squares')
    return ord_


ind, ud = Path(sys.argv[1]), Path(sys.argv[2])
trigger = sys.argv[3] if len(sys.argv) > 3 else 'lvkstil'
ud.mkdir(parents=True, exist_ok=True)
for f in sorted(p for p in ind.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.webp')):
    billede = Image.open(f).convert('RGB')
    x = proc(billede, 'an aerial view of', return_tensors='pt').to('cuda', torch.float16)
    with torch.no_grad():
        ids = model.generate(**x, max_new_tokens=40, num_beams=3, repetition_penalty=1.3)
    tekst = proc.decode(ids[0], skip_special_tokens=True)
    # Ord om stil fjernes: stilen skal ligge i triggerordet, ikke i beskrivelsen.
    tekst = re.sub(r'\b(illustration|illustrated|digital art|drawing|painting|painted|cartoon|render(ing)?)\b', '', tekst, flags=re.I)
    # BLIP ser fly og himmel i havnevandet; den del af sætningen er forkert
    if re.search(r'\b(plane|airplane|sky|runway|aircraft)\b', tekst): tekst = 'an aerial view of the harbour front'
    tekst = re.sub(r'\s+', ' ', tekst).strip(' ,.')
    dele = [trigger, tekst] + indholdsord(andele(np.array(billede)))
    (ud / f'{f.stem}.txt').write_text(', '.join(dele), encoding='utf-8')
    print(f.stem, '|', ', '.join(dele[1:])[:160], flush=True)

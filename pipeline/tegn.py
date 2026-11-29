#!/usr/bin/env python3
"""Trin 3: gentegn de rå celler som illustration med OpenAI's billedmodel.

Cellerne tegnes i rækkefølge, så hver celle får de allerede tegnede naboers kant (til venstre og foroven)
lagt ind i sit forlæg og kan fortsætte derfra. Vand er på forhånd udfyldt med den faste vandflade, og celler
der næsten kun er vand, sendes slet ikke til modellen.
Nøgle: OPENAI_API_KEY i miljøet (eller en proxy der selv sætter Authorization).
"""
import base64, json, os, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2, requests
from faelles import By, argumenter, vand

ap = argumenter(__doc__)
ap.add_argument('--kvalitet', default='high'); ap.add_argument('--model', default='gpt-image-2')
ap.add_argument('--samtidige', type=int, default=3); ap.add_argument('--til-linje', type=int, help='stop efter denne skrå linje (til prøver)'); ap.add_argument('--vandgraense', type=float, default=.97)
args = ap.parse_args(); by = By(args.by)
C, O = by.celle, by.overlap
NOEGLE = os.environ.get('OPENAI_API_KEY', 'proxy-injected')
maske = cv2.imread(str(by.ud / 'vand.png'), cv2.IMREAD_GRAYSCALE)
assert maske is not None, 'kør vand.py først'

PROMPT = """Redraw this oblique aerial photo of a Danish city as a clean, hand-illustrated isometric city map tile.
This is a faithful tracing job, not a creative one: keep every building, roof, street, courtyard, car park,
lawn, tree, quay and waterline in exactly the same position, shape, size and perspective as in the photo.
The tile must line up pixel-for-pixel with its neighbours, so do not move, add, remove, merge or crop
anything, and keep the content running all the way to every edge with no border, frame or margin.
Never invent features. Keep each surface what it is: asphalt stays asphalt, a car park stays an open paved
car park with faint bay markings, a flat grey roof stays a flat grey roof, a red tile roof stays red tile.
Dark flat roofs, shadows and asphalt are NOT water.
{vand}{naboer}Style: crisp detailed illustration like a modern miniature city game - clean straight building edges, tidy
roofs in their real colours, simplified but recognisable facades with rows of windows, soft even daylight
with gentle short shadows, lush green trees as rounded clumps, light warm-grey streets and paving.
Remove blur, cars, people and photographic noise. No text, no labels, no logos."""
VAND = """All open water in the input has already been replaced by its final flat teal illustration. Reproduce
that teal area exactly as it is, with the same outline and colour, and draw nothing on it.
"""
NABO = """The strip along the {kanter} of the input is NOT a photo: it is already finished illustration, copied from
the neighbouring tile. Reproduce that strip unchanged, and continue its exact colours, line work, level of
detail and brightness seamlessly into the rest of the tile so that no join is visible.
"""


def vandudsnit(k, r):
    x, y = by.hjoerne(k, r)
    return maske[y:y + C, x:x + C] > 0, vand(x, y, C, C)


def tegn(k, r):
    ud = by.fil(by.tegnet, k, r)
    raa = cv2.imread(str(by.fil(by.raa, k, r)))
    er_vand, flade = vandudsnit(k, r)
    if er_vand.mean() >= args.vandgraense:
        cv2.imwrite(str(ud), flade); print(f'celle {k},{r}: kun vand, ingen tegning'); return 0
    forlaeg = raa.copy(); forlaeg[er_vand] = flade[er_vand]
    kanter, ref = [], np.zeros((C, C), bool)
    if k > 0 and by.fil(by.tegnet, k - 1, r).exists():
        forlaeg[:, :O] = cv2.imread(str(by.fil(by.tegnet, k - 1, r)))[:, -O:]; ref[:, :O] = True; kanter.append('left edge')
    if r > 0 and by.fil(by.tegnet, k, r - 1).exists():
        forlaeg[:O, :] = cv2.imread(str(by.fil(by.tegnet, k, r - 1)))[-O:, :]; ref[:O, :] = True; kanter.append('top edge')
    prompt = PROMPT.format(vand=VAND if er_vand.any() else '',
                           naboer=NABO.format(kanter=' and '.join(kanter)) if kanter else '')
    png = cv2.imencode('.png', forlaeg)[1].tobytes()
    for forsoeg in range(1, 5):
        try:
            svar = requests.post('https://api.openai.com/v1/images/edits', headers={'Authorization': f'Bearer {NOEGLE}'},
                                 data={'model': args.model, 'prompt': prompt, 'size': f'{C}x{C}', 'quality': args.kvalitet},
                                 files={'image': (f'{k}_{r}.png', png, 'image/png')}, timeout=600)
        except requests.RequestException as fejl:
            print(f'celle {k},{r}: forsøg {forsoeg} mistede forbindelsen ({type(fejl).__name__})'); time.sleep(8 * forsoeg); continue
        if svar.ok:
            break
        print(f'celle {k},{r}: forsøg {forsoeg} fejlede: {svar.status_code} {svar.text[:200]}')
        if svar.status_code < 500 and svar.status_code != 429: return None
        time.sleep(8 * forsoeg)
    else:
        return None
    j = svar.json()
    img = cv2.imdecode(np.frombuffer(base64.b64decode(j['data'][0]['b64_json']), np.uint8), cv2.IMREAD_COLOR)
    if img.shape[:2] != (C, C): img = cv2.resize(img, (C, C), interpolation=cv2.INTER_AREA)
    # Tilpas farvetonen til de naboer, der allerede er tegnet (målt i den fælles stribe, uden for vandet).
    maal = ref & ~er_vand
    if maal.sum() > 5000:
        a, b = img[maal].astype(np.float32), forlaeg[maal].astype(np.float32)
        forst = np.clip(b.std(0) / np.maximum(a.std(0), 1), .85, 1.18)
        img = np.clip((img.astype(np.float32) - a.mean(0)) * forst + b.mean(0), 0, 255).astype(np.uint8)
    cv2.imwrite(str(ud), img)
    print(f"celle {k},{r}: tegnet ({'med ' + ' + '.join(kanter) if kanter else 'uden naboer'})", flush=True)
    return j.get('usage', {}).get('output_tokens', 0)


by.tegnet.mkdir(parents=True, exist_ok=True)
tokens, billeder, fejl = 0, 0, 0
# Celler på samme skrå linje (k + r) afhænger ikke af hinanden og kan tegnes samtidig.
for d in range(by.kol + by.raek - 1):
    if args.til_linje is not None and d > args.til_linje: break
    runde = [(k, r) for k, r in by.celler() if k + r == d and (not args.kun or args.kun == f'{k},{r}')
             and (args.forfra or not by.fil(by.tegnet, k, r).exists())]
    with ThreadPoolExecutor(args.samtidige) as pulje:
        for res in pulje.map(lambda kr: tegn(*kr), runde):
            if res is None: fejl += 1
            elif res: tokens += res; billeder += 1
    if fejl: break  # naboerne mangler, så det giver ikke mening at fortsætte
with open(by.ud / 'forbrug.jsonl', 'a') as f:
    f.write(json.dumps({'tid': time.strftime('%F %T'), 'model': args.model, 'kvalitet': args.kvalitet,
                        'billeder': billeder, 'output_tokens': tokens}) + '\n')
print(f'\n{billeder} celler tegnet af modellen, {tokens} output-tokens, {fejl} fejl.')
raise SystemExit(1 if fejl else 0)

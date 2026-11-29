#!/usr/bin/env python3
"""Trin 3: gentegn de rå celler som illustration med OpenAI's billedmodel.

Alle celler tegnes efter samme stilbillede, så farver, streg og detaljegrad bliver ens; kanterne flettes
bagefter i mosaik.py. Vand er på forhånd udfyldt med den faste vandflade, og celler
der næsten kun er vand, sendes slet ikke til modellen.
Nøgle: OPENAI_API_KEY i miljøet (eller en proxy der selv sætter Authorization).
"""
import base64, json, os, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2, requests
from faelles import By, ROOT, argumenter, vand
from ret import maal, godkendt

ap = argumenter(__doc__)
ap.add_argument('--kvalitet', default='high'); ap.add_argument('--model', default='gpt-image-2')
ap.add_argument('--samtidige', type=int, default=3); ap.add_argument('--forsoeg', type=int, default=3, help='hvor mange gange en celle højst tegnes for at bestå kvalitetskontrollen'); ap.add_argument('--nabokant', action='store_true', help='læg naboernes kant ind i forlægget (giver knæk i cellen; frarådes)'); ap.add_argument('--til-linje', type=int, help='stop efter denne skrå linje (til prøver)'); ap.add_argument('--vandgraense', type=float, default=.97)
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
{vand}{naboer}{stil}Style: crisp detailed illustration like a modern miniature city game - clean straight building edges, tidy
roofs in their real colours, simplified but recognisable facades with rows of windows, soft even daylight
with gentle short shadows, lush green trees as rounded clumps, light warm-grey streets and paving.
Remove blur, cars, people and photographic noise. No text, no labels, no logos."""
VAND = """All open water in the input has already been replaced by its final flat teal illustration. Reproduce
that teal area exactly as it is, with the same outline and colour, and draw nothing on it.
"""
STIL = """The second image is a STYLE REFERENCE only, showing another part of the same map. Match its colour palette,
saturation, brightness, line weight, sharpness and level of detail exactly, so both look like parts of one
drawing. Do not copy any of its content.
"""
NABO = """The strip along the {kanter} of the input is NOT a photo: it is already finished illustration, copied from
the neighbouring tile. Reproduce that strip unchanged, and continue its exact colours, line work, level of
detail and brightness seamlessly into the rest of the tile so that no join is visible.
"""


def stilfil():
    """Stilbilledet, som alle celler tegnes efter: byens eget (byer/<by>/stil.png) eller den første tegnede celle."""
    egen = ROOT / 'byer' / by.slug / 'stil.png'
    return egen if egen.exists() else by.ud / 'stil.png'


def vandudsnit(k, r):
    x, y = by.hjoerne(k, r)
    return maske[y:y + C, x:x + C] > 0, vand(x, y, C, C)


def tegn_en(k, r, med_stil):
    """Ét forsøg på at tegne cellen. -> (billede, tokens), (None, 0) ved fejl, eller ('vand', 0)."""
    ud = by.fil(by.tegnet, k, r)
    raa = cv2.imread(str(by.fil(by.raa, k, r)))
    er_vand, flade = vandudsnit(k, r)
    if er_vand.mean() >= args.vandgraense:
        cv2.imwrite(str(ud), flade); print(f'celle {k},{r}: kun vand, ingen tegning'); return 'vand', 0
    forlaeg = raa.copy(); forlaeg[er_vand] = flade[er_vand]
    kanter, ref = [], np.zeros((C, C), bool)
    if args.nabokant and k > 0 and by.fil(by.tegnet, k - 1, r).exists():
        forlaeg[:, :O] = cv2.imread(str(by.fil(by.tegnet, k - 1, r)))[:, -O:]; ref[:, :O] = True; kanter.append('left edge')
    if args.nabokant and r > 0 and by.fil(by.tegnet, k, r - 1).exists():
        forlaeg[:O, :] = cv2.imread(str(by.fil(by.tegnet, k, r - 1)))[-O:, :]; ref[:O, :] = True; kanter.append('top edge')
    stil = stilfil() if med_stil and stilfil().exists() else None
    prompt = PROMPT.format(vand=VAND if er_vand.any() else '', stil=STIL if stil else '',
                           naboer=NABO.format(kanter=' and '.join(kanter)) if kanter else '')
    png = cv2.imencode('.png', forlaeg)[1].tobytes()
    billeder = [('image[]', (f'{k}_{r}.png', png, 'image/png'))]
    if stil: billeder.append(('image[]', ('stil.png', stil.read_bytes(), 'image/png')))
    for forsoeg in range(1, 5):
        try:
            svar = requests.post('https://api.openai.com/v1/images/edits', headers={'Authorization': f'Bearer {NOEGLE}'},
                                 data={'model': args.model, 'prompt': prompt, 'size': f'{C}x{C}', 'quality': args.kvalitet},
                                 files=billeder, timeout=600)
        except requests.RequestException as fejl:
            print(f'celle {k},{r}: forsøg {forsoeg} mistede forbindelsen ({type(fejl).__name__})'); time.sleep(8 * forsoeg); continue
        if svar.ok:
            break
        print(f'celle {k},{r}: forsøg {forsoeg} fejlede: {svar.status_code} {svar.text[:200]}')
        if svar.status_code < 500 and svar.status_code != 429: return None, 0
        time.sleep(8 * forsoeg)
    else:
        return None, 0
    j = svar.json()
    img = cv2.imdecode(np.frombuffer(base64.b64decode(j['data'][0]['b64_json']), np.uint8), cv2.IMREAD_COLOR)
    if img.shape[:2] != (C, C): img = cv2.resize(img, (C, C), interpolation=cv2.INTER_AREA)
    # Tilpas farvetonen til de naboer, der allerede er tegnet (målt i den fælles stribe, uden for vandet).
    maal = ref & ~er_vand
    if maal.sum() > 5000:
        a, b = img[maal].astype(np.float32), forlaeg[maal].astype(np.float32)
        forst = np.clip(b.std(0) / np.maximum(a.std(0), 1), .85, 1.18)
        img = np.clip((img.astype(np.float32) - a.mean(0)) * forst + b.mean(0), 0, 255).astype(np.uint8)
    return img, j.get('usage', {}).get('output_tokens', 0)


def tegn(k, r):
    """Tegn cellen, kontrollér den mod fotoet, og prøv igen, hvis modellen har digtet eller skubbet indholdet.
    Det bedste forsøg gemmes. Celler, der mest er vand, tegnes uden stilbillede, fordi modellen ellers
    kopierer stilbilledets huse ud i vandet."""
    ud = by.fil(by.tegnet, k, r)
    raa = cv2.imread(str(by.fil(by.raa, k, r)))
    er_vand, _ = vandudsnit(k, r)
    tokens, bedst = 0, None
    for forsoeg in range(1, args.forsoeg + 1):
        img, t = tegn_en(k, r, med_stil=er_vand.mean() < .4)
        if isinstance(img, str): return 0
        if img is None: break
        tokens += t
        m = maal(raa, img, er_vand)
        if bedst is None or (godkendt(m), m['lighed'] - m['flytning'] / 200) > (godkendt(bedst[1]), bedst[1]['lighed'] - bedst[1]['flytning'] / 200): bedst = (img, m)
        if godkendt(m): break
        print(f"celle {k},{r}: forsøg {forsoeg} dumpede (lighed {m['lighed']}, flytning {m['flytning']} px)", flush=True)
    if bedst is None: return None
    img, m = bedst
    cv2.imwrite(str(ud), img)
    if not stilfil().exists() and er_vand.mean() < .1: cv2.imwrite(str(by.ud / 'stil.png'), img)
    print(f"celle {k},{r}: tegnet (lighed {m['lighed']}, flytning {m['flytning']} px{'' if godkendt(m) else ' - DUMPET, bedste forsøg gemt'})", flush=True)
    return tokens or 1


by.tegnet.mkdir(parents=True, exist_ok=True)
tokens, billeder, fejl = 0, 0, 0
mangler = [(k, r) for k, r in by.celler() if (not args.kun or f'{k},{r}' in args.kun.split())
           and (args.forfra or not by.fil(by.tegnet, k, r).exists())]
if args.nabokant:   # celler på samme skrå linje afhænger ikke af hinanden
    runder = [[c for c in mangler if sum(c) == d] for d in range(by.kol + by.raek - 1)]
elif stilfil().exists():
    runder = [mangler]
else:               # tegn først én celle, der bliver stilbillede for resten
    land = sorted(mangler, key=lambda c: (vandudsnit(*c)[0].mean() > .1, abs(c[0] - by.kol // 2) + abs(c[1] - by.raek // 2)))
    runder = [land[:1], land[1:]]
for d, runde in enumerate(runder):
    if args.til_linje is not None and d > args.til_linje: break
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

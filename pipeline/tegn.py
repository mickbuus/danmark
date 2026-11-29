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
from ret import maal, godkendt, ret

ap = argumenter(__doc__)
ap.add_argument('--kvalitet', default='high'); ap.add_argument('--model', default='gpt-image-2')
ap.add_argument('--samtidige', type=int, default=3); ap.add_argument('--forsoeg', type=int, default=3, help='hvor mange gange en celle højst tegnes for at bestå kvalitetskontrollen'); ap.add_argument('--til-linje', type=int, help='stop efter denne skrå linje (til prøver)'); ap.add_argument('--vandgraense', type=float, default=.97)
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
{vand}{stil}Style: crisp detailed illustration like a modern miniature city game - clean straight building edges, tidy
roofs in their real colours, simplified but recognisable facades with rows of windows, soft even daylight
with gentle short shadows, lush green trees as rounded clumps, light warm-grey streets and paving.
Remove blur, cars, people and photographic noise. No text, no labels, no logos."""
VAND = """All open water in the input has already been replaced by its final flat teal illustration. Reproduce
that teal area exactly as it is, with the same outline and colour, and draw nothing on it. Where teal meets
land it is a man-made harbour quay: keep that edge exactly where it is, straight and hard-edged with sharp
corners. Do not add rocks, plants, grass, beach, steps or basins along it, and do not round its corners.
"""
STIL = """The second image is a STYLE REFERENCE only, showing another part of the same map. Match its colour palette,
saturation, brightness, line weight, sharpness and level of detail exactly, so both look like parts of one
drawing. Do not copy any of its content.
"""

def stilfil():
    """Stilbilledet, som alle celler tegnes efter: byens eget (byer/<by>/stil.png) eller den første tegnede celle."""
    egen = ROOT / 'byer' / by.slug / 'stil.png'
    return egen if egen.exists() else by.ud / 'stil.png'


def udsnit(x, y):
    """Råfoto, vandmaske og vandflade for et vindue på celle-størrelse med øverste venstre hjørne i (x, y)."""
    return raamosaik()[y:y + C, x:x + C], maske[y:y + C, x:x + C] > 0, vand(x, y, C, C)


_raa = []
def raamosaik():
    """Alle rå celler sat sammen, så et vindue kan lægges hvor som helst (ikke kun på cellegitteret)."""
    if not _raa:
        m = np.zeros((by.hoejde, by.bredde, 3), np.uint8)
        for k, r in by.celler():
            x, y = by.hjoerne(k, r); m[y:y + C, x:x + C] = cv2.imread(str(by.fil(by.raa, k, r)))
        _raa.append(m)
    return _raa[0]


def vindue(k, r):
    """Hvor cellen skal tegnes fra. Normalt cellen selv. Er den mest vand, skubbes vinduet ind over land:
    en smal landstribe i et hav af vand får modellen til at digte, mens samme stribe tegnes fint, når
    vinduet også rummer byen bagved."""
    x, y = by.hjoerne(k, r)
    if (maske[y:y + C, x:x + C] > 0).mean() < .6: return x, y
    bedst = (1.0, x, y)
    for dy in range(-768, 769, 128):
        for dx in range(-768, 769, 128):
            nx, ny = x + dx, y + dy
            if nx < 0 or ny < 0 or nx + C > by.bredde or ny + C > by.hoejde: continue
            if abs(dx) > C - 300 or abs(dy) > C - 300: continue            # skal stadig dække en god del af cellen
            land_i_cellen = (maske[y:y + C, x:x + C] == 0)
            daekket = np.zeros((C, C), bool); daekket[max(dy, 0):C + min(dy, 0), max(dx, 0):C + min(dx, 0)] = True
            if (land_i_cellen & ~daekket).sum() > 0.02 * max(land_i_cellen.sum(), 1): continue   # al cellens land skal med
            andel = (maske[ny:ny + C, nx:nx + C] > 0).mean()
            if andel < bedst[0] - 1e-6: bedst = (andel, nx, ny)
    return bedst[1], bedst[2]


def tegn_en(raa, er_vand, flade, navn, med_stil):
    """Ét forsøg på at tegne et vindue. -> (billede, tokens) eller (None, 0) ved fejl."""
    forlaeg = raa.copy(); forlaeg[er_vand] = flade[er_vand]
    stil = stilfil() if med_stil and stilfil().exists() else None
    prompt = PROMPT.format(vand=VAND if er_vand.any() else '', stil=STIL if stil else '')
    billeder = [('image[]', (f'{navn}.png', cv2.imencode('.png', forlaeg)[1].tobytes(), 'image/png'))]
    if stil: billeder.append(('image[]', ('stil.png', stil.read_bytes(), 'image/png')))
    for forsoeg in range(1, 5):
        try:
            svar = requests.post('https://api.openai.com/v1/images/edits', headers={'Authorization': f'Bearer {NOEGLE}'},
                                 data={'model': args.model, 'prompt': prompt, 'size': f'{C}x{C}', 'quality': args.kvalitet},
                                 files=billeder, timeout=600)
        except requests.RequestException as fejl:
            print(f'celle {navn}: forsøg {forsoeg} mistede forbindelsen ({type(fejl).__name__})'); time.sleep(8 * forsoeg); continue
        if svar.ok:
            break
        print(f'celle {navn}: forsøg {forsoeg} fejlede: {svar.status_code} {svar.text[:200]}')
        if svar.status_code < 500 and svar.status_code != 429: return None, 0
        time.sleep(8 * forsoeg)
    else:
        return None, 0
    j = svar.json()
    img = cv2.imdecode(np.frombuffer(base64.b64decode(j['data'][0]['b64_json']), np.uint8), cv2.IMREAD_COLOR)
    if img.shape[:2] != (C, C): img = cv2.resize(img, (C, C), interpolation=cv2.INTER_AREA)
    return img, j.get('usage', {}).get('output_tokens', 0)


def tegn(k, r):
    """Tegn cellen, kontrollér den mod fotoet, og prøv igen, hvis modellen har digtet eller skubbet indholdet.
    Det bedste forsøg gemmes."""
    ud, navn = by.fil(by.tegnet, k, r), f'{k},{r}'
    cx, cy = by.hjoerne(k, r)
    if (maske[cy:cy + C, cx:cx + C] > 0).mean() >= args.vandgraense:
        cv2.imwrite(str(ud), vand(cx, cy, C, C)); print(f'celle {navn}: kun vand, ingen tegning'); return 0
    vx, vy = vindue(k, r)
    raa, er_vand, flade = udsnit(vx, vy)
    tokens, bedst = 0, None
    for forsoeg in range(1, args.forsoeg + 1):
        img, t = tegn_en(raa, er_vand, flade, navn, med_stil=er_vand.mean() < .4)
        if img is None: break
        tokens += t
        m = maal(raa, img, er_vand)
        if bedst is None or (godkendt(m), m['lighed'] - m['flytning'] / 200) > (godkendt(bedst[1]), bedst[1]['lighed'] - bedst[1]['flytning'] / 200): bedst = (img, m)
        if godkendt(m): break
        print(f"celle {navn}: forsøg {forsoeg} dumpede (lighed {m['lighed']}, flytning {m['flytning']} px)", flush=True)
    if bedst is None: return None
    img, m = bedst
    forskudt = (vx, vy) != (cx, cy)
    if forskudt:
        # Vinduet rettes på plads efter fotoet, og den del, der ligger i cellen, lægges ind på en vandflade.
        rettet, ok = ret(raa, img)
        celle = vand(cx, cy, C, C)
        dx, dy = vx - cx, vy - cy
        ys, xs = slice(max(dy, 0), C + min(dy, 0)), slice(max(dx, 0), C + min(dx, 0))
        ys2, xs2 = slice(max(-dy, 0), C + min(-dy, 0)), slice(max(-dx, 0), C + min(-dx, 0))
        del_, gyldig = celle[ys, xs], ok[ys2, xs2] & (maske[cy:cy + C, cx:cx + C][ys, xs] == 0)
        del_[gyldig] = rettet[ys2, xs2][gyldig]
        img = celle
    cv2.imwrite(str(ud), img)
    if not stilfil().exists() and er_vand.mean() < .1: cv2.imwrite(str(by.ud / 'stil.png'), img)
    print(f"celle {navn}: tegnet{' fra vindue forskudt ' + str((vx - cx, vy - cy)) if forskudt else ''} (lighed {m['lighed']}, flytning {m['flytning']} px"
          f"{'' if godkendt(m) else ' - DUMPET, bedste forsøg gemt'})", flush=True)
    return tokens or 1


by.tegnet.mkdir(parents=True, exist_ok=True)
tokens, billeder, fejl = 0, 0, 0
mangler = [(k, r) for k, r in by.celler() if (not args.kun or f'{k},{r}' in args.kun.split())
           and (args.forfra or not by.fil(by.tegnet, k, r).exists())]
if stilfil().exists():
    runder = [mangler]
else:               # tegn først én celle, der bliver stilbillede for resten
    land = sorted(mangler, key=lambda c: ((maske[by.hjoerne(*c)[1]:by.hjoerne(*c)[1] + C, by.hjoerne(*c)[0]:by.hjoerne(*c)[0] + C] > 0).mean() > .1,
                                          abs(c[0] - by.kol // 2) + abs(c[1] - by.raek // 2)))
    runder = [land[:1], land[1:]]
for d, runde in enumerate(runder):
    if args.til_linje is not None and d > args.til_linje: break
    with ThreadPoolExecutor(args.samtidige) as pulje:
        for res in pulje.map(lambda kr: tegn(*kr), runde):
            if res is None: fejl += 1
            elif res: tokens += res; billeder += 1
    if fejl: break
with open(by.ud / 'forbrug.jsonl', 'a') as f:
    f.write(json.dumps({'tid': time.strftime('%F %T'), 'model': args.model, 'kvalitet': args.kvalitet,
                        'billeder': billeder, 'output_tokens': tokens}) + '\n')
print(f'\n{billeder} celler tegnet af modellen, {tokens} output-tokens, {fejl} fejl.')
raise SystemExit(1 if fejl else 0)

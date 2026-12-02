#!/usr/bin/env python3
"""Trin 4: sæt de tegnede celler sammen til én mosaik.

Hver tegnet celle rettes først på plads efter sit rå foto (se ret.py), fordi billedmodellen forskyder
indholdet lidt. Derefter lægges cellerne på i rækkefølge. Hvor en ny celle overlapper det, der allerede ligger, findes det snit gennem
overlapsstriben, hvor de to tegninger ligner hinanden mest. Detaljer klippes skarpt dér, mens farvetonen
glider blødt over. Til sidst lægges den faste vandflade ind efter vandmasken.
Resultat: out/<by>/kort.png og en lille kort.jpg til gennemsyn.
"""
import numpy as np, cv2
from faelles import By, argumenter, vand
from ret import ret
import ret as _ret
from pathlib import Path
RET_FIL = Path(_ret.__file__)

ap = argumenter(__doc__); ap.add_argument('--kilde', default='tegnet')
args = ap.parse_args(); by = By(args.by)
C, O = by.celle, by.overlap
KANT = O // 4


def snit(forskel, ny_ok, gl_ok):
    """Billigste vej fra øverst til nederst gennem en stribe (rækker x O). Giver kolonnen pr. række.
    Til venstre for snittet bruges det gamle, til højre det nye - så snittet skal ligge, hvor begge har indhold."""
    h, w = forskel.shape
    pris = forskel.copy()
    pris[:, :KANT] += 1e4; pris[:, w - KANT:] += 1e4  # hold helst snittet væk fra stribens kanter, så overgangen kan være blød
    mangler_ny = np.cumsum((~ny_ok)[:, ::-1], 1)[:, ::-1]                     # ugyldige nye pixels til højre for snittet
    mangler_gl = np.c_[np.zeros((h, 1)), np.cumsum(~gl_ok, 1)[:, :-1]]         # ugyldige gamle pixels til venstre for snittet
    pris += 1e6 * (mangler_ny + mangler_gl)
    for y in range(1, h):
        f = pris[y - 1]
        pris[y] += np.minimum(f, np.minimum(np.r_[np.inf, f[:-1]], np.r_[f[1:], np.inf]))
    vej = np.zeros(h, int); vej[-1] = pris[-1].argmin()
    for y in range(h - 2, -1, -1):
        x = vej[y + 1]; a, b = max(x - 1, 0), min(x + 2, w)
        vej[y] = a + pris[y, a:b].argmin()
    return vej


def forskel(a, b):
    d = ((a.astype(np.float32) - b.astype(np.float32)) ** 2).sum(2)
    return cv2.GaussianBlur(d, (0, 0), 2) + 1  # +1: foretræk korte, rolige snit når alt er ens


_dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
UDLOEB = 220    # så langt ind i cellen klinger tilpasningen til naboen ud


def tilpas(ny, gl, ok):
    """Træk den nye celle det sidste stykke på plads efter det, der allerede ligger i overlappet.
    Bruges til de få pixels, cellerne stadig er uenige om (fx hvor to forskellige fotos mødes).
    `ok` er de pixels, hvor både den nye celle og det gamle har rigtigt indhold."""
    felt, vaegt = np.zeros((C, C, 2), np.float32), np.zeros((C, C, 1), np.float32)
    graa = lambda b: cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    udloeb = np.clip(1 - (np.arange(C, dtype=np.float32) - O) / UDLOEB, 0, 1)      # 1 i overlappet, 0 længere inde

    def maalt(a, b, m, lodret):   # glat flytning fra a til b, kun regnet ud fra pixels med rigtigt indhold
        f = _dis.calc(graa(a), graa(b), None); m = m.astype(np.float32)[..., None]
        # Meget glat på langs af sømmen (ellers bliver lige gader bølgede), mindre på tværs.
        sx, sy = (16, 90) if lodret else (90, 16)
        glat = lambda v: cv2.GaussianBlur(v, (0, 0), sigmaX=sx, sigmaY=sy)
        return glat(f * m) / np.maximum(glat(m)[..., None] if glat(m).ndim == 2 else glat(m), .05)

    if ok[:, :O].mean() > .3:
        f = maalt(gl[:, :O], ny[:, :O], ok[:, :O], True)
        kant = cv2.GaussianBlur(f[:, O - 32:].mean(1, keepdims=True), (1, 0), 40, sigmaY=40)   # meget rolig på langs
        hel = np.repeat(kant, C, 1); hel[:, :O] = f
        w = np.repeat(udloeb[None, :, None], C, 0); felt += hel * w; vaegt += w
    if ok[:O, :].mean() > .3:
        f = maalt(gl[:O, :], ny[:O, :], ok[:O, :], False)
        kant = cv2.GaussianBlur(f[O - 32:, :].mean(0, keepdims=True), (0, 1), 40, sigmaY=0.1)
        hel = np.repeat(kant, C, 0); hel[:O, :] = f
        w = np.repeat(udloeb[:, None, None], C, 1); felt += hel * w; vaegt += w
    if not vaegt.any(): return ny
    felt = cv2.GaussianBlur(np.clip(felt / np.maximum(vaegt, 1), -12, 12), (0, 0), 8)
    yy, xx = np.mgrid[0:C, 0:C].astype(np.float32)
    return cv2.remap(ny, xx + felt[..., 0], yy + felt[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def blaagroen(billede):
    """Pixels i vandfladens farve."""
    ref = cv2.cvtColor(vand(0, 0, 64, 64).mean((0, 1), keepdims=True).astype(np.uint8), cv2.COLOR_BGR2LAB)[0, 0].astype(np.int16)
    d = np.abs(cv2.cvtColor(billede, cv2.COLOR_BGR2LAB).astype(np.int16) - ref)
    return (d[..., 0] < 45) & (d[..., 1] < 14) & (d[..., 2] < 14)


BAAND = 1024


def laeg_vand(kort, raa_maske):
    """Læg den faste vandflade ind. Fotoets vandkant bestemmer, hvor der er vand - modellen kan finde på at
    tegne huse ude i fjorden, og de skal dækkes. Lige ved kajen (få pixels) følger vandet dog modellens egen
    tegnede kant, så kaj og vand mødes uden hak og lyse rande."""
    h, w = kort.shape[:2]
    # Kajkanter er lige. Fotoets vandkant rettes ud til rette linjer og rykkes få pixels ind over kajen, så den
    # dækker den ujævne rand, modellen tegner langs vandet.
    lige = np.zeros_like(raa_maske)
    for omrids in cv2.findContours(raa_maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        cv2.fillPoly(lige, [cv2.approxPolyDP(omrids, 7, True)], 255)
    raa_maske = cv2.dilate(lige, np.ones((17, 17), np.uint8))
    naer = cv2.dilate(raa_maske, np.ones((13, 13), np.uint8)) > 0
    # I bånd på BAAND rækker: et samlet kort (16.256 x 18.048 px) har ikke plads i hukommelsen som hele float-billeder.
    blaa = np.zeros((h, w), bool)
    for y in range(0, h, BAAND): blaa[y:y + BAAND] = blaagroen(kort[y:y + BAAND])
    m = ((raa_maske > 0) | (blaa & naer)).astype(np.uint8)
    n, maerker = cv2.connectedComponents(m, connectivity=4)
    med = np.zeros(n, bool); med[np.unique(maerker[raa_maske > 0])] = True; med[0] = False
    maske = cv2.morphologyEx(med[maerker].astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    cv2.imwrite(str(by.ud / 'vand-tegnet.png'), maske)
    a8 = cv2.GaussianBlur(maske, (0, 0), 1.2)
    for y in range(0, h, BAAND):      # vandfladen afhænger kun af de globale koordinater, så båndene mødes uden kant
        a = (a8[y:y + BAAND].astype(np.float32) / 255)[..., None]; hb = a.shape[0]
        kort[y:y + hb] = (kort[y:y + hb] * (1 - a) + vand(0, y, w, hb).astype(np.float32) * a).astype(np.uint8)
    return kort


rettet = by.ud / 'rettet'; rettet.mkdir(exist_ok=True)


def hent_celle(k, r):
    """Den tegnede celle, rettet på plads efter sit rå foto (gemmes, så det kun regnes én gang)."""
    f, g, raa = by.fil(by.ud / args.kilde, k, r), by.fil(rettet, k, r), by.fil(by.raa, k, r)
    if args.kilde != 'tegnet': return cv2.imread(str(f)), np.ones((C, C), bool)
    if not (g.exists() and g.stat().st_mtime >= max(f.stat().st_mtime, RET_FIL.stat().st_mtime)):
        x, y = by.hjoerne(k, r)
        er_vand = vandmaske is not None and (vandmaske[y:y + C, x:x + C] > 0).mean() > .5
        ud, ok = (cv2.imread(str(f)), np.ones((C, C), bool)) if er_vand else ret(cv2.imread(str(raa)), cv2.imread(str(f)))   # vand har intet at rette efter
        cv2.imwrite(str(g), np.dstack([ud, ok.astype(np.uint8) * 255]))    # gyldig-masken gemmes som gennemsigtighed
    bgra = cv2.imread(str(g), cv2.IMREAD_UNCHANGED)
    return bgra[..., :3], bgra[..., 3] > 0


vandmaske = cv2.imread(str(by.ud / 'vand.png'), cv2.IMREAD_GRAYSCALE)
kort = np.zeros((by.hoejde, by.bredde, 3), np.uint8)
lagt = np.zeros((by.hoejde, by.bredde), bool)      # her ligger der noget
godt = np.zeros((by.hoejde, by.bredde), bool)      # ... og det er rigtigt indhold, ikke udfyldning
antal = 0
for k, r in by.celler():
    f = by.fil(by.ud / args.kilde, k, r)
    if not f.exists(): continue
    x, y = by.hjoerne(k, r)
    gl = kort[y:y + C, x:x + C]; findes = lagt[y:y + C, x:x + C]; gl_ok = godt[y:y + C, x:x + C]
    ny, ny_ok = hent_celle(k, r)
    ny = tilpas(ny, gl, ny_ok & gl_ok) if findes.any() else ny
    m = np.ones((C, C), np.float32)  # 1 = brug den nye celle
    if findes[:, :O].all():          # venstre nabo: lodret snit
        vej = snit(forskel(ny[:, :O], gl[:, :O]), ny_ok[:, :O], gl_ok[:, :O])
        m[:, :O] *= (np.arange(O)[None, :] >= vej[:, None])
    if findes[:O, :].all():          # nabo foroven: vandret snit
        vej = snit(forskel(ny[:O, :], gl[:O, :]).T, ny_ok[:O, :].T, gl_ok[:O, :].T)
        m[:O, :] *= (np.arange(O)[:, None] >= vej[None, :])
    m[findes & gl_ok & ~ny_ok] = 0   # brug aldrig udfyldning, hvor der allerede ligger rigtigt indhold
    # To lag: detaljer klippes skarpt (ingen dobbeltkonturer), mens farvetonen glider blødt over
    # (ingen streger i rolige flader som græs og asfalt).
    skarp = cv2.GaussianBlur(m, (0, 0), 2.5)[..., None]
    bloed = cv2.GaussianBlur(m, (0, 0), KANT / 3)[..., None]
    skarp[~findes] = 1; bloed[~findes] = 1
    nyf = ny.astype(np.float32); glf = np.where(findes[..., None], gl, ny).astype(np.float32)
    ny_tone, gl_tone = cv2.GaussianBlur(nyf, (0, 0), 12), cv2.GaussianBlur(glf, (0, 0), 12)
    ud = (nyf - ny_tone) * skarp + (glf - gl_tone) * (1 - skarp) + ny_tone * bloed + gl_tone * (1 - bloed)
    kort[y:y + C, x:x + C] = np.clip(ud, 0, 255).astype(np.uint8)
    godt[y:y + C, x:x + C] = np.where(skarp[..., 0] > .5, ny_ok, gl_ok & findes)
    lagt[y:y + C, x:x + C] = True; antal += 1


# Samlet kort (fx Aalborg + Nørresundby): et andet, allerede samlet kort lægges ind på sin plads, oven på de lokale
# celler. Dets egen mosaik uden vand bruges (out/<by>/kort-uden-vand.png, lavet af mosaik.py --by <by>), så vandet
# bagefter lægges ud én gang over det hele i ét mønster. Langs kanten blødes det ud over UDBLOED px inde på det
# indlagte korts område; i vandet ses skellet ikke, fordi vandfladen ligger over. skel.png viser skellene.
UDBLOED = 150
skel = np.zeros((by.hoejde, by.bredde), np.uint8)
for navn, s in by.cfg.get('samlet', {}).items():
    if 'x' not in s or args.kilde != 'tegnet': continue
    andet = By(s['by']); ind = cv2.imread(str(andet.ud / 'kort-uden-vand.png'))
    assert ind is not None, f'kør mosaik.py --by {s["by"]} først'
    bb = andet.beskaer; ind = ind[bb:ind.shape[0] - bb, bb:ind.shape[1] - bb]
    x0, y0 = s['x'] + by.beskaer, s['y'] + by.beskaer          # i dette korts ubeskårne pixels
    h, w = ind.shape[:2]
    # kun den del, der ligger inden for kortet
    a0, b0 = max(x0, 0), max(y0, 0); a1, b1 = min(x0 + w, by.bredde), min(y0 + h, by.hoejde)
    ind = ind[b0 - y0:b1 - y0, a0 - x0:a1 - x0]
    yy, xx = np.mgrid[b0:b1, a0:a1].astype(np.float32)
    afstand = np.minimum.reduce([xx - x0, x0 + w - 1 - xx, yy - y0, y0 + h - 1 - yy])
    t = np.clip(afstand / UDBLOED, 0, 1); alfa = (t * t * (3 - 2 * t))[..., None]      # blød S-kurve
    under = kort[b0:b1, a0:a1].astype(np.float32)
    # hvor der ikke ligger en lokal celle under, bruges det indlagte kort fuldt ud
    alfa = np.where(lagt[b0:b1, a0:a1, None], alfa, 1.0)
    kort[b0:b1, a0:a1] = np.clip(ind * alfa + under * (1 - alfa), 0, 255).astype(np.uint8)
    lagt[b0:b1, a0:a1] = True
    skel[b0:b1, a0:a1] = np.where((alfa[..., 0] > 0) & (alfa[..., 0] < 1), 255, 0).astype(np.uint8)
    print(f'{navn}: lagt ind ved ({x0}, {y0}), {w} x {h} px, udblødt over {UDBLOED} px')
if skel.any(): cv2.imwrite(str(by.ud / 'skel.png'), skel)

if vandmaske is not None and args.kilde == 'tegnet':
    cv2.imwrite(str(by.ud / 'kort-uden-vand.png'), kort)
    kort = laeg_vand(kort, vandmaske)
navn = 'kort' if args.kilde == 'tegnet' else args.kilde
cv2.imwrite(str(by.ud / f'{navn}.png'), kort)
cv2.imwrite(str(by.ud / f'{navn}.jpg'), cv2.resize(kort, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(f'{antal} celler -> {by.ud / (navn + ".png")} ({by.bredde}x{by.hoejde})')

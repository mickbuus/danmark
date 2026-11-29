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

ap = argumenter(__doc__); ap.add_argument('--kilde', default='tegnet')
args = ap.parse_args(); by = By(args.by)
C, O = by.celle, by.overlap
KANT = O // 4


def snit(forskel):
    """Billigste vej fra øverst til nederst gennem en stribe (rækker x O). Giver kolonnen pr. række."""
    h, w = forskel.shape
    pris = forskel.copy()
    pris[:, :KANT] = pris[:, w - KANT:] = 1e12  # hold snittet væk fra stribens kanter, så overgangen kan være blød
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


def tilpas(ny, gl, findes):
    """Træk den nye celle det sidste stykke på plads efter det, der allerede ligger i overlappet.
    Bruges til de få pixels, cellerne stadig er uenige om (fx hvor to forskellige fotos mødes)."""
    felt, vaegt = np.zeros((C, C, 2), np.float32), np.zeros((C, C, 1), np.float32)
    graa = lambda b: cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    udloeb = np.clip(1 - (np.arange(C, dtype=np.float32) - O) / UDLOEB, 0, 1)      # 1 i overlappet, 0 længere inde
    if findes[:, :O].all():
        f = cv2.GaussianBlur(_dis.calc(graa(gl[:, :O]), graa(ny[:, :O]), None), (0, 0), 10)
        hel = np.repeat(cv2.GaussianBlur(f[:, O - 24:].mean(1, keepdims=True), (0, 0), 10), C, 1); hel[:, :O] = f
        w = np.repeat(udloeb[None, :, None], C, 0); felt += hel * w; vaegt += w
    if findes[:O, :].all():
        f = cv2.GaussianBlur(_dis.calc(graa(gl[:O, :]), graa(ny[:O, :]), None), (0, 0), 10)
        hel = np.repeat(cv2.GaussianBlur(f[O - 24:, :].mean(0, keepdims=True), (0, 0), 10), C, 0); hel[:O, :] = f
        w = np.repeat(udloeb[:, None, None], C, 1); felt += hel * w; vaegt += w
    if not vaegt.any(): return ny
    felt = np.clip(felt / np.maximum(vaegt, 1), -24, 24)
    yy, xx = np.mgrid[0:C, 0:C].astype(np.float32)
    return cv2.remap(ny, xx + felt[..., 0], yy + felt[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


rettet = by.ud / 'rettet'; rettet.mkdir(exist_ok=True)


def hent_celle(k, r):
    """Den tegnede celle, rettet på plads efter sit rå foto (gemmes, så det kun regnes én gang)."""
    f, g, raa = by.fil(by.ud / args.kilde, k, r), by.fil(rettet, k, r), by.fil(by.raa, k, r)
    if args.kilde != 'tegnet': return cv2.imread(str(f))
    if g.exists() and g.stat().st_mtime >= f.stat().st_mtime: return cv2.imread(str(g))
    x, y = by.hjoerne(k, r)
    er_vand = vandmaske is not None and (vandmaske[y:y + C, x:x + C] > 0).mean() > .5
    ud = cv2.imread(str(f)) if er_vand else ret(cv2.imread(str(raa)), cv2.imread(str(f)))   # vandflader har intet at rette efter
    cv2.imwrite(str(g), ud)
    return ud


vandmaske = cv2.imread(str(by.ud / 'vand.png'), cv2.IMREAD_GRAYSCALE)
kort = np.zeros((by.hoejde, by.bredde, 3), np.uint8)
lagt = np.zeros((by.hoejde, by.bredde), bool)
antal = 0
for k, r in by.celler():
    f = by.fil(by.ud / args.kilde, k, r)
    if not f.exists(): continue
    x, y = by.hjoerne(k, r)
    gl = kort[y:y + C, x:x + C]; findes = lagt[y:y + C, x:x + C]
    ny = tilpas(hent_celle(k, r), gl, findes)
    m = np.ones((C, C), np.float32)  # 1 = brug den nye celle
    if findes[:, :O].all():          # venstre nabo: lodret snit
        vej = snit(forskel(ny[:, :O], gl[:, :O]))
        m[:, :O] *= (np.arange(O)[None, :] >= vej[:, None])
    if findes[:O, :].all():          # nabo foroven: vandret snit
        vej = snit(forskel(ny[:O, :], gl[:O, :]).T)
        m[:O, :] *= (np.arange(O)[:, None] >= vej[None, :])
    # To lag: detaljer klippes skarpt (ingen dobbeltkonturer), mens farvetonen glider blødt over
    # (ingen streger i rolige flader som græs og asfalt).
    skarp = cv2.GaussianBlur(m, (0, 0), 2.5)[..., None]
    bloed = cv2.GaussianBlur(m, (0, 0), KANT / 3)[..., None]
    skarp[~findes] = 1; bloed[~findes] = 1
    nyf = ny.astype(np.float32); glf = np.where(findes[..., None], gl, ny).astype(np.float32)
    ny_tone, gl_tone = cv2.GaussianBlur(nyf, (0, 0), 12), cv2.GaussianBlur(glf, (0, 0), 12)
    ud = (nyf - ny_tone) * skarp + (glf - gl_tone) * (1 - skarp) + ny_tone * bloed + gl_tone * (1 - bloed)
    kort[y:y + C, x:x + C] = np.clip(ud, 0, 255).astype(np.uint8)
    lagt[y:y + C, x:x + C] = True; antal += 1

maske = vandmaske
if maske is not None and args.kilde == 'tegnet':
    # Træk masken lidt ind og gør overgangen blød, så modellens egen tegning af kajkanten bliver stående.
    a = (cv2.GaussianBlur(cv2.erode(maske, np.ones((17, 17), np.uint8)), (0, 0), 5).astype(np.float32) / 255)[..., None]
    kort = (kort * (1 - a) + vand(0, 0, by.bredde, by.hoejde).astype(np.float32) * a).astype(np.uint8)
navn = 'kort' if args.kilde == 'tegnet' else args.kilde
cv2.imwrite(str(by.ud / f'{navn}.png'), kort)
cv2.imwrite(str(by.ud / f'{navn}.jpg'), cv2.resize(kort, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(f'{antal} celler -> {by.ud / (navn + ".png")} ({by.bredde}x{by.hoejde})')

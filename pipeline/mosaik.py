#!/usr/bin/env python3
"""Trin 4: sæt de tegnede celler sammen til én mosaik.

Cellerne lægges på i rækkefølge. Hvor en ny celle overlapper det, der allerede ligger, findes det snit gennem
overlapsstriben, hvor de to tegninger ligner hinanden mest. Detaljer klippes skarpt dér, mens farvetonen
glider blødt over. Til sidst lægges den faste vandflade ind efter vandmasken.
Resultat: out/<by>/kort.png og en lille kort.jpg til gennemsyn.
"""
import numpy as np, cv2
from faelles import By, argumenter, vand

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


kort = np.zeros((by.hoejde, by.bredde, 3), np.uint8)
lagt = np.zeros((by.hoejde, by.bredde), bool)
antal = 0
for k, r in by.celler():
    f = by.fil(by.ud / args.kilde, k, r)
    if not f.exists(): continue
    ny = cv2.imread(str(f)); x, y = by.hjoerne(k, r)
    gl = kort[y:y + C, x:x + C]; findes = lagt[y:y + C, x:x + C]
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

maske = cv2.imread(str(by.ud / 'vand.png'), cv2.IMREAD_GRAYSCALE)
if maske is not None and args.kilde == 'tegnet':
    # Træk masken lidt ind og gør overgangen blød, så modellens egen tegning af kajkanten bliver stående.
    a = (cv2.GaussianBlur(cv2.erode(maske, np.ones((17, 17), np.uint8)), (0, 0), 5).astype(np.float32) / 255)[..., None]
    kort = (kort * (1 - a) + vand(0, 0, by.bredde, by.hoejde).astype(np.float32) * a).astype(np.uint8)
navn = 'kort' if args.kilde == 'tegnet' else args.kilde
cv2.imwrite(str(by.ud / f'{navn}.png'), kort)
cv2.imwrite(str(by.ud / f'{navn}.jpg'), cv2.resize(kort, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(f'{antal} celler -> {by.ud / (navn + ".png")} ({by.bredde}x{by.hoejde})')

#!/usr/bin/env python3
"""Trin 4: sæt de tegnede celler sammen til én mosaik.

Hver tegnet celle rettes først på plads efter sit rå foto (se ret.py), fordi billedmodellen forskyder
indholdet lidt. Derefter lægges cellerne på i rækkefølge. Hvor en ny celle overlapper det, der allerede ligger, findes det snit gennem
overlapsstriben, hvor de to tegninger ligner hinanden mest. Detaljer klippes skarpt dér, mens farvetonen
glider blødt over. Til sidst lægges den faste vandflade ind efter vandmasken.

Alt sker bånd for bånd, så kortet kan være meget større end hukommelsen (hele Aalborg: ca. 96.000 x 77.000 px):
cellerne lægges række for række på et lærred, der er én celle højt; når en række celler er lagt, er dens øverste
`skridt` rækker færdige og sendes videre til indlæg (samlede kort), vand og til sidst blokke.FliseSkriver.
Resultat: out/<by>/kort-fliser/ (tabsfri PNG-fliser af det beskårne kort), som fliser.py laver zoomfliser af.
Små kort kan også gemmes som ét billede med --kort-png (kort.png) og --uden-vand-png (kort-uden-vand.png, bruges,
når kortet skal lægges ind i et samlet kort).
"""
import numpy as np, cv2
from faelles import By, argumenter, vand
from blokke import FliseSkriver
from ret import ret
import ret as _ret
from pathlib import Path
RET_FIL = Path(_ret.__file__)

ap = argumenter(__doc__); ap.add_argument('--kilde', default='tegnet')
ap.add_argument('--fyld-raa', action='store_true',
                help='brug det rå skråfoto, hvor en celle endnu ikke er tegnet (så kortet kan udgives, mens det tegnes)')
ap.add_argument('--kort-png', action='store_true', help='gem også hele kortet som out/<by>/kort.png (kun små kort)')
ap.add_argument('--uden-vand-png', action='store_true', help='gem kortet uden vand som kort-uden-vand.png (kun små kort)')
args = ap.parse_args(); by = By(args.by)
C, O = by.celle, by.overlap
KANT = O // 4
MARGEN = 256     # vandet regnes i vinduer med så mange rækkers margen. Naboskabsoperationerne rækker under 30 px, men
                 # om en vandkant hænger sammen med vandfladen, kan afgøres længere væk (64: 6.147 px afveg fra et
                 # helt kort, 256: 286 px og højst 9 gråtoner)
SMAA = 400e6     # kort op til så mange pixels må holdes helt i hukommelsen (vandmasken i fuld opløsning, kort.png)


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


class Vand:
    """Vandmasken og de udrettede kajkanter. Små kort bruger vand.png i fuld opløsning (præcis som før); store kort
    bruger vand-kvart.png fra vand.py (kvart opløsning, som vand.py regner i), og kajkanterne findes af den."""

    def __init__(self):
        fuld, kvart = by.ud / 'vand.png', by.ud / 'vand-kvart.png'
        self.fuld = self.kvart = self.poly = None
        if fuld.exists() and (by.bredde * by.hoejde <= SMAA or not kvart.exists()):
            self.fuld = cv2.imread(str(fuld), cv2.IMREAD_GRAYSCALE)
            omrids = cv2.findContours(self.fuld, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
        elif kvart.exists():
            self.kvart = cv2.imread(str(kvart), cv2.IMREAD_GRAYSCALE)
            omrids = [np.round((o.astype(np.float32) + .5) * 4 - .5).astype(np.int32)
                      for o in cv2.findContours(self.kvart, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]]
        else:
            return
        # Kajkanter er lige. Fotoets vandkant rettes ud til rette linjer (én gang for hele kortet, så linjerne er de
        # samme på tværs af vinduerne) og rykkes få pixels ind over kajen (vand_vindue), så de dækker den ujævne rand,
        # modellen tegner langs vandet.
        self.poly = [cv2.approxPolyDP(o, 7, True) for o in omrids]
        self.ramme = [(int(p[:, 0, 1].min()), int(p[:, 0, 1].max())) for p in self.poly]

    def andel(self, x, y):
        """Andel vand i cellen med øverste venstre hjørne (x, y)."""
        if self.fuld is not None: return (self.fuld[y:y + C, x:x + C] > 0).mean()
        if self.kvart is not None: return (self.kvart[y // 4:(y + C) // 4, x // 4:(x + C) // 4] > 0).mean()
        return 0.0

    def lige(self, y0, y1):
        """De udrettede vandflader i rækkerne [y0, y1), fuld bredde."""
        ud = np.zeros((y1 - y0, by.bredde), np.uint8)
        for p, (a, b) in zip(self.poly, self.ramme):
            if b >= y0 and a < y1: cv2.fillPoly(ud, [p - np.array([0, y0], np.int32)], 255)
        return ud


def vand_vindue(kort_v, y0):
    """Vandmasken for et vindue af kortet (rækkerne y0.., fuld bredde). Lige ved kajen (få pixels) følger vandet
    modellens egen tegnede kant, så kaj og vand mødes uden hak og lyse rande."""
    raa_maske = cv2.dilate(V.lige(y0, y0 + len(kort_v)), np.ones((17, 17), np.uint8))
    naer = cv2.dilate(raa_maske, np.ones((13, 13), np.uint8)) > 0
    m = ((raa_maske > 0) | (blaagroen(kort_v) & naer)).astype(np.uint8)
    n, maerker = cv2.connectedComponents(m, connectivity=4)
    med = np.zeros(n, bool); med[np.unique(maerker[raa_maske > 0])] = True; med[0] = False
    return cv2.morphologyEx(med[maerker].astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))


rettet = by.ud / 'rettet'; rettet.mkdir(exist_ok=True)


def hent_celle(k, r):
    """Den tegnede celle, rettet på plads efter sit rå foto (gemmes, så det kun regnes én gang).
    Med --fyld-raa: det rå foto, hvis cellen ikke er tegnet endnu (sorte huller uden foto regnes ikke som indhold)."""
    f, g, raa = by.fil(by.ud / args.kilde, k, r), by.fil(rettet, k, r), by.fil(by.raa, k, r)
    if args.kilde != 'tegnet': return cv2.imread(str(f)), np.ones((C, C), bool)
    if not f.exists():
        foto = cv2.imread(str(raa))
        return foto, foto.max(2) > 8
    if not (g.exists() and g.stat().st_mtime >= max(f.stat().st_mtime, RET_FIL.stat().st_mtime)):
        x, y = by.hjoerne(k, r)
        er_vand = V.andel(x, y) > .5
        ud, ok = (cv2.imread(str(f)), np.ones((C, C), bool)) if er_vand else ret(cv2.imread(str(raa)), cv2.imread(str(f)))   # vand har intet at rette efter
        cv2.imwrite(str(g), np.dstack([ud, ok.astype(np.uint8) * 255]))    # gyldig-masken gemmes som gennemsigtighed
    bgra = cv2.imread(str(g), cv2.IMREAD_UNCHANGED)
    return bgra[..., :3], bgra[..., 3] > 0


def laeg_celle(lag, lagt, godt, x, k, r):
    """Læg celle k, r på lærredet (lag, lagt og godt er lærredets C rækker; x er cellens venstre kant)."""
    gl = lag[:, x:x + C]; findes = lagt[:, x:x + C]; gl_ok = godt[:, x:x + C]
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
    lag[:, x:x + C] = np.clip(ud, 0, 255).astype(np.uint8)
    godt[:, x:x + C] = np.where(skarp[..., 0] > .5, ny_ok, gl_ok & findes)
    lagt[:, x:x + C] = True


# Samlet kort (fx Aalborg + Nørresundby): et andet, allerede samlet kort lægges ind på sin plads, oven på de lokale
# celler. Dets egen mosaik uden vand bruges (out/<by>/kort-uden-vand.png, lavet af mosaik.py --by <by> --uden-vand-png),
# så vandet bagefter lægges ud én gang over det hele i ét mønster. Langs kanten blødes det ud over UDBLOED px inde på
# det indlagte korts område; i vandet ses skellet ikke, fordi vandfladen ligger over. skel-kvart.png viser skellene.
UDBLOED = 150
indlaeg = []
for navn, s in by.cfg.get('samlet', {}).items():
    if 'x' not in s or args.kilde != 'tegnet': continue
    andet = By(s['by']); ind = cv2.imread(str(andet.ud / 'kort-uden-vand.png'))
    assert ind is not None, f'kør mosaik.py --by {s["by"]} --uden-vand-png først'
    bb = andet.beskaer; ind = ind[bb:ind.shape[0] - bb, bb:ind.shape[1] - bb]
    indlaeg.append((navn, ind, s['x'] + by.beskaer, s['y'] + by.beskaer))   # hjørne i dette korts ubeskårne pixels
    print(f'{navn}: lægges ind ved ({s["x"] + by.beskaer}, {s["y"] + by.beskaer}), {ind.shape[1]} x {ind.shape[0]} px, '
          f'udblødt over {UDBLOED} px')
skel = np.zeros((by.hoejde // 4, by.bredde // 4), np.uint8) if indlaeg else None


def laeg_ind(baand, lagt, y0):
    """Læg de indlagte kort ind i båndet (rækkerne y0.., fuld bredde)."""
    for navn, ind, x0, iy0 in indlaeg:
        h, w = ind.shape[:2]
        a0, a1 = max(x0, 0), min(x0 + w, by.bredde)
        b0, b1 = max(iy0, y0), min(iy0 + h, y0 + len(baand))
        if b1 <= b0 or a1 <= a0: continue
        yy, xx = np.mgrid[b0:b1, a0:a1].astype(np.float32)
        afstand = np.minimum.reduce([xx - x0, x0 + w - 1 - xx, yy - iy0, iy0 + h - 1 - yy])
        t = np.clip(afstand / UDBLOED, 0, 1); alfa = (t * t * (3 - 2 * t))[..., None]      # blød S-kurve
        under = baand[b0 - y0:b1 - y0, a0:a1].astype(np.float32)
        # hvor der ikke ligger en lokal celle under, bruges det indlagte kort fuldt ud
        alfa = np.where(lagt[b0 - y0:b1 - y0, a0:a1, None], alfa, 1.0)
        stk = ind[b0 - iy0:b1 - iy0, a0 - x0:a1 - x0]
        baand[b0 - y0:b1 - y0, a0:a1] = np.clip(stk * alfa + under * (1 - alfa), 0, 255).astype(np.uint8)
        lagt[b0 - y0:b1 - y0, a0:a1] = True
        s = np.where((alfa[..., 0] > 0) & (alfa[..., 0] < 1), 255, 0).astype(np.uint8)
        q = skel[b0 // 4:b1 // 4, a0 // 4:a1 // 4]
        q[:] = np.maximum(q, cv2.resize(s, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_NEAREST))


class Udgang:
    """Modtager de færdige rækker (med vand): skriver fliserne og evt. kort.png."""

    def __init__(self):
        b = by.beskaer
        self.skriver = FliseSkriver(by.ud / 'kort-fliser', by.bredde - 2 * b, by.hoejde - 2 * b)
        self.hel = np.zeros((by.hoejde, by.bredde, 3), np.uint8) if args.kort_png else None

    def baand(self, y0, rk):
        b = by.beskaer
        if self.hel is not None: self.hel[y0:y0 + len(rk)] = rk
        a, z = max(y0, b), min(y0 + len(rk), by.hoejde - b)
        if z > a: self.skriver.baand(a - b, rk[a - y0:z - y0, b:by.bredde - b])

    def slut(self):
        meta = self.skriver.slut()
        if self.hel is not None:
            cv2.imwrite(str(by.ud / ('kort.png' if args.kilde == 'tegnet' else f'{args.kilde}.png')), self.hel)
        return meta


class VandStroem:
    """Lægger vandet på båndene. Vandmasken i en række afhænger af MARGEN rækker over og under, så rækkerne holdes
    tilbage, til rækkerne nedenunder er kommet. Vandfladen afhænger kun af de globale koordinater, så båndene mødes
    uden kant."""

    def __init__(self, ud):
        self.ud, self.buf, self.tbuf, self.start, self.faerdig = ud, None, None, 0, 0
        self.aktiv = V.poly is not None and args.kilde == 'tegnet'
        self.maske = np.zeros((by.hoejde // 4, by.bredde // 4), np.uint8) if self.aktiv else None

    def baand(self, y0, rk, tilladt):
        """tilladt: hvor der må lægges vand (tegnet land og rene vandceller ved siden af det, se vand_tilladt)."""
        if not self.aktiv: self.ud.baand(y0, rk); return
        self.buf = rk.copy() if self.buf is None else np.concatenate([self.buf, rk])
        self.tbuf = tilladt.copy() if self.tbuf is None else np.concatenate([self.tbuf, tilladt])
        if y0 + len(rk) - MARGEN > self.faerdig: self._behandl(y0 + len(rk) - MARGEN)

    def _behandl(self, til):
        """Læg vand på rækkerne [faerdig, til) og send dem videre."""
        v0 = max(self.faerdig - MARGEN, self.start)          # vinduets første række (med margen foroven)
        vindue = self.buf[v0 - self.start:]
        maske = vand_vindue(vindue, v0)
        maske[~self.tbuf[v0 - self.start:]] = 0               # intet vand, hvor landet omkring ikke er tegnet endnu
        a, z = self.faerdig - v0, til - v0                    # de rækker i vinduet, der gøres færdige nu
        a8 = cv2.GaussianBlur(maske, (0, 0), 1.2)[a:z]
        a8[~self.tbuf[v0 - self.start:][a:z]] = 0
        rk = vindue[a:z].copy()
        for x in range(0, by.bredde, 8192):
            al = (a8[:, x:x + 8192].astype(np.float32) / 255)[..., None]
            rk[:, x:x + 8192] = (rk[:, x:x + 8192] * (1 - al) + vand(x, self.faerdig, al.shape[1], len(rk)).astype(np.float32) * al).astype(np.uint8)
        q = self.maske[self.faerdig // 4:til // 4]
        if len(q): q[:] = cv2.resize(maske[a:z], (q.shape[1], q.shape[0]), interpolation=cv2.INTER_AREA)
        self.ud.baand(self.faerdig, rk)
        self.faerdig = til
        behold = max(self.faerdig - MARGEN, self.start)       # rækker over margenen smides ud
        self.buf = self.buf[behold - self.start:]; self.tbuf = self.tbuf[behold - self.start:]; self.start = behold

    def slut(self):
        if self.aktiv and self.faerdig < by.hoejde: self._behandl(by.hoejde)
        if self.maske is not None: cv2.imwrite(str(by.ud / 'vand-tegnet-kvart.png'), self.maske)
        return self.ud.slut()


if (args.kort_png or args.uden_vand_png) and by.bredde * by.hoejde > SMAA:
    raise SystemExit('--kort-png og --uden-vand-png er kun til små kort; brug out/<by>/kort-fliser/')
V = Vand()
stroem = VandStroem(Udgang())
uden_vand = np.zeros((by.hoejde, by.bredde, 3), np.uint8) if args.uden_vand_png else None

lag = np.zeros((C, by.bredde, 3), np.uint8)         # lærredet: én celle højt, fuld bredde
lagt = np.zeros((C, by.bredde), bool)               # her ligger der noget
godt = np.zeros((C, by.bredde), bool)               # ... og det er rigtigt indhold, ikke udfyldning


def vand_tilladt():
    """Celler, hvor der må lægges vand, selv om de ikke er tegnet: rene vandceller (sprunget over af tegningen, listet
    i out/<by>/vandceller.txt), der har en tegnet celle højst 2 celler væk. Så bliver fjorden mellem tegnede bredder
    vand, mens fjord og søer ude i det, der endnu ikke er tegnet, ikke står alene i det sorte. Det tegnede land (og
    indlagte kort) må altid have vand."""
    fil = by.ud / 'vandceller.txt'
    if not fil.exists(): return set()
    vandceller = {tuple(map(int, c.split('_'))) for c in fil.read_text().split()}
    tegnet = {(k, r) for k, r in by.celler() if by.fil(by.ud / args.kilde, k, r).exists()}
    for navn, ind, x0, iy0 in indlaeg:      # celler under et indlagt kort tæller som tegnede
        h, w = ind.shape[:2]
        tegnet |= {(k, r) for k, r in by.celler() if k * S < x0 + w and k * S + C > x0 and r * S < iy0 + h and r * S + C > iy0}
    return {(k, r) for k, r in vandceller
            if any((k + dk, r + dr) in tegnet for dk in range(-2, 3) for dr in range(-2, 3))}


S = by.skridt
VAND_OK = vand_tilladt()
if VAND_OK: print(f'vand også i {len(VAND_OK)} rene vandceller ved siden af det tegnede')
antal = antal_raa = 0
for r in range(by.raek):
    for k in range(by.kol):
        if not by.fil(by.ud / args.kilde, k, r).exists():
            if not (args.fyld_raa and args.kilde == 'tegnet' and by.fil(by.raa, k, r).exists()): continue
            antal_raa += 1
        laeg_celle(lag, lagt, godt, k * S, k, r); antal += 1
    y0 = r * S
    n = C if r == by.raek - 1 else S                  # de rækker, der nu er færdige (ved den sidste række: det hele)
    baand, baand_lagt = lag[:n].copy(), lagt[:n].copy()
    laeg_ind(baand, baand_lagt, y0)
    if uden_vand is not None: uden_vand[y0:y0 + n] = baand
    tilladt = baand_lagt.copy()
    for k, rr in VAND_OK:
        a, b = max(rr * S, y0), min(rr * S + C, y0 + n)
        if b > a: tilladt[a - y0:b - y0, k * S:k * S + C] = True
    stroem.baand(y0, baand, tilladt)
    # rul lærredet: de nederste O rækker overlapper den næste række celler
    lag[:O] = lag[S:S + O]; lag[O:] = 0
    lagt[:O] = lagt[S:S + O]; lagt[O:] = False
    godt[:O] = godt[S:S + O]; godt[O:] = False
    if (r + 1) % 10 == 0: print(f'  række {r + 1}/{by.raek}', flush=True)

meta = stroem.slut()
if skel is not None and skel.any(): cv2.imwrite(str(by.ud / 'skel-kvart.png'), skel)
if uden_vand is not None: cv2.imwrite(str(by.ud / 'kort-uden-vand.png'), uden_vand)
if antal_raa: print(f'heraf {antal_raa} rå skråfotos, hvor der endnu ikke er tegnet')
print(f'{antal} celler -> {by.ud / "kort-fliser"} ({meta["bredde"]} x {meta["hoejde"]} beskåret, udgave {meta["udgave"]})')

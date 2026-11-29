"""Retter en tegnet celle tilbage på plads efter dens rå foto.

Billedmodellen bevarer ikke geometrien præcist: indholdet bliver ofte skaleret eller skubbet nogle procent.
Her måles, hvor hvert punkt i det rå foto er endt i tegningen, og tegningen trækkes tilbage, så gader og
bygninger igen ligger, hvor de gør i fotoet - og dermed også passer med nabocellerne.
"""
import numpy as np, cv2

_dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
_clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))


def _graa(img):
    return _clahe.apply(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))


def flytning(raa, tegnet):
    """Felt (h, w, 2): for hvert punkt i det rå foto, hvor langt væk det ligger i tegningen."""
    h, w = raa.shape[:2]
    f = _dis.calc(_graa(raa), _graa(tegnet), None)
    # Grundbevægelsen (skalering, drejning, forskydning) findes robust fra et net af målepunkter ...
    ys, xs = np.mgrid[16:h:32, 16:w:32]
    fra = np.c_[xs.ravel(), ys.ravel()].astype(np.float32)
    til = fra + f[ys.ravel(), xs.ravel()]
    A, inde = cv2.estimateAffine2D(fra, til, method=cv2.RANSAC, ransacReprojThreshold=6)
    if A is None: return np.zeros((h, w, 2), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grund = np.dstack([A[0, 0] * xx + A[0, 1] * yy + A[0, 2] - xx, A[1, 0] * xx + A[1, 1] * yy + A[1, 2] - yy]).astype(np.float32)
    # ... og resten er en blød, lokal rest. Den måles igen efter grundrettelsen, glattes kraftigt og begrænses.
    forrettet = cv2.remap(tegnet, xx + grund[..., 0], yy + grund[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    rest = _dis.calc(_graa(raa), _graa(forrettet), None)
    rest = np.dstack([cv2.medianBlur(np.ascontiguousarray(rest[..., i]), 5) for i in (0, 1)])
    rest = np.clip(cv2.GaussianBlur(rest, (0, 0), 56), -14, 14)   # kun brede, rolige rettelser - ellers bliver lige linjer bølgede
    return (grund + rest).astype(np.float32)


def ret(raa, tegnet):
    """-> (rettet billede, gyldig-maske). Masken er False dér, hvor rettelsen måtte hente indhold uden for
    tegningen; de steder skal dækkes af nabocellen."""
    h, w = raa.shape[:2]
    f = flytning(raa, tegnet)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mx, my = xx + f[..., 0], yy + f[..., 1]
    # rest-feltet er målt i det forrettede billede; for små rester er summen en god tilnærmelse
    ud = cv2.remap(tegnet, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    gyldig = (mx >= 2) & (my >= 2) & (mx <= w - 3) & (my <= h - 3)
    return ud, gyldig


def _kanter(b, n):
    g = cv2.GaussianBlur(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), (0, 0), 3).astype(np.float32)
    k = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return cv2.resize(k, (n, n), interpolation=cv2.INTER_AREA)


def maal(raa, tegnet, er_vand):
    """Hvor tro er tegningen mod fotoet? -> {lighed, flytning}
    lighed: hvor godt tegningens kanter følger fotoets på land (1 = ens, 0 = intet til fælles). Lave tal
            betyder, at modellen har digtet.
    flytning: hvor langt modellen har skubbet indholdet (pixels, median). Store tal efterlader huller i kanten."""
    h = raa.shape[0]
    f = flytning(raa, tegnet)
    rettet, _ = ret(raa, tegnet)
    land = cv2.dilate(er_vand.astype(np.uint8), np.ones((61, 61), np.uint8)) == 0
    l8 = cv2.resize(land.astype(np.uint8), (h // 8, h // 8), interpolation=cv2.INTER_NEAREST) > 0
    a, b = _kanter(raa, h // 8), _kanter(rettet, h // 8)
    lighed = float(np.corrcoef(a[l8], b[l8])[0, 1]) if l8.sum() > 200 else 1.0
    return {'lighed': round(lighed, 3), 'flytning': round(float(np.median(np.hypot(f[..., 0], f[..., 1]))), 1)}


LIGHED_MIN, FLYTNING_MAX = 0.3, 60


def godkendt(m):
    return m['lighed'] >= LIGHED_MIN and m['flytning'] <= FLYTNING_MAX

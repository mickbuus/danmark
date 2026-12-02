#!/usr/bin/env python3
"""Terrænhøjder til kortet: et gitter med terrænets højde (DVR90) i kortets flade pixels.

Kortet er en skrå parallelprojektion set mod nord (45°). Et jordpunkt (E, N) i højden z vises i
    x = (E - E0) / m + bredde/2,    y = y_flad - (z - z0) * cos(e) / m,    y_flad = hoejde/2 - (N - N0) * sin(e) / m
dvs. et punkt h meter over z0 ligger h * cos(e) / m pixels højere (ca. 6,6 px pr. meter ved 0,1075 m/px).
Gitteret giver z for hvert (x, y_flad), altså for hvert (E, N). Det bruges af raa.py (hvilket jordpunkt viser
kortpixel (x, y)?) og kan bruges af siden og live-tjenesten til at flytte busser og biler op, hvor terrænet er højt.

Kilder (nøglen "terraen" i byens config.json, fx {"kilde": "dhm-mappe", "mappe": "out/lager/dhm-terraen"}):
- "dhm-mappe": Danmarks Højdemodel, DHM/Terræn (Klimadatastyrelsen, CC BY 4.0) som GeoTIFF-filer i en mappe, som
  hentet fra Dataforsyningens downloadside (1 km-fliser i UTM32, 0,4 m). Den rigtige kilde: terræn uden huse og
  træer. Alle *.tif i mappen (også i undermapper) læses; de skal være i EPSG:25832.
- "dhm": samme model via Dataforsyningens WCS (dhm_wcs_DAF, dækning dhm_terraen) med DATAFORSYNINGEN_TOKEN.
  IKKE AFPRØVET: nøglen fik 403 fra alle Dataforsyningens WMS/WCS-tjenester (2/12).
- "copernicus": Copernicus DEM GLO-30 (ESA), 30 m, offentlige filer på AWS. KUN TIL AT AFPRØVE KODEN: det er en
  overflademodel, så huse og træer løfter "jorden" op til taghøjde i byen. Må ikke bruges til det rigtige kort.

Gemmer out/<by>/terraen.png (uint16: z = værdi * SKALA + NUL meter) og terraen.json (gitterets placering).
Gitteret dækker kortet plus MARGEN px hele vejen rundt, fordi højtliggende punkter vises højere end deres flade plads.
"""
import json, math, os
from pathlib import Path
import numpy as np, cv2

SKALA, NUL = 0.01, -10.0          # cm, fra -10 m (vandflader, kajkanter under kote 0) til ca. 645 m
MARGEN = 640                       # kortpixels uden for kortet (ved 60 m over z0 ligger terrænet ca. 400 px højere)
LAGER = Path(__file__).resolve().parent.parent / 'out' / 'lager' / 'terraen'


def _geo(by):
    from pyproj import Transformer
    c = by.cfg
    til_utm = Transformer.from_crs(4326, 25832, always_xy=True)
    E0, N0 = til_utm.transform(c['center']['lon'], c['center']['lat'])
    return E0, N0, c['center'].get('terraenDvr90', 0)


def jord_flad(by, x, y):
    """Flade kortpixels (ubeskåret mosaik) -> (E, N) i UTM32."""
    E0, N0, _ = _geo(by)
    return E0 + (x - by.bredde / 2) * by.m, N0 + (by.hoejde / 2 - y) * by.m / by.sin_e


class Terraen:
    """Gitteret for en by. z_flad(x, y_flad) -> højde; loes(x, y) -> (y_flad, z) for de jordpunkter, kortpixel
    (x, y) viser. Koordinater er i den ubeskårne mosaik."""

    def __init__(self, by):
        meta = json.loads((by.ud / 'terraen.json').read_text())
        self.g = meta['skridt']; self.ox, self.oy = meta['x0_ubeskaaret'], meta['y0_ubeskaaret']
        raa = cv2.imread(str(by.ud / 'terraen.png'), cv2.IMREAD_UNCHANGED)
        assert raa is not None and raa.dtype == np.uint16, 'kør terraen.py først'
        self.z = (raa.astype(np.float32) * SKALA + NUL)
        self.z0 = _geo(by)[2]
        self.k = math.cos(math.radians(by.cfg['elevationDeg'])) / by.m      # pixels pr. meter højde

    def z_flad(self, x, yf):
        mx = ((np.asarray(x, np.float32) - self.ox) / self.g).astype(np.float32)
        my = ((np.asarray(yf, np.float32) - self.oy) / self.g).astype(np.float32)
        s = mx.shape
        mx, my = mx.reshape(1, -1) if mx.ndim < 2 else mx, my.reshape(1, -1) if my.ndim < 2 else my
        ud = np.empty(mx.shape, np.float32)
        # cv2.remap tager højst 32767 kolonner ad gangen
        for i in range(0, mx.shape[1], 32000):
            ud[:, i:i + 32000] = cv2.remap(self.z, mx[:, i:i + 32000], my[:, i:i + 32000], cv2.INTER_LINEAR,
                                           borderMode=cv2.BORDER_REPLICATE)
        return ud.reshape(s)

    def loes(self, x, y, gentag=8):
        """Kortpixel (x, y) viser jordpunktet (x, y_flad) i højden z, hvor y = y_flad - (z - z0) * k."""
        y = np.asarray(y, np.float32); yf = y.copy()
        for _ in range(gentag):
            z = self.z_flad(x, yf)
            yf = y + (z - self.z0) * self.k
        return yf, self.z_flad(x, yf)


# ---------- kilder ----------

def _proev(a, col, row):
    """Bilineær værdi af rasteret a i (col, row) (rasterio-pixelkoordinater: heltal er pixelhjørner, så
    pixelcentrum ligger ved +0,5). cv2.remap tager højst 32.767 punkter ad gangen."""
    col, row = (np.ravel(col) - .5).astype(np.float32), (np.ravel(row) - .5).astype(np.float32)
    ud = np.empty(col.size, np.float32)
    for i in range(0, col.size, 32000):
        ud[i:i + 32000] = cv2.remap(a, col[i:i + 32000].reshape(1, -1), row[i:i + 32000].reshape(1, -1),
                                    cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()
    return ud


def _copernicus(lon, lat):
    """Højde (m) i punkterne fra Copernicus DEM GLO-30 (fliser på 1 x 1 grad, hentes og gemmes i out/lager)."""
    import rasterio, requests
    z = np.full(lon.shape, np.nan, np.float32)
    for la in range(int(math.floor(lat.min())), int(math.floor(lat.max())) + 1):
        for lo in range(int(math.floor(lon.min())), int(math.floor(lon.max())) + 1):
            navn = f'Copernicus_DSM_COG_10_N{la:02d}_00_E{lo:03d}_00_DEM'
            fil = LAGER / f'{navn}.tif'
            if not fil.exists():
                LAGER.mkdir(parents=True, exist_ok=True)
                print(f'  henter {navn} ...', flush=True)
                r = requests.get(f'https://copernicus-dem-30m.s3.amazonaws.com/{navn}/{navn}.tif', timeout=300)
                r.raise_for_status(); fil.write_bytes(r.content)
            inde = (lat >= la) & (lat < la + 1) & (lon >= lo) & (lon < lo + 1)
            if not inde.any(): continue
            with rasterio.open(fil) as ds:
                a = ds.read(1).astype(np.float32); inv = ~ds.transform
                col, row = inv * (lon[inde], lat[inde])
                z[inde] = _proev(a, col, row)
    return z


def _mappe(E, N, mappe):
    """Højde (m) fra GeoTIFF-filer i en mappe (DHM/Terræn fra downloadsiden, EPSG:25832). E og N er gitre, hvor E kun
    varierer langs kolonnerne og N kun langs rækkerne, så hver fil dækker en rektangulær del af gitteret."""
    import rasterio
    rod = Path(mappe) if Path(mappe).is_absolute() else Path(__file__).resolve().parent.parent / mappe
    filer = sorted(rod.rglob('*.tif')) + sorted(rod.rglob('*.tiff'))
    assert filer, f'ingen GeoTIFF-filer i {rod}'
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    z = np.full(E.shape, np.nan, np.float32)
    e, n = E[0, :], N[:, 0]                        # e stiger med kolonnen, n falder med rækken
    afstand = min(abs(e[1] - e[0]), abs(n[1] - n[0]))      # gitterets afstand i meter
    brugt = 0
    for f in filer:
        with rasterio.open(f) as ds:
            assert ds.crs is None or ds.crs.to_epsg() == 25832, f'{f.name}: forventede EPSG:25832, fik {ds.crs}'
            v, s, h, o = ds.bounds.left, ds.bounds.bottom, ds.bounds.right, ds.bounds.top
            k = np.nonzero((e >= v) & (e < h))[0]; r = np.nonzero((n >= s) & (n < o))[0]
            if not len(k) or not len(r): continue
            # Kun den del af filen, gitteret rammer, og kun i den opløsning, gitteret skal bruge (gennemsnit af
            # 0,4 m-pixels): en 10 x 10 km-blok er 25.000 x 25.000 px (2,5 GB) i fuld opløsning.
            vin = from_bounds(max(v, e[k].min() - 10), max(s, n[r].min() - 10), min(h, e[k].max() + 10),
                              min(o, n[r].max() + 10), ds.transform).round_offsets().round_lengths()
            faktor = max(1, int(afstand / 2 / abs(ds.transform.a)))
            form = (max(1, int(vin.height // faktor)), max(1, int(vin.width // faktor)))
            a = ds.read(1, window=vin, out_shape=form, resampling=Resampling.average, masked=True)
            a = a.filled(np.nan).astype(np.float32)
            tf = ds.window_transform(vin) * ds.window_transform(vin).scale(vin.width / form[1], vin.height / form[0])
            inv = ~tf
            col, row = inv * np.meshgrid(e[k], n[r])
            ny = _proev(a, col, row).reshape(len(r), len(k))
            blok = z[r[0]:r[-1] + 1, k[0]:k[-1] + 1]
            blok[:] = np.where(np.isnan(ny), blok, ny)        # hvor filerne overlapper, vinder den sidste med data
            brugt += 1
    print(f'  {brugt} af {len(filer)} filer dækker kortet')
    return z


def _dhm(E, N, oploesning=2.0):
    """Højde (m) i punkterne fra Danmarks Højdemodel, terræn, via Dataforsyningens WCS (GeoTIFF i UTM32).
    Hentes i stykker på højst 4000 x 4000 px og gemmes i out/lager."""
    import rasterio, requests, hashlib
    token = os.environ.get('DATAFORSYNINGEN_TOKEN')
    assert token, 'DATAFORSYNINGEN_TOKEN mangler (DHM kræver nøglen)'
    e0, e1 = math.floor(E.min() / 1000) * 1000 - 200, math.ceil(E.max() / 1000) * 1000 + 200
    n0, n1 = math.floor(N.min() / 1000) * 1000 - 200, math.ceil(N.max() / 1000) * 1000 + 200
    stk = 4000 * oploesning
    z = np.full(E.shape, np.nan, np.float32)
    for ea in np.arange(e0, e1, stk):
        for na in np.arange(n0, n1, stk):
            eb, nb = min(ea + stk, e1), min(na + stk, n1)
            fil = LAGER / f'dhm_{int(ea)}_{int(na)}_{int(eb)}_{int(nb)}_{oploesning:g}m.tif'
            if not fil.exists():
                LAGER.mkdir(parents=True, exist_ok=True)
                print(f'  henter DHM {int(ea)},{int(na)} ...', flush=True)
                r = requests.get('https://api.dataforsyningen.dk/dhm_wcs_DAF', timeout=600, params={
                    'service': 'WCS', 'version': '1.0.0', 'request': 'GetCoverage', 'coverage': 'dhm_terraen',
                    'crs': 'EPSG:25832', 'bbox': f'{ea},{na},{eb},{nb}', 'format': 'GTiff',
                    'width': int(round((eb - ea) / oploesning)), 'height': int(round((nb - na) / oploesning)), 'token': token})
                if r.status_code != 200 or r.content[:2] not in (b'II', b'MM'):
                    raise SystemExit(f'DHM svarede {r.status_code} ({r.content[:60]!r}); har nøglen adgang til '
                                     'højdemodellen? Brug ellers "kilde": "copernicus".')
                fil.write_bytes(r.content)
            inde = (E >= ea) & (E < eb) & (N >= na) & (N < nb)
            if not inde.any(): continue
            with rasterio.open(fil) as ds:
                a = ds.read(1).astype(np.float32); inv = ~ds.transform
                if ds.nodata is not None: a[a == ds.nodata] = np.nan
                col, row = inv * (E[inde], N[inde])
                z[inde] = _proev(a, col, row)
    return z


def lav(by, kilde=None, skridt=None, mappe=None):
    from pyproj import Transformer
    t = by.cfg.get('terraen') or {}
    kilde, g = kilde or t.get('kilde', 'dhm-mappe'), skridt or t.get('skridt', 16)
    assert MARGEN % g == 0 and by.beskaer % g == 0, 'skridt skal gå op i margen og beskæring'
    xs = np.arange(-MARGEN, by.bredde + MARGEN + 1, g, dtype=np.float64)
    ys = np.arange(-MARGEN, by.hoejde + MARGEN + 1, g, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys)
    E, N = jord_flad(by, X, Y)
    if kilde == 'copernicus':
        lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(E, N)
        z = _copernicus(lon, lat)
    elif kilde == 'dhm':
        z = _dhm(E, N)
    elif kilde == 'dhm-mappe':
        z = _mappe(E, N, mappe or t.get('mappe', 'out/lager/dhm-terraen'))
    else:
        raise SystemExit(f'ukendt terrænkilde: {kilde}')
    mangler = np.isnan(z)
    if mangler.any():      # huller (fx vand i DHM) fyldes med nærmeste kendte værdi
        print(f'  {mangler.mean():.1%} uden højde, fyldes fra naboerne')
        if mangler.mean() > .05 and kilde == 'dhm-mappe': print('  ADVARSEL: mappen dækker ikke hele kortet (inkl. margen); hent flere fliser')
        z[mangler] = 0
        z = cv2.inpaint(z, mangler.astype(np.uint8), 5, cv2.INPAINT_TELEA)
    v = np.clip(np.round((z - NUL) / SKALA), 0, 65535).astype(np.uint16)
    cv2.imwrite(str(by.ud / 'terraen.png'), v)
    b = by.beskaer
    meta = {'kilde': kilde, 'skridt': g, 'skala': SKALA, 'nul': NUL, 'z0': _geo(by)[2],
            'x0_ubeskaaret': -MARGEN, 'y0_ubeskaaret': -MARGEN,
            # til siden: gitterets punkt [0, 0] i det beskårne korts pixels
            'x0': -MARGEN - b, 'y0': -MARGEN - b, 'bredde': len(xs), 'hoejde': len(ys)}
    (by.ud / 'terraen.json').write_text(json.dumps(meta, indent=1) + '\n')
    print(f'terræn ({kilde}, hvert {g}. px): {np.nanmin(z):.1f} til {np.nanmax(z):.1f} m, '
          f'{len(xs)} x {len(ys)} -> {by.ud / "terraen.png"}')
    return meta


if __name__ == '__main__':
    from faelles import By, argumenter
    ap = argumenter(__doc__)
    ap.add_argument('--kilde', choices=['dhm-mappe', 'dhm', 'copernicus'], help='i stedet for kilden i config.json')
    ap.add_argument('--mappe', help='mappe med DHM/Terræn-GeoTIFF (til dhm-mappe)')
    ap.add_argument('--skridt', type=int, help='gitterets afstand i kortpixels (standard 16)')
    a = ap.parse_args(); by = By(a.by); by.ud.mkdir(parents=True, exist_ok=True)
    lav(by, a.kilde, a.skridt, a.mappe)

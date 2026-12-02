"""Fælles geometri og stier for flise-pipelinen.

En by er ét stort billede ("mosaikken") i en skrå parallelprojektion set mod nord. Det tegnes i celler på
`celle` x `celle` pixels, som overlapper deres naboer med `overlap` pixels, så kanterne kan flettes sammen.
"""
import argparse, json, math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


class By:
    def __init__(self, slug):
        self.slug = slug
        self.cfg = c = json.loads((ROOT / 'byer' / slug / 'config.json').read_text())
        self.celle, self.overlap = c['celle'], c['overlap']
        self.skridt = self.celle - self.overlap
        self.kol, self.raek = c['kolonner'], c['raekker']
        self.bredde = self.skridt * (self.kol - 1) + self.celle
        self.hoejde = self.skridt * (self.raek - 1) + self.celle
        self.m = c['meterPrPixel']
        self.sin_e = math.sin(math.radians(c['elevationDeg']))
        # Så mange pixels skæres af hele vejen rundt, før kortet lægges på hjemmesiden. Yderkanten har ingen
        # nabocelle at hente indhold fra, når en celle er rettet på plads, og bliver derfor udtværet.
        self.beskaer = c.get('beskaer', 0)
        self.ud = ROOT / 'out' / slug
        self.raa, self.tegnet = self.ud / 'raa', self.ud / 'tegnet'

    def celler(self):
        return [(k, r) for r in range(self.raek) for k in range(self.kol)]

    def hjoerne(self, k, r):
        """Cellens øverste venstre hjørne i mosaikkens pixelkoordinater."""
        return k * self.skridt, r * self.skridt

    def fil(self, mappe, k, r):
        return mappe / f'{k}_{r}.png'


def argumenter(beskrivelse):
    ap = argparse.ArgumentParser(description=beskrivelse)
    ap.add_argument('--by', default='aalborg')
    ap.add_argument('--kun', help='kun disse celler, fx 2,1 eller "2,1 3,1"')
    ap.add_argument('--forfra', action='store_true', help='lav også celler om, der allerede findes')
    return ap


def vand(x0, y0, w, h):
    """Tegnet vandflade (BGR) for et udsnit af mosaikken. Afhænger kun af de globale koordinater,
    så den er ens i alle celler og helt uden kanter."""
    x, y = np.meshgrid(np.arange(x0, x0 + w, dtype=np.float32), np.arange(y0, y0 + h, dtype=np.float32))
    v = np.zeros_like(x)
    for fx, fy, a in [(.0031, .0093, 2.2), (-.0057, .0131, 1.8), (.0113, .0071, 1.3), (-.0191, .0237, 1.0),
                      (.0277, .0419, .7), (-.0473, .0311, .5), (.0091, -.0613, .5)]:
        v += a * np.sin(x * fx * 6.283 + y * fy * 6.283 + 900 * fx)
    basis = np.array([128, 104, 24], np.float32)  # BGR: rolig blågrøn
    return np.clip(basis + v[..., None] * np.array([1.0, .9, .5], np.float32), 0, 255).astype(np.uint8)


def kortdata(by):
    """Det, hjemmesiden og live-tjenesten skal vide om kortet: størrelse og omregning fra længde/bredde til
    kortpixels, både præcist via UTM og som lineær tilnærmelse (til ældre kode og som reserve)."""
    from pyproj import Transformer
    c = by.cfg
    til_ll = Transformer.from_crs(25832, 4326, always_xy=True)
    til_utm = Transformer.from_crs(4326, 25832, always_xy=True)
    E0, N0 = til_utm.transform(c['center']['lon'], c['center']['lat'])
    b = by.beskaer
    xs, ys = np.meshgrid(np.linspace(0, by.bredde, 9), np.linspace(0, by.hoejde, 9))
    lon, lat = til_ll.transform(E0 + (xs - by.bredde / 2) * by.m, N0 + (by.hoejde / 2 - ys) * by.m / by.sin_e)
    lon0, lat0 = c['center']['lon'], c['center']['lat']
    A = np.c_[lon.ravel() - lon0, lat.ravel() - lat0, np.ones(lon.size)]
    ax = np.linalg.lstsq(A, xs.ravel() - b, rcond=None)[0]; ay = np.linalg.lstsq(A, ys.ravel() - b, rcond=None)[0]   # i det beskårne korts pixels
    fejl = max(np.abs(A @ ax - (xs.ravel() - b)).max(), np.abs(A @ ay - (ys.ravel() - b)).max())
    # Den lineære tilnærmelse er kun reserve til ældre kode; siden, live-tjenesten, veje.py, skjul.py og steder.py
    # bruger utm-feltet nedenfor. Den rammer skævere, jo større kortet er (Aalborg midtby under 1 px, det samlede kort
    # 2,7 px, hele Aalborg ca. 64 px).
    if fejl >= 1: print(f'bemærk: den lineære reserveomregning (px) afviger {fejl:.1f} px; utm er præcis')
    return {'by': c.get('web', by.slug), 'navn': c['navn'], 'bredde': by.bredde - 2 * b, 'hoejde': by.hoejde - 2 * b, 'meterPrPixel': by.m,
            'elevationDeg': c['elevationDeg'], 'center': [c['center']['lon'], c['center']['lat']],
            'bbox': [float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max())],
            # x = px.x[0] * (lon - origo[0]) + px.x[1] * (lat - origo[1]) + px.x[2], og tilsvarende for y
            'px': {'origo': [lon0, lat0], 'x': [float(v) for v in ax], 'y': [float(v) for v in ay]},
            # Præcis omregning (bruges, når den findes): (E, N) i UTM32/ETRS89 ved terrænhøjden z0 ->
            # x = (E - E0) / meterPrPixel + x0,  y = y0 - (N - N0) * sin(elevation) / meterPrPixel
            # Et punkt h meter over z0 ligger h * cos(elevation) / meterPrPixel pixels højere.
            'utm': {'zone': 32, 'E0': float(E0), 'N0': float(N0), 'x0': by.bredde / 2 - b, 'y0': by.hoejde / 2 - b,
                    'z0': c['center'].get('terraenDvr90', 0)}}

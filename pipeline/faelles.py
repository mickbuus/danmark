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
    ap.add_argument('--kun', help='kun én celle, fx 2,1')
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

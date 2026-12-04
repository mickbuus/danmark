"""Kortets geometri for live-tjenesten: omregning fra længde/bredde til kortpixels.

Kortet er en skrå parallelprojektion (set mod nord). Et jordpunkt i højden z vises
    x = (E - E0) / m + x0,   y = y_flad - (z - z0) * cos(e) / m,   y_flad = y0 - (N - N0) * sin(e) / m
Uden terrænhøjder antages hele byen at ligge i z0; så lander alt på bakker for langt nede (ca. 6,6 px pr. meter).
Med terrængitteret (kort.json "terraen" + terraen.bin, lavet af drift/terraen_web.py) løftes punktet op, hvor
terrænet er højt, så busser, vejnet, husmaske og skilte ligger der, hvor kortet viser jorden.
"""
import json, math
from array import array
from pathlib import Path
from utm import til_utm


class Terraen:
    """Højdegitter i kortets flade pixels: z for (x, y_flad). Fil: uint16 rækkevis, z = værdi * skala + nul."""
    def __init__(self, meta, fil):
        self.x0, self.y0, self.g = meta['x0'], meta['y0'], meta['skridt']
        self.b, self.h, self.skala, self.nul = meta['bredde'], meta['hoejde'], meta['skala'], meta['nul']
        self.v = array('H'); self.v.frombytes(Path(fil).read_bytes())
        assert len(self.v) == self.b * self.h, 'terraen.bin passer ikke med kort.json'

    def z(self, x, yf):
        gx = min(max((x - self.x0) / self.g, 0), self.b - 1.001); gy = min(max((yf - self.y0) / self.g, 0), self.h - 1.001)
        i, j = int(gx), int(gy); fx, fy = gx - i, gy - j; v, b = self.v, self.b
        a = v[j * b + i] * (1 - fx) + v[j * b + i + 1] * fx
        c = v[(j + 1) * b + i] * (1 - fx) + v[(j + 1) * b + i + 1] * fx
        return (a * (1 - fy) + c * fy) * self.skala + self.nul


class Kort:
    def __init__(self, fil):
        d = json.loads(Path(fil).read_text())
        self.slug, self.navn = d['by'], d['navn']
        self.bredde, self.hoejde, self.m = d['bredde'], d['hoejde'], d['meterPrPixel']
        self.center, self.bbox = d['center'], d['bbox']
        e = math.radians(d['elevationDeg'])
        self.sin_e, self.cos_e = math.sin(e), math.cos(e)
        self._o, self._x, self._y = d['px']['origo'], d['px']['x'], d['px']['y']
        self.utm = d.get('utm')               # præcis omregning; uden den bruges den lineære tilnærmelse
        self.terraen = None
        t = d.get('terraen')
        if t and self.utm and (Path(fil).parent / t['fil']).exists():
            self.terraen = Terraen(t, Path(fil).parent / t['fil'])

    def px_flad(self, lon, lat):
        """Kortpixel for punktet, som om det lå i byens grundhøjde z0."""
        if self.utm:
            u = self.utm; E, N = til_utm(lon, lat, u['zone'])
            return (E - u['E0']) / self.m + u['x0'], u['y0'] - (N - u['N0']) * self.sin_e / self.m
        a, b = lon - self._o[0], lat - self._o[1]
        return self._x[0] * a + self._x[1] * b + self._x[2], self._y[0] * a + self._y[1] * b + self._y[2]

    def z(self, x, yf):
        """Terrænets højde (m) for den flade kortpixel; z0, hvis der ikke er et gitter."""
        return self.terraen.z(x, yf) if self.terraen else self.utm['z0'] if self.utm else 0

    def px(self, lon, lat):
        """Kortpixel for punktet på jorden (løftet op, hvor terrænet ligger højere end z0)."""
        x, yf = self.px_flad(lon, lat)
        if not self.terraen: return x, yf
        return x, yf - (self.terraen.z(x, yf) - self.utm['z0']) * self.cos_e / self.m

    def fart_px(self, kurs_grader, meter_pr_sek):
        """Hastighed over jorden -> pixels pr. sekund på kortet (x mod højre/øst, y nedad/syd)."""
        k = math.radians(kurs_grader)
        return meter_pr_sek * math.sin(k) / self.m, -meter_pr_sek * math.cos(k) * self.sin_e / self.m

    def hoejde_px(self, meter):
        """Hvor mange pixels en genstand i den højde ligger over sit punkt på jorden."""
        return meter * self.cos_e / self.m

    def indenfor(self, x, y, margen=0):
        return -margen <= x <= self.bredde + margen and -margen <= y <= self.hoejde + margen


def indlaes(webmappe):
    return {k.slug: k for k in (Kort(f) for f in sorted(Path(webmappe).glob('*/kort.json')))}

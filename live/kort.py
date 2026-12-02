"""Kortets geometri for live-tjenesten: omregning fra længde/bredde til kortpixels."""
import json, math
from pathlib import Path
from utm import til_utm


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

    def px(self, lon, lat):
        if self.utm:
            u = self.utm; E, N = til_utm(lon, lat, u['zone'])
            return (E - u['E0']) / self.m + u['x0'], u['y0'] - (N - u['N0']) * self.sin_e / self.m
        a, b = lon - self._o[0], lat - self._o[1]
        return self._x[0] * a + self._x[1] * b + self._x[2], self._y[0] * a + self._y[1] * b + self._y[2]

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

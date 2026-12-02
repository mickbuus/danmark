"""Kortet som tabsfri fliser i stedet for ét stort billede.

Et kort over hele Aalborg er ca. 96.000 x 77.000 px (22 GB som rå billede) og kan ikke ligge i hukommelsen. mosaik.py
skriver derfor det færdige kort som PNG-fliser på FLISE x FLISE px i out/<by>/kort-fliser/ (i det beskårne korts
pixels, samme opdeling som zoomfliserne på det øverste niveau), og fliser.py laver zoomfliserne derfra.

FliseSkriver tager imod kortet i vandrette bånd (vilkårlig højde, i rækkefølge oppefra) og skriver hver række af
fliser, så snart den er hel. laes() henter et vilkårligt udsnit tilbage.
"""
import hashlib, json, math, shutil
from pathlib import Path
import numpy as np, cv2

FLISE = 512


class FliseSkriver:
    def __init__(self, mappe, bredde, hoejde, flise=FLISE):
        self.mappe, self.w, self.h, self.f = Path(mappe), bredde, hoejde, flise
        if self.mappe.exists(): shutil.rmtree(self.mappe)
        self.mappe.mkdir(parents=True)
        self.buf = np.zeros((0, bredde, 3), np.uint8)
        self.y = 0                          # første række i bufferen (beskåret)
        self.ty = 0
        self.sha = hashlib.sha1()

    def baand(self, y0, rk):
        """Rækkerne y0.. (beskårne koordinater, sammenhængende med det, der allerede er givet)."""
        assert y0 == self.y + len(self.buf), f'bånd ude af rækkefølge: {y0} efter {self.y + len(self.buf)}'
        assert rk.shape[1] == self.w, (rk.shape, self.w)
        self.buf = np.concatenate([self.buf, rk]) if len(self.buf) else rk.copy()
        while len(self.buf) >= self.f:
            self._skriv_raekke(self.buf[:self.f]); self.buf = self.buf[self.f:]; self.y += self.f

    def _skriv_raekke(self, rk):
        for tx in range(math.ceil(self.w / self.f)):
            t = np.ascontiguousarray(rk[:, tx * self.f:(tx + 1) * self.f])
            self.sha.update(t.tobytes())
            cv2.imwrite(str(self.mappe / f'{tx}_{self.ty}.png'), t, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        self.ty += 1

    def slut(self):
        assert self.y + len(self.buf) == self.h, f'kortet er {self.h} rækker, fik {self.y + len(self.buf)}'
        if len(self.buf): self._skriv_raekke(self.buf); self.y += len(self.buf); self.buf = self.buf[:0]
        meta = {'bredde': self.w, 'hoejde': self.h, 'flise': self.f, 'udgave': self.sha.hexdigest()[:10]}
        (self.mappe / 'kort.json').write_text(json.dumps(meta) + '\n')
        return meta


class FliseLaeser:
    def __init__(self, mappe):
        self.mappe = Path(mappe)
        m = json.loads((self.mappe / 'kort.json').read_text())
        self.w, self.h, self.f, self.udgave = m['bredde'], m['hoejde'], m['flise'], m['udgave']
        self.nx, self.ny = math.ceil(self.w / self.f), math.ceil(self.h / self.f)

    def flise(self, tx, ty):
        return cv2.imread(str(self.mappe / f'{tx}_{ty}.png'))

    def laes(self, x0, y0, x1, y1):
        """Udsnittet [y0:y1, x0:x1] i beskårne koordinater (sort uden for kortet)."""
        ud = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
        for ty in range(max(y0 // self.f, 0), min((y1 - 1) // self.f + 1, self.ny)):
            for tx in range(max(x0 // self.f, 0), min((x1 - 1) // self.f + 1, self.nx)):
                t = self.flise(tx, ty); ax, ay = tx * self.f, ty * self.f
                a0, b0 = max(x0, ax), max(y0, ay); a1, b1 = min(x1, ax + t.shape[1]), min(y1, ay + t.shape[0])
                if a1 > a0 and b1 > b0: ud[b0 - y0:b1 - y0, a0 - x0:a1 - x0] = t[b0 - ay:b1 - ay, a0 - ax:a1 - ax]
        return ud

    def lille(self, maks_bredde):
        """Hele kortet nedskaleret, så bredden er højst maks_bredde (læser én række fliser ad gangen)."""
        s = min(1.0, maks_bredde / self.w)
        ud = np.zeros((max(1, round(self.h * s)), max(1, round(self.w * s)), 3), np.uint8)
        for ty in range(self.ny):
            rk = self.laes(0, ty * self.f, self.w, min((ty + 1) * self.f, self.h))
            a, b = round(ty * self.f * s), round(min((ty + 1) * self.f, self.h) * s)
            if b > a: ud[a:b] = cv2.resize(rk, (ud.shape[1], b - a), interpolation=cv2.INTER_AREA)
        return ud

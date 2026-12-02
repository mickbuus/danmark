"""Længde/bredde (ETRS89/WGS84) -> UTM (EPSG:25832 for zone 32) uden eksterne pakker.

Krügers formler (6. orden) for den transversale Mercator-projektion; afviger under 1 mm fra pyproj i Danmark.
Bruges af live-tjenesten og pipeline-scripts, så de kan regne præcist på store kort.
"""
import math

A = 6378137.0                     # GRS80 (ETRS89); WGS84 afviger under 0,1 mm
F = 1 / 298.257222101
K0 = 0.9996
N_ = F / (2 - F)
A_ = A / (1 + N_) * (1 + N_ ** 2 / 4 + N_ ** 4 / 64 + N_ ** 6 / 256)
ALFA = [N_ / 2 - 2 * N_ ** 2 / 3 + 5 * N_ ** 3 / 16 + 41 * N_ ** 4 / 180 - 127 * N_ ** 5 / 288 + 7891 * N_ ** 6 / 37800,
        13 * N_ ** 2 / 48 - 3 * N_ ** 3 / 5 + 557 * N_ ** 4 / 1440 + 281 * N_ ** 5 / 630 - 1983433 * N_ ** 6 / 1935360,
        61 * N_ ** 3 / 240 - 103 * N_ ** 4 / 140 + 15061 * N_ ** 5 / 26880 + 167603 * N_ ** 6 / 181440,
        49561 * N_ ** 4 / 161280 - 179 * N_ ** 5 / 168 + 6601661 * N_ ** 6 / 7257600,
        34729 * N_ ** 5 / 80640 - 3418889 * N_ ** 6 / 1995840,
        212378941 * N_ ** 6 / 319334400]


def til_utm(lon, lat, zone=32):
    """(E, N) i meter."""
    lam0 = math.radians(zone * 6 - 183)
    phi, lam = math.radians(lat), math.radians(lon) - lam0
    e = math.sqrt(F * (2 - F))
    t = math.sinh(math.atanh(math.sin(phi)) - e * math.atanh(e * math.sin(phi)))
    xi_, eta_ = math.atan2(t, math.cos(lam)), math.atanh(math.sin(lam) / math.sqrt(1 + t * t))
    xi, eta = xi_, eta_
    for j, a in enumerate(ALFA, 1):
        xi += a * math.sin(2 * j * xi_) * math.cosh(2 * j * eta_)
        eta += a * math.cos(2 * j * xi_) * math.sinh(2 * j * eta_)
    return 500000 + K0 * A_ * eta, K0 * A_ * xi

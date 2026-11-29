"""Busser og tog efter køreplanen.

Læser Rejseplanens åbne GTFS-køreplan (CC BY 4.0) og laver for hver tur gennem et kort et spor: en række
punkter (tidspunkt, x, y) langs den rute, køretøjet følger. Positionen på et givet tidspunkt findes ved at
gå langs sporet. Det er planlagte positioner - ikke hvor køretøjet faktisk er.
"""
import csv, io, itertools, math, zipfile
from datetime import date, timedelta

MARGEN_GRADER = (0.012, 0.006)   # hvor langt uden for kortet stoppesteder tages med (længde, bredde)
MARGEN_PX = 300                  # spor klippes så langt uden for kortkanten


def _laes(z, navn):
    return csv.DictReader(io.TextIOWrapper(z.open(navn), encoding='utf-8-sig', newline=''))


def _sek(t):
    h, m, s = t.split(':'); return int(h) * 3600 + int(m) * 60 + int(s)


def _aktive(z, dag):
    """Køreplanens driftsdage: de service_id'er, der kører på datoen."""
    d = dag.strftime('%Y%m%d'); ugedag = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'][dag.weekday()]
    aktive = {r['service_id'] for r in _laes(z, 'calendar.txt') if r[ugedag] == '1' and r['start_date'] <= d <= r['end_date']}
    for r in _laes(z, 'calendar_dates.txt'):
        if r['date'] == d: (aktive.add if r['exception_type'] == '1' else aktive.discard)(r['service_id'])
    return aktive


def _type(rute_type):
    t = int(rute_type or 3)
    if t in (0, 1, 2, 12) or 100 <= t < 200 or 400 <= t < 500 or 900 <= t < 1000: return 'tog'
    if t == 4 or 1000 <= t < 1100 or 1200 <= t < 1300: return 'faerge'
    return 'bus'


def byg(zipsti, kort, dag):
    """-> {by: [ {id, linje, mod, type, spor: [(sekunder efter midnat på `dag`, x, y), ...], stop: [...]}, ... ]}"""
    with zipfile.ZipFile(zipsti) as z:
        stop, navn = {}, {}
        for r in _laes(z, 'stops.txt'):
            try: stop[r['stop_id']] = (float(r['stop_lon']), float(r['stop_lat']))
            except ValueError: continue
            navn[r['stop_id']] = r['stop_name'].split(' (')[0]   # 'Nytorv (Østeraagade / Aalborg)' -> 'Nytorv'

        def naer(lon, lat):
            return any(k.bbox[0] - MARGEN_GRADER[0] <= lon <= k.bbox[2] + MARGEN_GRADER[0] and
                       k.bbox[1] - MARGEN_GRADER[1] <= lat <= k.bbox[3] + MARGEN_GRADER[1] for k in kort.values())
        naere = {s for s, (lon, lat) in stop.items() if naer(lon, lat)}

        # Stoptider: behold for hver tur den del, der ligger ved et kort (plus ét stop før og efter).
        tider, hele = {}, {}
        with z.open('stop_times.txt') as f:
            laeser = csv.reader(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))
            hoved = next(laeser); i_tur, i_ank, i_afg, i_stop, i_nr = (hoved.index(n) for n in
                ('trip_id', 'arrival_time', 'departure_time', 'stop_id', 'stop_sequence'))
            for tur, raekker in itertools.groupby(laeser, key=lambda r: r[i_tur]):
                raekker = list(raekker)
                hit = [i for i, r in enumerate(raekker) if r[i_stop] in naere]
                if not hit: continue
                raekker.sort(key=lambda r: int(r[i_nr]))
                hit = [i for i, r in enumerate(raekker) if r[i_stop] in naere]
                udsnit = raekker[max(hit[0] - 1, 0):hit[-1] + 2]
                try:
                    tider.setdefault(tur, []).extend((_sek(r[i_ank]), _sek(r[i_afg]), r[i_stop]) for r in udsnit if r[i_stop] in stop)
                    hele.setdefault(tur, []).extend((_sek(r[i_ank]), _sek(r[i_afg]), r[i_stop]) for r in raekker if r[i_stop] in stop)
                except ValueError: pass

        i_dag, i_gaar = _aktive(z, dag), _aktive(z, dag - timedelta(days=1))
        ture = {}
        for r in _laes(z, 'trips.txt'):
            if r['trip_id'] in tider and (r['service_id'] in i_dag or r['service_id'] in i_gaar):
                ture[r['trip_id']] = r
        ruter = {r['route_id']: r for r in _laes(z, 'routes.txt')}

        brugte = {t['shape_id'] for t in ture.values() if t.get('shape_id')}
        former = {}
        with z.open('shapes.txt') as f:
            laeser = csv.reader(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))
            hoved = next(laeser); i_id, i_lat, i_lon, i_nr = (hoved.index(n) for n in
                ('shape_id', 'shape_pt_lat', 'shape_pt_lon', 'shape_pt_sequence'))
            for r in laeser:
                if r[i_id] in brugte: former.setdefault(r[i_id], []).append((int(r[i_nr]), float(r[i_lon]), float(r[i_lat])))
        for pkt in former.values(): pkt.sort()

    ud = {slug: [] for slug in kort}
    for tur_id, t in ture.items():
        rute = ruter.get(t['route_id'], {})
        stoptider = sorted(tider[tur_id])
        forskydninger = ([0] if t['service_id'] in i_dag else []) + ([-86400] if t['service_id'] in i_gaar else [])
        for slug, k in kort.items():
            spor = _spor(k, stoptider, [(lon, lat) for _, lon, lat in former.get(t.get('shape_id'), [])], stop)
            if len(spor) < 2: continue
            for f in forskydninger:
                if spor[-1][0] + f < 0 or spor[0][0] + f > 86400 + 4 * 3600: continue
                ud[slug].append({'id': f'{tur_id}{"g" if f else ""}', 'linje': rute.get('route_short_name', ''),
                                 'mod': t.get('trip_headsign', ''), 'type': _type(rute.get('route_type')),
                                 'spor': [(s + f, x, y) for s, x, y in spor],
                                 # hele turens køreplan: (ankomst, afgang, stoppested, x, y)
                                 'stop': [(ank + f, afg + f, navn.get(sid, ''), *map(round, k.px(*stop[sid])))
                                          for ank, afg, sid in sorted(hele[tur_id])]})
    for liste in ud.values(): liste.sort(key=lambda t: t['spor'][0][0])
    return ud


def _spor(k, stoptider, form, stop):
    """Spor i kortpixels for én tur: følger rutens form mellem stoppestederne, med tiden fordelt efter afstand."""
    form = [k.px(lon, lat) for lon, lat in form]
    pkt, start = [], 0
    stoppx = [(ank, afg, k.px(*stop[s])) for ank, afg, s in stoptider]
    idx = []
    for _, _, (x, y) in stoppx:      # nærmeste punkt på formen, søgt fremad fra forrige stop
        if not form: idx.append(None); continue
        bedst, bi = None, start
        for i in range(start, len(form)):
            d = (form[i][0] - x) ** 2 + (form[i][1] - y) ** 2
            if bedst is None or d < bedst: bedst, bi = d, i
        idx.append(bi); start = bi
    if form:                         # læg stoppet ind på selve ruten, så køretøjet ikke slår et sving ud til standeren
        stoppx = [(ank, afg, form[i]) for (ank, afg, _), i in zip(stoppx, idx)]
    for n, (ank, afg, p) in enumerate(stoppx):
        if n:
            f_afg, f_p, f_i = stoppx[n - 1][1], stoppx[n - 1][2], idx[n - 1]
            mellem = form[f_i + 1:idx[n]] if form and idx[n] is not None and idx[n] > f_i else []
            vej = [f_p] + mellem + [p]
            laengder = [math.dist(vej[i], vej[i + 1]) for i in range(len(vej) - 1)]
            total = sum(laengder) or 1
            gaaet = 0
            for i, q in enumerate(mellem):
                gaaet += laengder[i]
                pkt.append((f_afg + (ank - f_afg) * gaaet / total, q[0], q[1]))
        pkt.append((ank, p[0], p[1]))
        if afg > ank: pkt.append((afg, p[0], p[1]))
    # Klip til kortet (med margen), og tynd ud i tætte punkter.
    inde = [i for i, (_, x, y) in enumerate(pkt) if k.indenfor(x, y, MARGEN_PX)]
    if not inde or not any(k.indenfor(x, y) for _, x, y in pkt): return []
    pkt = pkt[max(inde[0] - 1, 0):inde[-1] + 2]
    ud = [pkt[0]]
    for p in pkt[1:-1]:
        if math.dist(p[1:], ud[-1][1:]) >= 4 or p[0] - ud[-1][0] >= 20: ud.append(p)
    ud.append(pkt[-1])
    return [(round(s, 1), round(x), round(y)) for s, x, y in ud]

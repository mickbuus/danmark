#!/usr/bin/env python3
"""Live-tjenesten bag levendekort.dk.

GET /live/<by>  ->  hvad der bevæger sig på byens kort lige nu, i kortets pixelkoordinater:
  busser og tog efter køreplanen (spor for de næste minutter), fly (adsb.lol, ellers adsb.fi) og skibe (AIS via aisstream.io).
GET /live/<by>/tur/<id>  ->  én turs rute på kortet og hele dens køreplan.
GET /live/<by>/stop  ->  stoppestederne på kortet;  /live/<by>/stop/<id>  ->  de næste afgange derfra.
Miljøvariable: LIVE_WEB (mappe med <by>/kort.json), LIVE_DATA (lager til køreplan), LIVE_PORT,
AISSTREAM_NOEGLE (valgfri; uden den vises ingen skibe), GTFS_URL, og til test: LIVE_STATISK=1 (servér også
hjemmesiden) og LIVE_FORSKYD_SEK (flyt køreplanens ur).
"""
import asyncio, json, logging, math, os, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import aiohttp
from aiohttp import web
import koereplan
from kort import indlaes

log = logging.getLogger('live')
TZ = ZoneInfo('Europe/Copenhagen')
WEB = Path(os.environ.get('LIVE_WEB', Path(__file__).resolve().parent.parent / 'web'))
DATA = Path(os.environ.get('LIVE_DATA', '/tmp/levendekort-live'))
GTFS_URL = os.environ.get('GTFS_URL', 'https://www.rejseplanen.info/labs/GTFS.zip')
AIS_NOEGLE = os.environ.get('AISSTREAM_NOEGLE', '')
FREM, BAG = 240, 20            # sekunder af sporene, der sendes ud: frem i tiden og bagud
KNOB, FOD = 0.5144, 0.3048
FORSKYD = float(os.environ.get('LIVE_FORSKYD_SEK', 0))   # kun til test: flyt køreplanens ur, fx til myldretid

kort = indlaes(WEB)
ture = {}                      # by -> liste af ture (fra køreplanen)
stoppesteder = {}              # by -> {stop-id: {navn, sted, x, y, afgange: [(afgang, tur-nr), ...]}} for stop på kortet
plan = {'dag': None, 'status': 'indlæser køreplan'}
fly = {}                       # by -> (tidspunkt, liste)
fly_pause = {}                 # by eller kilde -> spørg ikke før dette tidspunkt (efter en fejl)
fly_kilde = {}                 # by -> den kilde, flyene sidst kom fra
# Lufthavne på kortene: (navn, ICAO, længde, bredde). Punktet på kortet viser de fly, der er ved lufthavnen lige nu
# (ADS-B), ikke en tidsplan: afgange og ankomster kræver tilladelse fra lufthavnen.
LUFTHAVNE = {'aalborg': ('Aalborg Lufthavn', 'EKYT', 9.871324, 57.086669)}   # terminalen (OSM)
LUFTHAVN_RADIUS = 15000        # meter fra lufthavnen
LUFTHAVN_LOFT = 2000           # meter over havet: højere oppe er flyet bare på vej forbi
lufthavn_fly = {}              # by -> liste af fly ved lufthavnen
skibe = {}                     # mmsi -> dict
sidst_spurgt = {}              # by -> tidspunkt for seneste forespørgsel
vejr = {}                      # by -> {temp, nedboer, sne, snedybde, skyer, vind, vindretning, kode, t}


# ---------- Køreplan ----------
async def hent_koereplan(session):
    zipsti = DATA / 'GTFS.zip'
    if not zipsti.exists() or time.time() - zipsti.stat().st_mtime > 20 * 3600:
        DATA.mkdir(parents=True, exist_ok=True)
        log.info('henter køreplan fra %s', GTFS_URL)
        async with session.get(GTFS_URL, timeout=aiohttp.ClientTimeout(total=900)) as r:
            r.raise_for_status()
            tmp = zipsti.with_suffix('.part')
            with open(tmp, 'wb') as f:
                async for bid in r.content.iter_chunked(1 << 20): f.write(bid)
            tmp.replace(zipsti)
    return zipsti


async def koereplan_loekke(app):
    while True:
        dag = (datetime.now(TZ) + timedelta(seconds=FORSKYD)).date()
        if plan['dag'] != dag:
            try:
                zipsti = await hent_koereplan(app['session'])
                ny = await asyncio.to_thread(koereplan.byg, zipsti, kort, dag)
                ture.clear(); ture.update(ny)
                stoppesteder.clear(); stoppesteder.update({by: stopregister(by) for by in ny})
                plan.update(dag=dag, status='ok')
                log.info('køreplan for %s: %s', dag, {b: len(t) for b, t in ny.items()})
            except Exception as fejl:
                log.exception('køreplan fejlede'); plan['status'] = f'køreplan mangler ({type(fejl).__name__})'
                await asyncio.sleep(600); continue
        await asyncio.sleep(60)


def koeretoejer(by, nu):
    """De ture, der er på kortet inden for de næste minutter, med den del af sporet der skal bruges."""
    if plan['dag'] is None: return []
    midnat = datetime.combine(plan['dag'], datetime.min.time(), TZ).timestamp() - FORSKYD
    s = nu - midnat
    ud = []
    for t in ture.get(by, []):
        spor = t['spor']
        if spor[0][0] > s + FREM: break
        if spor[-1][0] < s - BAG: continue
        a = max((i for i, p in enumerate(spor) if p[0] <= s - BAG), default=0)
        b = next((i for i, p in enumerate(spor) if p[0] >= s + FREM), len(spor) - 1)
        ud.append({'id': t['id'], 'linje': t['linje'], 'mod': t['mod'], 'type': t['type'],
                   'spor': [[round(midnat + p[0], 1), p[1], p[2]] for p in spor[a:b + 1]]})
    return ud


def del_navn(fuldt):
    """'Nytorv (Østeraagade / Aalborg)' -> ('Nytorv', 'Østeraagade / Aalborg')"""
    navn, _, rest = fuldt.partition(' (')
    return navn, rest.rstrip(')')


def stopregister(by):
    """Stoppestederne på kortet med deres afgange i dag, sorteret efter tid."""
    k, ud = kort[by], {}
    for nr, t in enumerate(ture.get(by, [])):
        for i, (ank, afg, fuldt, x, y, sid) in enumerate(t['stop']):
            if not k.indenfor(x, y) or i == len(t['stop']) - 1: continue    # sidste stop er ikke en afgang
            navn, sted = del_navn(fuldt)
            ud.setdefault(sid, {'navn': navn, 'sted': sted, 'x': x, 'y': y, 'afgange': []})['afgange'].append((afg, nr))
    for s in ud.values(): s['afgange'].sort()
    return ud


def afgange(by, sid, nu, antal=14):
    s = stoppesteder.get(by, {}).get(sid)
    if s is None or plan['dag'] is None: return None
    midnat = datetime.combine(plan['dag'], datetime.min.time(), TZ).timestamp() - FORSKYD
    sek, liste = nu - midnat, []
    for afg, nr in s['afgange']:
        if afg < sek - 30: continue
        t = ture[by][nr]
        liste.append({'tid': round(midnat + afg), 'linje': t['linje'], 'mod': t['mod'], 'type': t['type'], 'tur': t['id']})
        if len(liste) >= antal: break
    return {'id': sid, 'navn': s['navn'], 'sted': s['sted'], 'x': s['x'], 'y': s['y'], 'afgange': liste}


def tur(by, tur_id):
    """Én turs rute på kortet og hele dens køreplan."""
    t = next((t for t in ture.get(by, []) if t['id'] == tur_id), None)
    if t is None or plan['dag'] is None: return None
    midnat = datetime.combine(plan['dag'], datetime.min.time(), TZ).timestamp() - FORSKYD
    k = kort[by]
    return {'id': t['id'], 'linje': t['linje'], 'mod': t['mod'], 'type': t['type'],
            'rute': [[p[1], p[2]] for p in t['spor']],
            'stop': [{'navn': del_navn(navn)[0], 'ank': round(midnat + ank), 'afg': round(midnat + afg), 'x': x, 'y': y,
                      'paaKort': k.indenfor(x, y)} for ank, afg, navn, x, y, _ in t['stop']]}


# ---------- Fly ----------
async def hent_fly(app, by):
    k = kort[by]
    radius_nm, lat, lon = 12, f'{k.center[1]:.4f}', f'{k.center[0]:.4f}'
    # adsb.lol først, ellers adsb.fi (samme dataformat; begge frivillige netværk uden nøgle). En kilde, der fejler,
    # springes over i et minut (ved 429 "Too Many Requests" i fem), så den ikke spørges hvert andet sekund.
    data = None
    for navn, url in (('adsb.lol', f'https://api.adsb.lol/v2/point/{lat}/{lon}/{radius_nm}'),
                      ('adsb.fi', f'https://opendata.adsb.fi/api/v2/lat/{lat}/lon/{lon}/dist/{radius_nm}')):
        if time.time() < fly_pause.get(navn, 0): continue
        try:
            async with app['session'].get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                r.raise_for_status(); data = await r.json(content_type=None)
            fly_kilde[by] = navn; break
        except Exception as fejl:
            vent = 300 if getattr(fejl, 'status', 0) == 429 else 60
            log.warning('fly fra %s: %s (springes over i %d s)', navn, fejl, vent)
            fly_pause[navn] = time.time() + vent
    if data is None:
        fly_pause[by] = time.time() + 60; return
    nu, ud = time.time(), []
    for a in data.get('ac') or data.get('aircraft') or []:
        if a.get('lat') is None or a.get('t') == 'TWR' or a.get('seen_pos', 99) > 30: continue
        hoejde = a.get('alt_geom', a.get('alt_baro'))
        hoejde_m = 0 if hoejde in (None, 'ground') else max(float(hoejde) * FOD, 0)
        x, y = k.px_flad(a['lon'], a['lat'])            # flyets højde er over havet, ikke over terrænet
        op = k.hoejde_px(hoejde_m - (k.utm or {}).get('z0', 0))
        if not (k.indenfor(x, y, 3000) or k.indenfor(x, y - op, 1500)): continue
        fart = float(a.get('gs') or 0) * KNOB
        kurs = a.get('track', a.get('true_heading', 0)) or 0
        vx, vy = k.fart_px(kurs, fart)
        ud.append({'id': a['hex'], 'navn': (a.get('flight') or a.get('r') or '').strip(), 'model': a.get('t', ''),
                   'x': round(x), 'y': round(y), 'op': round(op), 'vx': round(vx, 2), 'vy': round(vy, 2),
                   'hoejde': round(hoejde_m), 'fart': round(fart * 3.6), 't': round(nu - a.get('seen_pos', 0), 1)})
    fly[by] = (nu, ud)
    if by in LUFTHAVNE: lufthavn_fly[by] = ved_lufthavn(LUFTHAVNE[by], data.get('ac') or data.get('aircraft') or [])


def ved_lufthavn(lh, alle):
    """De fly, der står på jorden, lander, letter eller flyver lavt nær lufthavnen, nærmeste først."""
    _, _, lon0, lat0 = lh
    ud = []
    for a in alle:
        if a.get('lat') is None or a.get('t') == 'TWR' or a.get('seen_pos', 99) > 60: continue
        dx = (a['lon'] - lon0) * 111320 * math.cos(math.radians(lat0)); dy = (a['lat'] - lat0) * 110540
        afstand = math.hypot(dx, dy)
        alt = a.get('alt_geom', a.get('alt_baro'))
        paa_jorden = alt == 'ground' or (alt is not None and float(alt) * FOD < 60 and float(a.get('gs') or 0) < 60)
        hoejde_m = 0 if paa_jorden or alt is None else max(float(alt) * FOD, 0)
        if afstand > LUFTHAVN_RADIUS or hoejde_m > LUFTHAVN_LOFT: continue
        stig = a.get('baro_rate', a.get('geom_rate'))     # fod i minuttet
        if paa_jorden: status = 'på jorden'
        elif stig is not None and stig < -250: status = 'lander' if afstand < 12000 else 'på vej ned'
        elif stig is not None and stig > 250: status = 'letter' if afstand < 8000 else 'stiger'
        else: status = 'lavt over området'
        ud.append({'id': a['hex'], 'navn': (a.get('flight') or '').strip(), 'reg': a.get('r', ''), 'model': a.get('t', ''),
                   'beskrivelse': a.get('desc', ''), 'status': status, 'afstand': round(afstand / 100) / 10,
                   'hoejde': round(hoejde_m), 'fart': round(float(a.get('gs') or 0) * KNOB * 3.6)})
    return sorted(ud, key=lambda f: f['afstand'])


async def fly_loekke(app):
    while True:
        nu = time.time()
        for by in kort:    # spørg kun, mens nogen kigger på kortet
            if nu - sidst_spurgt.get(by, 0) < 45 and nu - fly.get(by, (0,))[0] >= 9 and nu >= fly_pause.get(by, 0):
                await hent_fly(app, by)
        await asyncio.sleep(2)


# ---------- Vejr ----------
async def vejr_loekke(app):
    """Aktuelt vejr fra Open-Meteo (gratis, uden nøgle; bygger bl.a. på DMI's model). Hentes hvert 10. minut."""
    felter = 'temperature_2m,precipitation,rain,snowfall,snow_depth,cloud_cover,wind_speed_10m,wind_direction_10m,weather_code'
    test = os.environ.get('LIVE_VEJR_TEST')        # kun til test: fast vejr som JSON
    while True:
        fejlede = False
        for by, k in kort.items():
            if test:
                vejr[by] = {**json.loads(test), 't': time.time()}; continue
            try:
                async with app['session'].get('https://api.open-meteo.com/v1/forecast', timeout=aiohttp.ClientTimeout(total=15), params={
                        'latitude': f'{k.center[1]:.3f}', 'longitude': f'{k.center[0]:.3f}', 'current': felter,
                        'wind_speed_unit': 'ms', 'timezone': 'Europe/Copenhagen'}) as r:
                    d = await r.json(content_type=None)
                if 'current' not in d: raise ValueError(f"svar uden 'current': {str(d.get('reason') or d)[:150]}")
                c = d['current']
                vejr[by] = {'temp': round(c['temperature_2m']), 'nedboer': round(c.get('precipitation') or 0, 2),   # mm på 15 minutter
                            'sne': (c.get('snowfall') or 0) > 0, 'skyer': round(c.get('cloud_cover') or 0),
                            'snedybde': round((c.get('snow_depth') or 0) * 100, 1),                 # cm sne på jorden
                            'vind': round(c.get('wind_speed_10m') or 0), 'vindretning': round(c.get('wind_direction_10m') or 0),
                            'kode': c.get('weather_code'), 't': time.time()}
            except Exception as fejl:
                log.warning('vejr: %s', str(fejl)[:200]); fejlede = True
        await asyncio.sleep(60 if fejlede else 600)   # prøv hurtigt igen efter en fejl, så vejret ikke forsvinder i 10 min.


# ---------- Skibe ----------
async def skibe_loekke(app):
    if not AIS_NOEGLE:
        log.info('skibe: ingen AISSTREAM_NOEGLE, så laget er slået fra'); return
    kasser = [[[k.bbox[1] - .03, k.bbox[0] - .08], [k.bbox[3] + .03, k.bbox[2] + .08]] for k in kort.values()]
    while True:
        try:
            async with app['session'].ws_connect('wss://stream.aisstream.io/v0/stream', heartbeat=30) as ws:
                await ws.send_json({'APIKey': AIS_NOEGLE, 'BoundingBoxes': kasser,
                                    'FilterMessageTypes': ['PositionReport', 'StandardClassBPositionReport', 'ShipStaticData']})
                log.info('skibe: forbundet til aisstream')
                async for besked in ws:
                    if besked.type not in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY): break
                    d = json.loads(besked.data); meta = d.get('MetaData') or {}
                    mmsi = meta.get('MMSI')
                    if not mmsi: continue
                    s = skibe.setdefault(mmsi, {'id': str(mmsi)})
                    if meta.get('ShipName'): s['navn'] = meta['ShipName'].strip()
                    indhold = (d.get('Message') or {}).get(d.get('MessageType'), {})
                    if d.get('MessageType') == 'ShipStaticData':
                        dim = indhold.get('Dimension') or {}
                        s['laengde'] = (dim.get('A') or 0) + (dim.get('B') or 0)
                    elif 'Latitude' in indhold:
                        kurs = indhold.get('Cog', 0)
                        retning = indhold.get('TrueHeading', 511)
                        sog = indhold.get('Sog') or 0
                        if sog >= 102.2: sog = 0      # 102,3 knob betyder "fart ukendt" i AIS; skibet står så stille
                        s.update(lon=indhold['Longitude'], lat=indhold['Latitude'], fart=sog * KNOB,
                                 kurs=kurs if kurs < 360 else 0, retning=retning if retning < 360 else kurs, t=time.time())
        except Exception as fejl:
            log.warning('skibe: %s', fejl)
        await asyncio.sleep(30)


def skibe_i(by, nu):
    k, ud = kort[by], []
    for mmsi in [m for m, s in skibe.items() if nu - s.get('t', nu) > 900]: del skibe[mmsi]
    for s in skibe.values():
        if 'lon' not in s: continue
        x, y = k.px(s['lon'], s['lat'])
        if not k.indenfor(x, y, 500): continue
        vx, vy = k.fart_px(s['kurs'], s['fart'])
        ud.append({'id': s['id'], 'navn': s.get('navn', ''), 'x': round(x), 'y': round(y), 'vx': round(vx, 2), 'vy': round(vy, 2),
                   'retning': round(s['retning']), 'laengde': s.get('laengde') or 0, 'fart': round(s['fart'] / KNOB, 1), 't': round(s['t'], 1)})
    return ud


# ---------- Andre besøgende: hvor de kigger på kortet ----------
# Siden sender med hvert kald, hvor dens visning er (midtpunkt i kortpixels og zoom) under et tilfældigt id, som
# kun lever, så længe fanen er åben. Intet om personen: ingen IP-adresse, ingen GPS. Det holdes kun i hukommelsen
# og glemmes efter 30 sekunder.
kiggere = {}                    # by -> {id: (x, y, z, t)}
KIG_LEVETID, KIG_MAKS = 30, 400


def husk_kig(by, tekst, nu, k):
    try:
        ident, x, y, z = tekst.split(',')
        if not (4 <= len(ident) <= 24 and ident.isalnum()): return None
        x, y, z = float(x), float(y), float(z)
    except ValueError:
        return None
    if not (-500 <= x <= k.bredde + 500 and -500 <= y <= k.hoejde + 500 and 0.01 <= z <= 4): return None
    her = kiggere.setdefault(by, {})
    for i in [i for i, v in her.items() if nu - v[3] > KIG_LEVETID]: del her[i]
    if ident in her or len(her) < KIG_MAKS: her[ident] = (round(x), round(y), round(z, 3), nu)
    return ident


def andre_kiggere(by, selv, nu):
    return [{'id': i[:6], 'x': v[0], 'y': v[1], 'z': v[2]} for i, v in kiggere.get(by, {}).items() if i != selv and nu - v[3] <= KIG_LEVETID]


def lufthavn(by, nu):
    if by not in LUFTHAVNE: return None
    navn, kode, lon, lat = LUFTHAVNE[by]; k = kort[by]; x, y = k.px(lon, lat)
    if not k.indenfor(x, y): return None
    friske = nu - fly.get(by, (0,))[0] < 60
    return {'navn': navn, 'kode': kode, 'x': round(x), 'y': round(y), 'fly': lufthavn_fly.get(by, []) if friske else [], 'data': friske}


# ---------- HTTP ----------
async def live(request):
    by = request.match_info['by']
    if by not in kort: raise web.HTTPNotFound()
    nu = time.time(); sidst_spurgt[by] = nu
    selv = husk_kig(by, request.query.get('kig', ''), nu, kort[by]) if 'kig' in request.query else None
    svar = {'nu': round(nu, 2), 'koeretoejer': koeretoejer(by, nu), 'kiggere': andre_kiggere(by, selv, nu), 'fly': fly.get(by, (0, []))[1] if nu - fly.get(by, (0,))[0] < 40 else [],
            'skibe': skibe_i(by, nu), 'lufthavn': lufthavn(by, nu),
            'vejr': {n: v for n, v in vejr[by].items() if n != 't'} if by in vejr and nu - vejr[by]['t'] < 3600 else None,
            'kilder': {'koeretoejer': 'køreplan' if plan['status'] == 'ok' else plan['status'], 'fly': fly_kilde.get(by, 'adsb.lol'),
                       'skibe': 'aisstream.io' if AIS_NOEGLE else 'slået fra', 'vejr': 'open-meteo.com'}}
    return web.json_response(svar, headers={'Cache-Control': 'no-store'}, dumps=lambda o: json.dumps(o, separators=(',', ':'), ensure_ascii=False))


async def live_tur(request):
    by = request.match_info['by']
    svar = tur(by, request.match_info['tur']) if by in kort else None
    if svar is None: raise web.HTTPNotFound()
    return web.json_response(svar, headers={'Cache-Control': 'max-age=60'}, dumps=lambda o: json.dumps(o, separators=(',', ':'), ensure_ascii=False))


def som_json(data, cache):
    return web.json_response(data, headers={'Cache-Control': cache}, dumps=lambda o: json.dumps(o, separators=(',', ':'), ensure_ascii=False))


async def live_stop(request):
    by = request.match_info['by']
    if by not in kort: raise web.HTTPNotFound()
    return som_json([{'id': sid, 'navn': s['navn'], 'sted': s['sted'], 'x': s['x'], 'y': s['y']}
                     for sid, s in stoppesteder.get(by, {}).items()], 'max-age=300')


async def live_afgange(request):
    """Afgange fra ét stoppested, eller fra flere med komma imellem (fx begge sider af vejen), slået sammen.
    ?antal= (højst 40) bruges af afgangstavlen på /tv/."""
    by = request.match_info['by']
    try: antal = min(max(int(request.query.get('antal', 14)), 1), 40)
    except ValueError: antal = 14
    nu = time.time()
    dele = [afgange(by, sid, nu, antal) for sid in request.match_info['stop'].split(',')[:8]] if by in kort else []
    dele = [d for d in dele if d]
    if not dele: raise web.HTTPNotFound()
    svar = dict(dele[0])
    if len(dele) > 1:
        svar['id'] = ','.join(d['id'] for d in dele)
        svar['afgange'] = sorted((a for d in dele for a in d['afgange']), key=lambda a: a['tid'])[:antal]
    return som_json(svar, 'no-store')


async def start(app):
    app['session'] = aiohttp.ClientSession(trust_env=True, headers={'User-Agent': 'levendekort-live'})
    app['opgaver'] = [asyncio.create_task(f(app)) for f in (koereplan_loekke, fly_loekke, skibe_loekke, vejr_loekke)]


async def stop(app):
    for o in app['opgaver']: o.cancel()
    await app['session'].close()


def lav_app():
    app = web.Application()
    app.router.add_get('/live/sund', lambda r: web.Response(text='ok\n'))
    app.router.add_get('/live/{by}', live)
    app.router.add_get('/live/{by}/tur/{tur}', live_tur)
    app.router.add_get('/live/{by}/stop', live_stop)
    app.router.add_get('/live/{by}/stop/{stop}', live_afgange)
    if os.environ.get('LIVE_STATISK'):
        async def forside(request):
            sti = request.match_info.get('sti', '')
            fil = WEB / sti
            if fil.is_dir(): fil = fil / 'index.html'
            if not fil.is_file() or WEB not in fil.resolve().parents: raise web.HTTPNotFound()
            return web.FileResponse(fil)
        app.router.add_get('/{sti:.*}', forside)
    app.on_startup.append(start); app.on_cleanup.append(stop)
    return app


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(message)s')
    web.run_app(lav_app(), port=int(os.environ.get('LIVE_PORT', 8081)), access_log=None)

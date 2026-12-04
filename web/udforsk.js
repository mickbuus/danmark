// Udforsk byen: søgning (seværdigheder, stoppesteder, gader), delbare links til en visning eller et sted, og et
// stempelkort, hvor man får et stempel ved at stå ved en seværdighed. Bygger på window.levende fra live.js.
// Positionen fra telefonens GPS bruges kun her på enheden og sendes ingen steder hen; stemplerne gemmes i browseren.
(() => {
  const L = window.levende, by = document.body.dataset.by;
  if (!L || !L.panel || !window.viser || !by) return;
  const NAER = 60;                                              // meter fra stedet, hvor man kan få et stempel
  const el = L.el;
  const toast = Object.assign(document.createElement('div'), { className: 'toast', role: 'status' }); toast.hidden = true; document.body.append(toast);
  let toastTid = null;
  function besked(tekst, ms = 3500) { toast.textContent = tekst; toast.hidden = false; clearTimeout(toastTid); toastTid = setTimeout(() => { toast.hidden = true; }, ms); }

  // Navn -> adresse-venligt stykke: "Budolfi Kirke" -> "budolfi-kirke".
  const slug = s => s.toLowerCase().replace(/æ/g, 'ae').replace(/ø/g, 'oe').replace(/å/g, 'aa').normalize('NFD').replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const normal = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

  // Telefonens position (længde/bredde) -> kortpixels, præcist via UTM (kort.json 'utm'; samme formler som
  // live/utm.py). Afstanden til et sted måles så direkte på kortet i meter.
  let kort = null, gader = [];
  const kortKlar = fetch('kort.json', { cache: 'no-cache' }).then(r => r.json()).then(k => { kort = k; }).catch(() => {});
  function tilUtm(lon, lat, zone) {
    const F = 1 / 298.257222101, n = F / (2 - F), A = 6378137 / (1 + n) * (1 + n * n / 4 + n ** 4 / 64 + n ** 6 / 256), e = Math.sqrt(F * (2 - F));
    const alfa = [n / 2 - 2 * n * n / 3 + 5 * n ** 3 / 16 + 41 * n ** 4 / 180 - 127 * n ** 5 / 288 + 7891 * n ** 6 / 37800,
      13 * n * n / 48 - 3 * n ** 3 / 5 + 557 * n ** 4 / 1440 + 281 * n ** 5 / 630 - 1983433 * n ** 6 / 1935360,
      61 * n ** 3 / 240 - 103 * n ** 4 / 140 + 15061 * n ** 5 / 26880 + 167603 * n ** 6 / 181440,
      49561 * n ** 4 / 161280 - 179 * n ** 5 / 168 + 6601661 * n ** 6 / 7257600, 34729 * n ** 5 / 80640 - 3418889 * n ** 6 / 1995840,
      212378941 * n ** 6 / 319334400];
    const phi = lat * Math.PI / 180, lam = lon * Math.PI / 180 - (zone * 6 - 183) * Math.PI / 180;
    const t = Math.sinh(Math.atanh(Math.sin(phi)) - e * Math.atanh(e * Math.sin(phi)));
    const xi0 = Math.atan2(t, Math.cos(lam)), eta0 = Math.atanh(Math.sin(lam) / Math.sqrt(1 + t * t));
    let xi = xi0, eta = eta0;
    alfa.forEach((a, i) => { const j = 2 * (i + 1); xi += a * Math.sin(j * xi0) * Math.cosh(j * eta0); eta += a * Math.cos(j * xi0) * Math.sinh(j * eta0); });
    return [500000 + .9996 * A * eta, .9996 * A * xi];
  }
  const sinE = () => Math.sin(kort.elevationDeg * Math.PI / 180);
  function kortpixel(lon, lat) {
    const u = kort.utm;
    if (u) { const [E, N] = tilUtm(lon, lat, u.zone); return [(E - u.E0) / kort.meterPrPixel + u.x0, u.y0 - (N - u.N0) * sinE() / kort.meterPrPixel]; }
    const o = kort.px.origo, a = lon - o[0], b = lat - o[1];   // ældre kort uden UTM: den lineære tilnærmelse
    return [kort.px.x[0] * a + kort.px.x[1] * b + kort.px.x[2], kort.px.y[0] * a + kort.px.y[1] * b + kort.px.y[2]];
  }
  // Meter mellem to punkter på jorden, målt i kortpixels (kortet er forkortet mod nord med sin(elevation)).
  const afstand = ([x1, y1], [x2, y2]) => Math.hypot((x2 - x1) * kort.meterPrPixel, (y2 - y1) * kort.meterPrPixel / sinE());
  // Gader fra vejnettet: hver gade placeres midt på sit længste stykke.
  Promise.all([fetch('veje.json').then(r => r.ok ? r.json() : null), kortKlar]).then(([v]) => {
    if (!v || !kort) return;
    const bedst = new Map();
    for (const e of v.kanter) {
      if (!e.navn) continue;
      const pkt = [v.noder[e.a], ...e.pkt, v.noder[e.b]], m = pkt[Math.floor(pkt.length / 2)];
      const midt = pkt.length % 2 ? m : [(pkt[pkt.length / 2 - 1][0] + m[0]) / 2, (pkt[pkt.length / 2 - 1][1] + m[1]) / 2];
      if (midt[0] < 0 || midt[1] < 0 || midt[0] > kort.bredde || midt[1] > kort.hoejde) continue;   // kun stykker på kortet
      if (!bedst.has(e.navn) || bedst.get(e.navn).l < e.m) bedst.set(e.navn, { navn: e.navn, x: midt[0], y: midt[1], l: e.m });
    }
    gader = [...bedst.values()];
  }).catch(() => {});

  // ---------- Visningen i adressen ----------
  function gaaTil(x, y, z, straks) {
    viser.viewport.zoomTo(viser.viewport.imageToViewportZoom(z), null, straks);
    viser.viewport.panTo(viser.viewport.imageToViewportCoordinates(x, y), straks);
  }
  let aabentSted = null, aabentStop = null, skriv = null;
  function adresse() {
    if (aabentSted && !L.panel.hidden && L.panel.dataset.visning === 'sted') return `#sted=${slug(aabentSted.navn)}`;
    if (aabentStop && !L.panel.hidden && L.panel.dataset.visning === 'stop') return `#stop=${aabentStop.id}`;
    const c = viser.viewport.viewportToImageCoordinates(viser.viewport.getCenter(true));
    const z = viser.viewport.viewportToImageZoom(viser.viewport.getZoom(true));
    return `#x=${Math.round(c.x)}&y=${Math.round(c.y)}&z=${z.toFixed(2)}`;
  }
  const opdaterAdresse = () => { clearTimeout(skriv); skriv = setTimeout(() => history.replaceState(null, '', adresse()), 400); };
  viser.addHandler('animation-finish', opdaterAdresse);
  L.naarSted = (s, panel) => { aabentSted = s; opdaterAdresse(); udvidStedpanel(s, panel); };
  L.naarLuk = () => { aabentSted = null; aabentStop = null; opdaterAdresse(); };
  L.naarStop = s => { aabentStop = s; opdaterAdresse(); };

  function visStedPaaKort(s, straks) {
    const z = Math.max(viser.viewport.viewportToImageZoom(viser.viewport.getZoom()), .5);
    gaaTil(s.x, s.y - s.op / 2, z, straks); L.visSted(s);
  }
  async function laesAdresse() {
    const h = new URLSearchParams(location.hash.slice(1));
    if (h.get('stop')) {   // fx fra afgangstavlens QR-kode; flere stoppesteder med komma vises samlet
      await L.stopKlar; const ider = h.get('stop').split(','), s = L.stoppesteder().find(o => o.id === ider[0]);
      if (s) gaaTil(s.x, s.y, Math.max(viser.viewport.viewportToImageZoom(viser.viewport.getZoom()), .6), true);
      L.visStop({ id: h.get('stop') });
    }
    else if (h.get('sted')) { const s = (await L.stederKlar).find(s => slug(s.navn) === h.get('sted')); if (s) visStedPaaKort(s, true); }
    else if (h.has('x') && h.has('y')) gaaTil(+h.get('x'), +h.get('y'), +h.get('z') || .5, true);
  }
  if (viser.world.getItemCount()) laesAdresse(); else viser.addOnceHandler('open', laesAdresse);
  addEventListener('hashchange', laesAdresse);

  // ---------- Del ----------
  async function del(titel) {
    history.replaceState(null, '', adresse());
    const url = location.href;
    try {
      if (navigator.share) { await navigator.share({ title: titel, url }); return; }
      await navigator.clipboard.writeText(url); besked('Link kopieret');
    } catch (e) { if (e && e.name !== 'AbortError') besked(url, 8000); }
  }
  const delKnap = document.getElementById('del');
  if (delKnap) delKnap.onclick = () => del(aabentSted ? `${aabentSted.navn} · Levende kort` : document.title);

  // ---------- Søgning ----------
  const felt = document.getElementById('soeg'), liste = document.getElementById('soegeliste');
  let fund = [], valgt = -1;
  function soeg(q) {
    q = normal(q.trim());
    if (q.length < 2) return [];
    const alle = [
      ...L.steder().map(s => ({ navn: s.navn, type: s.type, vis: () => visStedPaaKort(s) })),
      ...L.stoppesteder().map(s => ({ navn: s.navn, type: 'Stoppested' + (s.sted ? `, ${s.sted}` : ''), vis: () => { gaaTil(s.x, s.y, .6); L.visStop(s); } })),
      ...gader.map(g => ({ navn: g.navn, type: 'Gade', vis: () => { gaaTil(g.x, g.y, .6); L.marker(g.x, g.y); L.lukPanel(); } })),
    ];
    const set = new Set();
    return alle.map(a => ({ a, i: normal(a.navn).indexOf(q) })).filter(o => o.i >= 0)
      .sort((x, y) => (x.i > 0) - (y.i > 0) || x.a.navn.length - y.a.navn.length)
      .map(o => o.a).filter(a => !set.has(a.navn + a.type) && set.add(a.navn + a.type)).slice(0, 8);
  }
  function visListe() {
    liste.replaceChildren(...fund.map((f, i) => {
      const li = el('li', '', i === valgt ? 'valgt' : ''); li.setAttribute('role', 'option'); li.id = `fund-${i}`;
      li.append(el('strong', f.navn), el('span', f.type));
      li.onmousedown = e => { e.preventDefault(); vaelg(i); };
      return li;
    }));
    if (felt.value.trim().length >= 2 && !fund.length) liste.append(el('li', 'Intet fundet på kortet', 'tom'));
    liste.hidden = !liste.children.length;
    felt.setAttribute('aria-expanded', String(!liste.hidden));
    if (valgt >= 0) felt.setAttribute('aria-activedescendant', `fund-${valgt}`); else felt.removeAttribute('aria-activedescendant');
  }
  function vaelg(i) { const f = fund[i]; if (!f) return; f.vis(); felt.value = ''; fund = []; valgt = -1; visListe(); felt.blur(); }
  if (felt && liste) {
    felt.addEventListener('input', () => { fund = soeg(felt.value); valgt = fund.length ? 0 : -1; visListe(); });
    felt.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { valgt = Math.min(valgt + 1, fund.length - 1); visListe(); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { valgt = Math.max(valgt - 1, 0); visListe(); e.preventDefault(); }
      else if (e.key === 'Enter') { vaelg(Math.max(valgt, 0)); e.preventDefault(); }
      else if (e.key === 'Escape') { felt.value = ''; fund = []; visListe(); felt.blur(); }
    });
    felt.addEventListener('blur', () => setTimeout(() => { liste.hidden = true; felt.setAttribute('aria-expanded', 'false'); }, 150));
  }

  // ---------- Stempelkort ----------
  const NOEGLE = `levendekort-stempler-${by}`;
  let stempler = {};
  try { stempler = JSON.parse(localStorage.getItem(NOEGLE) || '{}'); } catch (e) {}
  const gem = () => { try { localStorage.setItem(NOEGLE, JSON.stringify(stempler)); } catch (e) {} };
  L.stemplet = s => !!stempler[s.id];
  const dato = new Intl.DateTimeFormat('da-DK', { day: 'numeric', month: 'short', year: 'numeric' });
  const stempelKnap = document.getElementById('stempler');
  function opdaterKnap() {
    const n = L.steder().filter(s => stempler[s.id]).length;
    if (stempelKnap) { stempelKnap.textContent = `Stempelkort ${n}/${L.steder().length}`; stempelKnap.hidden = !L.steder().length; }
  }
  L.stederKlar.then(opdaterKnap);

  // Hent telefonens position én gang, og stempl det nærmeste sted, hvis man står ved det.
  async function tjekInd(kun) {
    await kortKlar;
    if (!navigator.geolocation || !kort) { besked('Telefonen kan ikke give en position her.'); return; }
    besked('Finder din position …', 15000);
    navigator.geolocation.getCurrentPosition(pos => {
      const her = kortpixel(pos.coords.longitude, pos.coords.latitude), tolerance = Math.min(pos.coords.accuracy || 0, 40);
      const steder = (kun ? [kun] : L.steder()).map(s => ({ s, m: afstand(her, [s.x, s.yf ?? s.y]) }))   // flade pixels: telefonens position er uden terræn.sort((a, b) => a.m - b.m);
      const naermest = steder[0];
      if (!naermest) { besked('Der er ingen seværdigheder på kortet.'); return; }
      if (naermest.m <= NAER + tolerance) {
        const ny = !stempler[naermest.s.id];
        if (ny) { stempler[naermest.s.id] = new Date().toISOString(); gem(); }
        opdaterKnap();
        const n = L.steder().filter(s => stempler[s.id]).length;
        besked(ny ? `Stempel: ${naermest.s.navn}! ${n} af ${L.steder().length}` : `${naermest.s.navn} er allerede stemplet.`, 5000);
        if (aabentSted) L.visSted(aabentSted); else if (!L.panel.hidden && L.panel.dataset.visning === 'stempler') visStempelkort();
      } else {
        const m = naermest.m >= 1000 ? `${(naermest.m / 1000).toLocaleString('da-DK', { maximumFractionDigits: 1 })} km` : `${Math.round(naermest.m / 10) * 10} m`;
        besked(`Du er ${m} fra ${naermest.s.navn}. Gå inden for ${NAER} m for at få stemplet.`, 6000);
      }
    }, fejl => besked(fejl.code === 1 ? 'Du har ikke givet lov til at bruge din position.' : 'Din position kunne ikke findes. Prøv igen udenfor.', 5000),
    { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 });
  }

  function stempelLinje(s) {
    const d = el('div', '', 'stempellinje');
    if (stempler[s.id]) d.append(el('span', `Stemplet ${dato.format(new Date(stempler[s.id]))}`, 'stemplet'));
    else {
      d.append(el('span', `Stå ved stedet for at få et stempel.`, 'ikke'));
      const k = el('button', 'Tjek ind', 'tjekind'); k.type = 'button'; k.onclick = () => tjekInd(s); d.append(k);
    }
    const delSted = el('button', 'Del', 'delknap'); delSted.type = 'button'; delSted.onclick = () => del(`${s.navn} · Levende kort`); d.append(delSted);
    return d;
  }
  function udvidStedpanel(s, panel) {
    panel.dataset.visning = 'sted';
    const note = panel.querySelector('.note'); panel.insertBefore(stempelLinje(s), note);
  }

  function visStempelkort() {
    const panel = L.panel, steder = L.steder(), n = steder.filter(s => stempler[s.id]).length;
    aabentSted = null; panel.dataset.visning = 'stempler';
    const titel = el('div', '', 'stopnavn'); titel.append(el('strong', 'Stempelkort'), el('span', `${n} af ${steder.length} seværdigheder`));
    const ol = el('ol', '', 'stempelliste');
    for (const s of [...steder].sort((a, b) => !!stempler[b.id] - !!stempler[a.id] || a.navn.localeCompare(b.navn, 'da'))) {
      const li = el('li'), k = el('button'); k.type = 'button';
      k.append(el('span', stempler[s.id] ? '✓' : '', stempler[s.id] ? 'maerke fuld' : 'maerke'), el('span', s.navn, 'navn'), el('span', s.type, 'om'));
      k.onclick = () => visStedPaaKort(s);
      li.append(k); ol.append(li);
    }
    const ind = el('button', 'Tjek ind her', 'tjekind stor'); ind.type = 'button'; ind.onclick = () => tjekInd();
    const fod = el('div', '', 'stempelfod'); fod.append(ind, el('p', `Stå inden for ${NAER} m af en seværdighed. Din position bruges kun på telefonen og gemmes ikke; stemplerne gemmes i din browser.`));
    panel.replaceChildren(L.hoved(titel), ol, fod);
    panel.setAttribute('aria-label', 'Stempelkort'); panel.hidden = false;
  }
  if (stempelKnap) stempelKnap.onclick = () => (!L.panel.hidden && L.panel.dataset.visning === 'stempler') ? L.lukPanel() : visStempelkort();
})();

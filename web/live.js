// Tegner det, der bevæger sig, oven på kortet: busser og tog efter køreplanen, fly og skibe - samt stoppesteder.
// Tjenesten /live/<by> sender positioner i kortets pixelkoordinater; her flyttes de jævnt mellem svarene.
window.levende = window.levende || {};
(() => {
  const by = document.body.dataset.by;
  const laerred = document.getElementById('live');
  const status = document.getElementById('status');
  const maerkat = document.getElementById('maerkat');
  const panel = document.getElementById('plan');
  if (!by || !laerred || !window.viser) return;
  let ctx = laerred.getContext('2d');
  // Køretøjer tegnes på et lag for sig. Bagefter viskes det ud, der står bag et hus (skjul.png, se pipeline/skjul.py),
  // og laget lægges oven på kortet.
  const lag = document.createElement('canvas'), lagCtx = lag.getContext('2d');
  // Med WebGL tegnes køretøjerne på et lærred for sig under 2D-lærredet (gl.js); ellers på 2D-laget ovenfor.
  // Afprøvning på telefonen: ?fps viser billeder pr. sekund; ?uden=biler,koeretoejer,skilte,lys,regn,live slår dele fra.
  const adr = new URLSearchParams(location.search), UDEN = new Set((adr.get('uden') || '').split(',').filter(Boolean));
  // Lag, der kan slås fra i lagpanelet (huskes i browseren) eller i adressen med ?uden=...
  const LAG = [['koeretoejer', 'Busser og tog', 'efter køreplanen'], ['skibe', 'Skibe'], ['fly', 'Fly'],
    ['biler', 'Simulerede biler', 'opdigtede, ikke rigtig trafik'], ['stop', 'Stoppesteder'], ['skilte', 'Seværdigheder'],
    ['kiggere', 'Andre besøgende'], ['regn', 'Regn og sne'], ['minikort', 'Minikort']];
  let SKJULT = new Set();
  try { SKJULT = new Set(JSON.parse(localStorage.getItem('levendekort-lag') || '[]')); } catch (e) {}
  const skjult = n => UDEN.has(n) || SKJULT.has(n);
  const taelling = {};    // lag -> antal i billedet (vises i lagpanelet)
  let lysVaerdi = null;
  if (adr.has('fps')) {
    const maaler = Object.assign(document.createElement('div'), { className: 'fpsmaaler' }); document.body.append(maaler);
    let antal = 0, t0 = performance.now();
    const tael = nu => { antal++; if (nu - t0 > 1000) { maaler.textContent = `${Math.round(antal * 1000 / (nu - t0))} fps · ${glLag ? 'WebGL' : '2D'} · ${window.viser && viser.drawer ? viser.drawer.getType() : ''}`; antal = 0; t0 = nu; } requestAnimationFrame(tael); }; requestAnimationFrame(tael);
  }
  if (UDEN.has('biler') && window.trafik) trafik.paa = false;
  const ctx2d = ctx, glLaerred = document.createElement('canvas');
  glLaerred.className = 'live-gl'; glLaerred.setAttribute('aria-hidden', 'true'); laerred.before(glLaerred);
  let glLag = null;
  try { glLag = window.lavGLLag && adr.get('lag') !== '2d' ? lavGLLag(glLaerred, ctx2d) : null; } catch (e) { glLag = null; }
  if (!glLag) glLaerred.remove();
  // Husmasken (se pipeline/skjul.py): små kort har ét billede (skjul.png, halv opløsning); store kort har fliser
  // (skjul.json + skjul/<i>_<j>.png), som hentes, efterhånden som man ser dem. Den lille oversigt bruges til at
  // afgøre, om et køretøj står bag et hus og derfor ikke kan klikkes på.
  let skjulInfo = null, skjulPrik = null;
  const skjulFliser = new Map();     // 'i_j' -> billede, ældst brugte først
  function lavPrik(billede, mapPxPrCelle, maks) {
    try {
      const f = Math.min(1, maks / Math.max(billede.width, billede.height)), c = document.createElement('canvas');
      c.width = Math.ceil(billede.width * f); c.height = Math.ceil(billede.height * f);
      const g = c.getContext('2d'); g.drawImage(billede, 0, 0, c.width, c.height);
      skjulPrik = { b: c.width, h: c.height, f: mapPxPrCelle / f, d: g.getImageData(0, 0, c.width, c.height).data };
    } catch (e) {}
  }
  function enkeltMaske() {
    const b = new Image();
    b.onload = () => {
      const f = Math.min(1, 4096 / Math.max(b.width, b.height)), c = document.createElement('canvas');   // telefoners teksturgrænse
      try { c.width = Math.round(b.width * f); c.height = Math.round(b.height * f); c.getContext('2d').drawImage(b, 0, 0, c.width, c.height); } catch (e) {}
      skjulInfo = { enkelt: b, lille: c };
      lavPrik(b, 2, b.width / 8);
    };
    b.src = 'skjul.png';
  }
  fetch('skjul.json', { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).then(j => {
    if (!j) return enkeltMaske();
    j.har = new Set(j.fliser); skjulInfo = j;
    const l = new Image(); l.onload = () => lavPrik(l, 1 / j.lilleSkala, l.width); l.src = j.lille;
  }).catch(enkeltMaske);
  // Maskens stykker på skærmen: [{ billede, x0, y0, x1, y1 }] i skærmpixels. ho og vn er kortets hjørner på skærmen.
  function maskeStykker(ho, vn, w, h) {
    if (!skjulInfo || !kortStr) return [];
    if (skjulInfo.enkelt) return [{ billede: glLag ? skjulInfo.lille : skjulInfo.enkelt, x0: ho.x, y0: ho.y, x1: vn.x, y1: vn.y, helt: true }];
    const sx = (vn.x - ho.x) / kortStr[0], sy = (vn.y - ho.y) / kortStr[1], F = skjulInfo.flise / skjulInfo.skala;
    const i0 = Math.max(0, Math.floor(-ho.x / sx / F)), i1 = Math.floor(Math.min(kortStr[0] - 1, (w - ho.x) / sx) / F);
    const j0 = Math.max(0, Math.floor(-ho.y / sy / F)), j1 = Math.floor(Math.min(kortStr[1] - 1, (h - ho.y) / sy) / F);
    if ((i1 - i0 + 1) * (j1 - j0 + 1) > 24) return [];   // så langt ude er køretøjerne alligevel kun prikker
    const ud = [];
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const n = `${i}_${j}`; if (!skjulInfo.har.has(n)) continue;
      let b = skjulFliser.get(n);
      if (b) skjulFliser.delete(n); else { b = new Image(); b.src = `skjul/${n}.png`; }
      skjulFliser.set(n, b);
      if (!b.complete || !b.naturalWidth) continue;
      ud.push({ billede: b, x0: ho.x + i * F * sx, y0: ho.y + j * F * sy,
        x1: ho.x + (i * F + b.naturalWidth / skjulInfo.skala) * sx, y1: ho.y + (j * F + b.naturalHeight / skjulInfo.skala) * sy });
    }
    while (skjulFliser.size > 40) {   // glem de fliser, der ikke er brugt længst
      const [n, b] = skjulFliser.entries().next().value; skjulFliser.delete(n); if (glLag && glLag.glem) glLag.glem(b);
    }
    return ud;
  }
  // Står kortpunktet (x, y) bag et hus? (groft gitter)
  const bagHus = (x, y) => {
    if (!skjulPrik) return false;
    const gx = Math.floor(x / skjulPrik.f), gy = Math.floor(y / skjulPrik.f);
    return gx >= 0 && gy >= 0 && gx < skjulPrik.b && gy < skjulPrik.h && skjulPrik.d[(gy * skjulPrik.b + gx) * 4 + 3] > 128;
  };
  const BLAEK = '#16323a';
  const VOGN = {   // længde, bredde, højde i meter; tag-, side- og endefarve; mindste længde på skærmen i pixels
    bus: { l: 12, b: 2.55, h: 3.1, tag: '#ffe07a', side: '#ffd23f', ende: '#e0b020', tekst: BLAEK, mindst: 17 },
    tog: { l: 24.5, b: 3.0, h: 4.0, tag: '#e8e8e8', side: '#c8102e', ende: '#9c0c24', tekst: BLAEK, mindst: 22 },   // pr. vogn
    bil: { l: 4.5, b: 1.8, h: 1.45, mindst: 9 },
  };
  const TOGVOGNE = 3, TOGAFSTAND = 25.3;                 // vogne pr. tog og meter mellem deres midtpunkter
  const RUDE = 'rgb(22 50 58 / .88)', SIDERUDE = 'rgb(34 66 78 / .82)', DAEK = '#1c1f22';
  const klokken = new Intl.DateTimeFormat('da-DK', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Copenhagen' });
  let data = null, kortStr = null, forskydning = 0, mPrPx = 0.1, sinE = Math.SQRT1_2, cosE = Math.SQRT1_2;
  let stoppesteder = [], tegnede = [], valgt = null;
  let valgtTur = null;    // den tur, hvis rute og køreplan vises
  let valgtStop = null;   // det stoppested, hvis afgange vises
  let foelg = false;      // kortet glider med den valgte bus
  let centrum = [9.92, 57.05];
  const lys = document.getElementById('lys'), vejrlinje = document.getElementById('vejr');
  if (UDEN.has('lys') && lys) lys.hidden = true;
  // Vejrkoder (WMO) -> kort dansk tekst
  const VEJRTEKST = k => k == null ? '' : k === 0 ? 'klart' : k <= 2 ? 'let skyet' : k === 3 ? 'overskyet' : k <= 48 ? 'tåge' : k <= 57 ? 'støvregn'
    : k <= 67 ? 'regn' : k <= 77 ? 'sne' : k <= 82 ? 'regnbyger' : k <= 86 ? 'snebyger' : 'torden';

  // Solens højde over horisonten i grader (tilnærmet; rigeligt til at afgøre dag, tusmørke og nat).
  function solhoejde(tid, lon, lat) {
    const d = new Date(tid * 1000), start = Date.UTC(d.getUTCFullYear(), 0, 0);
    const dag = (d - start) / 864e5, g = 2 * Math.PI / 365 * (dag - 81);
    const dekl = 23.44 * Math.sin(g) * Math.PI / 180;
    const tidsligning = 9.87 * Math.sin(2 * g) - 7.53 * Math.cos(g) - 1.5 * Math.sin(g);       // minutter
    const soltid = d.getUTCHours() + d.getUTCMinutes() / 60 + d.getUTCSeconds() / 3600 + lon / 15 + tidsligning / 60;
    const time = (soltid - 12) * 15 * Math.PI / 180, b = lat * Math.PI / 180;
    return Math.asin(Math.sin(b) * Math.sin(dekl) + Math.cos(b) * Math.cos(dekl) * Math.cos(time)) * 180 / Math.PI;
  }
  // 0 = fuldt dagslys, 1 = nat. Overgangen ligger fra solen står 6 grader over til 6 grader under horisonten.
  const moerke = () => Math.min(Math.max((6 - solhoejde(nuTid(), centrum[0], centrum[1])) / 12, 0), 1);

  fetch('kort.json', { cache: 'no-cache' }).then(r => r.json()).then(k => {
    mPrPx = k.meterPrPixel; const e = k.elevationDeg * Math.PI / 180; sinE = Math.sin(e); cosE = Math.cos(e);
    kortStr = [k.bredde, k.hoejde];
    centrum = k.center;
  });
  const hentStop = () => fetch(`/live/${by}/stop`).then(r => r.ok ? r.json() : []).then(s => { stoppesteder = s; }).catch(() => {});
  const stopKlar = hentStop(); setInterval(hentStop, 30 * 60 * 1000);
  // Seværdigheder (pipeline/steder.py): skilte på tag eller tårn, med tekst og billede fra Wikipedia.
  let steder = [], valgtSted = null, valgtLufthavn = false, markering = null;
  const stederKlar = fetch('steder.json', { cache: 'no-cache' }).then(r => r.ok ? r.json() : { steder: [] }).then(d => { steder = d.steder; return steder; }).catch(() => []);
  const SYMBOL = { 'Kirke': '✝', 'Slot': '♜', 'Museum': 'M', 'Rådhus': '⌂', 'Historisk bygning': '⌂', 'Udsigt': '◎', 'Ruin': '▲', 'Bro': '⌒', 'Park': '♣' };

  const nuTid = () => Date.now() / 1000 + forskydning;

  // ---------- Andre besøgende: hvor de kigger på kortet ----------
  // Et tilfældigt id, der kun lever, så længe fanen er åben. Siden sender kun visningens midtpunkt og zoom; ingen
  // GPS, intet om personen. Serveren glemmer det efter 30 sekunder.
  let mitId = '';
  try { mitId = sessionStorage.getItem('levendekort-kig') || ''; } catch (e) {}
  if (!/^[a-z0-9]{12}$/.test(mitId)) { mitId = Array.from({ length: 12 }, () => '0123456789abcdefghijklmnopqrstuvwxyz'[Math.floor(Math.random() * 36)]).join(''); try { sessionStorage.setItem('levendekort-kig', mitId); } catch (e) {} }
  function minVisning() {
    if (UDEN.has('kiggere') || document.hidden || !viser.world.getItemCount()) return '';
    const c = viser.viewport.viewportToImageCoordinates(viser.viewport.getCenter()), z = viser.viewport.viewportToImageZoom(viser.viewport.getZoom());
    return `?kig=${mitId},${Math.round(c.x)},${Math.round(c.y)},${z.toFixed(3)}`;
  }
  const kiggere = new Map();   // id -> { x, y, z, fra: {x,y}, t0 } (glider roligt til den nye plads)
  const KIGFARVER = ['#e4572e', '#17bebb', '#ffc914', '#76b041', '#9b5de5', '#f15bb5', '#00a6fb', '#ff8c42'];
  function opdaterKiggere(liste) {
    const nu = performance.now(), set = new Set();
    for (const k of liste) {
      set.add(k.id);
      const f = kiggere.get(k.id), her = f ? kigSted(f, nu) : { x: k.x, y: k.y };
      kiggere.set(k.id, { x: k.x, y: k.y, z: k.z, fra: her, t0: nu, farve: KIGFARVER[parseInt(k.id, 36) % KIGFARVER.length] });
    }
    for (const id of [...kiggere.keys()]) if (!set.has(id)) kiggere.delete(id);
  }
  function kigSted(k, nu) { const f = Math.min((nu - k.t0) / 2500, 1), e = f * f * (3 - 2 * f); return { x: k.fra.x + (k.x - k.fra.x) * e, y: k.fra.y + (k.y - k.fra.y) * e }; }
  // Hver anden besøgende: en lille farvet prik midt i det, de ser.
  function tegnKiggere(skala, synlig) {
    if (skjult('kiggere') || !kiggere.size) return;
    const nu = performance.now();
    for (const [id, k] of kiggere) {
      const s = kigSted(k, nu), p = tilSkaerm(s.x, s.y); if (!synlig(p)) continue;
      ctx.save();
      ctx.beginPath(); ctx.arc(p.x, p.y, 7, 0, 7); ctx.fillStyle = k.farve; ctx.fill(); ctx.lineWidth = 2.5; ctx.strokeStyle = '#fff'; ctx.stroke();
      ctx.restore();
      tegnede.push({ p, r: 12, noegle: 'kig:' + id, kig: k, prioritet: 3 });
    }
  }

  async function hent() {
    try {
      const r = await fetch(`/live/${by}${minVisning()}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      forskydning = d.nu - Date.now() / 1000;   // serverens ur i forhold til browserens
      data = d;
      opdaterKiggere(d.kiggere || []);
      if (valgtLufthavn && panel && !panel.hidden) visLufthavn();
      if (!stoppesteder.length) hentStop();
    } catch (e) { data = null; }
    opdaterStatus();
  }

  function opdaterStatus() {
    if (!status) return;
    if (!data) { status.textContent = 'Live-data er ikke tilgængelige lige nu.'; opdaterBiler(); return; }
    // Tæl det, der er i billedet lige nu (kortet er stort; hele byens tal siger ikke så meget).
    const nu = nuTid(), b = viser.viewport.viewportToImageRectangle(viser.viewport.getBounds(true));
    const inde = (x, y) => x >= b.x && y >= b.y && x <= b.x + b.width && y <= b.y + b.height;
    let busser = 0, tog = 0;
    for (const k of data.koeretoejer) { const p = sted(k.spor, nu); if (p && inde(p.x, p.y)) k.type === 'tog' ? tog++ : busser++; }
    const skibe = data.skibe.filter(s => inde(s.x, s.y)).length, fly = data.fly.filter(f => inde(f.x, f.y - f.op)).length;
    Object.assign(taelling, { koeretoejer: busser + tog, skibe, fly, stop: stoppesteder.filter(s => inde(s.x, s.y)).length,
      skilte: steder.filter(s => inde(s.x, s.y)).length, kiggere: kiggere.size });
    if (window.trafik) taelling.biler = trafik.biler.filter(c => { const p = trafik.sted(c); return inde(p.x, p.y); }).length;
    if (!lagpanel.hidden) tegnLagtal();
    const n = (tal, en, flere) => `${tal} ${tal === 1 ? en : flere}`;
    const talt = [];
    if (skjult('koeretoejer')) busser = tog = 0;
    if (data.kilder.koeretoejer === 'køreplan' && (busser || tog))
      talt.push([busser && n(busser, 'bus', 'busser'), tog && n(tog, 'tog', 'tog')].filter(Boolean).join(' og ') + ' efter køreplanen');
    if (skibe && !skjult('skibe')) talt.push(n(skibe, 'skib', 'skibe'));
    if (fly && !skjult('fly')) talt.push(`${fly} fly`);
    if (talt.length) talt[talt.length - 1] += ' i billedet';
    else talt.push(data.kilder.koeretoejer === 'køreplan' ? 'Ingen busser, skibe eller fly i billedet' : 'Ingen skibe eller fly i billedet');
    const dele = data.kilder.koeretoejer !== 'køreplan' ? [data.kilder.koeretoejer, ...talt] : talt;
    if (kiggere.size) dele.push(`${kiggere.size} ${kiggere.size === 1 ? 'anden kigger' : 'andre kigger'} med`);
    status.textContent = dele.join(' · ');
    opdaterBiler();
    if (vejrlinje) {
      const v = data.vejr, ur = klokken.format(new Date(nuTid() * 1000));
      vejrlinje.textContent = v ? `${ur} · ${v.temp}° · ${v.sne && v.nedboer ? 'sne' : VEJRTEKST(v.kode)} · vind ${v.vind} m/s` : ur;
    }
  }

  // Simulerede biler: tæller og knap til at slå dem til og fra. Valget huskes i browseren.
  const bilknap = document.getElementById('biler');
  try { if (window.trafik && localStorage.getItem('levendekort-biler') === 'fra') trafik.paa = false; } catch (e) {}
  function opdaterBiler() {
    if (!bilknap || !window.trafik) return;
    bilknap.hidden = !trafik.klar;
    const n = trafik.biler.length;
    bilknap.setAttribute('aria-pressed', String(trafik.paa));
    bilknap.textContent = trafik.paa ? (n === 1 ? '1 simuleret bil' : `${n} simulerede biler`) : 'Simulerede biler: slået fra';
    bilknap.title = trafik.paa ? 'Bilerne er opdigtede og viser ikke rigtig trafik. Tryk for at skjule dem.' : 'Tryk for at vise simuleret biltrafik';
  }
  function saetBiler(til) {
    trafik.paa = til; opdaterBiler();
    try { localStorage.setItem('levendekort-biler', trafik.paa ? 'til' : 'fra'); } catch (e) {}
  }
  if (bilknap) bilknap.onclick = () => { saetBiler(!trafik.paa); if (!lagpanel.hidden) tegnLagpanel(); };

  // Lagpanelet: en kontakt pr. lag med antallet i billedet.
  const lagknap = document.getElementById('lag'), lagpanel = document.getElementById('lagpanel') || Object.assign(document.createElement('div'), { hidden: true });
  const erTil = n => n === 'biler' ? !!(window.trafik && trafik.paa) : !skjult(n);
  function saetLag(n, til) {
    if (n === 'biler') { if (window.trafik) saetBiler(til); return; }
    UDEN.delete(n); til ? SKJULT.delete(n) : SKJULT.add(n);
    try { localStorage.setItem('levendekort-lag', JSON.stringify([...SKJULT])); } catch (e) {}
    if (n === 'minikort') visMinikort();
    opdaterStatus();
  }
  function visMinikort() { if (viser.navigator) viser.navigator.element.parentNode.style.display = skjult('minikort') ? 'none' : ''; }
  visMinikort();
  function tegnLagpanel() {
    const liste = document.createElement('ul');
    for (const [n, navn, note] of LAG) {
      if (n === 'biler' && !window.trafik) continue;
      if (n === 'minikort' && !viser.navigator) continue;
      const li = document.createElement('li'), l = document.createElement('label'), boks = document.createElement('input');
      boks.type = 'checkbox'; boks.checked = erTil(n); boks.onchange = () => saetLag(n, boks.checked);
      const tekst = document.createElement('span'); tekst.className = 'navn'; tekst.textContent = navn;
      if (note) { const s = document.createElement('small'); s.textContent = note; tekst.append(s); }
      const tal = document.createElement('span'); tal.className = 'tal'; tal.dataset.lag = n;
      l.append(boks, tekst, tal); li.append(l); liste.append(li);
    }
    const fod = document.createElement('p'); fod.textContent = 'Tallene er det, der er i billedet lige nu.';
    lagpanel.replaceChildren(liste, fod);
    tegnLagtal();
  }
  function tegnLagtal() {
    for (const t of lagpanel.querySelectorAll('.tal')) {
      const v = taelling[t.dataset.lag]; t.textContent = v === undefined || !erTil(t.dataset.lag) ? '' : String(v);
    }
  }
  if (lagknap) lagknap.onclick = () => {
    const aaben = lagpanel.hidden; lagpanel.hidden = !aaben; lagknap.setAttribute('aria-expanded', String(aaben));
    if (aaben) { opdaterStatus(); tegnLagpanel(); }
  };

  // Nedbør: skrå streger for regn, prikker for sne. Mængden følger den målte nedbør, retningen vinden.
  const draaber = Array.from({ length: 260 }, () => ({ x: Math.random(), y: Math.random(), f: .6 + Math.random() * .8 }));
  function nedboer(w, h) {
    const v = data && data.vejr; if (!v || !v.nedboer) return;
    const antal = Math.min(draaber.length, Math.round(40 + v.nedboer * 400)), t = performance.now() / 1000;
    const haeld = Math.max(-.6, Math.min(.6, -Math.sin(v.vindretning * Math.PI / 180) * v.vind / 12));   // vinden skubber regnen
    ctx.save();
    if (v.sne) {
      ctx.fillStyle = 'rgb(255 255 255 / .85)';
      for (let i = 0; i < antal; i++) { const d = draaber[i]; const y = ((d.y + t * .07 * d.f) % 1) * h, x = ((d.x + haeld * t * .03 + Math.sin(t * d.f + i) * .004 + 10) % 1) * w; ctx.beginPath(); ctx.arc(x, y, 1.6 * d.f, 0, 7); ctx.fill(); }
    } else {
      ctx.strokeStyle = 'rgb(210 230 245 / .5)'; ctx.lineWidth = 1.2; ctx.beginPath();
      for (let i = 0; i < antal; i++) { const d = draaber[i]; const y = ((d.y + t * 1.1 * d.f) % 1) * h, x = ((d.x + haeld * t * .5 + 10) % 1) * w; ctx.moveTo(x, y); ctx.lineTo(x + haeld * 14, y + 14 * d.f); }
      ctx.stroke();
    }
    ctx.restore();
  }

  // Position og retning på et spor [[tid, x, y], ...] til et tidspunkt; null uden for sporet.
  function sted(spor, t) {
    if (!spor.length || t < spor[0][0] || t > spor[spor.length - 1][0]) return null;
    let i = 1;
    while (i < spor.length - 1 && spor[i][0] < t) i++;
    const a = spor[i - 1], b = spor[i];
    const f = b[0] > a[0] ? (t - a[0]) / (b[0] - a[0]) : 0;
    // retning: nærmeste stykke med reel bevægelse (holder køretøjet stille, peger det stadig fremad)
    let dx = b[1] - a[1], dy = b[2] - a[2];
    for (let j = i; Math.hypot(dx, dy) < 2 && j < spor.length - 1; j++) { dx = spor[j + 1][1] - spor[j][1]; dy = spor[j + 1][2] - spor[j][2]; }
    for (let j = i - 1; Math.hypot(dx, dy) < 2 && j > 0; j--) { dx = spor[j][1] - spor[j - 1][1]; dy = spor[j][2] - spor[j - 1][2]; }
    return { x: a[1] + (b[1] - a[1]) * f, y: a[2] + (b[2] - a[2]) * f, dx, dy, i };
  }

  // Punkt d meter bag et sted på sporet (d < 0: foran), med retning. Bruges til togets vogne, så de følger sporet
  // gennem sving. Løber sporet ud, fortsættes ligeud.
  function langs(spor, s, d) {
    const meter = (a, b) => Math.hypot((b[1] - a[1]) * mPrPx, (b[2] - a[2]) * mPrPx / sinE);
    const frem = d < 0, skridt = frem ? 1 : -1;
    let rest = Math.abs(d), cur = [0, s.x, s.y], j = frem ? s.i : s.i - 1;
    for (; j >= 0 && j < spor.length; j += skridt) {
      const q = spor[j], l = meter(cur, q);
      if (l > 0.01) {
        // retningen er altid kørselsretningen: fremad langs sporet
        if (l >= rest) { const f = rest / l; return { x: cur[1] + (q[1] - cur[1]) * f, y: cur[2] + (q[2] - cur[2]) * f, dx: (q[1] - cur[1]) * skridt, dy: (q[2] - cur[2]) * skridt }; }
        rest -= l;
      }
      cur = q;
    }
    const l = Math.hypot(s.dx * mPrPx, s.dy * mPrPx / sinE) || 1;   // kortpixels pr. meter i kørselsretningen
    return { x: cur[1] + skridt * s.dx / l * rest, y: cur[2] + skridt * s.dy / l * rest, dx: s.dx, dy: s.dy };
  }

  function tilSkaerm(x, y) { return viser.viewport.imageToViewerElementCoordinates(new OpenSeadragon.Point(x, y)); }

  // ---------- Køretøjer i 3D, set i kortets egen skrå projektion (kameraet står i syd og kigger mod nord) ----------
  // ramme(): koordinatsystem for ét køretøj. pt(a, b, h) = a meter frem, b meter til højre, h meter op -> skærmpunkt.
  // p: skærmpunkt for køretøjets midte på jorden; (dx, dy): kørselsretning i kortpixels.
  function ramme(p, dx, dy, v, skala) {
    let oe = dx, no = -dy / sinE; const n = Math.hypot(oe, no) || 1; oe /= n; no /= n;   // retning på jorden (øst, nord)
    let px = skala / mPrPx;                               // skærmpixels pr. meter
    if (v.l * px < v.mindst) px = v.mindst / v.l;         // hold køretøjet synligt, når der er zoomet langt ud
    return { oe, no, px, pt: (a, b, h) => ({ x: p.x + (a * oe + b * no) * px, y: p.y - (a * no - b * oe) * px * sinE - h * px * cosE }) };
  }
  function flade(pkt, farve, streg = true) {
    ctx.beginPath(); pkt.forEach((q, i) => i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y)); ctx.closePath();
    ctx.fillStyle = farve; ctx.fill(); if (streg) ctx.stroke();
  }
  // Et rektangel på en side: side(u, h) giver punktet u meter hen ad siden og h meter oppe.
  const felt = (side, u0, u1, h0, h1, farve) => flade([side(u0, h0), side(u1, h0), side(u1, h1), side(u0, h1)], farve, false);
  function skygge(r, L, B) {   // skygge på jorden, forskudt lidt væk fra solen
    const o = { x: r.px * 1.1, y: -r.px * .45 };
    flade([r.pt(L, B, 0), r.pt(L, -B, 0), r.pt(-L, -B, 0), r.pt(-L, B, 0)].map(q => ({ x: q.x + o.x, y: q.y + o.y })), 'rgb(0 0 0 / .25)', false);
  }
  // En kasse fra a0 til a1 (frem), halv bredde B, fra højde h0 til h1. Kun de sider, der vender mod kameraet,
  // tegnes (de har en sydvendt normal). Returnerer de synlige sider, så der kan tegnes ruder, døre og hjul på dem:
  // for/bag: (b, h); venstre/højre: (a, h).
  function kasse(r, a0, a1, B, h0, h1, f) {
    const { pt, oe, no } = r, s = {};
    if (no < 0) { s.for = (b, h) => pt(a1, b, h); felt(s.for, -B, B, h0, h1, f.ende); }
    if (no > 0) { s.bag = (b, h) => pt(a0, -b, h); felt(s.bag, -B, B, h0, h1, f.ende); }
    if (oe < 0) { s.venstre = (a, h) => pt(a, -B, h); felt(s.venstre, a0, a1, h0, h1, f.side); }
    if (oe > 0) { s.hoejre = (a, h) => pt(a, B, h); felt(s.hoejre, a0, a1, h0, h1, f.side); }
    const top = [pt(a1, B, h1), pt(a1, -B, h1), pt(a0, -B, h1), pt(a0, B, h1)];
    // kanter: omrids af hele kassen, så den står skarpt mod kortet
    flade(top, f.tag);
    for (const navn of ['for', 'bag']) if (s[navn]) flade([s[navn](-B, h0), s[navn](B, h0), s[navn](B, h1), s[navn](-B, h1)], 'transparent');
    for (const navn of ['venstre', 'hoejre']) if (s[navn]) flade([s[navn](a0, h0), s[navn](a1, h0), s[navn](a1, h1), s[navn](a0, h1)], 'transparent');
    return s;
  }
  function hjul(side, a, radius) {   // et hjul på en side: en mørk skive, der står lodret
    const pkt = []; for (let k = 0; k < 12; k++) { const t = k / 12 * 2 * Math.PI; pkt.push(side(a + Math.cos(t) * radius, radius + Math.sin(t) * radius)); }
    flade(pkt, DAEK, false);
  }
  const moerkere = (hex, f) => { const n = parseInt(hex.slice(1), 16); return `rgb(${(n >> 16) * f | 0} ${(n >> 8 & 255) * f | 0} ${(n & 255) * f | 0})`; };
  function stregstil(r, tyk) { ctx.lineJoin = 'round'; ctx.lineWidth = Math.max(.7, r.px * tyk); ctx.strokeStyle = BLAEK; }

  // Bybus: gul, med rudebånd og vinduesstolper, døre i højre side, hjul, frontrude med linjeskilt og klimaanlæg på taget.
  function bus(p, dx, dy, skala, tekst) {
    const v = VOGN.bus, r = ramme(p, dx, dy, v, skala), L = v.l / 2, B = v.b / 2, fin = v.l * r.px > 44;
    skygge(r, L, B); stregstil(r, .1);
    const s = kasse(r, -L, L, B, 0, v.h, v);
    for (const side of [s.venstre, s.hoejre]) {
      if (!side) continue;
      felt(side, -L + .5, L - .35, 1.2, 2.75, SIDERUDE);
      if (fin) {
        ctx.save(); ctx.strokeStyle = v.side; ctx.lineWidth = Math.max(1, r.px * .13); ctx.beginPath();
        for (let a = -L + 2.1; a < L - .9; a += 1.55) { const q0 = side(a, 1.2), q1 = side(a, 2.75); ctx.moveTo(q0.x, q0.y); ctx.lineTo(q1.x, q1.y); }
        ctx.stroke(); ctx.restore();
        hjul(side, L - 2.6, .5); hjul(side, -L + 3.1, .5);
      }
    }
    if (s.hoejre) {   // døre: fordør og midterdør
      for (const [a0, a1] of [[L - 2.25, L - 1.05], [-.65, .65]]) felt(s.hoejre, a0, a1, .2, 2.75, 'rgb(48 88 100 / .92)');
    }
    if (s.for) {
      felt(s.for, -B + .12, B - .12, 1.0, 2.62, RUDE);
      felt(s.for, -B + .25, B - .25, 2.7, 3.0, '#141414');
      const hoej = .3 * r.px * cosE;
      if (tekst && hoej >= 6) {
        const m = s.for(0, 2.85); ctx.font = `700 ${Math.min(hoej, 14)}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillStyle = '#ffb21a'; ctx.fillText(tekst, m.x, m.y + .5);
      }
      if (fin) { felt(s.for, -B + .2, -B + .55, .45, .7, '#fff8d8'); felt(s.for, B - .55, B - .2, .45, .7, '#fff8d8'); }
    }
    if (s.bag) { felt(s.bag, -B + .3, B - .3, 1.9, 2.7, RUDE); if (fin) { felt(s.bag, -B + .15, -B + .45, .5, 1.0, '#c22'); felt(s.bag, B - .45, B - .15, .5, 1.0, '#c22'); } }
    if (fin) kasse(r, -L + .9, -L + 3.6, B * .72, v.h, v.h + .32, { tag: '#f1efe6', side: '#d9d6c8', ende: '#cbc8ba' });
    const midt = r.pt(1.2, 0, v.h), taghoejde = v.b * r.px * .8;
    if (tekst && taghoejde >= 8) {
      ctx.font = `700 ${Math.min(taghoejde, 16)}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = v.tekst; ctx.fillText(tekst, midt.x, midt.y + .5);
    }
    return { midt: r.pt(0, 0, v.h), r: Math.max(v.l * r.px / 2, 14) };
  }

  // Én togvogn: rød med hvidt tag, rudebånd og bogier. Forreste og bageste vogn har en skrå førerfront.
  function togvogn(p, dx, dy, skala, forrest, bagerst) {
    const v = VOGN.tog, r = ramme(p, dx, dy, v, skala), L = v.l / 2, B = v.b / 2, fin = v.l * r.px > 60;
    skygge(r, L, B); stregstil(r, .1);
    const s = kasse(r, -L, L, B, 0, v.h, v);
    for (const side of [s.venstre, s.hoejre]) {
      if (!side) continue;
      felt(side, -L + 1.2, L - 1.2, 1.9, 3.1, SIDERUDE);
      if (fin) {
        ctx.save(); ctx.strokeStyle = v.side; ctx.lineWidth = Math.max(1, r.px * .16); ctx.beginPath();
        for (let a = -L + 3; a < L - 2; a += 2.4) { const q0 = side(a, 1.9), q1 = side(a, 3.1); ctx.moveTo(q0.x, q0.y); ctx.lineTo(q1.x, q1.y); }
        ctx.stroke(); ctx.restore();
        for (const a of [-L + 2.5, -L + 4.8, L - 4.8, L - 2.5]) hjul(side, a, .45);
        felt(side, -L + .4, -L + 1.1, .4, 3.2, 'rgb(48 88 100 / .9)'); felt(side, L - 1.1, L - .4, .4, 3.2, 'rgb(48 88 100 / .9)');
      }
    }
    if (s.for) felt(s.for, -B + .2, B - .2, forrest ? 2.0 : 1.2, forrest ? 3.4 : 3.2, forrest ? RUDE : 'rgb(60 60 60 / .9)');
    if (s.bag) felt(s.bag, -B + .2, B - .2, bagerst ? 2.0 : 1.2, bagerst ? 3.4 : 3.2, bagerst ? RUDE : 'rgb(60 60 60 / .9)');
    return { midt: r.pt(0, 0, v.h), r: Math.max(v.l * r.px / 2, 14) };
  }

  // Personbil: karrosseri og en kabine med ruder rundt om. Når den er lille på skærmen, blot en kasse.
  function bil(p, dx, dy, skala, farve) {
    const v = VOGN.bil, r = ramme(p, dx, dy, v, skala), L = v.l / 2, B = v.b / 2;
    skygge(r, L, B); stregstil(r, .05);
    const krop = { tag: farve, side: moerkere(farve, .84), ende: moerkere(farve, .74) };
    if (v.l * r.px < 16) { kasse(r, -L, L, B, 0, v.h * .8, krop); return r; }
    const s = kasse(r, -L, L, B, .12, .78, krop);
    if (v.l * r.px > 26) for (const side of [s.venstre, s.hoejre]) if (side) { hjul(side, L - .8, .32); hjul(side, -L + .85, .32); }
    if (s.for) { felt(s.for, -B + .1, -B + .35, .5, .65, '#fffbe6'); felt(s.for, B - .35, B - .1, .5, .65, '#fffbe6'); }
    if (s.bag) { felt(s.bag, -B + .1, -B + .35, .5, .65, '#d0242a'); felt(s.bag, B - .35, B - .1, .5, .65, '#d0242a'); }
    kasse(r, -L * .62, L * .28, B * .86, .78, v.h, { tag: farve, side: SIDERUDE, ende: RUDE });
    return r;
  }

  // Lyskegle foran køretøjet, når det er mørkt.
  function lygter(p, dx, dy, v, skala, styrke, laengde, spred) {
    const r = ramme(p, dx, dy, v, skala), L = v.l / 2;
    const a = r.pt(L, 0, 0), l = r.pt(L + laengde, spred, 0), h = r.pt(L + laengde, -spred, 0);
    const g = ctx.createLinearGradient(a.x, a.y, (l.x + h.x) / 2, (l.y + h.y) / 2);
    g.addColorStop(0, `rgb(255 244 190 / ${.55 * styrke})`); g.addColorStop(1, 'rgb(255 244 190 / 0)');
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(l.x, l.y); ctx.lineTo(h.x, h.y); ctx.closePath(); ctx.fillStyle = g; ctx.fill();
  }

  function skrog(p, v, laengde, bredde) {
    ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(v);
    ctx.beginPath(); ctx.moveTo(laengde / 2, 0); ctx.lineTo(laengde * .2, -bredde / 2); ctx.lineTo(-laengde / 2, -bredde / 2);
    ctx.lineTo(-laengde / 2, bredde / 2); ctx.lineTo(laengde * .2, bredde / 2); ctx.closePath();
    ctx.fillStyle = '#f4f1ea'; ctx.strokeStyle = BLAEK; ctx.lineWidth = 1.2; ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#c8553d'; ctx.fillRect(-laengde * .3, -bredde * .25, laengde * .25, bredde * .5);
    ctx.restore();
  }

  function flyver(p, v, s, alfa, farve) {
    ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(v); ctx.globalAlpha = alfa; ctx.fillStyle = farve;
    ctx.beginPath();
    ctx.moveTo(s * .5, 0); ctx.lineTo(s * .1, -s * .07); ctx.lineTo(-s * .12, -s * .5); ctx.lineTo(-s * .22, -s * .5); ctx.lineTo(-s * .1, -s * .07);
    ctx.lineTo(-s * .4, -s * .05); ctx.lineTo(-s * .5, -s * .2); ctx.lineTo(-s * .56, -s * .2); ctx.lineTo(-s * .5, 0);
    ctx.lineTo(-s * .56, s * .2); ctx.lineTo(-s * .5, s * .2); ctx.lineTo(-s * .4, s * .05); ctx.lineTo(-s * .1, s * .07);
    ctx.lineTo(-s * .22, s * .5); ctx.lineTo(-s * .12, s * .5); ctx.lineTo(s * .1, s * .07); ctx.closePath(); ctx.fill();
    if (alfa === 1) { ctx.strokeStyle = BLAEK; ctx.lineWidth = 1; ctx.stroke(); }
    ctx.restore();
  }

  // Den valgte turs rute: en tydelig streg langs gaderne og en prik ved hvert stoppested på kortet.
  function tegnRute(t, nu) {
    const farve = t.type === 'tog' ? '#c8102e' : '#0b6e99';
    ctx.lineJoin = ctx.lineCap = 'round';
    for (const [bredde, stil] of [[9, 'rgb(255 255 255 / .9)'], [5, farve]]) {
      ctx.beginPath();
      t.rute.forEach(([x, y], i) => { const p = tilSkaerm(x, y); i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); });
      ctx.lineWidth = bredde; ctx.strokeStyle = stil; ctx.stroke();
    }
    for (const s of t.stop) {
      if (!s.paaKort) continue;
      const p = tilSkaerm(s.x, s.y);
      ctx.beginPath(); ctx.arc(p.x, p.y, 6, 0, 7); ctx.fillStyle = s.afg < nu ? '#c9d3d6' : '#fff'; ctx.fill();
      ctx.lineWidth = 2.5; ctx.strokeStyle = farve; ctx.stroke();
    }
  }

  // Færre simulerede biler på telefoner, og færre endnu, hvis enheden ikke kan følge med: måler, hvor lang tid
  // hvert billede tager, og skruer ned (eller op igen, dog ikke over loftet), så kortet stadig er let at trække i.
  const telefon = matchMedia('(pointer: coarse)').matches || Math.min(innerWidth, innerHeight) < 600;
  const bilLoft = telefon ? .2 : 1;
  let bilAndel = bilLoft, billedtid = 16, sidstBillede = performance.now(), sidstTilpasset = 0;
  if (window.trafik) trafik.andel = bilAndel;
  function tilpasBiler() {
    const nu = performance.now(), dt = nu - sidstBillede; sidstBillede = nu;
    if (dt < 200) billedtid = billedtid * .95 + dt * .05;          // spring pauser over (fx skjult fane)
    if (!window.trafik || nu - sidstTilpasset < 2000) return;
    sidstTilpasset = nu;
    if (billedtid > 24 && bilAndel > .08) bilAndel *= .7;
    else if (billedtid < 18 && bilAndel < bilLoft) bilAndel = Math.min(bilLoft, bilAndel * 1.15);
    trafik.andel = bilAndel;
  }

  // Et skilt pr. seværdighed: en streg fra stedet på jorden op til skiltet på taget, et symbol og (tæt på) navnet.
  // Lufthavnen: et skilt, der viser de fly, der er ved lufthavnen lige nu (ADS-B).
  function tegnLufthavn(l, skala, synlig) {
    const p = tilSkaerm(l.x, l.y); if (!synlig(p)) return;
    const r = skala >= .3 ? 15 : 12, n = l.fly.length;
    ctx.save();
    ctx.beginPath(); ctx.arc(p.x + 1, p.y + 2, r, 0, 7); ctx.fillStyle = 'rgb(0 0 0 / .22)'; ctx.fill();
    ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fillStyle = valgtLufthavn ? '#ffd23f' : '#f6f3ec'; ctx.fill();
    ctx.lineWidth = 2; ctx.strokeStyle = BLAEK; ctx.stroke();
    ctx.fillStyle = BLAEK; ctx.font = `700 ${Math.round(r * 1.15)}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('✈', p.x, p.y + 1);
    if (n) {   // antal fly ved lufthavnen
      const bx = p.x + r * .8, by = p.y - r * .8;
      ctx.beginPath(); ctx.arc(bx, by, 8, 0, 7); ctx.fillStyle = '#c8102e'; ctx.fill(); ctx.lineWidth = 1.5; ctx.strokeStyle = '#fff'; ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.font = '700 10.5px system-ui, sans-serif'; ctx.fillText(String(n), bx, by + .5);
    }
    if (skala >= .12) {
      ctx.font = '600 12.5px system-ui, sans-serif'; ctx.textAlign = 'left'; ctx.lineJoin = 'round';
      ctx.lineWidth = 3.5; ctx.strokeStyle = 'rgb(246 243 236 / .95)'; ctx.strokeText(l.navn, p.x + r + 6, p.y + 1);
      ctx.fillStyle = BLAEK; ctx.fillText(l.navn, p.x + r + 6, p.y + 1);
    }
    ctx.restore();
    tegnede.push({ p, r: r + 3, lufthavn: true, prioritet: 0 });
  }
  function visLufthavn() {
    const l = data && data.lufthavn; if (!panel || !l) return;
    valgtTur = null; valgtStop = null; valgtSted = null; valgtLufthavn = true;
    const titel = el('div', '', 'stopnavn'); titel.append(el('strong', l.navn), el('span', 'Fly ved lufthavnen lige nu'));
    const liste = el('ol', '', 'lufthavnsfly');
    for (const f of l.fly) {
      const li = el('li'), navn = el('div', '', 'flynavn');
      navn.append(el('strong', f.navn || f.reg || 'Ukendt fly'), el('span', [f.model, f.reg && f.navn ? f.reg : ''].filter(Boolean).join(' · ')));
      const tal = f.status === 'på jorden' ? `${f.afstand} km væk` : `${f.hoejde} m · ${f.fart} km/t · ${f.afstand} km væk`;
      li.append(navn, el('span', f.status, 'flystatus status-' + f.status.replace(/ /g, '-')), el('small', tal));
      liste.append(li);
    }
    if (!l.fly.length) liste.append(el('li', l.data ? 'Ingen fly på jorden eller i lav højde ved lufthavnen lige nu.' : 'Flydata er ikke tilgængelige lige nu.', 'tom'));
    const note = el('p', `Fly inden for 15 km og under 2.000 m, fra ADS-B (${data.kilder.fly}). Ikke en tidsplan. `, 'note');
    const link = el('a', 'Afgange og ankomster på aal.dk'); link.href = 'https://aal.dk/'; link.target = '_blank'; link.rel = 'noopener';
    note.append(link);
    panel.replaceChildren(hoved(titel), liste, note);
    panel.setAttribute('aria-label', `Fly ved ${l.navn}`);
    panel.dataset.visning = 'lufthavn'; if (levende.naarLuk) levende.naarLuk();
    panel.hidden = false;
  }

  function tegnSteder(skala, synlig) {
    const r = skala >= .3 ? 13 : 10;
    for (const s of steder) {
      const jord = tilSkaerm(s.x, s.y), p = tilSkaerm(s.x, s.y - s.op);
      if (!synlig(p)) continue;
      const aktiv = valgtSted && valgtSted.id === s.id;
      ctx.save();
      if (p.y < jord.y - r) {
        ctx.strokeStyle = 'rgb(22 50 58 / .55)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(jord.x, jord.y); ctx.lineTo(p.x, p.y + r); ctx.stroke();
        ctx.fillStyle = BLAEK; ctx.beginPath(); ctx.arc(jord.x, jord.y, 2.5, 0, 7); ctx.fill();
      }
      ctx.beginPath(); ctx.arc(p.x + 1, p.y + 2, r, 0, 7); ctx.fillStyle = 'rgb(0 0 0 / .22)'; ctx.fill();   // skygge (slørede skygger er dyre på telefoner)
      ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fillStyle = aktiv ? '#ffd23f' : '#f6f3ec'; ctx.fill();
      ctx.lineWidth = 2; ctx.strokeStyle = BLAEK; ctx.stroke();
      ctx.fillStyle = BLAEK; ctx.font = `700 ${Math.round(r * 1.05)}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(SYMBOL[s.type] || '★', p.x, p.y + 1);
      if (skala >= .3) {
        ctx.font = '600 12.5px system-ui, sans-serif'; ctx.textAlign = 'left'; ctx.lineJoin = 'round';
        ctx.lineWidth = 3.5; ctx.strokeStyle = 'rgb(246 243 236 / .95)'; ctx.strokeText(s.navn, p.x + r + 5, p.y + 1);
        ctx.fillStyle = BLAEK; ctx.fillText(s.navn, p.x + r + 5, p.y + 1);
      }
      ctx.restore();
      if (window.levende.stemplet && levende.stemplet(s)) {   // stemplet: et guldflueben på skiltet
        const bx = p.x + r * .75, by = p.y - r * .75;
        ctx.beginPath(); ctx.arc(bx, by, 6.5, 0, 7); ctx.fillStyle = '#ffd23f'; ctx.fill(); ctx.lineWidth = 1.5; ctx.strokeStyle = BLAEK; ctx.stroke();
        ctx.beginPath(); ctx.moveTo(bx - 3, by); ctx.lineTo(bx - .8, by + 2.4); ctx.lineTo(bx + 3.2, by - 2.6); ctx.lineWidth = 1.8; ctx.stroke();
      }
      tegnede.push({ p, r: r + 2, sted: s, prioritet: 1 });
    }
  }

  function tegn() {
    // Højst dobbelt opløsning: telefoner har ofte 3x, og det tredobler arbejdet uden at kunne ses på køretøjerne.
    const dpr = Math.min(window.devicePixelRatio || 1, 2), w = laerred.clientWidth, h = laerred.clientHeight;
    tilpasBiler();
    if (laerred.width !== Math.round(w * dpr) || laerred.height !== Math.round(h * dpr)) { laerred.width = Math.round(w * dpr); laerred.height = Math.round(h * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    tegnede = [];
    let foelgTil = null;
    const nat = moerke();
    if (lys && !UDEN.has('lys')) {   // skriv kun til siden, når mørket faktisk ændrer sig (hvert billede koster)
      const o = (nat * .38).toFixed(2);
      if (o !== lysVaerdi) { lysVaerdi = o; lys.style.opacity = o; lys.hidden = o === '0.00'; }
    }
    if (viser.world.getItemCount()) {
      const nu = nuTid();
      const skala = viser.viewport.viewportToImageZoom(viser.viewport.getZoom(true));   // skærmpixels pr. kortpixel
      const meter = m => m / mPrPx * skala;
      const synlig = p => p.x > -80 && p.y > -80 && p.x < w + 80 && p.y < h + 80;

      // Stoppesteder: små skilte, når der er zoomet nok ind til at skelne dem.
      if (skala >= 0.1 && !skjult('stop')) {
        for (const s of stoppesteder) {
          const p = tilSkaerm(s.x, s.y); if (!synlig(p)) continue;
          const aktiv = valgtStop && valgtStop.id === s.id, r = aktiv ? 9 : 6;
          ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fillStyle = aktiv ? '#ffd23f' : '#fff'; ctx.fill();
          ctx.lineWidth = 2; ctx.strokeStyle = BLAEK; ctx.stroke();
          ctx.fillStyle = BLAEK; ctx.fillRect(p.x - r * .45, p.y - r * .3, r * .9, r * .6);   // lille bus-symbol
          tegnede.push({ p, r: 11, stop: s, prioritet: 1 });
        }
      }
      if (valgtTur) tegnRute(valgtTur, nu);

      // Køretøjer (busser, togvogne og simulerede biler) tegnes bagfra og frem, så de forreste dækker de bageste.
      const ting = [];
      const ring = p => { ctx.beginPath(); ctx.ellipse(p.x, p.y, 26, 26 * sinE, 0, 0, 7); ctx.fillStyle = 'rgb(255 255 255 / .6)'; ctx.fill(); ctx.strokeStyle = BLAEK; ctx.lineWidth = 2; ctx.stroke(); };
      if (data) for (const k of data.koeretoejer) {
        const s = sted(k.spor, nu); if (!s) continue;
        const p = tilSkaerm(s.x, s.y), valgtNu = valgtTur && valgtTur.id === k.id;
        if (foelg && valgtNu) foelgTil = s;
        if (valgtNu && synlig(p)) ting.push({ y: -Infinity, tegn: () => ring(p) });
        if (k.type === 'tog') {
          // Vognene følger sporet: forreste vogn foran midtpunktet, bageste bagved.
          for (let n = 0; n < TOGVOGNE; n++) {
            const d = (n - (TOGVOGNE - 1) / 2) * TOGAFSTAND, q = d ? langs(k.spor, s, d) : s, qp = tilSkaerm(q.x, q.y);
            if (!synlig(qp)) continue;
            ting.push({ y: qp.y, tegn: () => {
              if (n === 0 && nat > .35) lygter(qp, q.dx, q.dy, VOGN.tog, skala, nat, 30, 6);
              const o = togvogn(qp, q.dx, q.dy, skala, n === 0, n === TOGVOGNE - 1);
              if (!bagHus(q.x, q.y)) tegnede.push({ p: o.midt, r: o.r, tur: k.id, prioritet: 0 });
            } });
          }
        } else if (synlig(p)) {
          ting.push({ y: p.y, tegn: () => {
            if (nat > .35) lygter(p, s.dx, s.dy, VOGN.bus, skala, nat, 22, 7);
            if (glLag) glLag.skjulTekst = bagHus(s.x, s.y);
            const o = bus(p, s.dx, s.dy, skala, k.linje);
            if (!bagHus(s.x, s.y)) tegnede.push({ p: o.midt, r: o.r, tur: k.id, prioritet: 0 });
          } });
        }
      }
      if (window.trafik && trafik.klar) {
        const u = viser.viewport.viewportToImageRectangle(viser.viewport.getBounds(true));   // det synlige udsnit
        trafik.omraade(u.x, u.y, u.x + u.width, u.y + u.height);
        trafik.opdater(nu);
        for (const c of trafik.biler) {
          const s = trafik.sted(c), p = tilSkaerm(s.x, s.y); if (!synlig(p)) continue;
          ting.push({ y: p.y, tegn: () => {
            if (nat > .35) lygter(p, s.dx, s.dy, VOGN.bil, skala, nat * .8, 11, 2.6);
            const r = bil(p, s.dx, s.dy, skala, c.farve);
            if (!bagHus(s.x, s.y)) tegnede.push({ p, r: Math.max(VOGN.bil.l * r.px / 2, 9), noegle: 'bil:' + c.id, tekst: 'Simuleret bil', note: 'Opdigtet trafik, ikke en rigtig bil', prioritet: 2 });
          } });
        }
      }
      if (skjult('koeretoejer')) ting.length = 0;
      ting.sort((a, b) => a.y - b.y);
      // Busser, tog og biler hører til på jorden: de tegnes på laget, alt uden for kortets kant skæres væk, og det,
      // der står bag et hus, viskes ud.
      const hoved = ctx;
      const ho = kortStr && tilSkaerm(0, 0), vn = kortStr && tilSkaerm(kortStr[0], kortStr[1]);
      if (glLag) {
        glLag.start(laerred.width, laerred.height); ctx = glLag; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        for (const t of ting) t.tegn();
        ctx = hoved; glLag.skjulTekst = false;
        glLag.tegn(kortStr ? [ho.x * dpr, ho.y * dpr, (vn.x - ho.x) * dpr, (vn.y - ho.y) * dpr] : null);
        if (kortStr) for (const m of maskeStykker(ho, vn, w, h)) glLag.maske(m.billede, m.x0 * dpr, m.y0 * dpr, m.x1 * dpr, m.y1 * dpr);
      } else {
      if (lag.width !== laerred.width || lag.height !== laerred.height) { lag.width = laerred.width; lag.height = laerred.height; }
      ctx = lagCtx; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
      ctx.save();
      if (kortStr) { ctx.beginPath(); ctx.rect(ho.x, ho.y, vn.x - ho.x, vn.y - ho.y); ctx.clip(); }
      for (const t of ting) t.tegn();
      ctx.restore();
      if (kortStr) {
        // Kun de dele af masken, der er på skærmen (hele masken skaleret hvert billede er tungt på en telefon).
        ctx.globalCompositeOperation = 'destination-out';
        for (const m of maskeStykker(ho, vn, w, h)) {
          const bw = m.billede.naturalWidth || m.billede.width, bh = m.billede.naturalHeight || m.billede.height;
          const sx = bw / (m.x1 - m.x0), sy = bh / (m.y1 - m.y0);
          const x0 = Math.max(m.x0, 0), y0 = Math.max(m.y0, 0), x1 = Math.min(m.x1, w), y1 = Math.min(m.y1, h);
          if (x1 > x0 && y1 > y0) ctx.drawImage(m.billede, (x0 - m.x0) * sx, (y0 - m.y0) * sy, (x1 - x0) * sx, (y1 - y0) * sy, x0, y0, x1 - x0, y1 - y0);
        }
        ctx.globalCompositeOperation = 'source-over';
      }
      ctx = hoved;
      if (lag.width && lag.height) { ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(lag, 0, 0); ctx.restore(); }
      }

      if (data) {
        if (!skjult('skibe')) for (const s of data.skibe) {
          const dt = Math.min(nu - s.t, 120), p = tilSkaerm(s.x + s.vx * dt, s.y + s.vy * dt);
          const laengde = Math.max(meter(s.laengde || 20), 16);
          skrog(p, (s.retning - 90) * Math.PI / 180, laengde, Math.max(laengde * .28, 6));
          tegnede.push({ p, r: Math.max(laengde / 2, 12), noegle: 'skib:' + s.id, tekst: s.navn || 'Skib', note: `${s.fart} knob`, prioritet: 0 });
        }
        if (!skjult('fly')) for (const f of data.fly) {
          const dt = Math.min(nu - f.t, 30), x = f.x + f.vx * dt, y = f.y + f.vy * dt;
          const v = Math.atan2(f.vy, f.vx), str = Math.max(meter(38), 22);
          flyver(tilSkaerm(x, y), v, str, .22, '#000');                 // skygge på jorden
          const p = tilSkaerm(x, y - f.op); flyver(p, v, str, 1, '#fff');
          tegnede.push({ p, r: str / 2, noegle: 'fly:' + (f.id || f.navn), tekst: f.navn || 'Fly', note: `${f.hoejde} m · ${f.fart} km/t`, prioritet: 0 });
        }
      }
      tegnKiggere(skala, synlig);
      if (data && data.lufthavn && !skjult('skilte')) tegnLufthavn(data.lufthavn, skala, synlig);
      if (!skjult('skilte')) tegnSteder(skala, synlig);
    }
    if (markering && performance.now() < markering.til && viser.world.getItemCount()) {   // pulserende ring om et søgt sted
      const p = tilSkaerm(markering.x, markering.y), f = (performance.now() % 1200) / 1200;
      ctx.save(); ctx.lineWidth = 3; ctx.strokeStyle = `rgb(255 210 63 / ${1 - f})`;
      ctx.beginPath(); ctx.ellipse(p.x, p.y, 12 + f * 30, (12 + f * 30) * sinE, 0, 0, 7); ctx.stroke();
      ctx.beginPath(); ctx.arc(p.x, p.y, 6, 0, 7); ctx.fillStyle = '#ffd23f'; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = BLAEK; ctx.stroke(); ctx.restore();
    }
    if (!skjult('regn')) nedboer(w, h);
    if (foelg) {
      if (foelgTil) viser.viewport.panTo(viser.viewport.imageToViewportCoordinates(foelgTil.x, foelgTil.y), true);
      else if (valgtTur && data) saetFoelg(false);     // bussen har forladt kortet
    }
    if (valgt && maerkat) {
      const ny = tegnede.find(t => t.noegle === valgt.noegle);
      if (ny) { maerkat.style.left = `${ny.p.x}px`; maerkat.style.top = `${ny.p.y - ny.r - 8}px`; } else skjulMaerkat();
    }
    requestAnimationFrame(tegn);
  }

  // ---------- Panelet: køreplan for en tur, eller afgange fra et stoppested ----------
  const el = (navn, tekst, klasse) => Object.assign(document.createElement(navn), { textContent: tekst || '', className: klasse || '' });
  const maerke = (linje, type) => el('span', linje, 'linje' + (type === 'tog' ? ' tog' : ''));
  function hoved(...indhold) {
    const h = el('div', '', 'planhoved'); h.append(...indhold);
    const luk = el('button', '×'); luk.type = 'button'; luk.setAttribute('aria-label', 'Luk'); luk.onclick = lukPanel; h.append(luk);
    return h;
  }
  function lukPanel() { valgtTur = null; valgtStop = null; valgtSted = null; valgtLufthavn = false; foelg = false; if (panel) panel.hidden = true; if (levende.naarLuk) levende.naarLuk(); }

  // Panelet for en seværdighed: billede med fotograf og licens, navn, type, Wikipedias indledning og et link.
  function visSted(s) {
    if (!panel) return;
    valgtTur = null; valgtStop = null; valgtSted = s; valgtLufthavn = false;
    const indhold = [];
    if (s.billede) {
      const fig = el('figure', '', 'stedbillede'), img = new Image();
      img.src = s.billede; img.alt = s.navn; img.loading = 'lazy'; fig.append(img);
      const kredit = el('a', s.foto, 'kredit'); kredit.href = s.fotoside; kredit.target = '_blank'; kredit.rel = 'noopener';
      fig.append(kredit); indhold.push(fig);
    }
    const tekst = el('div', '', 'stedtekst');
    if (s.tekst) tekst.append(el('p', s.tekst));
    else tekst.append(el('p', 'Der er ingen artikel om stedet på Wikipedia endnu.', 'tom'));
    if (s.wiki) { const l = el('a', 'Læs mere på Wikipedia'); l.href = s.wiki; l.target = '_blank'; l.rel = 'noopener'; tekst.append(l); }
    indhold.push(tekst);
    const titel = el('div', '', 'stopnavn'); titel.append(el('strong', s.navn), el('span', s.type));
    panel.replaceChildren(hoved(titel), ...indhold, el('p', s.tekst ? 'Tekst: Wikipedia (CC BY-SA 4.0). Sted: OpenStreetMap.' : 'Sted: OpenStreetMap.', 'note'));
    panel.setAttribute('aria-label', s.navn);
    panel.hidden = false;
    if (levende.naarSted) levende.naarSted(s, panel);
  }
  function saetFoelg(til) {
    foelg = til;
    const knap = panel && panel.querySelector('.foelg');
    if (knap) { knap.setAttribute('aria-pressed', String(til)); knap.textContent = til ? 'Følger' : 'Følg'; }
    if (til && valgtTur && viser.viewport.viewportToImageZoom(viser.viewport.getZoom()) < 0.3) viser.viewport.zoomTo(viser.viewport.imageToViewportZoom(0.45));
  }
  // Trækker man selv i kortet, slipper det bussen.
  viser.addHandler('canvas-drag', () => { if (foelg) saetFoelg(false); });
  function skjulMaerkat() { valgt = null; if (maerkat) maerkat.hidden = true; }

  async function visTur(id) {
    try {
      const r = await fetch(`/live/${by}/tur/${encodeURIComponent(id)}`);
      if (!r.ok) throw new Error(r.status);
      valgtTur = await r.json(); valgtStop = null; valgtLufthavn = false; foelg = false; tegnTurpanel(true);
    } catch (e) { lukPanel(); }
  }

  // Alle turens stop med tid; passerede stop er dæmpede, næste stop fremhævet.
  function tegnTurpanel(rul) {
    if (!panel || !valgtTur) return;
    const t = valgtTur, nu = nuTid(), gammel = panel.querySelector('ol');
    const top = gammel ? gammel.scrollTop : 0;
    const liste = el('ol');
    const naeste = t.stop.findIndex(s => s.afg >= nu);
    t.stop.forEach((s, i) => {
      const li = el('li', '', i < naeste || naeste < 0 ? 'koert' : i === naeste ? 'naeste' : '');
      li.append(el('time', klokken.format(new Date(s.afg * 1000))), el('span', s.navn));
      liste.append(li);
    });
    const knap = el('button', foelg ? 'Følger' : 'Følg', 'foelg'); knap.type = 'button'; knap.setAttribute('aria-pressed', String(foelg));
    knap.title = 'Lad kortet følge køretøjet'; knap.onclick = () => saetFoelg(!foelg);
    const paaKortNu = data && data.koeretoejer.some(k => k.id === t.id && sted(k.spor, nu));
    knap.disabled = !paaKortNu && !foelg;
    panel.replaceChildren(hoved(maerke(t.linje, t.type), el('strong', `mod ${t.mod}`), knap), liste, el('p', 'Tider efter køreplanen, ikke bussens faktiske position.', 'note'));
    panel.setAttribute('aria-label', `Køreplan for ${t.type === 'tog' ? 'tog' : 'bus'} ${t.linje}`);
    panel.dataset.visning = 'tur'; if (levende.naarLuk) levende.naarLuk();
    panel.hidden = false;
    const aktuel = liste.querySelector('.naeste');
    liste.scrollTop = rul ? (aktuel ? Math.max(aktuel.offsetTop - liste.offsetTop - 40, 0) : 0) : top;
  }

  async function visStop(s) {
    try {
      const r = await fetch(`/live/${by}/stop/${encodeURIComponent(s.id)}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      valgtStop = await r.json(); valgtTur = null; valgtLufthavn = false; tegnStoppanel();
    } catch (e) { lukPanel(); }
  }

  // De næste afgange fra stoppestedet. Et klik på en afgang viser den bus' rute og køreplan.
  function tegnStoppanel() {
    if (!panel || !valgtStop) return;
    const s = valgtStop, nu = nuTid();
    const titel = el('div', '', 'stopnavn'); titel.append(el('strong', s.navn)); if (s.sted) titel.append(el('span', s.sted));
    const liste = el('ol', '', 'afgange');
    for (const a of s.afgange) {
      const min = Math.round((a.tid - nu) / 60);
      const li = el('li'), knap = el('button'); knap.type = 'button';
      knap.append(el('time', klokken.format(new Date(a.tid * 1000))), maerke(a.linje, a.type), el('span', a.mod, 'mod'),
        el('span', min <= 0 ? 'nu' : min < 60 ? `${min} min` : '', 'om'));
      knap.onclick = () => visTur(a.tur);
      li.append(knap); liste.append(li);
    }
    if (!s.afgange.length) liste.append(el('li', 'Ingen flere afgange i dag.', 'tom'));
    // Afgangstavle på fuld skærm (til en skærm eller tablet) for alle stoppesteder med samme navn.
    const ider = stoppesteder.filter(o => o.navn === s.navn && o.sted === s.sted).map(o => o.id);
    const tv = el('a', 'Vis som afgangstavle', 'tvlink'); tv.href = `/tv/?by=${by}&stop=${(ider.length ? ider : [s.id]).join(',')}`;
    const note = el('p', 'Afgange efter køreplanen. Tryk på en afgang for at se ruten. ', 'note'); note.append(tv);
    panel.replaceChildren(hoved(titel), liste, note);
    panel.setAttribute('aria-label', `Afgange fra ${s.navn}`);
    panel.dataset.visning = 'stop'; if (levende.naarLuk) levende.naarLuk();
    if (levende.naarStop) levende.naarStop(s);
    panel.hidden = false;
  }

  setInterval(() => {
    if (!panel || panel.hidden) return;
    if (valgtTur) tegnTurpanel(false);
    else if (valgtStop) visStop(valgtStop);
  }, 30000);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { lukPanel(); skjulMaerkat(); } });

  viser.addHandler('canvas-click', e => {
    if (!e.quick) return;
    const hit = tegnede.map(t => ({ t, d: Math.hypot(t.p.x - e.position.x, t.p.y - e.position.y) })).filter(o => o.d <= o.t.r + 6)
      .sort((a, b) => a.t.prioritet - b.t.prioritet || a.d - b.d)[0];
    skjulMaerkat();
    if (!hit) return lukPanel();
    if (hit.t.tur) return visTur(hit.t.tur);
    if (hit.t.stop) return visStop(hit.t.stop);
    if (hit.t.sted) return visSted(hit.t.sted);
    if (hit.t.lufthavn) return visLufthavn();
    if (hit.t.kig) {   // hop hen, hvor den anden kigger
      const k = hit.t.kig;
      viser.viewport.zoomTo(viser.viewport.imageToViewportZoom(k.z));
      viser.viewport.panTo(viser.viewport.imageToViewportCoordinates(k.x, k.y));
      return;
    }
    lukPanel();
    if (maerkat) {
      valgt = hit.t; maerkat.hidden = false;
      maerkat.replaceChildren(el('strong', hit.t.tekst), el('span', hit.t.note));
    }
  });

  // Til udforsk.js (søgning, delbare links, stempelkort).
  Object.assign(window.levende, {
    stederKlar, stopKlar, steder: () => steder, stoppesteder: () => stoppesteder, visSted, visStop, lukPanel, el, hoved, panel,
    marker(x, y) { markering = { x, y, til: performance.now() + 5000 }; },
  });

  hent(); setInterval(hent, 10000); setInterval(opdaterStatus, 2000); viser.addHandler('animation-finish', opdaterStatus);
  if (UDEN.has('live')) { laerred.hidden = true; glLaerred.remove(); } else requestAnimationFrame(tegn);
})();

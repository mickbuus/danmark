// Tegner det, der bevæger sig, oven på kortet: busser og tog efter køreplanen, fly og skibe - samt stoppesteder.
// Tjenesten /live/<by> sender positioner i kortets pixelkoordinater; her flyttes de jævnt mellem svarene.
(() => {
  const by = document.body.dataset.by;
  const laerred = document.getElementById('live');
  const status = document.getElementById('status');
  const maerkat = document.getElementById('maerkat');
  const panel = document.getElementById('plan');
  if (!by || !laerred || !window.viser) return;
  const ctx = laerred.getContext('2d');
  const BLAEK = '#16323a';
  const VOGN = {   // længde, bredde, højde i meter; tag-, side- og endefarve
    bus: { l: 12, b: 2.55, h: 3.1, tag: '#ffe07a', side: '#ffd23f', ende: '#e0b020', tekst: BLAEK },
    tog: { l: 75, b: 3.0, h: 4.0, tag: '#e8e8e8', side: '#c8102e', ende: '#9c0c24', tekst: BLAEK },
  };
  const klokken = new Intl.DateTimeFormat('da-DK', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Copenhagen' });
  let data = null, forskydning = 0, mPrPx = 0.1, sinE = Math.SQRT1_2, cosE = Math.SQRT1_2;
  let stoppesteder = [], tegnede = [], valgt = null;
  let valgtTur = null;    // den tur, hvis rute og køreplan vises
  let valgtStop = null;   // det stoppested, hvis afgange vises
  let foelg = false;      // kortet glider med den valgte bus
  let centrum = [9.92, 57.05];
  const lys = document.getElementById('lys'), vejrlinje = document.getElementById('vejr');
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
    centrum = k.center;
  });
  const hentStop = () => fetch(`/live/${by}/stop`).then(r => r.ok ? r.json() : []).then(s => { stoppesteder = s; }).catch(() => {});
  hentStop(); setInterval(hentStop, 30 * 60 * 1000);

  const nuTid = () => Date.now() / 1000 + forskydning;

  async function hent() {
    try {
      const r = await fetch(`/live/${by}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      forskydning = d.nu - Date.now() / 1000;   // serverens ur i forhold til browserens
      data = d;
      if (!stoppesteder.length) hentStop();
    } catch (e) { data = null; }
    opdaterStatus();
  }

  function opdaterStatus() {
    if (!status) return;
    if (!data) { status.textContent = 'Live-data er ikke tilgængelige lige nu.'; return; }
    const nu = nuTid();
    const paaKort = data.koeretoejer.filter(k => sted(k.spor, nu)).length;
    const dele = [];
    if (data.kilder.koeretoejer !== 'køreplan') dele.push(data.kilder.koeretoejer);
    else dele.push(`${paaKort} ${paaKort === 1 ? 'bus eller tog' : 'busser og tog'} efter køreplanen`);
    if (data.fly.length) dele.push(`${data.fly.length} fly`);
    if (data.skibe.length) dele.push(`${data.skibe.length} ${data.skibe.length === 1 ? 'skib' : 'skibe'}`);
    status.textContent = dele.join(' · ');
    if (vejrlinje) {
      const v = data.vejr, ur = klokken.format(new Date(nuTid() * 1000));
      vejrlinje.textContent = v ? `${ur} · ${v.temp}° · ${v.sne && v.nedboer ? 'sne' : VEJRTEKST(v.kode)} · vind ${v.vind} m/s` : ur;
    }
  }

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
    return { x: a[1] + (b[1] - a[1]) * f, y: a[2] + (b[2] - a[2]) * f, dx, dy };
  }

  function tilSkaerm(x, y) { return viser.viewport.imageToViewerElementCoordinates(new OpenSeadragon.Point(x, y)); }

  // En kasse i 3D, set i kortets egen skrå projektion (kameraet står i syd og kigger mod nord).
  // p: skærmpunkt for kassens midte på jorden; (dx, dy): kørselsretning i kortpixels; mål i meter.
  function vogn(p, dx, dy, type, skala, tekst) {
    const v = VOGN[type] || VOGN.bus;
    let oe = dx, no = -dy / sinE; const n = Math.hypot(oe, no) || 1; oe /= n; no /= n;   // retning på jorden (øst, nord)
    let px = skala / mPrPx;                               // skærmpixels pr. meter mod øst
    const mindst = type === 'tog' ? 60 : 17;              // hold køretøjet synligt, når der er zoomet langt ud
    if (v.l * px < mindst) px = mindst / v.l;
    const hjoerne = (a, b, h) => ({ x: p.x + (a * oe + b * no) * px, y: p.y - (a * no - b * oe) * px * sinE - h * px * cosE });
    const L = v.l / 2, B = v.b / 2;
    const bund = [hjoerne(L, B, 0), hjoerne(L, -B, 0), hjoerne(-L, -B, 0), hjoerne(-L, B, 0)];   // for-højre, for-venstre, bag-venstre, bag-højre
    const top = [hjoerne(L, B, v.h), hjoerne(L, -B, v.h), hjoerne(-L, -B, v.h), hjoerne(-L, B, v.h)];
    const flade = (pkt, farve) => { ctx.beginPath(); pkt.forEach((q, i) => i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y)); ctx.closePath(); ctx.fillStyle = farve; ctx.fill(); ctx.stroke(); };
    ctx.lineJoin = 'round'; ctx.lineWidth = Math.max(1, px * .12); ctx.strokeStyle = BLAEK;
    // skygge på jorden, forskudt lidt væk fra solen
    ctx.save(); ctx.strokeStyle = 'transparent'; flade(bund.map(q => ({ x: q.x + px * 1.2, y: q.y - px * .5 })), 'rgb(0 0 0 / .25)'); ctx.restore();
    // de sider, der vender mod kameraet (mod syd): normalens nord-komposant er negativ
    const sider = [
      { i: 0, j: 1, nord: no, ende: true, for: true },       // front
      { i: 1, j: 2, nord: oe, ende: false },                 // venstre side
      { i: 2, j: 3, nord: -no, ende: true },                 // bagende
      { i: 3, j: 0, nord: -oe, ende: false },                // højre side
    ];
    for (const s of sider) {
      if (s.nord >= 0) continue;
      flade([bund[s.i], bund[s.j], top[s.j], top[s.i]], s.ende ? v.ende : v.side);
      // rudebånd
      const mix = (a, b, f) => ({ x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f });
      const ind = s.ende ? .12 : .04;
      const a0 = mix(bund[s.i], bund[s.j], ind), a1 = mix(bund[s.i], bund[s.j], 1 - ind), b0 = mix(top[s.i], top[s.j], ind), b1 = mix(top[s.i], top[s.j], 1 - ind);
      ctx.save(); ctx.strokeStyle = 'transparent';
      flade([mix(a0, b0, .45), mix(a1, b1, .45), mix(a1, b1, .86), mix(a0, b0, .86)], s.for ? 'rgb(22 50 58 / .85)' : 'rgb(22 50 58 / .6)');
      ctx.restore();
    }
    flade(top, v.tag);
    const midt = { x: (top[0].x + top[2].x) / 2, y: (top[0].y + top[2].y) / 2 };
    const taghoejde = v.b * px * .8;
    if (tekst && taghoejde >= 8) {
      ctx.font = `700 ${Math.min(taghoejde, 16)}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = v.tekst; ctx.fillText(tekst, midt.x, midt.y + .5);
    }
    return { midt, r: Math.max(v.l * px / 2, 14) };
  }

  // Lyskegle foran køretøjet, når det er mørkt.
  function lygter(p, dx, dy, type, skala, styrke) {
    const v = VOGN[type] || VOGN.bus;
    let oe = dx, no = -dy / sinE; const n = Math.hypot(oe, no) || 1; oe /= n; no /= n;
    let px = skala / mPrPx; const mindst = type === 'tog' ? 60 : 17; if (v.l * px < mindst) px = mindst / v.l;
    const pkt = (a, b) => ({ x: p.x + (a * oe + b * no) * px, y: p.y - (a * no - b * oe) * px * sinE });
    const a = pkt(v.l / 2, 0), l = pkt(v.l / 2 + 22, 7), r = pkt(v.l / 2 + 22, -7);
    const g = ctx.createLinearGradient(a.x, a.y, (l.x + r.x) / 2, (l.y + r.y) / 2);
    g.addColorStop(0, `rgb(255 244 190 / ${.55 * styrke})`); g.addColorStop(1, 'rgb(255 244 190 / 0)');
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(l.x, l.y); ctx.lineTo(r.x, r.y); ctx.closePath(); ctx.fillStyle = g; ctx.fill();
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

  function tegn() {
    const dpr = window.devicePixelRatio || 1, w = laerred.clientWidth, h = laerred.clientHeight;
    if (laerred.width !== Math.round(w * dpr) || laerred.height !== Math.round(h * dpr)) { laerred.width = Math.round(w * dpr); laerred.height = Math.round(h * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    tegnede = [];
    let foelgTil = null;
    const nat = moerke();
    if (lys) lys.style.opacity = (nat * .62).toFixed(3);
    if (viser.world.getItemCount()) {
      const nu = nuTid();
      const skala = viser.viewport.viewportToImageZoom(viser.viewport.getZoom(true));   // skærmpixels pr. kortpixel
      const meter = m => m / mPrPx * skala;
      const synlig = p => p.x > -80 && p.y > -80 && p.x < w + 80 && p.y < h + 80;

      // Stoppesteder: små skilte, når der er zoomet nok ind til at skelne dem.
      if (skala >= 0.1) {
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

      if (data) {
        // Køretøjer tegnes bagfra og frem, så de forreste dækker de bageste.
        const vogne = [];
        for (const k of data.koeretoejer) { const s = sted(k.spor, nu); if (s) vogne.push({ k, s, p: tilSkaerm(s.x, s.y) }); }
        vogne.sort((a, b) => a.p.y - b.p.y);
        for (const { k, s, p } of vogne) {
          if (foelg && valgtTur && valgtTur.id === k.id) foelgTil = s;
          if (!synlig(p)) continue;
          const tog = k.type === 'tog';
          if (valgtTur && valgtTur.id === k.id) { ctx.beginPath(); ctx.ellipse(p.x, p.y, 26, 26 * sinE, 0, 0, 7); ctx.fillStyle = 'rgb(255 255 255 / .6)'; ctx.fill(); ctx.strokeStyle = BLAEK; ctx.lineWidth = 2; ctx.stroke(); }
          if (nat > .35) lygter(p, s.dx, s.dy, tog ? 'tog' : 'bus', skala, nat);
          const o = vogn(p, s.dx, s.dy, tog ? 'tog' : 'bus', skala, tog ? '' : k.linje);
          tegnede.push({ p: o.midt, r: o.r, tur: k.id, prioritet: 0 });
        }
        for (const s of data.skibe) {
          const dt = Math.min(nu - s.t, 120), p = tilSkaerm(s.x + s.vx * dt, s.y + s.vy * dt);
          const laengde = Math.max(meter(s.laengde || 20), 16);
          skrog(p, (s.retning - 90) * Math.PI / 180, laengde, Math.max(laengde * .28, 6));
          tegnede.push({ p, r: Math.max(laengde / 2, 12), tekst: s.navn || 'Skib', note: `${s.fart} knob`, prioritet: 0 });
        }
        for (const f of data.fly) {
          const dt = Math.min(nu - f.t, 30), x = f.x + f.vx * dt, y = f.y + f.vy * dt;
          const v = Math.atan2(f.vy, f.vx), str = Math.max(meter(38), 22);
          flyver(tilSkaerm(x, y), v, str, .22, '#000');                 // skygge på jorden
          const p = tilSkaerm(x, y - f.op); flyver(p, v, str, 1, '#fff');
          tegnede.push({ p, r: str / 2, tekst: f.navn || 'Fly', note: `${f.hoejde} m · ${f.fart} km/t`, prioritet: 0 });
        }
      }
    }
    nedboer(w, h);
    if (foelg) {
      if (foelgTil) viser.viewport.panTo(viser.viewport.imageToViewportCoordinates(foelgTil.x, foelgTil.y), true);
      else if (valgtTur && data) saetFoelg(false);     // bussen har forladt kortet
    }
    if (valgt && maerkat) {
      const ny = tegnede.find(t => t.tekst === valgt.tekst);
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
  function lukPanel() { valgtTur = null; valgtStop = null; foelg = false; if (panel) panel.hidden = true; }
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
      valgtTur = await r.json(); valgtStop = null; foelg = false; tegnTurpanel(true);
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
    panel.hidden = false;
    const aktuel = liste.querySelector('.naeste');
    liste.scrollTop = rul ? (aktuel ? Math.max(aktuel.offsetTop - liste.offsetTop - 40, 0) : 0) : top;
  }

  async function visStop(s) {
    try {
      const r = await fetch(`/live/${by}/stop/${encodeURIComponent(s.id)}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      valgtStop = await r.json(); valgtTur = null; tegnStoppanel();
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
    panel.replaceChildren(hoved(titel), liste, el('p', 'Afgange efter køreplanen. Tryk på en afgang for at se ruten.', 'note'));
    panel.setAttribute('aria-label', `Afgange fra ${s.navn}`);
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
    lukPanel();
    if (maerkat) {
      valgt = hit.t; maerkat.hidden = false;
      maerkat.replaceChildren(el('strong', hit.t.tekst), el('span', hit.t.note));
    }
  });

  hent(); setInterval(hent, 10000); setInterval(opdaterStatus, 2000);
  requestAnimationFrame(tegn);
})();

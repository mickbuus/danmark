// Tegner det, der bevæger sig, oven på kortet: busser og tog efter køreplanen, fly og skibe.
// Tjenesten /live/<by> sender positioner i kortets pixelkoordinater; her flyttes de jævnt mellem svarene.
(() => {
  const by = document.body.dataset.by;
  const laerred = document.getElementById('live');
  const status = document.getElementById('status');
  const maerkat = document.getElementById('maerkat');
  if (!by || !laerred || !window.viser) return;
  const ctx = laerred.getContext('2d');
  const FARVE = { bus: '#ffd23f', tog: '#c8102e', faerge: '#ffffff', skib: '#f4f1ea', fly: '#ffffff' };
  const planboks = document.getElementById('plan');
  const klokken = new Intl.DateTimeFormat('da-DK', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Copenhagen' });
  let data = null, forskydning = 0, mPrPx = 0.1, tegnede = [], valgt = null;
  let valgtTur = null;   // den tur, hvis rute og køreplan vises

  fetch('kort.json').then(r => r.json()).then(k => { mPrPx = k.meterPrPixel; });

  async function hent() {
    try {
      const r = await fetch(`/live/${by}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      forskydning = d.nu - Date.now() / 1000;   // serverens ur i forhold til browserens
      data = d;
    } catch (e) { data = null; }
    opdaterStatus();
  }

  function opdaterStatus() {
    if (!status) return;
    if (!data) { status.textContent = 'Live-data er ikke tilgængelige lige nu.'; return; }
    const nu = Date.now() / 1000 + forskydning;
    const paaKort = data.koeretoejer.filter(k => sted(k.spor, nu)).length;
    const dele = [];
    if (data.kilder.koeretoejer !== 'køreplan') dele.push(data.kilder.koeretoejer);
    else dele.push(`${paaKort} ${paaKort === 1 ? 'bus eller tog' : 'busser og tog'} efter køreplanen`);
    if (data.fly.length) dele.push(`${data.fly.length} fly`);
    if (data.skibe.length) dele.push(`${data.skibe.length} ${data.skibe.length === 1 ? 'skib' : 'skibe'}`);
    status.textContent = dele.join(' · ');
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
    return { x: a[1] + (b[1] - a[1]) * f, y: a[2] + (b[2] - a[2]) * f, v: Math.atan2(dy, dx) };
  }

  function tilSkaerm(x, y) { return viser.viewport.imageToViewerElementCoordinates(new OpenSeadragon.Point(x, y)); }

  function kasse(p, v, laengde, bredde, farve, tekst) {
    ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(v);
    ctx.fillStyle = 'rgb(0 0 0 / .28)'; rund(-laengde / 2 + 1.5, -bredde / 2 + 2.5, laengde, bredde, bredde * .3); ctx.fill();
    ctx.fillStyle = farve; ctx.strokeStyle = '#16323a'; ctx.lineWidth = Math.max(1, bredde * .08);
    rund(-laengde / 2, -bredde / 2, laengde, bredde, bredde * .3); ctx.fill(); ctx.stroke();
    ctx.fillStyle = 'rgb(22 50 58 / .75)'; rund(laengde / 2 - bredde * .45, -bredde * .36, bredde * .25, bredde * .72, 1); ctx.fill(); // forrude
    ctx.restore();
    if (tekst && bredde >= 9) {
      ctx.font = `600 ${Math.min(bredde * .78, 15)}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = farve === FARVE.tog ? '#fff' : '#16323a'; ctx.fillText(tekst, p.x, p.y + .5);
    }
  }
  function rund(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }

  function skrog(p, v, laengde, bredde) {
    ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(v);
    ctx.beginPath(); ctx.moveTo(laengde / 2, 0); ctx.lineTo(laengde * .2, -bredde / 2); ctx.lineTo(-laengde / 2, -bredde / 2);
    ctx.lineTo(-laengde / 2, bredde / 2); ctx.lineTo(laengde * .2, bredde / 2); ctx.closePath();
    ctx.fillStyle = FARVE.skib; ctx.strokeStyle = '#16323a'; ctx.lineWidth = 1.2; ctx.fill(); ctx.stroke();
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
    if (alfa === 1) { ctx.strokeStyle = '#16323a'; ctx.lineWidth = 1; ctx.stroke(); }
    ctx.restore();
  }

  function tegn() {
    const dpr = window.devicePixelRatio || 1, w = laerred.clientWidth, h = laerred.clientHeight;
    if (laerred.width !== Math.round(w * dpr) || laerred.height !== Math.round(h * dpr)) { laerred.width = Math.round(w * dpr); laerred.height = Math.round(h * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    tegnede = [];
    if (data && viser.world.getItemCount()) {
      const nu = Date.now() / 1000 + forskydning;
      const skala = viser.viewport.viewportToImageZoom(viser.viewport.getZoom(true));   // skærmpixels pr. kortpixel
      const meter = m => m / mPrPx * skala;
      if (valgtTur) tegnRute(valgtTur, nu);
      for (const k of data.koeretoejer) {
        const s = sted(k.spor, nu); if (!s) continue;
        const p = tilSkaerm(s.x, s.y);
        if (valgtTur && valgtTur.id === k.id) { ctx.beginPath(); ctx.arc(p.x, p.y, 20, 0, 7); ctx.fillStyle = 'rgb(255 255 255 / .55)'; ctx.fill(); ctx.strokeStyle = '#16323a'; ctx.lineWidth = 2; ctx.stroke(); }
        const tog = k.type === 'tog';
        const bredde = Math.max(meter(tog ? 3.2 : 2.6) * 1.6, 7), laengde = Math.max(meter(tog ? 75 : 12), bredde * (tog ? 5 : 2.2));
        kasse(p, s.v, laengde, bredde, FARVE[k.type] || FARVE.bus, tog ? '' : k.linje);
        tegnede.push({ p, r: Math.max(laengde / 2, 12), tur: k.id, tekst: `${tog ? 'Tog' : 'Bus'} ${k.linje} mod ${k.mod}`, note: 'efter køreplanen' });
      }
      for (const s of data.skibe) {
        const dt = Math.min(nu - s.t, 120), p = tilSkaerm(s.x + s.vx * dt, s.y + s.vy * dt);
        const laengde = Math.max(meter(s.laengde || 20), 16);
        skrog(p, (s.retning - 90) * Math.PI / 180, laengde, Math.max(laengde * .28, 6));
        tegnede.push({ p, r: Math.max(laengde / 2, 12), tekst: s.navn || 'Skib', note: `${s.fart} knob` });
      }
      for (const f of data.fly) {
        const dt = Math.min(nu - f.t, 30), x = f.x + f.vx * dt, y = f.y + f.vy * dt;
        const v = Math.atan2(f.vy, f.vx), str = Math.max(meter(38), 22);
        flyver(tilSkaerm(x, y), v, str, .22, '#000');                 // skygge på jorden
        const p = tilSkaerm(x, y - f.op); flyver(p, v, str, 1, FARVE.fly);
        tegnede.push({ p, r: str / 2, tekst: f.navn || 'Fly', note: `${f.hoejde} m · ${f.fart} km/t` });
      }
    }
    if (valgt && maerkat) {
      const ny = tegnede.find(t => t.tekst === valgt.tekst);
      if (ny) { maerkat.style.left = `${ny.p.x}px`; maerkat.style.top = `${ny.p.y - ny.r - 8}px`; } else skjul();
    }
    requestAnimationFrame(tegn);
  }

  // Den valgte turs rute: en tydelig streg langs gaderne og en prik ved hvert stoppested på kortet.
  function tegnRute(t, nu) {
    const farve = t.type === 'tog' ? FARVE.tog : '#0b6e99';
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

  async function visTur(id) {
    try {
      const r = await fetch(`/live/${by}/tur/${encodeURIComponent(id)}`);
      if (!r.ok) throw new Error(r.status);
      valgtTur = await r.json(); visPlan();
    } catch (e) { lukTur(); }
  }
  function lukTur() { valgtTur = null; if (planboks) planboks.hidden = true; }

  // Køreplanen for den valgte tur: alle stop med tid; passerede stop er dæmpede, næste stop fremhævet.
  function visPlan() {
    if (!planboks || !valgtTur) return;
    const t = valgtTur, nu = Date.now() / 1000 + forskydning;
    const el = (navn, tekst, klasse) => Object.assign(document.createElement(navn), { textContent: tekst || '', className: klasse || '' });
    const hoved = el('div', '', 'planhoved');
    hoved.append(el('span', t.linje, 'linje' + (t.type === 'tog' ? ' tog' : '')), el('strong', `mod ${t.mod}`));
    const luk = el('button', '×'); luk.type = 'button'; luk.setAttribute('aria-label', 'Luk køreplan'); luk.onclick = lukTur; hoved.append(luk);
    const liste = el('ol');
    const naeste = t.stop.findIndex(s => s.afg >= nu);
    t.stop.forEach((s, i) => {
      const li = el('li', '', i < naeste || naeste < 0 ? 'koert' : i === naeste ? 'naeste' : '');
      li.append(el('time', klokken.format(new Date(s.afg * 1000))), el('span', s.navn));
      liste.append(li);
    });
    planboks.replaceChildren(hoved, liste, el('p', 'Tider efter køreplanen, ikke bussens faktiske position.', 'note'));
    planboks.hidden = false;
    const aktuel = liste.querySelector('.naeste'); if (aktuel) liste.scrollTop = Math.max(aktuel.offsetTop - liste.offsetTop - 40, 0);
  }
  setInterval(() => { if (valgtTur && planboks && !planboks.hidden) { const top = planboks.querySelector('ol').scrollTop; visPlan(); planboks.querySelector('ol').scrollTop = top; } }, 30000);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { lukTur(); skjul(); } });

  function skjul() { valgt = null; if (maerkat) maerkat.hidden = true; }
  viser.addHandler('canvas-click', e => {
    if (!e.quick || !maerkat) return;
    const hit = tegnede.map(t => ({ t, d: Math.hypot(t.p.x - e.position.x, t.p.y - e.position.y) })).filter(o => o.d <= o.t.r + 8).sort((a, b) => a.d - b.d)[0];
    if (!hit) { lukTur(); return skjul(); }
    if (hit.t.tur) { skjul(); return visTur(hit.t.tur); }
    lukTur();
    valgt = hit.t; maerkat.hidden = false;
    maerkat.replaceChildren(Object.assign(document.createElement('strong'), { textContent: hit.t.tekst }), Object.assign(document.createElement('span'), { textContent: hit.t.note }));
  });

  hent(); setInterval(hent, 10000); setInterval(opdaterStatus, 2000);
  requestAnimationFrame(tegn);
})();

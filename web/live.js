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
  let data = null, forskydning = 0, mPrPx = 0.1, tegnede = [], valgt = null;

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
      for (const k of data.koeretoejer) {
        const s = sted(k.spor, nu); if (!s) continue;
        const p = tilSkaerm(s.x, s.y);
        const tog = k.type === 'tog';
        const bredde = Math.max(meter(tog ? 3.2 : 2.6) * 1.6, 7), laengde = Math.max(meter(tog ? 75 : 12), bredde * (tog ? 5 : 2.2));
        kasse(p, s.v, laengde, bredde, FARVE[k.type] || FARVE.bus, tog ? '' : k.linje);
        tegnede.push({ p, r: Math.max(laengde / 2, 12), tekst: `${tog ? 'Tog' : 'Bus'} ${k.linje} mod ${k.mod}`, note: 'efter køreplanen' });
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

  function skjul() { valgt = null; if (maerkat) maerkat.hidden = true; }
  viser.addHandler('canvas-click', e => {
    if (!e.quick || !maerkat) return;
    const hit = tegnede.map(t => ({ t, d: Math.hypot(t.p.x - e.position.x, t.p.y - e.position.y) })).filter(o => o.d <= o.t.r + 8).sort((a, b) => a.d - b.d)[0];
    if (!hit) return skjul();
    valgt = hit.t; maerkat.hidden = false;
    maerkat.replaceChildren(Object.assign(document.createElement('strong'), { textContent: hit.t.tekst }), Object.assign(document.createElement('span'), { textContent: hit.t.note }));
  });

  hent(); setInterval(hent, 10000); setInterval(opdaterStatus, 2000);
  requestAnimationFrame(tegn);
})();

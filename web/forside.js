// Forsiden: Danmarkskort, hvor de byer, der er tegnet, lyser op med deres præcise omfang. Data: danmark.json
// (pipeline/danmark.py). Et klik på en by zoomer ind på udsnittet og åbner byens kort.
(() => {
  const svg = document.getElementById('danmark'), kort = document.getElementById('bykort'), liste = document.getElementById('byliste');
  const NS = 'http://www.w3.org/2000/svg';
  const rolig = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const ny = (navn, egenskaber, foraelder) => { const e = document.createElementNS(NS, navn); for (const [k, v] of Object.entries(egenskaber)) e.setAttribute(k, v); if (foraelder) foraelder.append(e); return e; };
  const tal = x => x.toLocaleString('da-DK', { maximumFractionDigits: 2 });
  let vb = null, data = null, zoomer = false;

  fetch('danmark.json').then(r => r.json()).then(d => { data = d; tegn(); }).catch(() => {});

  function saetVb(b) { vb = b; svg.setAttribute('viewBox', b.map(v => v.toFixed(2)).join(' ')); }

  function tegn() {
    saetVb(data.viewBox);
    const defs = ny('defs', {}, svg);
    const glans = ny('radialGradient', { id: 'glans' }, defs);
    ny('stop', { offset: '0', 'stop-color': '#ffe27a', 'stop-opacity': '.95' }, glans);
    ny('stop', { offset: '.35', 'stop-color': '#ffd23f', 'stop-opacity': '.45' }, glans);
    ny('stop', { offset: '1', 'stop-color': '#ffd23f', 'stop-opacity': '0' }, glans);
    ny('path', { d: data.nabo, class: 'nabo' }, svg);
    ny('path', { d: data.land, class: 'land' }, svg);
    const [bx, by, bw, bh] = data.bornholm.boks;
    ny('rect', { x: bx, y: by, width: bw, height: bh, rx: 6, class: 'boks' }, svg);
    ny('path', { d: data.bornholm.land, class: 'land' }, svg);

    liste.replaceChildren();
    for (const b of data.byer) {
      const [mx, my] = b.midt;
      const a = ny('a', { href: `${b.slug}/`, class: 'by', 'aria-label': `${b.navn}, ${b.udsnit}` }, svg);
      ny('circle', { cx: mx, cy: my, class: 'glorie', fill: 'url(#glans)' }, a);
      ny('circle', { cx: mx, cy: my, class: 'ring' }, a);
      ny('polygon', { points: b.omrids.map(p => p.join(',')).join(' '), class: 'omrids' }, a);
      const t = ny('text', { class: 'navn' }, a); t.textContent = b.navn;
      a.addEventListener('click', e => { e.preventDefault(); aabn(b); });
      a.addEventListener('mouseenter', () => visKort(b)); a.addEventListener('focus', () => visKort(b));
      const li = document.createElement('li'), l = document.createElement('a');
      l.href = `${b.slug}/`; l.textContent = b.navn; l.addEventListener('click', e => { e.preventDefault(); aabn(b); });
      li.append(l); liste.append(li);
    }
    stoerrelser();
    // Kortet for den første by vises med det samme; de andre ved at pege på dem.
    visKort(data.byer[0]);
    addEventListener('resize', () => { stoerrelser(); if (kort.dataset.by) visKort(data.byer.find(b => b.slug === kort.dataset.by)); });
  }

  // Glorie, ring og navn har samme størrelse på skærmen, uanset hvor stort kortet vises.
  function stoerrelser() {
    const k = Math.max(vb[2] / svg.clientWidth, vb[3] / svg.clientHeight);   // kortenheder pr. skærmpixel
    // Byer, der ligger tæt (fx Aalborg og Nørresundby), får navnene stablet under hinanden, nordligste øverst.
    const byer = [...svg.querySelectorAll('a.by')].map(a => ({ a, cx: +a.children[0].getAttribute('cx'), cy: +a.children[0].getAttribute('cy') }))
      .sort((p, q) => p.cy - q.cy);
    const placeret = [];
    for (const b of byer) {
      const [g, r, , t] = b.a.children;
      g.setAttribute('r', 34 * k); r.setAttribute('r', 9 * k); r.style.strokeWidth = 2.5 * k;
      const naboer = placeret.filter(p => Math.hypot(p.cx - b.cx, p.cy - b.cy) < 24 * k).length;
      t.setAttribute('x', b.cx + 15 * k); t.setAttribute('y', b.cy + (6 + naboer * 21) * k); t.style.fontSize = `${17 * k}px`; t.style.strokeWidth = 4 * k;
      placeret.push(b);
    }
  }

  // Kortet ved siden af byen: billede, navn, omfang og et link.
  function visKort(b) {
    if (zoomer) return;
    kort.href = `${b.slug}/`; kort.dataset.by = b.slug;
    kort.replaceChildren();
    if (b.billede) { const img = new Image(); img.src = b.billede; img.alt = ''; img.width = 1200; img.height = 967; kort.append(img); }
    const tekst = document.createElement('span'); tekst.className = 'tekst';
    const s = document.createElement('strong'); s.textContent = b.navn;
    const u = document.createElement('span'); u.textContent = `${b.udsnit[0].toUpperCase() + b.udsnit.slice(1)} · ${tal(b.km[0])} × ${tal(b.km[1])} km`;
    const k = document.createElement('span'); k.className = 'knap'; k.textContent = 'Åbn kortet →';
    tekst.append(s, u, k); kort.append(tekst);
    kort.onclick = e => { e.preventDefault(); aabn(b); };
    kort.hidden = false;
    const smal = innerWidth < 640;
    kort.classList.toggle('bund', smal);
    if (!smal) {   // placér kortet til højre for byen (eller til venstre, hvis der ikke er plads)
      const m = svg.getScreenCTM(), p = new DOMPoint(b.midt[0], b.midt[1]).matrixTransform(m);
      const bredde = 280, plads = innerWidth - p.x - 40;
      kort.style.left = `${plads > bredde + 150 ? p.x + 150 : p.x - bredde - 40}px`;   // højre for navnet
      kort.style.top = `${Math.min(Math.max(p.y - 70, 16), innerHeight - 290)}px`;
    } else { kort.style.left = kort.style.top = ''; }
  }

  // Zoom ind på byens præcise udsnit, og åbn så byens kort.
  function aabn(b) {
    if (rolig || !vb) { location.href = `${b.slug}/`; return; }
    zoomer = true; svg.classList.add('zoomer'); kort.hidden = true;
    const xs = b.omrids.map(p => p[0]), ys = b.omrids.map(p => p[1]);
    const w = (Math.max(...xs) - Math.min(...xs)) * 30, h = (Math.max(...ys) - Math.min(...ys)) * 30;   // kystlinjen er for grov til at gå tættere på
    const fra = vb.slice(), til = [b.midt[0] - w / 2, b.midt[1] - h / 2, w, h];
    const t0 = performance.now(), varighed = 1300;
    // Zoom jævnt i logaritmisk skala, så turen ikke farer forbi til sidst.
    const step = nu => {
      const f = Math.min((nu - t0) / varighed, 1), e = f < .5 ? 4 * f * f * f : 1 - (-2 * f + 2) ** 3 / 2;
      const s = Math.exp(Math.log(fra[2]) * (1 - e) + Math.log(til[2]) * e) / fra[2];
      const cx = fra[0] + fra[2] / 2 + (til[0] + til[2] / 2 - fra[0] - fra[2] / 2) * e, cy = fra[1] + fra[3] / 2 + (til[1] + til[3] / 2 - fra[1] - fra[3] / 2) * e;
      saetVb([cx - fra[2] * s / 2, cy - fra[3] * s / 2, fra[2] * s, fra[3] * s]);
      if (f < 1) requestAnimationFrame(step); else setTimeout(() => { location.href = `${b.slug}/`; }, 350);
    };
    requestAnimationFrame(step);
  }
  // Kommer man tilbage med browserens tilbage-knap, skal kortet stå udzoomet igen.
  addEventListener('pageshow', e => { if (e.persisted && data) { zoomer = false; saetVb(data.viewBox); svg.classList.remove('zoomer'); stoerrelser(); visKort(data.byer[0]); } });
})();

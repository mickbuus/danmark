// Simuleret biltrafik. Bilerne er OPDIGTEDE: de kører rundt på det rigtige vejnet (OpenStreetMap), og hvor mange
// der er, følger tid på døgnet (myldretid morgen og eftermiddag på hverdage, få om natten). Ingen af dem viser en
// rigtig bil. live.js tegner dem og skriver på siden, at de er simulerede.
//
// Model: hver vej er en eller to baner (én pr. kørselsretning, i højre side). Bilerne holder afstand til bilen
// foran (en forenklet "intelligent driver model"), sænker farten før sving og venter, hvis en anden bil er i
// krydset. De kommer ind fra kortets kant eller trækker ud fra en sidegade, og de forsvinder ud over kanten
// eller parkerer i en sidegade.
window.trafik = (() => {
  // Andel af "fuld myldretid" time for time (0-23). Hverdag har to toppe; weekenden en flad eftermiddag.
  const HVERDAG = [.07, .05, .04, .04, .07, .18, .5, .95, 1, .72, .6, .62, .68, .66, .72, .88, 1, .92, .7, .52, .42, .33, .22, .13];
  const WEEKEND = [.12, .09, .06, .05, .05, .07, .12, .2, .3, .42, .55, .62, .66, .66, .64, .6, .57, .52, .46, .4, .34, .28, .22, .16];
  const PR_KM = 26;                 // biler pr. km vej i fuld myldretid
  const BILLAENGDE = 4.5;           // meter
  const FARVER = [['#f2f2ef', 22], ['#24272b', 17], ['#8c9399', 16], ['#c3c8cc', 14], ['#2f4f7a', 9], ['#a3262a', 7],
    ['#e9e1cf', 4], ['#3e6b4f', 3], ['#5b3b2e', 3], ['#d7a531', 2], ['#4b8fc7', 3]];
  const dag = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Copenhagen', weekday: 'short', hour: 'numeric', minute: 'numeric', hourCycle: 'h23' });

  let mPrPx = .1, sinE = Math.SQRT1_2, bredde = 0, hoejde = 0, km = 0, klar = false, paa = true, andel = 1, sidstFjernet = 0;
  let baner = [], ud = [], ind = [], stoerst = [], grad = [], inde = [], indgange = [], sidegader = [];
  let biler = [], naesteId = 1, sidst = 0, sidstTilfoejet = 0;
  const kryds = new Map();          // knude -> { bil, t }: hvem der er ude i krydset lige nu

  const tilfaeldig = liste => { let s = 0; for (const [, v] of liste) s += v; let r = Math.random() * s; for (const [x, v] of liste) if ((r -= v) <= 0) return x; return liste[0][0]; };
  const jord = p => [p[0] * mPrPx, -p[1] * mPrPx / sinE];          // kortpixel -> meter øst, meter nord
  const kortpkt = q => [q[0] / mPrPx, -q[1] * sinE / mPrPx];

  // Flyt en linje (i meter) et stykke til højre for kørselsretningen.
  function forskyd(pkt, afstand) {
    if (!afstand) return pkt;
    return pkt.map((p, i) => {
      const a = pkt[Math.max(i - 1, 0)], b = pkt[Math.min(i + 1, pkt.length - 1)];
      let dx = b[0] - a[0], dy = b[1] - a[1]; const n = Math.hypot(dx, dy) || 1; dx /= n; dy /= n;
      return [p[0] + dy * afstand, p[1] - dx * afstand];
    });
  }
  const retning = (bane, ende) => {   // enhedsvektor i meter ved banens start (0) eller slut (1)
    const g = bane.jord, [a, b] = ende ? [g[g.length - 2], g[g.length - 1]] : [g[0], g[1]];
    const dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1; return [dx / n, dy / n];
  };

  function byg(net, kort) {
    mPrPx = kort.meterPrPixel; sinE = Math.sin(kort.elevationDeg * Math.PI / 180); bredde = kort.bredde; hoejde = kort.hoejde;
    const N = net.noder;
    ud = N.map(() => []); grad = N.map(() => 0);
    inde = N.map(p => p[0] >= 0 && p[1] >= 0 && p[0] <= bredde && p[1] <= hoejde);
    net.kanter.forEach((e, i) => {
      grad[e.a]++; grad[e.b]++; km += e.m / 1000;
      const pkt = [N[e.a], ...e.pkt, N[e.b]].map(jord);
      const retninger = e.envejs ? [[e.a, e.b, pkt]] : [[e.a, e.b, pkt], [e.b, e.a, [...pkt].reverse()]];
      for (const [fra, til, p] of retninger) {
        const g = forskyd(p, e.envejs ? 0 : 1.6);      // tovejsvej: kør i højre side
        const cum = [0]; for (let j = 1; j < g.length; j++) cum.push(cum[j - 1] + Math.hypot(g[j][0] - g[j - 1][0], g[j][1] - g[j - 1][1]));
        const bane = { nr: baner.length, kant: i, fra, til, jord: g, pkt: g.map(kortpkt), cum, l: cum[cum.length - 1],
          fart: e.fart / 3.6, vaegt: e.vaegt, biler: [] };
        baner.push(bane); ud[fra].push(bane);
      }
    });
    ind = N.map(() => []); for (const b of baner) ind[b.til].push(b);
    stoerst = ind.map(l => Math.max(0, ...l.map(b => b.vaegt)));
    // Indgange: baner, der starter i en vejende uden for kortet. Sidegader: hvor biler kan parkere og trække ud.
    indgange = baner.filter(b => !inde[b.fra] && grad[b.fra] === 1).map(b => [b, b.vaegt]);
    sidegader = baner.filter(b => b.vaegt <= 1.5 && b.l > 25).map(b => [b, b.l]);
    klar = baner.length > 0;
  }

  // Hvor gerne en bil kører fra den ene bane til den næste: vejens klasse, og helst ligeud.
  function vaelg(bane) {
    const muligt = ud[bane.til].filter(b => b.kant !== bane.kant);
    if (!muligt.length) return inde[bane.til] ? ud[bane.til].find(b => b.kant === bane.kant) || null : null;   // blindgyde: vend; kortets kant: kør ud
    const [ix, iy] = retning(bane, 1);
    return tilfaeldig(muligt.map(b => { const [ox, oy] = retning(b, 0), cos = ix * ox + iy * oy; return [b, b.vaegt ** 1.5 * (cos > .7 ? 1 : cos > -.2 ? .45 : .12)]; }));
  }
  // Hvor skarpt svinget i enden af banen er (0 = ligeud, 2 = vending).
  function sving(bane, naeste) {
    if (!naeste) return 0;
    const [ix, iy] = retning(bane, 1), [ox, oy] = retning(naeste, 0); return 1 - (ix * ox + iy * oy);
  }

  function nyBil(bane, s) {
    const naeste = vaelg(bane);
    return { id: naesteId++, bane, s, v: bane.fart * .6, naeste, sving: sving(bane, naeste), lyst: .82 + Math.random() * .22,
      farve: tilfaeldig(FARVER), stille: 0, holder: null };
  }

  function maal(nu) {
    const dele = Object.fromEntries(dag.formatToParts(new Date(nu * 1000)).map(d => [d.type, d.value]));
    const profil = dele.weekday === 'Sat' || dele.weekday === 'Sun' ? WEEKEND : HVERDAG;
    const t = +dele.hour, f = +dele.minute / 60, tid = profil[t] * (1 - f) + profil[(t + 1) % 24] * f;
    return Math.round(km * PR_KM * tid * andel);   // andel: færre biler på langsomme enheder (sættes af live.js)
  }

  // Er der plads til en ny bil på banen ved position s?
  const ledig = (bane, s) => bane.biler.every(c => Math.abs(c.s - s) > 9);

  function fyld(antal) {   // første gang: læg bilerne ud på vejene med det samme
    const valg = baner.map(b => [b, b.l * b.vaegt ** 1.4]);   // flest på de store veje
    for (let i = 0, forsoeg = 0; i < antal && forsoeg < antal * 5; forsoeg++) {
      const b = tilfaeldig(valg), s = Math.random() * b.l;
      if (!ledig(b, s)) continue;
      const c = nyBil(b, s); c.v = b.fart * .8; biler.push(c); b.biler.push(c); i++;
    }
  }

  function slip(c) { if (c.holder != null && kryds.get(c.holder)?.bil === c) kryds.delete(c.holder); c.holder = null; }

  function skridt(dt, nu, tid) {
    const oensket = maal(nu);
    if (!biler.length) fyld(oensket);
    // Nye biler: fra kortets kant (mest) eller ud fra en parkeringsplads i en sidegade.
    if (biler.length < oensket && tid - sidstTilfoejet > 250 / Math.max(oensket - biler.length, 1)) {
      sidstTilfoejet = tid;
      if (indgange.length && Math.random() < .78) { const b = tilfaeldig(indgange); if (ledig(b, 0)) { const c = nyBil(b, 0); biler.push(c); b.biler.push(c); } }
      else if (sidegader.length) { const b = tilfaeldig(sidegader), s = b.l * (.2 + Math.random() * .6); if (ledig(b, s)) { const c = nyBil(b, s); c.v = 0; biler.push(c); b.biler.push(c); } }
    }
    // Langt flere biler end ønsket (fx når andelen er sat ned på en telefon): fjern en ad gangen, ikke alle på én gang.
    if (biler.length > oensket * 1.15 + 3 && tid - sidstFjernet > 150) {
      sidstFjernet = tid; const c = biler.splice(Math.floor(Math.random() * biler.length), 1)[0];
      slip(c); c.bane.biler.splice(c.bane.biler.indexOf(c), 1);
    }
    for (const b of baner) b.biler.sort((x, y) => y.s - x.s);     // forreste bil først
    const fjern = new Set();
    for (const b of baner) {
      b.biler.forEach((c, i) => {
        const foran = b.biler[i - 1];
        let afstand = 1e9, vForan = 0;
        if (foran) { afstand = foran.s - c.s - BILLAENGDE; vForan = foran.v; }
        else if (c.naeste) {
          const bag = c.naeste.biler[c.naeste.biler.length - 1];
          if (bag && bag !== c) { afstand = b.l - c.s + bag.s - BILLAENGDE; vForan = bag.v; }
        }
        const rest = b.l - c.s;
        // Kryds: kun én bil (eller en kolonne fra samme bane) ad gangen. Holdes et kryds for længe, slippes det.
        // Den store vej har forkørselsret: en bil fra en mindre vej venter, til der ikke kommer nogen på den store.
        if (c.naeste && grad[b.til] >= 3 && rest < 30) {
          const k = kryds.get(b.til);
          if (k && tid - k.t > 5000) kryds.delete(b.til);
          // Modkørende på samme vej, der begge kører ligeud, krydser ikke hinanden og må køre samtidig.
          const modkoerende = k && k.til && k.fra.kant === c.naeste.kant && k.til.kant === b.kant;
          let optaget = kryds.has(b.til) && k.bil !== c && k.fra !== b && !modkoerende && !(b.vaegt > k.fra.vaegt);
          if (!optaget && b.vaegt < stoerst[b.til])
            optaget = ind[b.til].some(o => o.vaegt > b.vaegt && o.biler.some(x => x.v > 1 && o.l - x.s < 25 && o.l - x.s > 1));
          // Kør ikke ind i krydset, før der er plads på den anden side (så krydset ikke blokeres).
          if (!optaget && c.holder !== b.til) { const bag = c.naeste.biler[c.naeste.biler.length - 1]; optaget = !!bag && bag.s < 7 && bag.v < 2; }
          if (optaget) { if (rest - 3 < afstand) { afstand = Math.max(rest - 3, 0); vForan = 0; } }
          else if (rest < 6 && c.holder !== b.til) { slip(c); kryds.set(b.til, { bil: c, fra: b, til: c.naeste, t: tid }); c.holder = b.til; }
        }
        // Ønsket fart: vejens fart, lavere i sving og helt ned før en vending.
        let v0 = b.fart * c.lyst;
        if (c.sving > .3 && rest < 30) v0 = Math.min(v0, (c.sving > 1.5 ? 2.5 : 5) + rest * .35);
        if (b.vaegt <= .2) v0 = Math.min(v0, 4);
        const sStjerne = 2 + c.v * 1.3 + c.v * (c.v - vForan) / (2 * Math.sqrt(1.6 * 2.8));
        const acc = 1.6 * (1 - (c.v / Math.max(v0, .5)) ** 4 - (sStjerne / Math.max(afstand, .3)) ** 2);
        c.v = Math.max(0, c.v + Math.max(acc, -9) * dt);
        c.s += c.v * dt;
        c.stille = c.v < .2 ? c.stille + dt : 0;
        if (c.stille > 40) fjern.add(c);                         // sidder fast: lad den forsvinde stille og roligt
      });
    }
    for (const c of biler) {
      if (fjern.has(c)) continue;
      while (c.s >= c.bane.l) {
        const n = c.naeste;
        if (!n) { fjern.add(c); break; }                      // ude over kortets kant
        // Drejer bilen fra en større vej ind i en sidegade, parkerer den ofte (oftere, når der er for mange biler).
        if (n.vaegt <= 1.5 && c.bane.vaegt > 1.5 && Math.random() < (biler.length > oensket ? .7 : .3)) { fjern.add(c); break; }
        c.s -= c.bane.l; c.bane = n; c.naeste = vaelg(n); c.sving = sving(n, c.naeste);
      }
      if (c.holder != null && c.bane.fra === c.holder && c.s > 3) slip(c);
    }
    if (fjern.size) { for (const c of fjern) slip(c); biler = biler.filter(c => !fjern.has(c)); }
    for (const b of baner) b.biler.length = 0;
    for (const c of biler) c.bane.biler.push(c);
  }

  // Bilens punkt og retning i kortpixels.
  function sted(c) {
    const b = c.bane, s = Math.min(Math.max(c.s, 0), b.l);
    let i = 1; while (i < b.cum.length - 1 && b.cum[i] < s) i++;
    const a = b.pkt[i - 1], e = b.pkt[i], f = b.cum[i] > b.cum[i - 1] ? (s - b.cum[i - 1]) / (b.cum[i] - b.cum[i - 1]) : 0;
    return { x: a[0] + (e[0] - a[0]) * f, y: a[1] + (e[1] - a[1]) * f, dx: e[0] - a[0], dy: e[1] - a[1] };
  }

  function opdater(nu) {
    const tid = performance.now();
    if (!klar || !paa) { sidst = tid; return; }
    const dt = Math.min((tid - sidst) / 1000, .1); sidst = tid;
    if (dt > 0) skridt(dt, nu, tid);
  }

  const by = document.body.dataset.by;
  if (by) Promise.all([fetch('veje.json', { cache: 'no-cache' }), fetch('kort.json', { cache: 'no-cache' })])
    .then(([v, k]) => v.ok && k.ok ? Promise.all([v.json(), k.json()]) : null)
    .then(r => { if (r) byg(r[0], r[1]); }).catch(() => {});

  return {
    opdater, sted,
    get info() { return { baner: baner.length, indgange: indgange.length, sidegader: sidegader.length, km: +km.toFixed(1), maal: klar ? maal(Date.now() / 1000) : 0, kryds: kryds.size }; },
    get biler() { return paa ? biler : []; },
    get klar() { return klar; },
    get paa() { return paa; },
    get andel() { return andel; },
    set andel(v) { andel = Math.min(Math.max(v, .05), 1); },
    set paa(v) { paa = !!v; if (!paa) { biler = []; kryds.clear(); for (const b of baner) b.biler.length = 0; } },
  };
})();

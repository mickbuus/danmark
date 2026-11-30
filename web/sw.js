// Service worker: gør levendekort.dk til en installérbar webapp og gemmer kortfliserne på enheden.
// - Kortfliser (/fliser/) og biblioteker (/lib/, /ikoner/): fra lageret først. Fliserne ligger under en adresse
//   med kortets fingeraftryk, så de aldrig bliver forældede.
// - Sider, scripts, stilark og kortdata: fra serveren først, så nye udgaver slår igennem med det samme; lageret
//   bruges kun, når der ikke er net.
// - Live-data (/live/) og alt fra andre domæner: røres ikke.
const UDGAVE = 'levendekort-2';
const FLISER = 'levendekort-fliser';
const MAKS_FLISER = 3000;   // ca. 60-100 MB
const SKAL = ['/', '/index.html', '/kort.css', '/forside.js', '/danmark.json', '/kort.js', '/live.js', '/trafik.js', '/gl.js', '/udforsk.js',
  '/lib/openseadragon.min.js', '/manifest.webmanifest', '/ikoner/ikon-192.png', '/favicon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(UDGAVE).then(c => c.addAll(SKAL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(navne => Promise.all(navne.filter(n => n !== UDGAVE && n !== FLISER).map(n => caches.delete(n))))
    .then(() => self.clients.claim()));
});

async function lagerFoerst(req, navn) {
  const c = await caches.open(navn), gemt = await c.match(req);
  if (gemt) return gemt;
  const svar = await fetch(req);
  if (svar.ok) { c.put(req, svar.clone()); if (navn === FLISER && Math.random() < .02) ryd(c); }
  return svar;
}

async function netFoerst(req) {
  const c = await caches.open(UDGAVE);
  try {
    const svar = await fetch(req);
    if (svar.ok) c.put(req, svar.clone());
    return svar;
  } catch (fejl) {
    const gemt = await c.match(req);
    if (gemt) return gemt;
    throw fejl;
  }
}

async function ryd(c) {   // smid de ældste fliser ud, når lageret bliver stort
  const noegler = await c.keys();
  for (const k of noegler.slice(0, Math.max(0, noegler.length - MAKS_FLISER))) await c.delete(k);
}

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/live/')) return;
  if (url.pathname.includes('/fliser/')) e.respondWith(lagerFoerst(e.request, FLISER));
  else if (url.pathname.startsWith('/lib/') || url.pathname.startsWith('/ikoner/')) e.respondWith(lagerFoerst(e.request, UDGAVE));
  else e.respondWith(netFoerst(e.request));
});

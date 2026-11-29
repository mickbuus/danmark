// Gengiver rå isometriske fliser fra Googles Photorealistic 3D Tiles med en hovedløs browser.
// Brug: npm run render -- [--only col,row] [--force]
// Nøgle: enten GOOGLE_MAPS_KEY i miljøet, eller en proxy der selv sætter X-Goog-Api-Key.
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import esbuild from 'esbuild';
import cfg from './config.mjs';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
const outDir = path.join(root, 'out', cfg.name, 'raw');
const args = process.argv.slice(2);
const force = args.includes('--force');
const only = args.includes('--only') ? args[args.indexOf('--only') + 1] : null;
const KEY = process.env.GOOGLE_MAPS_KEY || '';

await fs.mkdir(outDir, { recursive: true });
const bundle = await esbuild.build({
  entryPoints: [path.join(here, 'render/page.src.js')], bundle: true, format: 'esm', write: false, logLevel: 'error',
});
const pageJs = bundle.outputFiles[0].contents;
const dracoDir = path.join(root, 'node_modules/three/examples/jsm/libs/draco/gltf');
const types = { '.js': 'text/javascript', '.wasm': 'application/wasm', '.html': 'text/html' };
const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://x');
    let body;
    if (url.pathname === '/') body = await fs.readFile(path.join(here, 'render/page.html'));
    else if (url.pathname === '/page.js') body = pageJs;
    else if (url.pathname.startsWith('/draco/')) body = await fs.readFile(path.join(dracoDir, path.basename(url.pathname)));
    else { res.writeHead(404).end(); return; }
    res.writeHead(200, { 'content-type': types[path.extname(url.pathname)] || 'text/html' }).end(body);
  } catch { res.writeHead(404).end(); }
}).listen(0);
const port = server.address().port;

const browser = await chromium.launch({
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: cfg.tileSizePx, height: cfg.tileSizePx } });
page.on('pageerror', e => console.error('[side]', e.message));

// Alle kald til Google går gennem Node, så nøglen aldrig ligger i browseren.
let requests = 0, rootRequests = 0;
await page.route('https://tile.googleapis.com/**', async route => {
  const url = new URL(route.request().url());
  if (KEY) url.searchParams.set('key', KEY); else url.searchParams.delete('key');
  requests++;
  if (url.pathname.endsWith('/root.json')) rootRequests++;
  try {
    const r = await fetch(url, { headers: KEY ? {} : { 'X-Goog-Api-Key': 'proxy-injected' } });
    const buf = Buffer.from(await r.arrayBuffer());
    if (!r.ok) console.error(`[google] ${r.status} ${url.pathname} ${buf.toString().slice(0, 200)}`);
    await route.fulfill({
      status: r.status, body: buf,
      headers: { 'content-type': r.headers.get('content-type') || 'application/octet-stream', 'access-control-allow-origin': '*' },
    });
  } catch (e) { console.error('[google]', e.message); await route.abort(); }
});

await page.goto(`http://127.0.0.1:${port}/`);
await page.waitForFunction(() => typeof window.setup === 'function');
await page.evaluate(c => window.setup(c), { ...cfg, apiToken: 'via-node' });

const attribution = new Set();
let done = 0, failed = 0;
for (let row = 0; row < cfg.rows; row++) for (let col = 0; col < cfg.cols; col++) {
  if (only && only !== `${col},${row}`) continue;
  const file = path.join(outDir, `${col}_${row}.png`);
  if (!force && await fs.stat(file).then(() => true, () => false)) { continue; }
  const t0 = Date.now();
  const r = await page.evaluate(([c, rw]) => window.renderTile(c, rw), [col, row]);
  r.attribution.forEach(a => attribution.add(a));
  if (!r.visible) { failed++; console.error(`flise ${col},${row}: ingen data (${r.errors[0] || 'ukendt fejl'})`); continue; }
  await fs.writeFile(file, Buffer.from(r.png.split(',')[1], 'base64'));
  done++;
  console.log(`flise ${col},${row}: ${r.visible} 3D-fliser, ${((Date.now() - t0) / 1000).toFixed(0)} s${r.complete ? '' : ' (timeout, muligvis ufuldstændig)'}`);
}
await fs.writeFile(path.join(root, 'out', cfg.name, 'attribution.json'), JSON.stringify([...attribution], null, 2));
console.log(`\n${done} fliser gengivet, ${failed} fejlede. ${requests} forespørgsler til Google, heraf ${rootRequests} afregnede (root).`);
await browser.close(); server.close();
process.exit(failed ? 1 : 0);

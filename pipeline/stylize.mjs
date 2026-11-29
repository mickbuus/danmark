// Gentegner de rå fliser (skråfoto-udsnit) som illustration med OpenAI's billedmodel.
// Brug: npm run stylize -- [--only col,row] [--force] [--quality high|medium|low] [--model gpt-image-2]
// Nøgle: OPENAI_API_KEY i miljøet (eller en proxy der selv sætter Authorization).
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import cfg from './config.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (k, d) => args.includes(k) ? args[args.indexOf(k) + 1] : d;
const force = args.includes('--force');
const only = opt('--only', null);
const quality = opt('--quality', 'high');
const model = opt('--model', 'gpt-image-2');
const concurrency = Number(opt('--concurrency', 3));
const rawDir = opt('--in', path.join(root, 'out', cfg.name, 'raw'));
const outDir = opt('--out', path.join(root, 'out', cfg.name, 'styled'));
const KEY = process.env.OPENAI_API_KEY || 'proxy-injected';

export const PROMPT = `Redraw this oblique aerial photo of a Danish city as a clean, hand-illustrated isometric city map tile.
This is a faithful tracing job, not a creative one: keep every building, roof, street, courtyard, car park,
lawn, tree, quay and waterline in exactly the same position, shape, size and perspective as in the photo.
The tile must line up pixel-for-pixel with its neighbours, so do not move, add, remove, merge or crop
anything, and keep the content running all the way to every edge with no border, frame or margin.
Never invent features: draw water ONLY where the photo clearly shows open water (a fjord or harbour basin) -
dark flat roofs, shadows, asphalt and car parks are NOT water and must stay roofs, shadows, asphalt and car
parks. Keep each surface what it is: asphalt stays asphalt, a car park stays an open paved car park with
faint bay markings, a flat grey roof stays a flat grey roof, a red tile roof stays red tile.
Style: crisp detailed illustration like a modern miniature city game - clean straight building edges, tidy
roofs in their real colours, simplified but recognisable facades with rows of windows, soft even daylight
with gentle short shadows, lush green trees as rounded clumps, light warm-grey streets and paving, and calm
teal-blue water where there really is water. Remove blur, cars, people and photographic noise.
No text, no labels, no logos.`;

await fs.mkdir(outDir, { recursive: true });
const files = (await fs.readdir(rawDir)).filter(f => /^\d+_\d+\.png$/.test(f)).sort();
const todo = [];
for (const f of files) {
  if (only && f !== only.replace(',', '_') + '.png') continue;
  if (!force && await fs.stat(path.join(outDir, f)).then(() => true, () => false)) continue;
  todo.push(f);
}
console.log(`${todo.length} fliser skal tegnes (${model}, kvalitet ${quality})`);

const usage = { input_tokens: 0, output_tokens: 0, images: 0 };
async function one(f) {
  const form = new FormData();
  form.set('model', model);
  form.set('prompt', PROMPT);
  form.set('size', `${cfg.tileSizePx}x${cfg.tileSizePx}`);
  form.set('quality', quality);
  form.set('image', new Blob([await fs.readFile(path.join(rawDir, f))], { type: 'image/png' }), f);
  for (let attempt = 1; attempt <= 3; attempt++) {
    let r;
    try {
      r = await fetch('https://api.openai.com/v1/images/edits', {
        method: 'POST', headers: { Authorization: `Bearer ${KEY}` }, body: form,
      });
    } catch (e) {
      console.error(`${f}: forsøg ${attempt} mistede forbindelsen (${e.cause?.code || e.message})`);
      await new Promise(s => setTimeout(s, 5000 * attempt));
      continue;
    }
    const j = await r.json().catch(() => ({}));
    if (r.ok && j.data?.[0]?.b64_json) {
      await fs.writeFile(path.join(outDir, f), Buffer.from(j.data[0].b64_json, 'base64'));
      usage.input_tokens += j.usage?.input_tokens || 0;
      usage.output_tokens += j.usage?.output_tokens || 0;
      usage.images++;
      console.log(`${f}: ok (${j.usage?.input_tokens ?? '?'} ind, ${j.usage?.output_tokens ?? '?'} ud)`);
      return;
    }
    console.error(`${f}: forsøg ${attempt} fejlede: ${r.status} ${j.error?.message || ''}`);
    if (r.status < 500 && r.status !== 429) break;
    await new Promise(s => setTimeout(s, 5000 * attempt));
  }
  process.exitCode = 1;
}
const queue = [...todo];
await Promise.all(Array.from({ length: concurrency }, async () => { while (queue.length) await one(queue.shift()); }));
await fs.writeFile(path.join(outDir, '..', `usage-${Date.now()}.json`), JSON.stringify({ model, quality, ...usage }, null, 2));
console.log(`\nFærdig: ${usage.images} billeder, ${usage.input_tokens} input-tokens, ${usage.output_tokens} output-tokens.`);

// Sætter fliserne sammen til ét billede. Brug: npm run stitch -- raw|styled [skala]
import path from 'node:path';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import cfg from './config.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const kind = process.argv[2] || 'styled';
const scale = Number(process.argv[3] || 0.5);
const dir = path.join(root, 'out', cfg.name, kind);
const s = Math.round(cfg.tileSizePx * scale);
const layers = [];
for (let row = 0; row < cfg.rows; row++) for (let col = 0; col < cfg.cols; col++) {
  const f = path.join(dir, `${col}_${row}.png`);
  if (!await fs.stat(f).then(() => true, () => false)) continue;
  layers.push({ input: await sharp(f).resize(s, s).toBuffer(), left: col * s, top: row * s });
}
const out = path.join(root, 'out', cfg.name, `${kind}.jpg`);
await sharp({ create: { width: cfg.cols * s, height: cfg.rows * s, channels: 3, background: '#e8e8e8' } })
  .composite(layers).jpeg({ quality: 88 }).toFile(out);
console.log(`${layers.length} fliser -> ${out}`);

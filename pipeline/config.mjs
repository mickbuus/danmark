// Fælles opsætning for flise-pipelinen ligger i config.json, så både Node- og Python-scripts kan læse den.
// Alle fliser ligger i ét gitter i billedplanet, så nabofliser støder præcist op til hinanden.
import fs from 'node:fs';
export default JSON.parse(fs.readFileSync(new URL('./config.json', import.meta.url), 'utf8'));

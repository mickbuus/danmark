# Data til Aalborg-kortet

De tegnede celler fra billedmodellen (tabsfri WebP) og det, der hører til. De ligger her, fordi de koster
penge at lave igen. De rå celler er ikke med; de kan laves gratis igen med `pipeline/raa.py`.

Sådan lægges de på plads i en arbejdskopi af `main`:

```bash
git fetch origin data-aalborg
mkdir -p out/aalborg/tegnet
git archive origin/data-aalborg aalborg | tar -x -C out/
python3 - <<'PY'
import cv2, glob, os
for f in glob.glob('out/aalborg/tegnet/*.webp'):
    cv2.imwrite(f[:-5] + '.png', cv2.imread(f)); os.remove(f)
PY
```

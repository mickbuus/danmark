#!/bin/bash
# Tegn de faste sammenligningsceller (out/lokal/saet/ind) med en opsætning og lav en oversigt:
# foto | version 1 | denne opsætning | OpenAI (hvor den findes).
# Brug: [miljøvariable for opsætningen] bash lokal/sammenlign_saet.sh <navn> [lora-fil]
# Version 1 laves med: bash lokal/sammenlign_saet.sh v1   (standard for tegn_by.sh)
set -euo pipefail
NAVN=${1:?navn}
LORA_FIL=${2:-out/lora/kortstil.safetensors}
ROD=$(pwd -W 2>/dev/null || pwd)
export INDMAPPE=out/lokal/saet/ind UDMAPPE=out/lokal/saet FACITMAPPE=out/lokal/saet/facit
export FARVE_CN=${FARVE_CN-xinsir/controlnet-tile-sdxl-1.0} FARVE_VAEGT=${FARVE_VAEGT:-0.5}
export INDSTILLINGER=${INDSTILLINGER:-'[["t",1.0,0.8,0]]'}
bash lokal/proev_lora.sh "$LORA_FIL" "$NAVN" 2>&1 | grep -E "Færdig|Error|Traceback" || true
MSYS_NO_PATHCONV=1 docker run --rm -v "$ROD/out/lokal/saet:/u" -e NAVN="$NAVN" levendekort-lokal python -c "
import cv2, numpy as np, glob, os
navn = os.environ['NAVN']
def t(im, s):
    im = cv2.resize(im, (1024, 1024)); cv2.rectangle(im, (0, 0), (1024, 70), (255, 255, 255), -1)
    cv2.putText(im, s, (20, 52), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 3); return im
tom = np.full((1024, 1024, 3), 255, np.uint8)
def find(m):
    f = sorted(glob.glob(m)); return cv2.imread(f[0]) if f else None
r = []
for f in sorted(glob.glob('/u/ind/*')):
    s = os.path.splitext(os.path.basename(f))[0]
    v1, ny, fa = find(f'/u/v1_{s}_*.png'), find(f'/u/{navn}_{s}_*.png'), find(f'/u/facit/{s}.png')
    r.append(np.hstack([t(cv2.imread(f), 'Foto ' + s), t(v1, 'Version 1') if v1 is not None else tom,
                        t(ny, navn) if ny is not None else tom, t(fa, 'OpenAI') if fa is not None else tom]))
cv2.imwrite(f'/u/oversigt_{navn}.jpg', cv2.resize(np.vstack(r), None, fx=.35, fy=.35), [cv2.IMWRITE_JPEG_QUALITY, 85])
# Udsnit i fuld opløsning (midten af hver celle), så detaljer og skarphed kan ses
u = [np.hstack([b[:, i * 1024 + 312:i * 1024 + 712] for i in range(4)])[362:762] for b in r]
cv2.imwrite(f'/u/udsnit_{navn}.jpg', np.vstack(u[::2]), [cv2.IMWRITE_JPEG_QUALITY, 88])
print('oversigt:', f'out/lokal/saet/oversigt_{navn}.jpg')
"

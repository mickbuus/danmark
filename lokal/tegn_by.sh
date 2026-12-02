#!/bin/bash
# Tegn alle rå celler i en by lokalt med den bedste opsætning (1/12) i stedet for pipeline/tegn.py (OpenAI):
# LoRA (vægt 1,3) + canny-ControlNet + farve-ControlNet (tile, 0,5), 100 % ommaling, biler malet ud.
# Kør fra repoets rod efter raa.py: bash lokal/tegn_by.sh noerresundby [out/lora/kortstil.safetensors]
# Resultat: out/<by>/tegnet/<k>_<r>.png. Kan afbrydes og startes igen; færdige celler springes over.
set -euo pipefail
BY=${1:?by, fx noerresundby}
LORA_FIL=${2:-out/lora/kortstil.safetensors}
ROD=$(pwd -W 2>/dev/null || pwd)
# På Windows: hold pc'en vågen, mens der tegnes (ellers går den i dvale, se lokal/vaagen.ps1)
if command -v powershell.exe >/dev/null; then
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ROD/lokal/vaagen.ps1" "$(cat /proc/$$/winpid 2>/dev/null || echo $$)" &
fi
# ORDEN=<fil i out/<by>/>: kun de celler, i den rækkefølge. SPRING_VAND=0.97: spring rene vandceller over.
# CONTAINER=<navn>: giv containeren et navn, så den kan stoppes udefra (docker stop <navn>).
MSYS_NO_PATHCONV=1 docker run --rm ${CONTAINER:+--name "$CONTAINER"} --gpus all -v levendekort-modeller:/modeller \
  ${ORDEN:+-e ORDEN="/by/$ORDEN"} -e SPRING_VAND="${SPRING_VAND:-}" \
  -v "$ROD/out/$BY/raa:/ind:ro" -v "$ROD/out/$BY:/by" -v "$ROD/$(dirname "$LORA_FIL"):/lora:ro" \
  -v "$ROD/lokal/tegn_lokalt.py:/app/tegn_lokalt.py:ro" -v "$ROD/lokal/biler.py:/app/biler.py:ro" \
  -e TEGN_TIL=/by/tegnet -e UD=/by/lokal-log \
  -e KONTROLNET=diffusers/controlnet-canny-sdxl-1.0 -e STIL= -e LORA="/lora/$(basename "$LORA_FIL")" \
  -e LORA_VAEGT=1.3 -e TRIGGER=lvkstil -e UDGLAT=6,18 -e FJERN_BILER=1 \
  -e FARVE_CN=xinsir/controlnet-tile-sdxl-1.0 -e FARVE_VAEGT=0.5 -e CELLER="${CELLER:-}" \
  -e INDSTILLINGER='[["f100",1.0,0.8,0]]' \
  levendekort-lokal

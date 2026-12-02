#!/bin/bash
# Tegn de fire prøveceller med en trænet LoRA (uden IP-Adapter) og læg OpenAI-tegningen af samme udsnit yderst
# til højre. Kør fra repoets rod: bash lokal/proev_lora.sh out/lora/kortstil.safetensors [navn]
# Resultat: out/lokal/sammenlign_<navn>_<celle>.jpg = foto | hver indstilling | OpenAI
# Standard er den bedste indstilling fundet 1/12 (vægt 1,3, udglattet foto, biler malet ud, 90 % ommaling).
# Alt kan overskrives i miljøet, fx FJERN_BILER= UDGLAT= INDSTILLINGER='[["p95",0.95,0.8,0]]'
# INDMAPPE/UDMAPPE/FACITMAPPE: andre celler end de fire prøveceller (stier fra repoets rod).
# BESKRIVELSER=out/lokal/beskrivelser bruger en beskrivelse pr. celle som prompt (lav dem med lokal/beskriv.py).
set -euo pipefail
LORA_FIL=${1:?sti til .safetensors}
NAVN=${2:-$(basename "$LORA_FIL" .safetensors)}
ROD=$(pwd -W 2>/dev/null || pwd)
MSYS_NO_PATHCONV=1 docker run --rm --gpus all -v levendekort-modeller:/modeller \
  -v "$ROD/${UDMAPPE:-out/lokal}:/ud" -v "$ROD/${FACITMAPPE:-out/lokal/facit}:/facit:ro" \
  -v "$ROD/$(dirname "$LORA_FIL"):/lora:ro" ${INDMAPPE:+-v "$ROD/$INDMAPPE:/ind:ro"} \
  -v "$ROD/lokal/tegn_lokalt.py:/app/tegn_lokalt.py:ro" -v "$ROD/lokal/biler.py:/app/biler.py:ro" \
  -e KONTROLNET=diffusers/controlnet-canny-sdxl-1.0 -e STIL= -e LORA="/lora/$(basename "$LORA_FIL")" \
  -e UDGLAT="${UDGLAT-6,18}" -e FJERN_BILER="${FJERN_BILER-1}" -e MIN_KANT="${MIN_KANT:-40}" \
  -e LORA_VAEGT="${LORA_VAEGT:-1.3}" -e TRIGGER="${TRIGGER:-lvkstil}" -e PROEVE="$NAVN" -e CELLER="${CELLER:-}" \
  ${BESKRIVELSER:+-v "$ROD/$BESKRIVELSER:/beskrivelser:ro"} \
  -e PROMPT -e TRIN -e SAMPLER -e FORFIN -e FARVE_CN -e FARVE_VAEGT -e FARVE_SLOER -e INDSTILLINGER="${INDSTILLINGER:-[[\"p90\",0.90,0.85,0]]}" \
  levendekort-lokal

#!/bin/bash
# Tegn de fire prøveceller med en trænet LoRA (uden IP-Adapter) i tre indstillinger og læg OpenAI-tegningen
# af samme udsnit yderst til højre. Kør fra repoets rod: bash lokal/proev_lora.sh out/lora/kortstil.safetensors
# Resultat: out/lokal/sammenlign_<navn>_<celle>.jpg = foto | 75 % | 85 % | 95 % ommaling | OpenAI
set -euo pipefail
LORA_FIL=${1:?sti til .safetensors}
NAVN=${2:-$(basename "$LORA_FIL" .safetensors)}
ROD=$(pwd -W 2>/dev/null || pwd)
MSYS_NO_PATHCONV=1 docker run --rm --gpus all -v levendekort-modeller:/modeller \
  -v "$ROD/out/lokal:/ud" -v "$ROD/out/lokal/facit:/facit:ro" -v "$ROD/$(dirname "$LORA_FIL"):/lora:ro" \
  -v "$ROD/lokal/tegn_lokalt.py:/app/tegn_lokalt.py:ro" \
  -e KONTROLNET=diffusers/controlnet-canny-sdxl-1.0 -e STIL= -e LORA="/lora/$(basename "$LORA_FIL")" \
  -e UDGLAT -e MIN_KANT -e LORA_VAEGT="${LORA_VAEGT:-1.0}" -e TRIGGER=lvkstil -e PROEVE="$NAVN" \
  -e INDSTILLINGER="${INDSTILLINGER:-[[\"p75\",0.75,0.9,0],[\"p85\",0.85,0.9,0],[\"p95\",0.95,0.8,0]]}" \
  levendekort-lokal

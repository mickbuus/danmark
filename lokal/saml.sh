#!/bin/bash
# Læg det, der er tegnet indtil nu, sammen og send det til serveren. Kør fra repoets rod, også mens der tegnes:
#   bash lokal/saml.sh aalborg-stor [mappe i indbakken]
# vand.py (OSM-data fra out/<by>/osm-vand.json), mosaik.py, fliser.py --maal out/<by>/web og lokal/send_fliser.sh.
# Kører på processoren (grafikkortet tegner imens). Log: out/<by>/saml.log.
set -euo pipefail
BY=${1:?by, fx aalborg-stor}
TIL=${2:-$BY}
ROD=$(pwd -W 2>/dev/null || pwd)
UD=out/$BY
log() { echo "$(date '+%d/%m %H:%M:%S') $*" | tee -a "$UD/saml.log"; }
P="docker run --rm -v $ROD:/r -w /r/pipeline levendekort-pipeline python"
log "saml: $(ls "$UD/tegnet" | wc -l) tegnede celler, $(ls "$UD/raa" 2>/dev/null | wc -l) rå"
MSYS_NO_PATHCONV=1 $P vand.py --by "$BY" 2>&1 | tail -1 | tee -a "$UD/saml.log"
MSYS_NO_PATHCONV=1 $P mosaik.py --by "$BY" 2>&1 | tail -1 | tee -a "$UD/saml.log"
MSYS_NO_PATHCONV=1 $P fliser.py --by "$BY" --maal "$UD/web" 2>&1 | tail -1 | tee -a "$UD/saml.log"
# --delete: fliserne får et nyt fingeraftryk hver gang; den forrige udgave i indbakke/<TIL>/ fjernes
RSYNC_FLAG=--delete bash lokal/send_fliser.sh "$UD/web" "$TIL" 2>&1 | grep -E "^sent|total size|rror" | tee -a "$UD/saml.log"
log "saml: færdig"

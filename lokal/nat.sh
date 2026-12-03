#!/bin/bash
# Tegn et stort kort i løbet af en nat: rå celler og tegning side om side, bid for bid i ringenes rækkefølge.
# Kør fra repoets rod efter terraen.py og lokal/ringe.py:   bash lokal/nat.sh aalborg-stor [06:45]
# - out/<by>/ring1.txt, ring2.txt, ring3.txt deles i bidder på BID celler (out/<by>/nat/del-NNN.txt).
# - raa.py laver de rå celler bid for bid (containeren raa-del) og markerer hver færdig bid (del-NNN.ok).
# - tegn_by.sh tegner bid for bid i samme rækkefølge (containeren tegn-stor), når biddens rå celler er klar, og
#   springer rene vandceller over (SPRING_VAND).
# - Efter tidspunktet SLUT (standard 06:45) startes ingen nye bidder; den igangværende tegning stoppes udefra med
#   docker stop tegn-stor. Alt kan genoptages: færdige rå og tegnede celler springes over.
# - Windows holdes vågen, så længe skriptet kører (lokal/vaagen.ps1). Log: out/<by>/nat.log.
set -uo pipefail
# Startet skjult fra Windows (Start-Process bash.exe) mangler Git-værktøjernes sti
export PATH="/usr/bin:/bin:/mingw64/bin:$PATH"
BY=${1:?by, fx aalborg-stor}
SLUT=${2:-06:45}
BID=${BID:-300}
ROD=$(pwd -W 2>/dev/null || pwd)
UD=out/$BY; N=$UD/nat
mkdir -p "$N"
log() { echo "$(date '+%d/%m %H:%M:%S') $*" >> "$UD/nat.log"; }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ROD/lokal/vaagen.ps1" "$(cat /proc/$$/winpid 2>/dev/null || echo $$)" &

# Vent på terrængitteret (forberedelsen), og stop forberedelsens kørsel af raa.py for alle celler i én omgang
# (containeren raa-stor fra out/<by>/forbered.sh): bidderne her laver dem i ringenes rækkefølge i stedet.
until [ -f "$UD/terraen.png" ]; do sleep 30; done
for i in 1 2 3 4 5 6; do docker ps -q -f name=^raa-stor$ | grep -q . && docker rm -f raa-stor >/dev/null && log "stoppede raa-stor (erstattes af bidder)"; sleep 10; done

# Bidder (kun første gang; findes de, bruges de igen, så rækkefølgen ligger fast)
if ! ls "$N"/del-*.txt >/dev/null 2>&1; then
  cat "$UD/ring1.txt" "$UD/ring2.txt" "$UD/ring3.txt" | grep -v '^$' | split -l "$BID" -d -a 3 --additional-suffix=.txt - "$N/del-"
fi
DELE=$(ls "$N"/del-*.txt | sort)
log "start: $(echo "$DELE" | wc -l) bidder à $BID celler, stop for nye bidder $SLUT"

for_sent() { [ "$(date +%H%M)" -ge "${SLUT/:/}" ] && [ "$(date +%H%M)" -lt 1200 ]; }

# Rå celler, bid for bid (i baggrunden). Først de genbrugte cellers (fra ringe.py): de er allerede tegnet, men
# mosaik.py skal bruge deres rå celler med terræn for at rette tegningerne ind.
(
  if [ -f "$UD/raa-genbrug.txt" ] && [ ! -f "$N/genbrug.ok" ]; then
    log "raa: genbrugte celler starter"
    MSYS_NO_PATHCONV=1 docker run --rm --name raa-del -e DATAFORSYNINGEN_TOKEN="$(tr -d '\r\n' < out/noegler/dataforsyningen.txt)" \
      -v "$ROD:/r" -w /r/pipeline levendekort-pipeline python raa.py --by "$BY" --kun "$(cat "$UD/raa-genbrug.txt")" \
      >> "$UD/raa-nat.log" 2>&1 && touch "$N/genbrug.ok" && log "raa: genbrugte celler færdig" || log "raa: genbrugte celler FEJL"
  fi
  for d in $DELE; do
    ok=${d%.txt}.ok; [ -f "$ok" ] && continue
    for_sent && { log "raa: stopper ($SLUT)"; break; }
    log "raa: $(basename "$d") starter"
    MSYS_NO_PATHCONV=1 docker run --rm --name raa-del -e DATAFORSYNINGEN_TOKEN="$(tr -d '\r\n' < out/noegler/dataforsyningen.txt)" \
      -v "$ROD:/r" -w /r/pipeline levendekort-pipeline python raa.py --by "$BY" --kun "$(tr '_' ',' < "$d" | tr '\n' ' ')" \
      >> "$UD/raa-nat.log" 2>&1 && touch "$ok" && log "raa: $(basename "$d") færdig" || log "raa: $(basename "$d") FEJL (se raa-nat.log)"
  done
) &
RAA=$!

# Tegning, bid for bid
for d in $DELE; do
  ok=${d%.txt}.ok
  while [ ! -f "$ok" ]; do
    for_sent && break 2
    kill -0 $RAA 2>/dev/null || { log "tegn: raa er stoppet, og $(basename "$d") er ikke færdig"; break 2; }
    sleep 30
  done
  for_sent && { log "tegn: stopper ($SLUT)"; break; }
  log "tegn: $(basename "$d") starter"
  CONTAINER=tegn-stor ORDEN="nat/$(basename "$d")" SPRING_VAND=0.97 bash lokal/tegn_by.sh "$BY" >> "$UD/tegn-nat.log" 2>&1
  log "tegn: $(basename "$d") slut ($(ls "$UD/tegnet" | wc -l) tegnede celler i alt)"
done
log "slut: $(ls "$UD/tegnet" | wc -l) tegnede celler"
wait $RAA 2>/dev/null

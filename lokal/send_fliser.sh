#!/bin/bash
# Send en mappe med fliser til serverens indbakke med rsync over SSH (ikke via git).
# Brug fra repoets rod:  bash lokal/send_fliser.sh <lokal mappe> <mappe i indbakken>
#   fx  bash lokal/send_fliser.sh out/aalborg-stor/web aalborg-stor
# Serveren tager kun imod rsync til mick@192.168.155.105 i mappen indbakke; stien er relativ til den.
# Nøglen: %USERPROFILE%\.ssh\levendekort_fliser (monteres skrivebeskyttet og kopieres med rettigheder 600, som ssh
# kræver). Serverens værtsnøgle gemmes ved første forbindelse i Docker-volumenet levendekort-ssh og tjekkes derefter.
# Ekstra rsync-flag kan gives i RSYNC_FLAG, fx RSYNC_FLAG=--dry-run.
set -euo pipefail
FRA=${1:?lokal mappe, fx out/aalborg-stor/web}
TIL=${2:?mappe i indbakken, fx aalborg-stor}
VAERT=${VAERT:-mick@192.168.155.105}
NOEGLE="${USERPROFILE:-$HOME}/.ssh/levendekort_fliser"
[ -d "$FRA" ] || { echo "findes ikke: $FRA"; exit 1; }
[ -f "$NOEGLE" ] || { echo "nøglen mangler: $NOEGLE"; exit 1; }
case "$TIL" in /*|*..*) echo "stien i indbakken skal være relativ og uden ..: $TIL"; exit 1;; esac
docker image inspect levendekort-send >/dev/null 2>&1 || docker build -q -t levendekort-send lokal/send >/dev/null
ROD=$(pwd -W 2>/dev/null || pwd)
NOEGLE_W=$(cygpath -w "$NOEGLE" 2>/dev/null || echo "$NOEGLE")
MSYS_NO_PATHCONV=1 docker run --rm \
  -v "$ROD/$FRA:/fra:ro" -v "$NOEGLE_W:/noegle:ro" -v levendekort-ssh:/ssh \
  -e VAERT="$VAERT" -e TIL="$TIL" -e RSYNC_FLAG="${RSYNC_FLAG:-}" \
  levendekort-send sh -c '
    install -m 600 /noegle /tmp/noegle
    exec rsync -a --info=stats1 --partial $RSYNC_FLAG \
      -e "ssh -i /tmp/noegle -o UserKnownHostsFile=/ssh/known_hosts -o StrictHostKeyChecking=accept-new -o BatchMode=yes -o ConnectTimeout=20" \
      /fra/ "$VAERT:$TIL/"'

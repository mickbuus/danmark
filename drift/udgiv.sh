#!/usr/bin/env bash
# Udgiver et kort, som pc'en har sendt til indbakken med lokal/send_fliser.sh.
#
#   bash drift/udgiv.sh <navn i indbakken> <by>       fx: bash drift/udgiv.sh aalborg-stor aalborg
#
# Fliserne kopieres til /opt/levendekort-data/fliser/<fingeraftryk>/, som webcontaineren viser under
# /kort/fliser/ (skrivebeskyttet, se drift/compose.yml). Store kort ligger dermed hverken i git eller i imaget.
# Byens kort.json (og forside.jpg, hvis den findes) lægges i web/<by>/ og peger på de udgivne fliser.
# Bagefter: lav vejnet, husmaske og seværdigheder for det nye kort, hvis det er større end før
# (pipeline/veje.py, skjul.py og steder.py --by <by>), commit og kør drift/opdater.sh.
# Gamle fliseudgaver slettes ikke automatisk; browsere med en gammel side åben bruger dem stadig et stykke tid.
set -euo pipefail
cd "$(dirname "$0")/.."
navn=${1:?navn i indbakken}; by=${2:?byens navn i web/}
DATA=/opt/levendekort-data
ind="$DATA/indbakke/$navn"
[ -f "$ind/kort.json" ] || { echo "ingen kort.json i $ind"; exit 1; }
dzi=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['fliser'])" "$ind/kort.json")
udgave=$(basename "$(dirname "$dzi")")
[ -f "$ind/fliser/$udgave/kort.dzi" ] || { echo "fliserne $udgave mangler i $ind/fliser"; exit 1; }
antal=$(find "$ind/fliser/$udgave" -type f | wc -l)
echo "$navn: udgave $udgave, $antal filer"
mkdir -p "$DATA/fliser"
# Kopiér (ikke flyt), så indbakken kan bruges til at sende ændringer næste gang. Hårde links sparer plads.
cp -al "$ind/fliser/$udgave" "$DATA/fliser/$udgave.ny" 2>/dev/null || cp -a "$ind/fliser/$udgave" "$DATA/fliser/$udgave.ny"
rm -rf "$DATA/fliser/$udgave"; mv "$DATA/fliser/$udgave.ny" "$DATA/fliser/$udgave"
chmod -R a+rX "$DATA/fliser/$udgave"
mkdir -p "web/$by"
python3 - "$ind/kort.json" "web/$by/kort.json" "$udgave" "$by" <<'EOF'
import json, sys
k = json.load(open(sys.argv[1])); k['by'] = sys.argv[4]
k['fliser'] = f'/kort/fliser/{sys.argv[3]}/kort.dzi'
open(sys.argv[2], 'w').write(json.dumps(k, ensure_ascii=False, indent=1))
EOF
[ -f "$ind/forside.jpg" ] && cp "$ind/forside.jpg" "web/$by/forside.jpg"
echo "web/$by/kort.json peger nu på /kort/fliser/$udgave/kort.dzi"
# Terrænhøjder (fra pipeline/terraen.py), så busser, vejnet, husmaske og skilte løftes op på bakkerne.
if [ -f "$ind/terraen.png" ] && [ -f "$ind/terraen.json" ]; then
  docker run --rm -v "$PWD:/repo" -v "$ind:/ind:ro" -w /repo levendekort-lokal \
    python drift/terraen_web.py /ind "$by" 2>&1 | grep -v -i "cache\|it/s"
else
  echo "ADVARSEL: intet terrængitter i $ind; alt placeres, som om byen var flad (forkert på bakkerne)"
fi

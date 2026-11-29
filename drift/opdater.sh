#!/usr/bin/env bash
# Henter nyeste version fra GitHub, bygger begge images og genstarter containerne.
# Køres på serveren: bash /opt/levendekort/drift/opdater.sh
set -euo pipefail
cd "$(dirname "$0")/.."
git fetch -q origin && git merge -q --ff-only origin/main
REV=$(git rev-parse HEAD); TAG=${REV:0:7}
docker build -q --build-arg LEVENDEKORT_REVISION="$REV" --tag "levendekort:$TAG" .
docker build -q --build-arg LEVENDEKORT_REVISION="$REV" --tag "levendekort-live:$TAG" -f live/Dockerfile .
[ -f drift/.env ] || touch drift/.env
LEVENDEKORT_TAG=$TAG docker compose --env-file drift/.env -f drift/compose.yml up -d
echo "Kører nu version $TAG"

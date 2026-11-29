# Drift

Hjemmesiden er statisk: alt i `web/` kopieres ind i et nginx-image. Der er ingen database og ingen hemmeligheder.

```bash
git clone https://github.com/mickbuus/danmark /opt/levendekort   # første gang
cd /opt/levendekort && git fetch -q origin && git merge -q --ff-only origin/main
REV=$(git rev-parse HEAD)
docker build -q --build-arg LEVENDEKORT_REVISION=$REV --tag levendekort:${REV:0:7} .
LEVENDEKORT_TAG=${REV:0:7} docker compose -f drift/compose.eksempel.yml up -d
curl -s http://127.0.0.1:8090/sund    # -> ok
```

## Nginx Proxy Manager

Opret en Proxy Host for `levendekort.dk` og `www.levendekort.dk` med SSL (Let's Encrypt, Force SSL) og send
trafikken til containeren på port 8080 - på samme måde som de andre sider på serveren er koblet på:

- Kører Nginx Proxy Manager selv i Docker, så sæt containeren på samme Docker-netværk og brug
  `levendekort` som Forward Hostname og `8080` som port (og fjern `ports` i compose-filen).
- Ellers brug serverens adresse og den udgivne port (8090 i eksemplet; vælg en ledig).

Et nyt kort lægges op ved at køre pipelinen (`pipeline/fliser.py` skriver til `web/<by>/`), committe og bygge igen.

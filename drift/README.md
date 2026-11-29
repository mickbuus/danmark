# Drift

Hjemmesiden er statisk: alt i `web/` kopieres ind i et nginx-image. Der er ingen database og ingen hemmeligheder.
Containeren hedder `levendekort`, lytter på port 8080 og sidder på det fælles Docker-netværk `proxy`.

```bash
git clone https://github.com/mickbuus/danmark /opt/levendekort   # første gang
cd /opt/levendekort && git fetch -q origin && git merge -q --ff-only origin/main
REV=$(git rev-parse HEAD)
docker build -q --build-arg LEVENDEKORT_REVISION=$REV --tag levendekort:${REV:0:7} .
LEVENDEKORT_TAG=${REV:0:7} docker compose -f drift/compose.yml up -d
docker inspect --format '{{.State.Health.Status}}' levendekort    # -> healthy efter ca. 30 sekunder
```

## Nginx Proxy Manager

Opret en Proxy Host:

- Domain Names: `levendekort.dk` og `www.levendekort.dk`
- Scheme `http`, Forward Hostname `levendekort`, Forward Port `8080`
- SSL: nyt Let's Encrypt-certifikat, Force SSL slået til

## Nyt kort

Kør pipelinen (`pipeline/fliser.py` skriver til `web/<by>/`), commit, og kør kommandoerne ovenfor igen.

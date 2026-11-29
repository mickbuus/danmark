# Drift

To containere på det fælles Docker-netværk `proxy`:

- `levendekort` – hjemmesiden (nginx, port 8080). Alt i `web/` kopieres ind i imaget.
- `levendekort-live` – live-data (Python, port 8081). Hjemmesiden sender `/live/...` videre hertil.

Ingen database. Den eneste hemmelighed er en valgfri nøgle til skibsdata.

## Første gang

```bash
sudo mkdir -p /opt/levendekort && sudo chown "$USER" /opt/levendekort
git clone https://github.com/mickbuus/danmark /opt/levendekort
bash /opt/levendekort/drift/opdater.sh
```

## Opdatering

```bash
bash /opt/levendekort/drift/opdater.sh
```

Scriptet henter fra GitHub, bygger begge images og genstarter containerne. Tjek bagefter:

```bash
docker ps --filter name=levendekort
```

## Skibe (valgfrit)

Opret en gratis nøgle på aisstream.io, læg den i `/opt/levendekort/drift/.env` og kør opdateringen igen:

```bash
echo "AISSTREAM_NOEGLE=din-nøgle" > /opt/levendekort/drift/.env && chmod 600 /opt/levendekort/drift/.env
```

## Nginx Proxy Manager

Proxy Host for `levendekort.dk` og `www.levendekort.dk`: Scheme `http`, Forward Hostname `levendekort`,
Forward Port `8080`, SSL med Let's Encrypt og Force SSL.

## Live-tjenesten

- Henter Rejseplanens åbne køreplan én gang i døgnet (ca. 55 MB, gemmes i volumen `live-data`) og regner
  dagens ture gennem hvert kort ud. Busser og tog vises efter køreplanen, ikke efter deres faktiske position.
- Spørger adsb.lol om fly hvert 10. sekund, men kun mens nogen har kortet åbent.
- Lytter på skibspositioner fra aisstream.io, hvis nøglen er sat.

Log: `docker logs levendekort-live`.

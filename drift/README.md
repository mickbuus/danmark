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

## Store kort uden for git

Kort tegnet på pc'en sendes med `lokal/send_fliser.sh` til `/opt/levendekort-data/indbakke/<navn>/` (en SSH-nøgle,
der kun kan bruge rsync til indbakken). Læg dem i drift med:

```bash
bash /opt/levendekort/drift/udgiv.sh <navn> <by>
```

Fliserne kopieres til `/opt/levendekort-data/fliser/<fingeraftryk>/`, som webcontaineren viser skrivebeskyttet
under `/kort/fliser/`. `web/<by>/kort.json` peger derhen. Commit kort.json og kør opdateringen.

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

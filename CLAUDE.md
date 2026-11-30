# levendekort.dk

Illustrerede, levende miniaturekort over danske byer. Første by er Aalborg midtby. Siden er i drift på
https://levendekort.dk. Brugeren skriver dansk; kode, kommentarer og sidetekster er på dansk.

## Hvor tingene kører

- **Serveren** (`mick-server`, bruger `mick`) har repoet i `/opt/levendekort`. Her kører to containere på det
  fælles Docker-netværk `proxy` bag Nginx Proxy Manager: `levendekort` (nginx, statisk side) og
  `levendekort-live` (Python, live-data). Opdatering: `bash drift/opdater.sh`. Se `drift/README.md`.
- **Samme server kører apuri.dk i produktion.** Rør aldrig apuri-containere, deres netværk eller Nginx Proxy
  Managers øvrige værter. Genstart ikke serveren uden at spørge: disken er krypteret og skal låses op af
  brugeren (SSH til port 2222 som root, fra telefonens nøgle).
- Grafikkort: GTX 1070, 8 GB. Docker kan bruge det (`--gpus all`).

## Opbygning

- `byer/<by>/config.json` – udsnit, skala, gitter. `stil.png` er stilbilledet, alle celler tegnes efter.
- `pipeline/` – laver byens kort: `raa.py` (rå celler fra skråfotos) → `vand.py` (vandmaske) → `tegn.py`
  (billedmodel, med kvalitetskontrol og omforsøg) → `mosaik.py` (retter celler på plads, sætter sammen) →
  `fliser.py` (zoomfliser til `web/<by>/`). `kontrol.py` viser celler, der dumper. `ret.py` er fælles.
  `veje.py` (vejnet til de simulerede biler) og `skjul.py` (maske over det, husene dækker) henter fra
  OpenStreetMap og skal køres igen, hvis kortets udsnit ændres. Det samme gælder `steder.py` (seværdigheder
  med Wikipedia-tekst). `danmark.py` laver forsidens Danmarkskort og køres, når der kommer en ny by. `vinduer.py` og `sne.py` finder
  vinduer og tage i det tegnede kort (kræver OpenCV; kan køres i imaget `levendekort-lokal`) og køres efter
  `fliser.py` og `skjul.py`.
- `web/` – hjemmesiden uden byggetrin. `kort.js` (OpenSeadragon), `live.js` (alt der bevæger sig),
  `trafik.js` (simuleret biltrafik).
- `live/` – live-tjenesten: køreplan (GTFS), fly (adsb.lol), skibe (aisstream.io), vejr (Open-Meteo).
- `lokal/` – prøve: tegn celler med SDXL + ControlNet på serverens grafikkort. Aldrig kørt endnu.
- `out/` er ikke i git. De tegnede celler ligger på grenen `data-aalborg` (se dens README for at hente dem).

## Nøgler

- `DATAFORSYNINGEN_TOKEN` (skråfotos) og `OPENAI_API_KEY` (billedmodel) skal sættes i miljøet for at køre
  `raa.py` og `tegn.py`. De ligger ikke på serveren endnu; bed brugeren lægge dem ind, aldrig i chat eller git.
- `AISSTREAM_NOEGLE` ligger i `drift/.env` på serveren (ikke i git).
- `tegn.py` koster ca. 1,50 kr. pr. celle (gpt-image-2, høj kvalitet). Spørg, før der tegnes mere end et par
  celler. Der er brugt ca. 240 kr. indtil nu.

## Det er vigtigt at vide

- Kortet er en skrå parallelprojektion set mod nord (45°). `kort.json` har omregningen fra længde/bredde til
  kortpixels; live-tjenesten og siden bruger den. Ændres kortets størrelse eller beskæring, skal `fliser.py`
  køres, så `kort.json` og fliserne følges ad.
- Billedmodellen skubber indholdet 10–100 px og digter smådetaljer. Derfor retter `mosaik.py` hver celle på
  plads efter sit rå foto, og `tegn.py` dumper celler, der afviger for meget. Vandet tegnes aldrig af
  modellen; det lægges på efter fotoets vandkant.
- Bilerne er simulerede og skal altid være mærket som det på siden. Der findes ingen åbne data om rigtige biler.
- Busser og tog vises efter køreplanen, ikke efter faktisk position. Det skal stå på siden, til der er
  rigtige positioner (Rejseplanens retningslinjer: data må ikke kunne misforstås; API'et kun ikke-kommercielt).
- Zoomfliser ligger under en adresse med kortets fingeraftryk, så browsere ikke blander gamle og nye kort.

## Status og åbne punkter

Se `STATUS.md`.

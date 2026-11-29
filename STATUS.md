# Status (30. november 2026)

Overdragelse fra en sky-session til en session på serveren. Opdatér filen, når noget ændrer sig.

## I drift

- Aalborg midtby tegnet i 0,1 m pr. pixel (80 celler, 8.832 × 7.040 px efter beskæring).
- Busser og tog som 3D-kasser efter køreplanen, klik på bus (rute, køreplan, "Følg"), klik på stoppested
  (kommende afgange), fly, skibe, nat med lygter, vejr.
- Seneste version, der er bekræftet lagt op af brugeren, er fra før rettelserne efter gennemgangen. Kør
  `bash drift/opdater.sh` og tjek siden.

## Ikke afprøvet

- **Efter genstarten 29/11 svarede levendekort.dk ikke udefra.** Tjek først `docker ps` og siden i en browser.
- Vejrdata fra Open-Meteo er kun testet med prøvedata. Se `docker logs levendekort-live | grep vejr`.
- Skibslaget: nøglen er læst, men der er aldrig set et skib på kortet. Se `docker logs levendekort-live | grep skibe`.
- Tegning af fly er aldrig set i brug (ingen fly over midtbyen under test).

## I gang: prøve med lokal billedmodel

`lokal/` tegner fire celler ved Aalborghus Slot med SDXL + ControlNet (canny) i to indstillinger. Imaget
`levendekort-lokal` er bygget på serveren, men aldrig kørt:

```bash
mkdir -p /opt/levendekort/out/lokal
docker run --rm --gpus all -v levendekort-modeller:/modeller -v /opt/levendekort/out/lokal:/ud levendekort-lokal
```

Første kørsel henter ca. 10 GB modeller. Scriptet er skrevet uden adgang til et grafikkort, så regn med fejl:
modelnavne, hukommelse (8 GB) og versioner er det mest sandsynlige. Det, prøven skal vise:

1. Bliver huse og gader stående præcist i forhold til fotoet?
2. Forsvinder de opdigtede smådetaljer (træer, hække, skure)?
3. Hvor lang tid tager en celle, og er stilen god nok? Sammenlign med `byer/aalborg/stil.png`.

Er svaret ja, bør Nørresundby og lufthavnen tegnes lokalt i stedet for med OpenAI.

## Kendte fejl i kortet

Fundet ved en gennemgang af hele kortet mod de rå fotos:

- Opdigtede smådetaljer spredt over kortet: træer i gader uden træer, hække, små skure; caféborde på pladsen
  nord for Budolfi er blevet til plantekasser. Kan ikke fjernes med efterbehandling.
- Enkelte bølgede gader og tagkanter i den sydlige del og ved den store karré mod øst. Ikke set efter siden
  registreringen blev gjort roligere.
- Kort udtværet stribe ved sydkanten i det sydøstlige hjørne.
- Celle 6,1 dumper kontrollen knebent (flytning 73 px).
- Facader "ligger ned" på skæve bygninger (fx slottet). Det er projektionen, ikke en fejl.
- Køretøjer kan ligge op til en buslængde forkert i den højtliggende sydlige del (ingen terrænhøjder).

## Aftalt rækkefølge for nye ting

1. Rigtige buspositioner: brugeren har søgt (eller skal søge) Rejseplanen Labs om API 2.0 og SIRI-ET.
   Når nøglen er der, skiftes fra køreplan til faktiske positioner i `live/`.
2. ~~Følg bussen~~ (færdig)
3. ~~Tid på døgnet og vejr~~ (færdig)
4. Større kort: Nørresundby med broerne (ca. 250 celler) og lufthavnen (ca. 350 celler). Venter på
   brugerens valg og på udfaldet af den lokale prøve.
5. Klik på bygninger (BBR).
6. Søgning og delbare links.
7. Ledige p-pladser og bycykler, hvis der findes åbne data (ikke undersøgt).

Andet, der er talt om: simuleret biltrafik på vejnettet (skal mærkes tydeligt som simuleret), flere byer
under `levendekort.dk/<by>`.

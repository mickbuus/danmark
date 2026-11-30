# Status (30. november 2026)

Overdragelse fra en sky-session til en session på serveren. Opdatér filen, når noget ændrer sig.

## I drift

- Aalborg midtby tegnet i 0,1 m pr. pixel (80 celler, 8.832 × 7.040 px efter beskæring).
- Busser og tog efter køreplanen, klik på bus (rute, køreplan, "Følg"), klik på stoppested (kommende afgange),
  fly, skibe, nat med lygter, vejr.
- Busser har ruder med stolper, døre i højre side, hjul, frontrude med linjeskilt og klimaanlæg på taget. Tog
  er tre vogne, der følger sporet gennem sving (30/11).
- **Simuleret biltrafik** (30/11): opdigtede biler på det rigtige vejnet fra OpenStreetMap (`web/trafik.js`,
  vejnet fra `pipeline/veje.py`). Antallet følger tid på døgnet: ca. 420-500 i myldretiden på hverdage, ca. 90
  sent om aftenen. Bilerne holder i højre side, overholder ensretning, holder afstand, sænker farten i sving,
  viger for større veje og venter i kryds. Siden siger tydeligt, at de er simulerede (knappen "N simulerede
  biler", mærkat ved klik, kildelinjen), og de kan slås fra.
- Køretøjer bag høje huse skjules (`pipeline/skjul.py` laver `skjul.png` ud fra husenes grundrids og højder i
  OSM). Før blev busser tegnet oven på tagene, hvor en gade ligger skjult bag en husrække.
- Rettet 30/11: AIS-fart 102,3 knob (betyder "ukendt") fik skibe til at sejle hurtigt mod nord.

## Ikke afprøvet

- Den simulerede trafik er kun afprøvet i Chromium på en pc. Ydelsen på ældre telefoner er ikke målt (500 biler
  i myldretiden). Vejnettet passer med gaderne, men ligger enkelte steder et par meter ved siden af (fx
  Boulevarden). Husenes højde er gættet ud fra bygningstypen for ca. 60 % af husene.

- **Efter genstarten 29/11 svarede levendekort.dk ikke udefra.** Tjek først `docker ps` og siden i en browser.
- Vejrdata fra Open-Meteo er kun testet med prøvedata. Se `docker logs levendekort-live | grep vejr`.
- Skibslaget: nøglen er læst, men der er aldrig set et skib på kortet. Se `docker logs levendekort-live | grep skibe`.
- Tegning af fly er aldrig set i brug (ingen fly over midtbyen under test).

## Prøve med lokal billedmodel (kørt 30/11)

`lokal/` tegnede de fire celler ved Aalborghus Slot med SDXL + ControlNet (canny) i to indstillinger på GTX 1070.
Den fulde ControlNet gav "CUDA out of memory"; den lille (`controlnet-canny-sdxl-1.0-small`) virker med 5,9 GB.
Billeder: `out/lokal/sammenlign_*.jpg` (foto | forsigtig | fri).

1. **Placering: ja.** Huse og gader står præcist som på fotoet, uden forskydning.
2. **Opdigtede detaljer:** "forsigtig" finder ikke på noget; "fri" digter (garage, gårdhave, grønne skær).
   Men "forsigtig" beholder også fotoets egne biler og parkeringspladser.
3. **Stil: nej, ikke endnu.** Begge ligner et udvasket, gråblåt foto med udtværede flader, langt fra `stil.png`.
   **Tid:** 226 s (forsigtig) og 326 s (fri) pr. celle; 600 celler ≈ 38 timer.

**Stilforsøg 30/11** (IP-Adapter, `lokal/tegn_lokalt.py`):
- InstantStyle (stilbilledet kun i stilblokken) og 50-70 % ommaling: næsten ingen effekt.
- Stilbilledet i alle lag og 85-90 % ommaling: varme farver, ingen dis, husene står stadig præcist. Med
  `stil.png` (en park) låner modellen grønne tage og anlæg. Med en tegnet bycelle som reference (3_4, hentet
  fra `data-aalborg`) er det bedst indtil nu, men stadig en blank 3D-gengivelse frem for den malede stil:
  digtede grønne tagterrasser, fotoets biler bliver stående, en mørk klods i parken ved slottet.
- 7-8 min. pr. celle (ca. 75 timer for 600 celler).
- Billeder: `out/lokal/sammenlign_ref34_*.jpg` (foto | 85 %/0,6 | 90 %/0,8 | reference).

Næste skridt, billigst først: ret prompten (ingen grønne tage, ingen biler) og filtrér svage kanter fra skygger
og løv; derefter evt. en LoRA trænet på de 80 færdige celler (svært på 8 GB), eller lokal tegning efterfulgt
af en pudsning med OpenAI-modellen.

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

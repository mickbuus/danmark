# Status (30. november 2026)

Overdragelse fra en sky-session til en session på serveren. Opdatér filen, når noget ændrer sig.

## I drift

- **Aalborg og Nørresundby som ét kort** (2/12): levendekort.dk/aalborg, 16.000 x 17.792 px (`byer/aalborg-samlet`,
  PR #2, fliser fra grenen `data-aalborg-samlet`). Midtbyen er de 80 OpenAI-celler, lagt ind ved (6273, 10498);
  Nørresundby (252 celler) og 68 nye celler syd for fjorden er tegnet lokalt; skellet over land er blødt ud over
  150 px, vandet er lagt ud én gang over det hele. Vejnet (69,8 km), husmaske (4.325 huse) og 31 seværdigheder er
  lavet her. /noerresundby sender videre til /aalborg (samme pixelkoordinater). Kendte rester: svag slørring ved
  enkelte huse langs skellet, takkede kanter mellem bådene i havnebassinet, grønne tage bliver sandfarvede.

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
- **Seværdigheder** (30/11): 16 steder fra OpenStreetMap (kirker, museer, slottet, rådhuset m.m.) med skilt på
  tag eller tårn; klik viser Wikipedias indledning og et billede med fotograf og licens (`pipeline/steder.py`).
- **Søgning, delbare links og stempelkort** (30/11, `web/udforsk.js`): søg seværdigheder, stoppesteder og gader;
  adressen følger visningen (`#x=..&y=..&z=..` eller `#sted=budolfi-kirke`) og kan deles. Stempel, når man står
  inden for 60 m af en seværdighed (GPS én gang, gemmes kun i browseren). Første skridt mod spillet.
- Lys i vinduerne og sne på tagene blev prøvet 30/11 og fjernet 1/12: vinduerne kunne ikke findes præcist nok i
  tegningen, og sne lagt på som en flad maske så kunstig ud (især om aftenen). Idé til sne: tegn en vinterudgave
  af kortet med den lokale model og skift fliser, når der ligger sne. `snedybde` er stadig med i live-data.
- **Hvem kigger hvor** (1/12): andre besøgende vises som en lille farvet prik dér, hvor de kigger på kortet
  (cirklen om deres visning blev fjernet efter ønske); skiltet viser "N andre kigger med", og et tryk hopper derhen. Siden sender visningens midtpunkt og zoom
  med hvert kald til `/live/<by>?kig=id,x,y,z` under et tilfældigt id pr. fane. Ingen IP, ingen GPS; serveren
  holder det kun i hukommelsen i 30 s (højst 400 pr. by). `?uden=kiggere` slår det fra.
- **Webapp** (30/11): manifest, ikoner og service worker (`web/sw.js`), fliserne gemmes på enheden. Køretøjerne
  tegnes med WebGL (`web/gl.js`); kortet med OpenSeadragons canvas-tegner, fordi dens WebGL-tegner hakkede på
  telefoner (60 mod 6-8 fps målt af brugeren). Afprøvning: `?fps`, `?uden=biler,koeretoejer,skilte,lys,regn,live`.
- **Afgangstavle** (4/12, `web/tv/`): `levendekort.dk/tv/?by=aalborg&stop=<id>[,<id>]` viser de næste afgange på
  fuld skærm til en skærm eller en gammel iPad (skrevet uden nyere sprogtræk), med ur, QR-kode til stoppestedet på
  kortet og teksten "efter køreplanen". Uden `stop` vælger man stoppested; stop med samme navn slås sammen
  (`/live/<by>/stop/<id>,<id>?antal=30`). Stoppanelet på kortet har linket "Vis som afgangstavle", og
  `#stop=<id>` åbner kortet ved stoppestedet. QR: qrcode-generator 1.4.4 (MIT) i `web/lib/qrcode.js`.
- Forsiden er et Danmarkskort, hvor tegnede byer lyser op med deres præcise omfang (`pipeline/danmark.py`).
- Rettet 30/11: AIS-fart 102,3 knob (betyder "ukendt") fik skibe til at sejle hurtigt mod nord.

## Ikke afprøvet

- **Køretøjer, vejnet, husmaske og skilte på terrænet** (2/12, i drift; terræn -1,8 til 50,6 m fra DHM): kortet viser bakker
  løftet ca. 6,6 px pr. meter over z0 (Nørresundby NØ ligger 40-46 m: ca. 260 px). Uden gitter lander biler i
  parken, på den anden side af vejen og bag en husmaske, der ligger for langt nede. `live/kort.py` løfter nu
  punkter med `web/<by>/terraen.bin` (fra `drift/terraen_web.py`, som `udgiv.sh` kører, når pc'en sender
  terraen.png og terraen.json med); veje.py, skjul.py og steder.py skal køres igen bagefter.

- **Fliser uden for git** (2/12): `drift/udgiv.sh` lægger et kort fra indbakken i `/opt/levendekort-data/fliser/`,
  som vises under `/kort/fliser/`. Aalborg-kortet kører nu sådan (udgave 5a39cfef1e, lavet af den nye blokvise
  `fliser.py`); de gamle fliser i git er fjernet.

- **Præcis omregning via UTM** (2/12): `kort.json` har nu feltet `utm` (E0, N0, x0, y0, z0), som er den præcise
  sammenhæng mellem UTM32 og kortpixels. Live-tjenesten (`live/kort.py`, `live/utm.py`), stempelkortet
  (`web/udforsk.js`) og `veje.py`, `skjul.py` og `steder.py` bruger den; den lineære `px` er kun reserve.
  Nødvendig for det store Aalborg-kort (ca. 10 x 11 km). Mangler: terrænhøjder (Aalborg SV og Hasseris ligger
  30-50 m højere end z0) og blokvis `mosaik.py`/`fliser.py`.
- **Biler kun omkring udsnittet** (2/12): `trafik.js` simulerer kun vejene i det synlige udsnit plus en margen
  (30 % af skærmen, mindst 120 m), slået op i et gitter. Antallet følger vejlængden i området, højst 700. Biler
  kører ud ved områdets kant, nye kommer ind dér, og et nyt område efter et langt hop fyldes med det samme.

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

**Hurtig runde 30/11** (ny prompt uden grønne tage og biler, kanter i beplantning fjernet): de grønne tage, bilerne
og klodsen i parken forsvandt, men hvor de var, kom grå udtværede pletter, og parker blev til slørede klatter.
Billedet blev gråere. Lav guidance (4) ændrer næsten intet. Konklusion: på GTX 1070 med den lille ControlNet og
uden stilmodel er loftet nået. At fjerne kanter i det grønne er nu valgfrit (`FJERN_GROENT=1`).

## Næste: lokal tegning på brugerens pc (RTX 4080 Super, 16 GB)

Aftalt 30/11: der skal flere byer, så det er værd at gøre lokal tegning god nok. Pc'en (Windows) har et
RTX 4080 Super med 16 GB, ca. 6-10 gange hurtigere end serverens kort. Plan:

1. Brugeren starter en Claude Code-session på pc'en i en klon af repoet (Docker Desktop med WSL2 og en nyere
   NVIDIA-driver; `docker run --gpus all` som på serveren). Hent de tegnede celler fra `data-aalborg`.
2. Kør prøven med den fulde ControlNet (`KONTROLNET=diffusers/controlnet-canny-sdxl-1.0`) og bycelle 3_4 som
   reference, uden CPU-offload (skal slås fra i scriptet), for at se, hvor meget det alene giver.
3. Træn en SDXL-LoRA på de 80 tegnede celler (fx kohya sd-scripts, kun UNet, 1024 px, bf16, ca. 1-2 timer).
   Brug den med ControlNet canny. Det er det eneste, der realistisk kan ramme den malede stil.
4. Sammenlign med OpenAI-cellerne på de fire prøveceller. Er det godt nok: tegn Nørresundby og lufthavnen
   lokalt (forventet under et minut pr. celle) gennem den samme `mosaik.py` og `fliser.py`.

Strøm: ca. 300 W under last; kortet kan sættes til ca. 75 % effekt for mindre varme og støj.

**Kørt 1/12 på pc'en** (trin 1-3):
- Fuld ControlNet uden CPU-offload (slås nu selv fra ved 12 GB eller mere, `OFFLOAD=1/0` tvinger): **9 s pr. celle**
  (13,6 GB med IP-Adapter, 9,7 GB uden). Med IP-Adapter og 3_4 som reference: varmere, men træer er klatter, og
  græs bliver til grå flader.
- LoRA trænet med kohya sd-scripts v0.9.1 (`lokal/lora/`, kun UNet, rang 32, 1.600 skridt, 28 min. på 4080 Super;
  triggerord `lvkstil`). Filer i `out/lora/` (ikke i git). Afprøvning: `bash lokal/proev_lora.sh out/lora/kortstil.safetensors`.
- **Resultat:** LoRA'en (uden IP-Adapter) gør en stor forskel: runde, tegnede træer, grønne plæner, rene flader,
  ingen opdigtede klodser, og husene står stadig præcist. Mangler mod OpenAI: blødere og mindre mættet, stier og
  pladser bliver mørkegrå asfalt, fotoets parkerede biler bliver stående. Epoke 4 og 10 er næsten ens.
- Justeret 1/12: LoRA-vægt 1,3 er bedst (1,6 laver sand af græs). Ved 95-100 % ommaling mister modellen fotoets
  farver (græsplæner bliver til sand). Løsning: `UDGLAT=6,18` glatter fotoet (mean shift), før det males om, så
  flader beholder farven, og der males 90 % om med kantlås 0,85. **Bedste indstilling indtil nu:**
  `LORA_VAEGT=1.3 UDGLAT=6,18 INDSTILLINGER='[["p90",0.90,0.85,0]]' bash lokal/proev_lora.sh out/lora/kortstil.safetensors`
  Grønne plæner, skarpe tegnede træer og tage, slottet præcist. Kraftigere udglatning (12,28) fjerner træer;
  `MIN_KANT=150` (færre kanter) får modellen til at digte et hus i parken.
- Tilbage: fotoets biler bliver til hvide klatter på p-pladser, store træer i parker bliver nogle steder til
  plæne, træer på pladser bliver hvide buske. Mindre mættet og detaljeret end OpenAI.
- Oversigt: `out/lokal/oversigt.jpg` (foto | før LoRA | første LoRA-forsøg | bedste | OpenAI). OpenAI-udsnittet er
  fundet ved at lægge fotoet på kortet og passer kun omtrent.
- **Biler fjernet** (1/12, `lokal/biler.py`, `FJERN_BILER=1`, nu standard i `proev_lora.sh`): YOLO11x finder
  7-21 køretøjer pr. celle, og de males ud med OpenCV-inpainting, før cellen tegnes. P-pladserne er nu tomme, men
  deres striber forsvinder også.
- **LoRA 2 med en beskrivelse pr. celle** (`lokal/beskriv.py`: BLIP-sætning plus ord ud fra farverne; Florence-2
  blev fravalgt, fordi den kræver at køre fremmed kode fra Hugging Face). Filer i `out/lora2/`. Resultatet er næsten
  det samme som LoRA 1, med eller uden beskrivelse i prompten (`out/lokal/oversigt2.jpg`). Ved 90 % ommaling er
  det fotoet og kanterne, der bestemmer billedet; LoRA'ens træning er ikke længere flaskehalsen.
- Tilbage mod OpenAI: fladere og mindre detaljeret (ingen p-pladsstriber, få detaljer på flade tage), træer på
  pladser bliver hvide buske. Idéer: en ekstra forfinende omgang (fx 2x opskalering og 30 % ommaling med LoRA'en),
  højere LoRA-rang, eller at lade modellen tegne mere frit (95-100 %) med farvestyring fra fotoet (fx en
  ControlNet for farver/segmentering ved siden af canny). Prøv også på celler uden for prøveudsnittet.

**Loop 1/12 aften (arbejdslog, grenen `lokal-lora`):**
- Forfinende omgang (`FORFIN=1.5,0.3` og `2,0.35`: opskalér, mal 30-35 % om, skalér ned): tegningen blev *blødere*,
  ikke skarpere. Fravalgt (forsøg 1 uden forbedring). Udsnit: `out/lokal/fin_udsnit.jpg`.
- Celler uden for prøveudsnittet (`out/lokal/udenfor/oversigt_udenfor.jpg`): 3 i Nørresundby (`byer/noerresundby`,
  18 x 14 celler, 1,7 x 1,9 km, bro og by) og 3 i Aalborg (havn, tæt by). Opsætningen holder: huse på plads, rene
  flader, biler væk. Fejl: et grønt tag (Aalborg 6_3) bliver terrakotta. Cellen "10,11" ramte vand, ikke broen.
- Pipeline: `raa.py --kun` tager nu flere celler; `fliser.py --maal` lægger fliser uden for `web/`; `faelles.py`
  tillader op til 3 px fejl i den lineære omregning (Nørresundby rammer 1,9 px = 20 cm) med en advarsel.
- **Farve-ControlNet** (`FARVE_CN=xinsir/controlnet-tile-sdxl-1.0`, vægt 0,5, sløret foto) ved siden af canny, og
  100 % ommaling: tydeligt bedre. Fyldige, skarpe træer; træer på pladser er grønne (før hvide); rækkehuse i tæt by
  beholder røde tage. Ca. 12 s pr. celle, 12,3 GB. Grønne tage bliver stadig sandfarvede.
  Oversigter: `out/lokal/sammenlign_farve0.5_*.jpg`, `out/lokal/udenfor/oversigt_farve.jpg`.
  Stadig tydeligt fra OpenAI (færre detaljer), så Aalborg midtby tegnes ikke om.
- **Nørresundby tegnes** med den opsætning: `lokal/tegn_by.sh noerresundby` (tegner `out/<by>/raa` til
  `out/<by>/tegnet`, kan genoptages). Rå celler hentet (252, 47 skråfotos); vandmasken fanger fjorden og begge broer.

**Nørresundby version 1 (2/12): færdig som prøvekort i `out/noerresundby/v1/`** (ikke på siden, intet i `web/`).
- 252 celler tegnet lokalt (1/12 23.23 - 2/12 07.22), `vand.py`, `mosaik.py` og `fliser.py --maal out/noerresundby/v1`
  kørt (07.33-07.35, før Windows Update genstartede pc'en 07.37). 16.000 x 12.416 px, 1.094 fliser.
- Se kortet: `out/noerresundby/v1/oversigt_kort.jpg` (hele kortet, 4.000 px), `oversigt_foto_og_kort.jpg` (fotos ved
  siden af), og i en browser via en lokal webserver i `out/noerresundby/v1` (`index.html`, OpenSeadragon), fx
  i PowerShell fra repoets rod `docker run --rm -p 8080:80 -v "${PWD}\out\noerresundby\v1:/usr/share/nginx/html:ro"
  nginx:1.27-alpine` og så http://localhost:8080 (afprøvet: side, kort.json, .dzi og fliser svarer).
- Fejl i kortet: søen længst mod vest er ikke fundet som vand (grå); husenes skygger på vandet ved Aalborg-kajen mod
  vest står som mørke trapper; grønne tage bliver sandfarvede; detaljer og skarphed under OpenAI-niveau.
- **Hastighed: tegningen tog 8 timer, men kun ca. 53 min. var arbejde.** Mellem celle 8_12 (00.10.51) og 8_13
  (07.17.41) stod alt stille i 7 t 6 min. Windows' hændelseslog: "Systemet går i slumretilstand. Slumreårsag: System
  Idle" kl. 00.10.58, vågnet 07.17.31. Windows regner ikke arbejde på grafikkortet som aktivitet. Alle andre celler
  tog 11-25 s (median 13 s mellem to færdige celler). Grafikkortet er ikke flaskehalsen: `nvidia-smi` under en
  kørsel viser højst 14,3 GB af 16 GB (ca. 13,6 GB under last, 234 W), så intet spilder over i almindelig RAM.
  Rettet: `lokal/tegn_by.sh` starter `lokal/vaagen.ps1`, som beder Windows holde sig vågen (SetThreadExecutionState),
  så længe tegningen kører (afprøvet: Windows accepterer det, og vagten stopper selv bagefter; ikke afprøvet en hel nat).
  Windows Update kan stadig genstarte pc'en; sæt evt. aktive timer i Windows Update, før en lang kørsel.

**Nørresundby version 2 (2/12 aften): ny vandmaske, klar til drift fra grenen `data-noerresundby`.**
- Brugeren så v1 og bad om tre rettelser: den yderste grå stribe fjord mod vest og bugten mod nordvest var ikke
  vand; husenes skygger på vandet ved Aalborg-kajen (mørke trapper) og havnebassinet i Nørresundby (mørk firkant)
  var ikke vand; mørke klatter ved kysten mod nordvest.
- Årsag: `vand.py` fandt kun vand ud fra fotoets farve og ro. Den yderste stribe er fra et lysere foto, skyggerne
  er for mørke, og klatterne hang ikke sammen med den store vandflade.
- Rettet i `pipeline/vand.py`: OpenStreetMaps kystlinje deler kortet i områder, og et område er vand, hvis fotoet
  siger vand i mindst 30 % af det; søer/bassiner kommer med som polygoner. Fra fotoet trækkes kun det fra, der er
  tydeligt lysere end vandet omkring (målt kun hvor fotoet selv viser vand) eller uroligt: broer, både, moler.
  Vandfladen (kote 0) er rykket Z0/tan(45°) = 3 m mod syd (ca. 20 px), fordi kortet viser jorden i kote 3.
  OSM-data gemmes i `out/<by>/osm-vand.json`; `--uden-osm` giver den gamle maske, `--hent` henter igen.
  Overpass (overpass-api.de) var overbelastet ("502, request queue is full") og svarede først efter et par forsøg;
  de to andre servere svarede slet ikke.
- Ingen celler er tegnet om: alle tre fejl lå i vandmasken, og mosaikken lægger den faste vandflade over det,
  masken dækker. Kontrolleret v1 mod v2 på de berørte steder. `mosaik.py` og `fliser.py --maal out/noerresundby/v2`
  kørt; 1.094 fliser. Oversigt: `out/noerresundby/v2/oversigt_foto_v1_v2.jpg` og `oversigt_kort.jpg`.
- Tilbage: kanterne mellem bådene i havnebassinet er lidt takkede (bådene holdes uden for vandet); lidt mudderbred i
  bugten mod nordvest er gråbrun (lys mudder på fotoet); to små damme mod øst er vand (de findes i OSM og fotoet).
  Aalborg midtby er ikke kørt med den nye `vand.py` (dens `vand.png` er fra data-aalborg og uændret).
- Grenen `data-noerresundby` (uden fælles historie, som `data-aalborg`): `web/noerresundby/` med fliserne,
  `kort.json`, `forside.jpg` og `kilder-skraafoto.json` samt en README. På serveren:
  `git fetch origin data-noerresundby && git archive origin/data-noerresundby web | tar -x -C .` i `/opt/levendekort`.
  Afprøvet på pc'en: arkivet indeholder alle 1.094 fliser, identiske med `out/noerresundby/v2`. Bemærk: det er kun
  kortet. Byens side (`web/noerresundby/index.html`, `veje.json`, `skjul.png`, `steder.json` m.m.) og forsidens
  Danmarkskort mangler stadig, så byen vises ikke på levendekort.dk, før de er lavet.

- Forbedringsforsøg på 8 faste celler (`lokal/sammenlign_saet.sh <navn>`, celler i `out/lokal/saet/ind`, version 1
  som grundlinje): forsøg A (DPM++ 2M Karras, 40 skridt, kantlås 1,0, farvelås 0,4, guidance 7, prompt med
  tagdetaljer og p-pladsstriber) gav næsten ingen forskel og fik modellen til at digte solceller: ikke bedre.
  Forsøg B (LoRA 1,6, farvelås 0,6) nåede ikke at køre (docker-kaldet fejlede før genstarten, årsag ikke fundet).
  Ikke prøvet endnu: LoRA rang 64 med flere skridt, andre vægte for de to ControlNet, Aalborg midtby lokalt.

**Samlet Aalborg-kort (2/12 aften, gren `aalborg-samlet`, data på `data-aalborg-samlet`): Aalborg og Nørresundby
som ét kort under navnet `aalborg`. Ikke i drift.**
- `byer/aalborg-samlet/config.json`: Nørresundbys gitter (18 kolonner) forlænget til 20 rækker; centrum flyttet
  2.688 px mod syd, så Nørresundbys 252 celler k_r bruges uændret (kontrolleret: gitteret passer på 0,0003 px).
  16.000 x 17.792 px efter beskæring (254 px længere mod syd end Aalborgs sydkant, fordi gitteret vokser i hele
  rækker). Nøglen `"web": "aalborg"` giver navnet i `kort.json`.
- Aalborg-kortet ligger ved (6273, 10498) i det samlede korts beskårne pixels, regnet ud fra de to configs (præcist
  6272,89 / 10497,97; samme projektion og målestok, ingen skalering). Kontrolleret med `utm` i begge `kort.json`.
  Brugerens målte 0,03 % i målestok skyldtes den lineære tilnærmelse.
- Aalborg-delen er OpenAI-cellerne fra `data-aalborg`, samlet med `mosaik.py --by aalborg` (rå celler hentet igen);
  resultatet afviger 3,6/255 i gennemsnit fra kortet i drift (WebP-komprimering). Dets `kort-uden-vand.png` lægges
  ind af `mosaik.py` (nøglen `samlet` i opsætningen), blødt ud over 150 px inde på Aalborg-kortet; derefter lægges
  vandet ud én gang over det hele, så mønsteret er ét. `mosaik.py` lægger nu vand i bånd af 1.024 rækker (før:
  hele kortet på én gang; døde af hukommelsesmangel ved 16.256 x 18.048 px).
- 68 nye celler tegnet lokalt (rækkerne 14-19 vest og øst for Aalborg og række 19 under det; listen i
  `out/aalborg-samlet/lokale-celler.txt`), 20 min. `vand.py` med OSM-kystlinjen på hele kortet (18,3 % vand).
- Skel: i vandet ses de ikke; over land (vest-, øst- og sydkanten og nordvesthjørnet ved havnefronten) fortsætter
  gaderne over skellet; enkelte steder ses en svag slørring, hvor de to tegninger af samme hus ikke er ens.
  Oversigt: `out/aalborg-samlet/oversigt_skel.jpg` (rød ramme = OpenAI-kortets kant, orange = udblødning over land,
  blå = nye lokale celler), udsnit i fuld opløsning: `oversigt_skel_udsnit.jpg` og `oversigt_skel_udsnit2.jpg`.
- `kort.json` har `utm` (fra `main`). Den lineære reserve `px` rammer op til 2,7 px skævt på dette kort.
- **Før drift:** `veje.json`, `skjul.png`, `tage.png`, `steder.json`, `vinduer.json` og `sne.png` i `web/aalborg/` er
  i det gamle korts pixels og skal laves igen (se README på `data-aalborg-samlet`); `web/noerresundby/` bliver
  overflødig; forsidens Danmarkskort skal laves om.
- Overpass var igen overbelastet (502/504); OSM-data blev hentet med curl og gemt i `out/aalborg-samlet/osm-vand.json`.

## Hele Aalborg: pipelinen gjort klar (2/12 nat, gren `aalborg-stor`). Tegningen er IKKE startet.

**Trin 1, terrænhøjder** (`pipeline/terraen.py`, `raa.py`):
- `terraen.py` laver et gitter med terrænets højde (DVR90) for hvert (E, N) i kortets flade pixels, hvert 16. px,
  med 640 px margen: `out/<by>/terraen.png` (uint16, z = værdi * 0,01 - 10 m) og `terraen.json`. `raa.py` finder for
  hver kortpixel det terrænpunkt, den viser (y = y_flad - (z - z0) * cos(45°) / 0,1075; løses ved iteration, 0,002 px
  præcist), og projicerer det ind i fotoet. Uden `"terraen"` i config.json er alt som før (afprøvet: bit for bit som
  `raa.py` fra `main`). `fliser.py` kopierer `terraen.png` med og beskriver gitteret i `kort.json` under `terraen`,
  så siden og live-tjenesten kan flytte køretøjer op (ikke gjort endnu: `web/` og `live/` er ikke rørt).
- Kilder (`"terraen": {"kilde": ...}`): `dhm-mappe` (DHM/Terræn som GeoTIFF i en mappe, den rigtige),
  `dhm` (Dataforsyningens WCS, ikke afprøvet), `copernicus` (30 m overflademodel, KUN til at afprøve koden).
- Dataforsyningens nøgle giver 403 fra alle WMS/WCS-tjenester (også skærmkort og `dhm_temp` = Quick DHM, som kun er
  et billede); den virker kun til skråfoto-REST. DHM hentes i stedet fra **Datafordeleren** (`pipeline/dhm_hent.py`,
  nøgle i `out/noegler/datafordeler.txt`, læses ved hver kørsel): rasterfildownload, datasæt `Terraen_10x10`, nyeste
  levering (3, juni 2026), filer `DTM_10km_<N>_<E>.tif` (0,4 m, 25.000 x 25.000 px, 2,5 GB). Datafordeleren sender
  TIFF'en direkte (ikke zip, som dokumentationen siger), uden længde og uden mulighed for at genoptage, og
  hentningen kan blive afbrudt; `dhm_hent.py` tjekker størrelsen og henter forfra. En ny nøgle virkede først efter
  ca. 15 min. Aalborg-området: `DTM_10km_631_55`, `631_56`, `632_55`, `632_56`; det samlede kort bruger kun `632_55`.
- Afprøvet med DHM/Terræn (`DTM_10km_632_55`) på det samlede korts område: gitteret på 3 s og 380 MB; midtbyen og
  syd for den ligger 2-5 m over havet (Copernicus' overflademodel sagde 5-20 m: huse og træer), Nørresundbys
  nordøstlige del 40-46 m. Hvor nabocellerne kommer fra forskellige skråfotos, faldt uenigheden i overlappet fra
  12-16 px (fladt) til 2,7-2,8 px; inden for samme foto er der ingen forskel. Indholdet flytter
  0-19 px, ikke 260: den flade antagelse placerer et højt punkt rigtigt, når fotoet ser det fra præcis 45°; fejlen er
  forskellen mellem fotoets vinkel og 45°. De ca. 260 px ved 40 m er dér, hvor kortet viser Hasseris i forhold til den
  flade (E, N), og det er det, siden og live-tjenesten skal bruge terrængitteret til.

**Trin 2, mosaik og fliser i blokke** (`mosaik.py`, `fliser.py`, `vand.py`, `blokke.py`):
- Intet holder længere hele kortet i hukommelsen. `mosaik.py` lægger cellerne række for række på et lærred én celle
  højt; indlæg, vand og udskrift følger bånd for bånd. Resultatet er `out/<by>/kort-fliser/` (tabsfri PNG-fliser på
  512 px af det beskårne kort) i stedet for `kort.png` (`--kort-png`/`--uden-vand-png` findes stadig til små kort).
  Vandet regnes i vinduer med 256 rækkers margen; kajkanterne rettes ud én gang for hele kortet.
- `vand.py` bygger den rå mosaik direkte i kvart opløsning og gemmer `vand-kvart.png`; `vand.png` i fuld opløsning kun
  for små kort (bit for bit som før). Store kort bruger `vand-kvart.png` i `mosaik.py` (vandkanten flytter 1-2 px).
- `fliser.py` læser `kort-fliser/`, skriver det øverste niveau flise for flise og laver hvert niveau under af 2 x 2
  fliser fra niveauet over (tabsfrit imellem). Gamle kort med kun `kort.png` deles først op.
- Afprøvet på det samlede kort: 286 af 293 mio. pixels afviger fra det gamle `kort.png`, højst 9 gråtoner (vandkanter);
  øverste to zoomniveauer byte for byte ens, de lavere tabsfrit højst 1 gråtone forskellige. `mosaik.py` 1,4 GB og
  4,5 min. (før: død af hukommelsesmangel ved 15,5 GB), `vand.py` 2 GB, `fliser.py` 0,3 GB og 30 s.
- `faelles.kortdata`: den lineære reserveomregning `px` stopper ikke længere kortet; den rammer 64 px skævt på hele
  Aalborg, men alt bruger `utm` (kun `danmark.py`'s omrids på forsiden bruger `px`, ca. 7 m skævt).

**Trin 3, opsætning** (`byer/aalborg-stor/config.json`, `pipeline/genbrug.py`):
- Længde 9,850-10,015, bredde 57,000-57,097 (lufthavnen og Kvickly ved Nørre Uttrup mod nord, Sofiendal og Skalborg
  mod vest og syd, universitetshospitalet og Sønder Tranders mod sydøst). 106 x 81 = 8.586 celler, 94.848 x 72.448 px
  efter beskæring, 10,2 x 11,1 km. Gitteret flugter med det samlede korts: celle k_r der er (k+36)_(r+26) her
  (kontrolleret: 0,0000 px). OpenAI-midtbyen lægges ind ved (38529, 33794). Terræn: `dhm-mappe` fra `out/dhm`.
- `genbrug.py --by aalborg-stor` har kopieret de 320 tegnede celler fra det samlede kort. De rå celler laves igen med
  terræn af `raa.py` (8.586 celler, ca. 13 GB plus skråfotos), og `mosaik.py` retter de gamle tegninger ind efter dem.
  OpenAI-midtbyen er lavet ud fra flade rå celler og bruges som den er (lavtliggende, få pixels forskel).

**Trin 4, fliser til serveren med rsync** (`lokal/send_fliser.sh`, `lokal/send/Dockerfile`):
- `bash lokal/send_fliser.sh out/<by>/web <mappe i indbakken>` sender med rsync over SSH fra en lille
  Alpine-container. Nøglen `%USERPROFILE%\.ssh\levendekort_fliser` monteres skrivebeskyttet; serverens værtsnøgle
  gemmes i Docker-volumenet `levendekort-ssh` (ED25519, gemt ved første forbindelse).
- Afprøvet 2/12 med det samlede kort (efter at brugeren fjernede nøglens adgangskode): `bash lokal/send_fliser.sh
  out/aalborg-samlet/web-ny aalborg-samlet` sendte 1.521 filer (51 MB) til `indbakke/aalborg-samlet/` på 8 s; en ny
  tør kørsel med `--checksum` fandt intet at sende, så serverens kopi er identisk. Fliserne er ikke lagt i drift.
- Terrængitter til det samlede kort (2/12 kl. 23): `terraen.py --by aalborg-samlet --kilde dhm-mappe --mappe out/dhm`
  (blokken `DTM_10km_632_55`; config.json er uændret, så dets rå celler ikke laves om). -1,9 til 50,9 m, ingen huller.
  `terraen.png` og `terraen.json` er sendt med fliserne til `indbakke/aalborg-samlet/` (kontrolleret med
  `--checksum`). Gitteret er i kortets flade pixels, samme ramme som `utm` i `kort.json`. `fliser.py` kopierer nu
  også `terraen.json` med, så det følger med `aalborg-stor`.

**Natten 2.-3/12: hele Aalborg tegnes (gren `aalborg-nat`).** `lokal/nat.sh aalborg-stor 06:45` kører skjult:
rå celler og tegning i bidder på 300 celler i ringenes rækkefølge (`lokal/ringe.py`: ring 1 Nørresundby til
lufthavnen og Kvickly samt Vestbyen og Hasseris, 4.492 celler; ring 2 Vejgaard, Sofiendal, Frydendal,
Grønlandshavnen, 1.814; ring 3 Aalborg SV, Aalborg Øst, Tranders, universitetshospitalet, 1.920), indefra og ud.
Rene vandceller springes over. Hver anden time samler `lokal/saml.sh` og sender til `indbakke/aalborg-stor/`.
Logs: `out/aalborg-stor/nat.log`, `saml.log`.
- 23.04: DHM-blokkene og terrængitteret færdige; rå celler og tegning startet (`nat.sh` skulle startes igen: skjult
  startet manglede bash Git-værktøjernes sti). 12 s pr. celle, ca. 280 celler i timen.
- 00.10-00.40: de genbrugte celler fra det samlede kort fik ikke rå celler med terræn (ringene springer dem over);
  lavet separat (360 celler). Rettes i `ringe.py`/`nat.sh` til næste gang. `vand.py` løb tør for hukommelse på hele
  Aalborg; regner nu store kort i 1/8 opløsning (6 GB) og bruger en fast mindste vandflade (0,1 km²).
- 01.17, første samling sendt: 786 celler i mosaikken (466 nye), 35.300 fliser, 172 MB til `indbakke/aalborg-stor/`,
  med `terraen.png`/`terraen.json`. Alle 8.586 rå celler er klar (01.12). Vandfladen ligger også, hvor der endnu
  ikke er tegnet; en stor OSM-vandflade i Aalborg Øst kom med, før der var rå celler dér.
- 03.19, anden samling sendt: 1.410 celler i mosaikken (1.090 nye, 4 bidder), 225 MB. Den falske vandflade i Aalborg
  Øst er væk. Ca. 300 celler i timen; 21 rene vandceller sprunget over indtil nu.
- 05.26, tredje samling sendt: 1.949 celler i mosaikken (1.629 nye), 280 MB.
- **07.01 stoppet som aftalt; sidste samling sendt 07.47:** 2.556 tegnede celler i kortet (320 genbrugt fra det
  samlede kort, 2.236 nye i nat), 335 MB, 35.300 fliser med `terraen.png`/`terraen.json` i `indbakke/aalborg-stor/`.
  Oversigt: `out/aalborg-stor/oversigt-nat-2026-12-03.jpg`.

**Nået:** ring 1 er halvt tegnet (2.236 af 4.492 celler, 63 rene vandceller sprunget over): Nørresundby helt op
mod lufthavnen og Kvickly ved Nørre Uttrup samt Vestbyen og Hasseris, som ét sammenhængende stykke omkring det
samlede kort. Alle 8.586 rå celler med terræn (DHM) er klar, så de næste nætter kun skal tegne.

**Mangler:** 2.256 celler af ring 1 (lufthavnens baner mod vest, de yderste marker mod nord og øst), hele ring 2
(1.814: Vejgaard, Sofiendal, Frydendal, Grønlandshavnen) og ring 3 (1.920: Aalborg SV, Aalborg Øst, Tranders,
universitetshospitalet). Ved ca. 280 celler i timen er det ca. 21 timer, altså omkring tre nætter mere. Vandfladen
ligger også dér, hvor der endnu ikke er tegnet, så fjorden og søerne står i det sorte. En samling af hele kortet
tager 40-45 min (mosaikken er enkelttrådet).

**Genoptag:** `bash lokal/nat.sh aalborg-stor 06:45` (skjult: `Start-Process 'C:\Program Files\Git\usr\bin\bash.exe'
-WindowStyle Hidden -WorkingDirectory <repo> -ArgumentList 'lokal/nat.sh','aalborg-stor','06:45'`). Den springer
færdige rå og tegnede celler over (bid 0-7 er tegnet; hver af dem koster kun en indlæsning af modellen, ca. 1 min.)
og fortsætter med bid 8 (`out/aalborg-stor/nat/del-008.txt`). Samling og
afsendelse: `bash lokal/saml.sh aalborg-stor`. Rettet efter natten: `nat.sh` laver selv de genbrugte cellers rå
celler først (`raa-genbrug.txt` fra `ringe.py`).

**Fortsat 4/12 kl. 15.50** (gren `aalborg-nat`, `main` flettet ind): `nat.sh` startet skjult igen fra 2.556
tegnede celler; den stopper først for nye bidder kl. 06.45, medmindre den stoppes (`docker stop tegn-stor` og
processen `bash.exe` med `nat.sh`). Docker Desktop skulle startes efter genstarten
(`%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe`).
- `mosaik.py` lægger nu ikke vand, hvor landet omkring endnu ikke er tegnet: kun på tegnet land (og indlagte kort)
  og i rene vandceller, som tegningen sprang over, med en tegnet celle højst 2 celler væk. Det samlede kort er
  uændret (samme fingeraftryk 5a39cfef1e). Hver anden time samles og sendes der til `indbakke/aalborg-stor/`.
- 16.48: sendt med 2.564 tegnede celler (udgave c204e2ae8c, 35.300 fliser, vand 9,6 %). Intet vand uden for det
  tegnede. Tegningen var da nået til 2.780 celler (ring 1, bid 8).
- 18.49: sendt med 3.098 tegnede celler (udgave 8b495f3fef). Tegningen var da nået til 3.368 celler (bid 10),
  ca. 290 celler i timen.
- 23.22: sendt med `mosaik.py --fyld-raa` til `indbakke/aalborg-stor-foto/` (udgave d590da2045, 35.300 fliser,
  1,06 GB): 4.088 tegnede celler og 4.498 rå skråfotos, hvor der endnu ikke er tegnet. Oversigt i
  `out/aalborg-stor/oversigt-foto.jpg`. Mosaikken tager ca. 2 timer med alle celler (mod ~50 min ellers). At se på:
  kridtgraven ved Rørdal står lyst turkis fra fotoet med en kantet vandplet, og fjordkanten yderst mod vest er
  trappet, hvor vandet følger cellerne.
- **Stoppet 5/12 kl. 01.02** (pænt: `nat.sh` og `tegn-stor` stoppet midt i bid 15, der genoptages med samme
  kommando; færdige celler springes over): **4.850 af 8.586 celler tegnet**. Rå celler for bid 0-27 er klar.
  Den almindelige samling til `aalborg-stor` kl. 00.45 blev stoppet og ikke sendt; serveren har dér 18.49-udgaven.
- **Fra nu af** bruger samlinger af hele Aalborg `mosaik.py --by aalborg-stor --fyld-raa` og sendes til
  `indbakke/aalborg-stor-foto/` (ikke `aalborg-stor`). `lokal/saml.sh` gør endnu det gamle; ret den, før den bruges
  igen. Med alle celler tager mosaikken ca. 2 timer.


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
5. ~~Klik på bygninger (BBR)~~ (fravalgt 30/11: tørt indhold, rammer skævt på det skrå kort; evt. senere en let
   udgave med navngivne bygninger fra OpenStreetMap)
6. ~~Søgning og delbare links~~ (færdig)
7. Begivenheder, ledige p-pladser og bycykler: undersøgt 1/12, **venter på Aalborg Kommune**.
   - Bycykler: Donkey Republic har et åbent GBFS-feed for Aalborg (CC0), men det er tomt (0 stationer, 0 cykler).
   - Ledige p-pladser: ingen åbne data; kommunen henviser til appen "Papp parkering", APCOA har kun sin egen app.
   - Begivenheder: Aalborg Bibliotekernes åbne API (`/api/v1/events`) dækker kun bibliotekerne (på kortet kun
     Hovedbiblioteket). Kalenderen på aalborg.dk bruger et internt, udokumenteret API (`/api/citi/events`); brug
     det ikke uden aftale.
   - Næste skridt: bed Aalborg Kommune om kalenderen som åbent feed og om belægningen i de kommunale p-huse.

Fra smallsf.com (gennemgået 4/12, prioriteret; 1 og 2 er i gang):
1. Hele Aalborg ud med det samme: rå skråfotos, hvor der endnu ikke er tegnet (`mosaik.py --fyld-raa`), og tegningen
   lægges på efterhånden. Evt. skyer, der toner ind ved kortets kant og ved indlæsning.
2. ~~Afgangstavle / TV-tilstand med QR~~ (færdig 4/12; klik på stop og bus fandtes allerede).
3. Statuslinje (tid, vejr, "N busser · N skibe · N fly i billedet") og lagpanel med kontakter og antal.
4. Minikort med visningens firkant (vigtigt på hele Aalborg).
5. Fly- og skibspaneler med type, højde/fart, alder på data, links (FlightAware, VesselFinder); fly i størrelse
   efter type med skygge; skibe efter type med kølvand.
6. Trafiklys fra OSM (`highway=traffic_signals`) i simulationen; taxaer, varevogne og lastbiler.
7. Følg en simuleret bil til et valgt mål.
8. Gadelys om natten som glød langs vejene; gyldent lys ved solnedgang.
9. Klik på bygninger med BBR (byggeår, anvendelse, etager) via Datafordeleren, hvor vi allerede har en nøgle.
10. Planlagte byggerier fra plandata.dk (lokalplaner).
Mindre: "Sådan er det lavet"-side med før/efter-skyder, påskeæg, egne lister med steder. Fravalgt: lyd, tåge.

Idéer fra 30/11 (ikke besluttet):
- **Spil:** login og XP (stempelkort og "hvem kigger hvor" er lavet) (GPS tjekkes én gang på telefonen, gemmes ikke), opgaver og
  samlinger. Andre brugere vises dér, hvor de *kigger* på kortet, ikke dér, hvor de *er* (GDPR og tryghed).
  Butikker senere (ekstra stempler, tilbud), tydeligt mærket som reklame. Kræver et lille backend med konti.
- **Telefon:** gør siden til en installérbar webapp (PWA), og tegn kort og køretøjer med WebGL. En egentlig app,
  når spillet skal bruge GPS i baggrunden eller pushbeskeder.

Andet, der er talt om: simuleret biltrafik på vejnettet (skal mærkes tydeligt som simuleret), flere byer
under `levendekort.dk/<by>`.

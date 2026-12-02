# Data til Nørresundby-kortet (version 2)

Zoomfliserne og `kort.json` for Nørresundby med Limfjordsbroen og jernbanebroen, tegnet lokalt på en RTX 4080
Super med SDXL + stil-LoRA + to ControlNet (canny og tile) i stedet for OpenAI. Se `STATUS.md` og `lokal/` på
grenen `lokal-lora` for hvordan.

- 18 x 14 celler, 16.000 x 12.416 px efter beskæring, 0,1075 m pr. pixel, 1.094 fliser (WebP), ca. 29 MB.
- Udsnittet står i `byer/noerresundby/config.json` på `lokal-lora`.
- Version 2 har en ny vandmaske (`pipeline/vand.py` med OpenStreetMaps kystlinje): vandet dækker nu også den
  yderste stribe mod vest, bugten mod nordvest, havnebassinet og husenes skygger på vandet ved Aalborg-kajen.
- `kilder-skraafoto.json`: hvilket skråfoto hver celle er tegnet efter.

Kilder: Klimadatastyrelsen, Skråfoto (CC BY 4.0). Vandets udstrækning: © OpenStreetMaps bidragydere (ODbL).

## Læg på plads på serveren

Filerne ligger under `web/noerresundby/`, så de kan pakkes ud direkte i repoet:

```bash
cd /opt/levendekort
git fetch origin data-noerresundby
git archive origin/data-noerresundby web | tar -x -C .
```

`kort.json` peger på `fliser/<fingeraftryk>/kort.dzi`, som ved Aalborg.

**Det er kun kortet.** Siden for byen mangler stadig: `web/noerresundby/index.html` og det, `live.js`, `trafik.js`
og `udforsk.js` henter (`veje.json`, `skjul.png`, `tage.png`, `sne.png`, `vinduer.json`, `steder.json`). De laves med
`veje.py`, `skjul.py`, `steder.py`, `vinduer.py` og `sne.py` med `--by noerresundby` (de forventer `web/noerresundby/kort.json`),
og byen skal på forsidens Danmarkskort (`danmark.py`). Den lineære omregning i `kort.json` rammer op til 1,9 px
(ca. 20 cm) skævt på et kort af denne størrelse.

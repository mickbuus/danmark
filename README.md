# Data til det samlede Aalborg-kort (Aalborg + Nørresundby)

Zoomfliserne, `kort.json` og `forside.jpg` for ét kort over Aalborg og Nørresundby under navnet `aalborg`.
Opsætningen står i `byer/aalborg-samlet/config.json` på grenen `aalborg-samlet`.

- 16.000 x 17.792 px efter beskæring, 0,1075 m pr. pixel, 1.518 fliser (WebP), ca. 52 MB.
- `kort.json` har feltet `utm` (præcis omregning). Den lineære reserve i `px` rammer op til 2,7 px skævt.
- Indhold:
  - **Aalborg midtby: OpenAI-cellerne** fra `data-aalborg`, samlet med `mosaik.py --by aalborg` (som kortet i drift)
    og lagt ind ved (6273, 10498) i dette korts pixels. Langs kanten blødt ud over 150 px mod den lokale tegning.
  - **Nørresundby og fjorden:** de 252 lokalt tegnede celler fra `data-noerresundby` (samme gitter).
  - **68 nye celler** syd for fjorden, vest og øst for Aalborg-kortet og en række under det, tegnet lokalt med samme
    opsætning (SDXL + stil-LoRA + canny- og farve-ControlNet).
  - **Vandet** er lagt ud én gang over hele kortet efter én vandmaske (`vand.py` med OpenStreetMaps kystlinje), så
    mønsteret er ét og skellet ikke ses i vandet.

Kilder: Klimadatastyrelsen, Skråfoto (CC BY 4.0). Vandets udstrækning: © OpenStreetMaps bidragydere (ODbL).

## Før det lægges i drift

Dette erstatter `web/aalborg/kort.json`. **De øvrige filer i `web/aalborg/` er i det gamle korts pixels** og skal
laves igen til det nye kort, ellers står biler, busser, seværdigheder, sne og lys forkert:
`veje.json` (`veje.py`), `skjul.png` og `tage.png` (`skjul.py`), `steder.json` (`steder.py`), `vinduer.json`
(`vinduer.py`), `sne.png` (`sne.py`). Skriptene læser `web/<by>/kort.json`, så de køres med `--by aalborg`, efter
at denne grens `kort.json` er lagt på plads. Live-tjenesten læser også `kort.json` og skal genstartes. Siden
`web/noerresundby/` bliver overflødig, og forsidens Danmarkskort (`danmark.py`) skal laves om.

## Læg på plads på serveren

```bash
cd /opt/levendekort
git fetch origin data-aalborg-samlet
git archive origin/data-aalborg-samlet web | tar -x -C .
```

`kort.json` peger på `fliser/<fingeraftryk>/kort.dzi`; den gamle fliseudgave i `web/aalborg/fliser/` kan slettes
bagefter.

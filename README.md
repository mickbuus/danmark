# danmark

Et illustreret, levende miniaturekort over Aalborg (og senere flere danske byer).

## Flise-pipeline

1. `npm run render` – laver rå skråfliser ud fra Klimadatastyrelsens skråfotos til `out/<navn>/raw/`.
   Hvert foto omregnes med sin kamerageometri til et fælles gitter (45 grader, set mod nord).
2. `npm run stylize` – gentegner hver flise som illustration med OpenAI's billedmodel til `out/<navn>/styled/`.
3. `npm run stitch -- raw|styled` – sætter fliserne sammen til ét oversigtsbillede.

Udsnit og gitter styres i `pipeline/config.json`. Scripts springer fliser over, der allerede findes
(`--force` laver dem om, `--only 2,1` tager én flise).

Krav: Node 22, Python 3 med `pip install -r pipeline/requirements.txt`.
Nøgler læses fra `DATAFORSYNINGEN_TOKEN` og `OPENAI_API_KEY`, eller sættes af en proxy.

`npm run render:google` er en alternativ kilde (Googles Photorealistic 3D Tiles). Den virker ikke med en
betalingskonto i EØS og bruges ikke.

## Data

Indeholder data fra Klimadatastyrelsen, Skråfoto (CC BY 4.0).

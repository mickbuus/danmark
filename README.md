# danmark

Et illustreret, levende miniaturekort over Aalborg (og senere flere danske byer).

## Flise-pipeline

1. `npm run render` – gengiver rå isometriske fliser fra Googles Photorealistic 3D Tiles til `out/<navn>/raw/`.
2. `npm run stylize` – gentegner hver flise som illustration med OpenAI's billedmodel til `out/<navn>/styled/`.
3. `npm run stitch -- raw|styled` – sætter fliserne sammen til ét oversigtsbillede.

Udsnit, kameravinkel og gitter styres i `pipeline/config.mjs`. Scripts springer fliser over, der allerede findes (`--force` tegner om, `--only 2,1` tager én flise).

Nøgler læses fra `GOOGLE_MAPS_KEY` (Map Tiles API slået til) og `OPENAI_API_KEY`, eller sættes af en proxy.

# levendekort

Illustrerede, levende miniaturekort over danske byer. Første by er Aalborg.

## Opbygning

- `byer/<by>/config.json` – udsnit, skala og gitter for én by.
- `pipeline/` – laver byens tegnede kort. Hvert trin springer over det, der allerede er lavet.
- `out/<by>/` – resultater (ikke i git).

## Fra skråfoto til tegnet kort

En by er ét stort billede i skrå parallelprojektion set mod nord. Det tegnes i celler, der overlapper
hinanden, så kanterne kan sættes sammen uden synlige søm.

```bash
pip install -r requirements.txt
cd pipeline
python3 raa.py      # 1. rå celler ud fra Klimadatastyrelsens skråfotos
python3 vand.py     # 2. find åbent vand (tegnes ikke af modellen)
python3 tegn.py     # 3. gentegn cellerne med OpenAI's billedmodel, med nabokanter som forlæg
python3 mosaik.py   # 4. sæt cellerne sammen til out/<by>/kort.png
```

Alle trin tager `--by <navn>` (standard: aalborg), `--kun k,r` for én celle og `--forfra` for at lave om.
Trin 3 koster penge: ca. 0,21 USD pr. celle i høj kvalitet.

Nøgler læses fra `DATAFORSYNINGEN_TOKEN` og `OPENAI_API_KEY`, eller sættes af en proxy.

## Data

Indeholder data fra Klimadatastyrelsen, Skråfoto (CC BY 4.0).

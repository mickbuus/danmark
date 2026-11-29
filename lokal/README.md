# Prøve: tegn kortet på serverens eget grafikkort

En afprøvning af, om en åben billedmodel (Stable Diffusion XL) låst til fotoets kanter kan erstatte den
betalte billedmodel. Den tegner de fire celler ved Aalborghus Slot i to indstillinger.

Kræver et NVIDIA-kort med mindst 8 GB, en fungerende driver (`nvidia-smi` uden fejl) og ca. 15 GB diskplads.
Første kørsel henter ca. 10 GB modeller; de gemmes i Docker-volumenet `levendekort-modeller`.

```bash
cd /opt/levendekort && git pull --ff-only
docker build -f lokal/Dockerfile -t levendekort-lokal .
mkdir -p /opt/levendekort/out/lokal
docker run --rm --gpus all -v levendekort-modeller:/modeller -v /opt/levendekort/out/lokal:/ud levendekort-lokal
```

Resultatet ligger i `/opt/levendekort/out/lokal/`: `sammenlign_*.jpg` viser foto, forsigtig og fri side om side.

Fotos i `proeve/`: Klimadatastyrelsen, Skråfoto (CC BY 4.0).

# Træning af en SDXL-LoRA på de tegnede celler, så den lokale model lærer kortets malede stil.
# Bygges fra repoets rod: docker build -f lokal/lora/Dockerfile -t levendekort-lora .
# Bruger kohya sd-scripts (fast version) og samme modelvolumen som levendekort-lokal.
FROM pytorch/pytorch:2.5.1-cuda12.1-cudnn9-runtime
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch v0.9.1 https://github.com/kohya-ss/sd-scripts /sd-scripts
WORKDIR /sd-scripts
# torch står i grundimaget; resten efter sd-scripts' egne versioner
RUN pip install --no-cache-dir -r requirements.txt "numpy<2"
COPY lokal/lora/datasaet.toml lokal/lora/traen.sh lokal/lora/forbered.py /lora/
ENV HF_HOME=/modeller PYTHONUNBUFFERED=1
CMD ["bash", "/lora/traen.sh"]

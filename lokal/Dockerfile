# Prøve: tegn celler med en åben billedmodel (Stable Diffusion XL), låst til fotoets kanter med ControlNet.
# Kører på serverens eget grafikkort. Bygges fra repoets rod: docker build -f lokal/Dockerfile -t levendekort-lokal .
# PyTorch-versionen er valgt, fordi den stadig understøtter ældre kort som GTX 1070.
FROM pytorch/pytorch:2.5.1-cuda12.1-cudnn9-runtime
RUN pip install --no-cache-dir diffusers==0.31.0 transformers==4.46.3 accelerate==1.1.1 safetensors opencv-python-headless pillow
# peft: til at indlæse en LoRA (egen linje, så det store lag ovenfor kan genbruges)
RUN pip install --no-cache-dir peft==0.13.2
# ultralytics: finder biler i fotoet, så de kan fjernes før tegning. timm/einops: Florence-2 til beskrivelser.
RUN pip install --no-cache-dir ultralytics==8.3.40 timm==1.0.11 einops==0.8.0 && \
    pip uninstall -y opencv-python && pip install --no-cache-dir --force-reinstall --no-deps opencv-python-headless
WORKDIR /app
COPY lokal/tegn_lokalt.py lokal/biler.py ./
COPY lokal/proeve/ /ind/
COPY byer/aalborg/stil.png /stil.png
ENV HF_HOME=/modeller PYTHONUNBUFFERED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
CMD ["python", "tegn_lokalt.py"]

# Prøve: tegn celler med en åben billedmodel (Stable Diffusion XL), låst til fotoets kanter med ControlNet.
# Kører på serverens eget grafikkort. Bygges fra repoets rod: docker build -f lokal/Dockerfile -t levendekort-lokal .
# PyTorch-versionen er valgt, fordi den stadig understøtter ældre kort som GTX 1070.
FROM pytorch/pytorch:2.5.1-cuda12.1-cudnn9-runtime
RUN pip install --no-cache-dir diffusers==0.31.0 transformers==4.46.3 accelerate==1.1.1 safetensors opencv-python-headless pillow
# peft: til at indlæse en LoRA (egen linje, så det store lag ovenfor kan genbruges)
RUN pip install --no-cache-dir peft==0.13.2
WORKDIR /app
COPY lokal/tegn_lokalt.py .
COPY lokal/proeve/ /ind/
COPY byer/aalborg/stil.png /stil.png
ENV HF_HOME=/modeller PYTHONUNBUFFERED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
CMD ["python", "tegn_lokalt.py"]

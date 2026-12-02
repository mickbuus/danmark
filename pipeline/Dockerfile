# Pipelinen (raa.py, terraen.py, vand.py, mosaik.py, fliser.py ...) uden grafikkort. Bygges fra repoets rod:
#   docker build -f pipeline/Dockerfile -t levendekort-pipeline .
# Køres med repoet monteret, fx: docker run --rm -v "$PWD:/r" -w /r/pipeline levendekort-pipeline python raa.py
FROM python:3.12-slim
# libexpat1: rasterio (GDAL) skal bruge den; slim-imaget har den ikke
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV PYTHONUNBUFFERED=1 OPENCV_IO_MAX_IMAGE_PIXELS=17179869184

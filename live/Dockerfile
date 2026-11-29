# Live-tjenesten: henter køreplan, fly og skibe og omregner dem til kortets koordinater.
# Bygges fra repoets rod: docker build -f live/Dockerfile .
FROM python:3.12-slim
ARG LEVENDEKORT_REVISION=ukendt
LABEL org.opencontainers.image.source="https://github.com/mickbuus/danmark" \
      org.opencontainers.image.revision="${LEVENDEKORT_REVISION}"
RUN useradd --system --uid 10001 --create-home live && mkdir /data && chown live /data
WORKDIR /app
COPY live/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY live/*.py ./
COPY web/ /web/
ENV LIVE_WEB=/web LIVE_DATA=/data LIVE_PORT=8081 PYTHONUNBUFFERED=1
USER live
EXPOSE 8081
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8081/live/sund', timeout=2)" || exit 1
CMD ["python", "server.py"]

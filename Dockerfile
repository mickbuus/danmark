# Hjemmesiden er rene filer i web/, serveret af nginx uden root-rettigheder på port 8080.
FROM nginxinc/nginx-unprivileged:1.27-alpine
ARG LEVENDEKORT_REVISION=ukendt
LABEL org.opencontainers.image.source="https://github.com/mickbuus/danmark" \
      org.opencontainers.image.revision="${LEVENDEKORT_REVISION}"
COPY drift/nginx.conf /etc/nginx/conf.d/default.conf
COPY web/ /usr/share/nginx/html/
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1:8080/sund || exit 1

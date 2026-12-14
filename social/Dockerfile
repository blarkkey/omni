# Service social OMNI — image minimale
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    OMNI_SOCIAL_HOST=0.0.0.0 \
    OMNI_SOCIAL_PORT=7440 \
    OMNI_SOCIAL_DB=/data/omni-social.db

WORKDIR /app
COPY server.py /app/server.py

RUN useradd --system --uid 10001 omni && mkdir -p /data && chown omni:omni /data
USER omni
VOLUME ["/data"]
EXPOSE 7440

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:7440/v1/health', timeout=3)"

CMD ["python", "/app/server.py"]

# syntax=docker/dockerfile:1.7
# Seedshelf production image: gunicorn + WhiteNoise, PostgreSQL or SQLite.
ARG PYTHON_VERSION=3.13

FROM python:${PYTHON_VERSION}-slim AS deps
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv && /opt/venv/bin/pip install -r /tmp/requirements.txt

FROM python:${PYTHON_VERSION}-slim AS runtime
ARG SEEDSHELF_VERSION=dev
ARG SEEDSHELF_BUILD=dev
ARG SEEDSHELF_COMMIT=""
LABEL org.opencontainers.image.title="Seedshelf" \
      org.opencontainers.image.description="Catalog, lending and germination tests for seed libraries" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.source="https://github.com/lobojoel2003/Seedshelf" \
      org.opencontainers.image.url="https://github.com/lobojoel2003/Seedshelf" \
      org.opencontainers.image.version="${SEEDSHELF_VERSION}" \
      org.opencontainers.image.revision="${SEEDSHELF_COMMIT}"

# DejaVu covers far more scripts than the built-in PDF fonts, for label printing.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --uid 10001 --home-dir /home/seedshelf seedshelf

COPY --from=deps /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    SEEDSHELF_BUILD=${SEEDSHELF_BUILD} \
    SEEDSHELF_COMMIT=${SEEDSHELF_COMMIT} \
    SEEDSHELF_STATIC_ROOT=/app/staticfiles \
    DATABASE_URL=sqlite:////app/data/seedshelf.sqlite3

WORKDIR /app
COPY manage.py ./
COPY seedshelf ./seedshelf
COPY docker/entrypoint.sh /usr/local/bin/seedshelf-entrypoint
RUN SEEDSHELF_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput -v0 \
    && mkdir -p /app/data \
    && chown -R seedshelf:seedshelf /app/data

USER seedshelf
EXPOSE 8000
VOLUME ["/app/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '8000'), timeout=4)"]
ENTRYPOINT ["seedshelf-entrypoint"]
CMD ["gunicorn"]

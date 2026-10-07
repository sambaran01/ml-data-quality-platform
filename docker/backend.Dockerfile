FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY pyproject.toml README.md ./
COPY backend ./backend
RUN pip install --prefix=/install .

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    OBJECT_STORAGE_PATH=/app/local_data/objects
WORKDIR /app
RUN groupadd --system --gid 10001 datagate \
    && useradd --system --uid 10001 --gid datagate --home-dir /app datagate \
    && mkdir -p /app/local_data/objects \
    && chown -R datagate:datagate /app
COPY --from=builder /install /usr/local
COPY --chown=datagate:datagate backend ./backend
COPY --chown=datagate:datagate examples/dashboard ./examples/dashboard
COPY --chown=datagate:datagate scripts ./scripts
COPY --chown=datagate:datagate datasets/fixtures ./datasets/fixtures
COPY --chown=datagate:datagate config ./config
COPY --chown=datagate:datagate alembic.ini ./alembic.ini
USER datagate
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

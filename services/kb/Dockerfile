ARG PYTHON_IMAGE=python:3.12.16-slim-trixie
FROM ${PYTHON_IMAGE} AS build
WORKDIR /build
COPY libs/contracts /build/contracts
COPY libs/platform_stub /build/platform_stub
COPY libs/tracing /build/tracing
COPY libs/foundation /build/foundation
COPY services/kb/requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt /build/contracts /build/tracing /build/platform_stub /build/foundation
RUN mkdir -p /opt/models && PYTHONPATH=/install/lib/python3.12/site-packages FASTEMBED_CACHE_PATH=/opt/models python -c "from fastembed.rerank.cross_encoder import TextCrossEncoder; TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2', cache_dir='/opt/models')"

FROM ${PYTHON_IMAGE}
WORKDIR /app
COPY --from=build /install /usr/local
COPY --chown=10001:10001 --from=build /opt/models /opt/models
COPY services/kb/src/ /app/src/
COPY data/snapshot/cards.jsonl.gz /app/data/snapshot/cards.jsonl.gz
ENV SNAPSHOT_PATH=/app/data/snapshot/cards.jsonl.gz FASTEMBED_CACHE_PATH=/opt/models
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]

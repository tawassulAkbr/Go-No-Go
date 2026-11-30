ARG PYTHON_IMAGE=python:3.12.16-alpine3.23
FROM ${PYTHON_IMAGE} AS build
WORKDIR /build
COPY libs/contracts /build/contracts
COPY libs/platform_stub /build/platform_stub
COPY libs/tracing /build/tracing
COPY services/agentops/requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt /build/contracts /build/tracing /build/platform_stub

FROM ${PYTHON_IMAGE}
WORKDIR /app
COPY --from=build /install /usr/local
COPY services/agentops/src/ /app/src/
COPY config/budgets.yaml /app/config/budgets.yaml
ENV PYTHONPATH=/app/src
RUN mkdir -p /data/agentops && chown 10001:10001 /data/agentops
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]

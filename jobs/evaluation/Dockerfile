ARG PYTHON_IMAGE=python:3.12.16-alpine3.23
FROM ${PYTHON_IMAGE} AS build
WORKDIR /build
COPY libs/contracts /build/contracts
COPY libs/llm /build/llm
COPY libs/tracing /build/tracing
COPY jobs/evaluation/requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt /build/contracts /build/llm /build/tracing

FROM ${PYTHON_IMAGE}
WORKDIR /app
COPY --from=build /install /usr/local
COPY jobs/evaluation/runner.py /app/runner.py
COPY jobs/evaluation/run_eval.py /app/run_eval.py
COPY jobs/evaluation/behaviors.py /app/behaviors.py
COPY eval/fixtures /app/eval/fixtures
COPY config/budgets.yaml /app/config/budgets.yaml
COPY config/prompt_registry.json /app/config/prompt_registry.json
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
CMD ["python", "/app/run_eval.py"]

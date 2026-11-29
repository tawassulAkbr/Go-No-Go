# M10 comparison run

Use the same llama.cpp build and prompt format for the base and tuned GGUF. Start two local servers with the corresponding weights:

```bash
llama-server -m base.gguf --host 0.0.0.0 --port 8081 --ctx-size 2048 --parallel 1
llama-server -m model.gguf --host 0.0.0.0 --port 8082 --ctx-size 2048 --parallel 1
```

Configure M5 for the hosted model, then run from the repository root:

```bash
BASE_SCORER_URL=http://127.0.0.1:8081 \
TUNED_SCORER_URL=http://127.0.0.1:8082 \
python jobs/evaluation/compare_models.py \
  --test jobs/finetune/data/test.jsonl \
  --failure-note "Explain the observed error using the cited evidence and rubric."
```

The test file must contain 60 or more checked examples. Output includes a JSON record and Markdown comparison. The local cost column records API spend only; GPU/CPU electricity and hardware amortization are excluded and should be stated in the project report.

For the Kubernetes resource measurement, run at least 50 `/score` requests while capturing `kubectl top pod -n idea-validator` every ten seconds. Record the typical and peak values, then tune the scorer and llama-server resource requests/limits to approximately typical and 1.5× peak. The checked-in values are starting values only; they are not claimed as measurements.

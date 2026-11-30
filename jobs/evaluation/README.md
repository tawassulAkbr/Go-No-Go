# M10 comparison run

Register the base and tuned models in Ollama before comparing. For the base model, run `ollama pull qwen2.5:1.5b-instruct`. For a tuned GGUF, create a Modelfile with `FROM /absolute/path/to/model.gguf`, then run `ollama create phase8-scorer -f Modelfile`. One Ollama server can serve both registered models:

```bash
ollama serve
```

Configure M5 for the hosted model, then run from the repository root:

```bash
BASE_SCORER_URL=http://127.0.0.1:11434 \
TUNED_SCORER_URL=http://127.0.0.1:11434 \
BASE_SCORER_MODEL=qwen2.5:1.5b-instruct \
TUNED_SCORER_MODEL=phase8-scorer \
python jobs/evaluation/compare_models.py \
  --test jobs/finetune/data/test.jsonl
```

The test file must contain 60 or more checked examples. The JSON retains the checked-file SHA-256, local model tags, hosted model per prediction, and individual results. Use these records to explain a measured non-improvement example in the report. The Markdown summary displays the selected example even while interpretation is pending. The local cost column records API spend only; GPU/CPU electricity and hardware amortization are excluded and should be stated in the project report.

For the Kubernetes resource measurement, run at least 50 `/score` requests while capturing `kubectl top pod -n idea-validator` every ten seconds. Record the typical and peak values, then tune the scorer and Ollama resource requests/limits to approximately typical and 1.5× peak. The checked-in values are starting values only; they are not claimed as measurements.

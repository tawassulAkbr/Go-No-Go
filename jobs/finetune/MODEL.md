# M10 model release record

The repository contains the training and serving pipeline, not model weights. The trained model is exported outside Git and verified by SHA-256 before importing into Ollama (`phase8-scorer:latest`).

| Field | Value |
|---|---|
| Base model | `Qwen/Qwen2.5-1.5B-Instruct` |
| Fine-tuning | QLoRA, settings in `settings.json` (trained on Kaggle GPU T4) |
| GGUF quantization | `Q4_K_M` (`llama.cpp` revision `5bc3f57a4c96b5dc1e3537404643a969db190c2e`) |
| Exported GGUF size | `986,048,160` bytes (~940 MiB) |
| Adapter SHA-256 | `a327d8f5c6c9e675cb75f7f198fb9415c8d88fa4b9681fc5a4ed4876b0510f6b` |
| GGUF SHA-256 | `d5ff6950c1d3b1dc459d4ae181a533d288da5913ec86783c8129fe787dfca0ca` |
| Kaggle artifact source | `https://www.kaggle.com/code/tawassulakbar/go-no-go-qwen-export-compare` (balanced adapter: `https://www.kaggle.com/code/tawassulakbar/go-no-go-qwen-training-balanced`) |
| Ollama model tag | `phase8-scorer:latest` (verified locally in `gono-go-ollama-1` on 2026-12-08) |
| Training curve & metrics | `eval/results/finetune_training_curve.png`, `eval/results/finetune_training_curve.json`, `eval/results/finetune_training_metrics.json` (`eval_loss: 0.3342` at epoch 2.0, 146 steps, `r=16, alpha=32, lr=2e-4`, 4-bit NF4 double-quant, `390` unique / `582` rebalanced train rows) |

Verify the hash before importing:

```powershell
Get-FileHash .\model.gguf -Algorithm SHA256
# Expected: D5FF6950C1D3B1DC459D4AE181A533D288DA5913EC86783C8129FE787DFCA0CA
```

The model import helper mounts the `scorer-models` PVC without internet access. After the verified GGUF is copied, register it in Ollama with a Modelfile (`FROM /models/model.gguf`) and `ollama create phase8-scorer -f /models/Modelfile`. See `k8s/model-import-pod.yaml` and the Phase 8 instructions in the project README.

## Measured Base vs Fine-Tuned comparison (60 checked test rows, Kaggle T4)

All rows below were measured on the same 60 member-checked thin-evidence test examples (`tawassulakbar/gono-go-finetune/test.jsonl`, checked by `m1` and `m2`). Raw JSON outputs are saved in `eval/results/finetune_base_vs_adapter.json`, `eval/results/finetune_export_manifest.json`, and `eval/results/finetune_balanced_comparison.json`.

| Model | Valid JSON rate | Real evidence ID citations | MAE vs human (valid) | Exact match | Within ±1 pt | Mean latency (T4) |
|---|---:|---:|---:|---:|---:|---:|
| Base `Qwen/Qwen2.5-1.5B-Instruct` | **0.0%** (0/60) | 0.0% | n/a | 0.0% | 0.0% | 2,995.6 ms |
| Fine-tuned QLoRA v1 (exported GGUF) | **100.0%** (60/60) | **100.0%** | **0.2167** | — | **100.0%** | 3,812.2 ms |
| Fine-tuned QLoRA v2 (balanced adapter) | **100.0%** (60/60) | **100.0%** | **0.1667** | **83.33%** (50/60) | **100.0%** | 3,650.2 ms |
| Hosted fallback | *Not measured (OpenAI credit exhausted; xAI/Gemini 403)* | — | — | — | — | — |

### Where fine-tuning did not fully help (required failure analysis)
1. **Minority-class bias:** Even after class balancing (v2), the adapter predicts the majority score `2` on 53/60 test rows and recalls only **38.46%** (5/13) of minority `score=1` rows (`gold_score_1_count: 13`, `predicted_score_counts: {"2": 53, "1": 7}`).
2. **Scope boundary:** The 60 checked rows cover thin-evidence cases (`scores 0–2` / `1–2` only); full `0–5` calibration across rich multi-source evidence still depends on expanding multi-source annotations.

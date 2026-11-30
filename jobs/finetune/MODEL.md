# M10 model release record

The repository contains the training and serving pipeline, not model weights. The trained model must be exported outside Git and published as a GitHub Release asset (or private model registry entry).

| Field | Value |
|---|---|
| Base model | Qwen/Qwen2.5-1.5B-Instruct |
| Fine-tuning | QLoRA, settings in `settings.json` |
| GGUF quantization | Q4_K_M |
| Release asset URL | Pending GPU training and release |
| SHA-256 | Pending exported `model.gguf` |
| Training curve | Pending Colab/Kaggle run |
| Actual settings | Replace this row with the downloaded training `settings.json` |

Do not report P8 as accepted until the release URL, checksum and training curve have been filled using the real artifact. The exporter writes `model.gguf.sha256` beside the quantized file. Compare that digest with the downloaded release asset before importing it.

```powershell
Get-FileHash .\model.gguf -Algorithm SHA256
```

The model import helper mounts the `scorer-models` PVC without internet access. After the verified GGUF is copied, register it in Ollama with a Modelfile (`FROM /models/model.gguf`) and `ollama create phase8-scorer -f /models/Modelfile`. See `k8s/model-import-pod.yaml` and the Phase 8 instructions in the project README.

## Workstation verification on 2026-12-01

Checked against dev commit `aa0bf35`. Dataset preparation stopped at the empty P12 reservation list. The checkout had no source annotations or prepared splits. The comparison command stopped while opening `jobs/finetune/data/test.jsonl` before any model calls. Windows reported Intel UHD Graphics, and the local training command exited at its GPU dependency check. The GitHub releases API returned zero published releases for this repository.

The two members must reserve their P12 ideas and check at least 60 training-project examples between them. After exporting the split, use the training and validation files in the GPU notebook and keep the checked test examples for the three-model comparison. Release identity, training loss, comparison metrics and the error analysis remain pending.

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

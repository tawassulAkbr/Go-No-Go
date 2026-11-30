# M10t dataset and training workflow

## 1. Reserve P12 IDs

Both members choose the labelled verdict idea IDs and add one ID per line to `eval/labelled/ids.txt`. The preparation script refuses to run if this file has no IDs.

## 2. Draft and review examples

Install the repository development environment so `libs/llm` is available, configure M5 through the local `.env`, then draft about 450 rows from 75 KB cards:

```bash
python jobs/finetune/draft_labels.py --cards 75
```

This command makes six hosted M5 calls per card. It writes only unchecked thin-evidence drafts. For more unique cards, use `--offset-cards N --append`. Both members must reserve P12 IDs first. Check source evidence and rubric use, correct the rating, then set `checked: true` and `checked_by: m1` or `m2`. Include verified contradictory-evidence cases by adding the source quotes and setting `case_type: "contradictory"`. Keep unchecked drafts with `checked_by: null`. Do not label anything from `eval/labelled/ids.txt`.

## 3. Build and verify the split

```bash
python jobs/finetune/prepare_dataset.py
python scripts/check_leakage.py
```

The leakage checker requires the team's adjudicated `eval/labelled/labelled.jsonl`
and compares its IDs with `eval/labelled/ids.txt`, every `train.jsonl` idea ID,
and the train/test IDs in `data/manifest.json`. It exits nonzero when any input
is absent or inconsistent or a Phase 12 idea appears in model-development data.
CI leaves this gate pending only while both the reviewed label export and the
fine-tuning split are absent; once either appears, all required files must pass.

The builder validates every annotation and exported chat record with JSON Schema, requires 300 training examples after splitting, 60 hand-checked examples from both members, thin-evidence and contradictory cases, all six dimensions and rounded score levels 0–5, and separates data by idea ID with seed 2026. It writes `data/train.jsonl`, `data/test.jsonl`, and `data/manifest.json`. Checked examples are confined to the test split. The manifest includes dimension-by-score and hard-case count tables.

## 4. Train on Colab or Kaggle

Upload the prepared files and this directory to a T4 GPU notebook. Install `requirements-train.txt`, then run:

```bash
python train.py --data data --settings settings.json --output artifacts
```

The script uses 4-bit NF4 QLoRA, rank 16, alpha 32, dropout .05, learning rate 2e-4, up to three epochs, effective batch 8 and max sequence 2048. It evaluates each epoch and early-stops when evaluation loss rises. The output includes the adapter, actual settings, loss history and metrics. Merge and export the GGUF with `export_gguf.py`; keep all weights outside Git and fill in `MODEL.md` after release.

The notebook `train.ipynb` provides the same GPU workflow. Weights and API tokens must not be committed or embedded in notebook outputs.

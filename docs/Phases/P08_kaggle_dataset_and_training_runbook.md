# P8 Kaggle dataset and fine-tuning runbook

**Owners:** Tawassul and Ayesha for the human review; Member 2 for the Kaggle training run. Start from the existing [P8 plan](P08_finetuning_and_scorer.md), [dataset workflow](../../jobs/finetune/README.md), and [Kaggle notebook instructions](../../jobs/finetune/kaggle/README.md).

## Can we train on `cards.jsonl.gz`?

**Yes, as source material.** [`data/snapshot/cards.jsonl.gz`](../../data/snapshot/cards.jsonl.gz) currently has **2,297 idea cards**: 847 Hacker News, 850 RubyGems, and 600 crates.io. These cards contain ideas and source text; they are **not** score-labelled training examples. Do not upload the compressed snapshot to Kaggle as `train.jsonl` or claim that the snapshot itself satisfies the 300-example requirement. The separate live KB count reported elsewhere includes later ingested cards and is not the count of this checked-in snapshot.

The scorer learns from one record per **idea + evidence + scoring dimension**. The six dimensions are `demand_pain`, `competition`, `differentiation`, `feasibility`, `risk`, and `learning`. Each annotation needs a 0–5 score, confidence, cited evidence IDs, a reason supported by the cited text, a case type, and review provenance. The exact format is in [`annotation.schema.json`](../../jobs/finetune/annotation.schema.json).

## What must be added before Kaggle

| File or result | Add or complete |
|---|---|
| [`eval/labelled/ids.txt`](../../eval/labelled/ids.txt) | Both members reserve at least **30 distinct Phase 12 evaluation idea IDs** (50 preferred) before drafting training examples. These IDs must stay out of model-development data. The file currently has comments only. Select real evaluation cases with profiles and recorded Validate evidence; do not invent verdicts. |
| `eval/labelled/candidates.jsonl`, `labels_m1.csv`, `labels_m2.csv`, `resolutions.csv`, `labelled.jsonl` | Record the evaluation cases; each member independently supplies verdicts and rationales, then jointly resolves disagreements. Follow [`eval/labelled/README.md`](../../eval/labelled/README.md). The final `labelled.jsonl` is required by the leakage checker. |
| `jobs/finetune/annotations.jsonl` | Draft and then review scoring annotations from the snapshot. Start with about **75 distinct cards × 6 dimensions = 450 drafts**; expand to more cards if filtering or idea-level holdout leaves fewer than 300 training rows. Every draft is initially unchecked. |
| Human-checked annotations | At least **60 genuinely checked examples**, with both `checked_by: "m1"` and `checked_by: "m2"` represented. Correct scores and source reasons before setting `checked: true`. The builder places all checked ideas in the test split. |
| Coverage and hard cases | Include all six dimensions and every rounded score level **0, 1, 2, 3, 4, 5** for each dimension. Include both `thin_evidence` and `contradictory` cases. The draft utility makes only `thin_evidence` rows, so verified contradictory examples must be added or corrected during review. Do not force a score merely to fill a bucket. |
| `jobs/finetune/data/train.jsonl`, `test.jsonl`, `manifest.json` | Generate these with `prepare_dataset.py` after review. The builder requires **at least 300 training rows after the idea-level split**, at least 60 hand-checked test rows, no training/test idea overlap, and a complete manifest. These three files are what Kaggle reads. |

## Local preparation sequence

Run from the repository root in PowerShell with the project's Python environment. These are example commands; use the Python executable that has the repository dependencies installed.

```powershell
# 1. Both members select and record the distinct Phase 12 idea IDs first.
notepad eval/labelled/ids.txt

# 2. Draft roughly 450 unchecked scoring rows. This uses M5/model calls;
#    a Kaggle token alone does not supply the scorer labels.
python jobs/finetune/draft_labels.py --cards 75

# 3. Both members check source links, rubric use, ratings, and reasons in
#    jobs/finetune/annotations.jsonl. Add verified contradictory cases.

# 4. Build only after the reviewed annotations meet the requirements.
python jobs/finetune/prepare_dataset.py

# 5. Export adjudicated Phase 12 labels, then prove there is no overlap.
python -m scripts.phase12_labels export --output eval/labelled/labelled.jsonl --provenance eval/labelled/provenance.json
python scripts/check_leakage.py
```

`draft_labels.py` requires reserved IDs and a working M5 LLM path; it makes hosted/model drafts, **not** human labels. If 75 cards are insufficient, use `--offset-cards N --append` on a new card range. Do not run `--append` over the same range. The dataset builder will explain missing counts, dimensions, score levels, or hard cases. Do not mark AI drafts as human checked. The leakage check fails until the adjudicated Phase 12 export exists.

## Kaggle sequence

1. Make a **private** Kaggle Dataset named `gono-go-finetune` containing exactly the prepared `train.jsonl`, `test.jsonl`, and `manifest.json` at its root. The notebook reads `/kaggle/input/gono-go-finetune/`; change its path if the dataset name differs. Keep review provenance private.
2. Import [`jobs/finetune/kaggle/train.ipynb`](../../jobs/finetune/kaggle/train.ipynb), attach that Dataset, select the notebook's supported T4 GPU accelerator, and enable internet for the repository and base-model downloads. The notebook checks the 300/60 counts and idea separation before training.
3. Run the notebook using the committed [`settings.json`](../../jobs/finetune/settings.json) as the starting configuration: Qwen2.5-1.5B-Instruct, 4-bit QLoRA, LoRA rank 16, up to three epochs, effective batch size 8. Record the **actual** settings and loss curve; stop or revise if validation loss worsens.
4. Download the adapter, `training_curve.json`, `training_curve.png`, `training_metrics.json`, and actual `settings.json`. Merge and quantize to `model.gguf` with [`export_gguf.py`](../../jobs/finetune/export_gguf.py), using a built llama.cpp checkout as that script requires. Do not commit weights or tokens.
5. Record the model asset URL and SHA-256 in [`MODEL.md`](../../jobs/finetune/MODEL.md). Import the GGUF into the model PVC, verify `/score` and fallback behaviour, and run [`compare_models.py`](../../jobs/evaluation/compare_models.py) on the hand-checked test set. Report base vs tuned vs hosted metrics and one measured example where tuning did not help.

The Kaggle API key, if used for CLI upload, belongs only in ignored local credentials or Kaggle Secrets. The Kaggle website can be used without putting a key in this repository. Never add a real token to `.env.example`, the private Kaggle Dataset, notebook cells, or Git.

## Time estimate from today's state

These are planning estimates for **two members working together**, not measured run times. They assume a usable M5 label-drafting path and an available Kaggle GPU. The evaluation-case work may take longer because the repo currently lacks the required 30 distinct adjudicated cases.

| Work | Estimated elapsed time |
|---|---:|
| Select/record 30+ distinct Phase 12 cases and independently review/adjudicate them | 1–3 working days |
| Draft 450+ scoring rows, inspect sources, correct 60+ by both members, add hard cases and score coverage | 1–3 working days |
| Run dataset/leakage checks, fix rejected rows, package/upload Kaggle Dataset | 2–6 hours |
| Kaggle setup, base-model download, QLoRA training and one review/retry | 2–8 hours of GPU/session time |
| Export GGUF, download, serve, compare three models and record report evidence | 4–10 hours |

**Practical total: about 3–7 working days** from the current empty training set, with parallel human review. Once the three checked Kaggle input files already exist, the online training stage itself is usually a same-day task; the human dataset is the main schedule risk. GPU availability, model downloads, failed schema checks, and the local disk/cluster limits can extend the calendar time. Do not start the Kaggle training cell until the manifest and leakage gates pass.

## Completion checklist

- [ ] Phase 12 IDs reserved; both independent verdict sheets and the adjudicated export exist.
- [ ] `annotations.jsonl` has genuine reviewed scores, 60+ checks by both members, all dimension/score buckets, and thin/contradictory cases.
- [ ] `prepare_dataset.py` reports 300+ train rows and 60+ hand-checked test rows; `check_leakage.py` passes.
- [ ] Private Kaggle Dataset is attached; notebook completes and saves real training metrics.
- [ ] GGUF asset and SHA-256 are recorded; scorer serves it and the base/tuned/hosted comparison is measured.
- [ ] The report contains settings, dataset distribution, comparison table, and one case where tuning did not help.

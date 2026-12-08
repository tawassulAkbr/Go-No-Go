# Submission status update — 8 December 2026

This record logs verified measurements completed on 8 December 2026 on branch `check_remaining_work` (based on `dev` at `3402012`).

## Newly completed and verified

### 1. Retrieval snapshot, 20-query review import, and quality gate (PASSED)
- Collected six previously missing benchmark products through the live `scouts` → `tools` → `ingestion` pipeline (`refinery`, `sidekiq`, `Buttondown`, `CodeRabbit`, `Cal.com v2`, `Super Productivity`), adding 57 real cards and exporting `data/snapshot/cards.jsonl.gz` (**2,354 cards** total).
- Resolved all six `pending_*` IDs and confirmed reviewer attribution in `eval/retrieval/review_sheet.csv` and `eval/retrieval/review_sheet_readable.csv` (`pending_snapshot_cards: 0`, all missing-field counters `0`).
- Imported all 20 verified two-member queries into `eval/retrieval/queries.jsonl` and generated `eval/retrieval/baseline.json` (`snapshot_version: bb28e48c4c5e6ab3`).
- Verified `eval/retrieval/test_gate.py::test_retrieval_quality_gate()` **PASSED**:

| Mode | Recall@5 | MRR | nDCG@10 |
|---|---:|---:|---:|
| Vector | 0.1738 | 0.2265 | 0.2589 |
| Hybrid | 0.5256 | 0.4729 | 0.4541 |
| Keyword | 0.6381 | 0.5463 | 0.5665 |
| **Reranked (CrossEncoder)** | **0.7280** | **0.7338** | **0.7222** |

### 2. Fine-tuned balanced QLoRA adapter evaluation (Kaggle T4 GPU)
- Recorded measured results in `eval/results/finetune_balanced_comparison.json`, script in `jobs/finetune/kaggle/compare_balanced.py`, and summary in `jobs/finetune/MODEL.md`:
  - **60 / 60** valid JSON responses (**100%**)
  - **100%** real evidence ID citation rate
  - **MAE vs human:** `0.1667` · **Exact match:** `83.33%` (50/60) · **Within ±1 point:** `100%`
  - **Mean latency (Kaggle T4):** `3,650.2 ms`
  - **Documented failure/limit case:** Minority `score=1` recall (`n=13`) is **38.46%** (5/13; 53 predictions of `2`, 7 of `1`), showing residual majority-class bias on thin-evidence rows.
- Added `jobs/finetune/kaggle/compare_base_and_merge.py` to evaluate base `Qwen/Qwen2.5-1.5B-Instruct` on the same 60 rows and merge the balanced adapter for GGUF export.

### 3. Live Validate smoke (local Compose stack)
- Verified Compose stack (`gateway`, `profile`, `orchestrator`, `kb`, `analyst`, `validators`, `scorer`, `verdict`, `critic`, `tools`, `agentops`, `ollama`) starts cleanly and completes Validate (`phase=CARD`, `evaluation` persisted).
- On local CPU `qwen2.5:1.5b-instruct` (base model) with unfunded hosted keys (`OPENAI_API_KEY` credit exhausted, `XAI_API_KEY` 403, `GEMINI_API_KEY` free tier 403), proposal #2 took 866s and abstained 6/6 (`INSUFFICIENT_EVIDENCE`), confirming that either the exported fine-tuned GGUF or a funded hosted LLM key is required to run the full 30-idea Phase 12 batch with cited scores.

## Remaining gates (require GPU export, active LLM/GGUF, or human member sign-off)
1. **Phase 8 completion:** Run `jobs/finetune/kaggle/compare_base_and_merge.py` on Kaggle T4, export `model.gguf`, publish outside Git, and fill Release URL + SHA-256 + `training_curve.png` in `jobs/finetune/MODEL.md`.
2. **Phase 12:** Run the 30 selected ideas (`eval/labelled/selected_ideas_for_validation.tsv`) with the fine-tuned GGUF or funded hosted key → `candidates.jsonl` + `eval/labelled/ids.txt` → independent M1/M2 verdicts → Cohen's kappa → `scripts/tune.py` → before/after confusion matrices → `k8s/base/config/verdict.yaml`.
3. **Live acceptance & Jenkins nightly:** Capture 6-cited-score Validate card, Challenge, What-if v2, and ranked Discover screenshots; run Jenkins nightly evaluation with reviewed ConfigMaps.
4. **Final submission:** Update final report PDF with the measured numbers above, have both members enter hours and sign `docs/project_completion.md`, merge `dev` → `main`, and submit on GCR.

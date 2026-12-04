# Decision record #2: fine-tuned scorer with hosted fallback

**Status:** chosen architecture; measured decision pending Phase 8 evaluation.

M10 serves a small QLoRA-tuned model through local Ollama. M9 sends computed features, the active rubric, idea and retrieved evidence to M10. M10 validates the returned schema and every evidence citation, retries malformed local output once, then asks the hosted M5 model and logs a fallback. M11 remains the only verdict authority.

The choice is consistent with the project's cost/latency goal while preserving the stronger hosted model for invalid local output. It does not assert that fine-tuning is more accurate or faster. Accept the deployment decision only after `eval/results/model_comparison.md` contains the checked-set comparison and an explained example where tuning did not help.

| Measure | Base | Fine-tuned | Hosted | Source |
|---|---:|---:|---:|---|
| MAE vs human | Pending | Pending | Pending | Checked test set |
| Within 1 point | Pending | Pending | Pending | Checked test set |
| Valid JSON | Pending | Pending | Pending | Checked test set |
| Real evidence citations | Pending | Pending | Pending | Checked test set |
| Mean latency | Pending | Pending | Pending | 50+ calls per model |
| Cost per score | Pending | Pending | Pending | M5 usage + local inference cost definition |

No training run, model artifact, benchmark or cluster resource measurement is claimed until its evidence is committed.

# Provisional dataset review status

The snapshot contains 2,297 unique cards. `review_queue.csv` selects 75
cards with fuller text: 45 HN, 15 crates.io, and 15 RubyGems. The queue now
marks all 75 card reviews `completed`: 37 under `Tawassul` and 38 under
`Aisha`. It contains source quotes, but no dimension scores, confidence values,
or rating reasons. Confirm that `Aisha` is the M2 reviewer called `Ayesha` in
the Phase 12 instructions before mapping reviewers to `m1` and `m2`.
`scoring_review.csv` expands the completed card queue into 450 six-dimension
rating rows. Qwen drafted all 450 scores and reasons on 2026-12-06, with low
confidence (0.3), `score_review_status=drafted`, and no `checked_by`. The
matching schema-valid annotations are in `annotations_draft.jsonl`, all with
`checked: false`. The score distribution is 6 zeros, 109 ones, and 335 twos.
Every rating still needs human review and correction.

This is a completed card review, not yet a scoring review. All 75 cards
come from a single source each. The HN posts are maker-authored launch posts;
the registry cards are package descriptions. They do not by themselves prove
independent user pain, a competitor gap, or adoption. Any rubric rating based
only on these cards should have low confidence and cite only the card supplied.

No production `annotations.jsonl`, train/test split, or Kaggle upload ZIP has
been created. The direct hosted draft attempt failed because the configured
OpenAI account returned `credit_balance_exhausted`; the configured xAI endpoint
returned 403. The local M5 service is unavailable in this environment.

Ollama v0.40.21 was downloaded to `.local/ollama` on 2026-12-06. Its archive
SHA-256 matched the official release digest
`cd138f8e33433ad7d5c227859e7dc04f6333e69fb1ad1729da5d972602064d7b`.
The `qwen2.5:1.5b-instruct` model was pulled and listed successfully. A
one-card, six-dimension sample passed schema validation after adding guards
against unsupported maximum scores and repeated reasons. Its six ratings were
all `2` with confidence `0.5`, showing that the local 1.5B model's first pass
is too generic to use as a complete training dataset without substantial
evidence and human review. The sample remains under `/tmp`, outside production
annotations. No GPU was detected locally; Kaggle API authentication passed a
read-only check using the configured token.

The complete Qwen draft also needed conservative caps: one-source evidence
cannot establish high scores, particularly a low-risk score. All six dimensions
were capped at 2. These drafts cannot satisfy the dataset builder's 0–5 score
coverage or contradictory-case requirement. The 30 selected Phase 12 ideas
remain `not_run` because the Validate app/API is unavailable. Do not report
them as validated and do not start Kaggle training from these drafts.

To continue, improve the source evidence and provisional annotations;
then review and correct the six dimension ratings for each card. M1 and M2
must each verify their own checked examples and reserve the separate Phase 12
idea IDs before the dataset builder can run. Keep AI-generated review notes and
ratings marked as provisional until that happens.

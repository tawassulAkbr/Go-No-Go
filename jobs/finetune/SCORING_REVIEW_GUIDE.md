# Scoring review guide

Use this guide for both `scoring_review_m1.csv` (Tawassul) and
`scoring_review_m2.csv` (Ayesha). Review the sheets independently. Do not copy
the other member's judgments into your sheet.

Each row is one idea evaluated on one of the six dimensions. The idea and
evidence quote are supplied as context. Fill every blank judgment field:

| Column | What to enter |
|---|---|
| `idea_id` | Leave as supplied. It ties the six dimension rows to one idea. |
| `idea` | Leave as supplied. |
| `dimension` | Leave as supplied. Review the matching rubric below. |
| `evidence_id` | Leave as supplied. This is the source card for the quote. |
| `evidence_quote` | Leave as supplied. Use it as evidence; do not assume claims it does not support. |
| `score` | Integer 0–5, selected from the rubric. Use only what the supplied evidence and profile can support. |
| `confidence` | Number from 0 to 1 reflecting confidence in this rating. Low or missing evidence should mean low confidence. |
| `reason` | Brief explanation tied to the quote and rubric. State what the evidence supports and what is missing. |
| `case_type` | `standard`, `thin_evidence`, or `contradictory`. Use `contradictory` only when available sources conflict; one short source is usually `thin_evidence`. |
| `reviewer` | Pre-filled member name; leave unchanged. |
| `review_status` | Change `pending` to `reviewed` only after checking that row and correcting its judgment. |

Rubrics are in `rubrics/` as `demand_pain@v1.yaml`, `competition@v1.yaml`,
`differentiation@v1.yaml`, `feasibility@v1.yaml`, `risk@v1.yaml`, and
`learning@v1.yaml`. Read the relevant rubric for each row; do not infer high
scores from a product description alone. If the quote cannot justify a score,
choose the score the rubric supports, explain the evidence gap, and lower
confidence.

When finished, keep the two member sheets separate and return both. The
training data will be prepared only after the reviews are checked for coverage,
evidence citations, both reviewers, and required hard cases. These review
sheets do not replace the separate Phase 12 verdict review sheets.

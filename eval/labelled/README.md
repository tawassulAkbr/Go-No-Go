# Phase 12 human verdict labels

Review assignment: **M1 = Tawassul** and **M2 = Ayesha**. These names identify
who will confirm each independent sheet; they do not indicate that any verdict
has been reviewed or signed. The sheets remain pending until candidate
evaluations are recorded and each member enters their own decisions.

This directory holds the team's independently reviewed verdict set. No case in
the checked-in Phase 11 fixture counts as a human label. The current `ids.txt`
is deliberately empty until both members select the evaluation ideas.

`proposed_ideas.tsv` is an idea pool supplied for selection. Its "likely"
categories are hypotheses, not verdict labels. Select ideas from it, run each
through the app's Validate flow, and save the resulting complete evaluation
records as `candidates.jsonl` before creating member review sheets. Only the
real `evaluation.idea_id` values from those runs belong in `ids.txt`.

`selected_ideas_for_validation.tsv` contains a reproducible selection of 30
proposals from that pool (random seed `20261206`, with 8 likely GO, 8 likely
NO-GO, 7 likely PIVOT, and 7 likely INSUFFICIENT_EVIDENCE). Its
`validation_status` is `not_run` until each proposal has a real Validate run.
The proposal row numbers are not `evaluation.idea_id` values.

1. Both members select at least 30 distinct idea IDs (50 or more preferred),
   put them in `ids.txt`, and prepare one `candidates.jsonl` record per ID.
   Each record has `case_id` and a complete `evaluation` object accepted by
   `jobs/evaluation/runner.py`, **without** `expected_verdict`. The profile's
   `user_id` is the `profile_id` used in the review sheets. Scores and evidence
   must come from the recorded validation run; do not invent them for tuning.
2. Generate two blank sheets with separate output paths:

   ```powershell
   python -m scripts.phase12_labels template --output eval/labelled/labels_m1.csv
   python -m scripts.phase12_labels template --output eval/labelled/labels_m2.csv
   ```

3. M1 and M2 independently fill **every** verdict and a source-based rationale.
   Keep the sheets separate until both are finished. Valid verdicts are `GO`,
   `PIVOT`, `NO-GO`, and `INSUFFICIENT_EVIDENCE`.
4. Create a sheet containing only disagreements, review those together, and
   fill a joint verdict, rationale, and `resolved_by` value `m1+m2`:

   ```powershell
   python -m scripts.phase12_labels disagreements --output eval/labelled/resolutions.csv
   ```

5. Export only after all disputes are resolved. The command requires at least
   30 cases and all four verdict classes. It records Cohen's kappa and keeps
   both members' original decisions in the provenance file:

   ```powershell
   python -m scripts.phase12_labels export --output eval/labelled/labelled.jsonl --provenance eval/labelled/provenance.json
   ```

The commands refuse to overwrite existing sheets or results. Any changed
evaluation input or adjudication requires a fresh reviewed export. Never treat
the fixture's 100% accuracy as a Phase 12 agreement result.

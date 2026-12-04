# Review the Phase 6 CSV

For a shorter handoff, use [`review_draft_tawassul.csv`](review_draft_tawassul.csv)
or [`review_draft_ayesha.csv`](review_draft_ayesha.csv). Each contains that member's
80 assigned rows, the existing AI Yes/No suggestions, and blank member-decision
cells. `PENDING_MEMBER_CONFIRMATION` means the named member has not confirmed the
row. Transfer confirmed decisions to `review_sheet.csv` before running the
importer; the draft files are not baseline inputs.

Open [`review_sheet.csv`](review_sheet.csv) in your editor or Excel. Each row is one possible result for the `query` in the first column. Ctrl+click the `candidate_url` in an editor, or copy it into a browser. Review **both** questions independently:

| Column | Enter | Basis |
|---|---|---|
| `automated_link_status` | Already filled; do not edit | A diagnostic from 2026-11-29. It can be wrong when a site blocks automated requests. |
| `ai_link_suggestion` | Already filled; do not edit | An AI summary of the link check. It is not your confirmation. |
| `link_works_yes_no_unclear` | `Yes`, `No`, or `Unclear` | **Yes:** the link opens a page about this candidate. **No:** 404, dead site, or redirect to unrelated content. **Unclear:** timeout, access block, or you cannot tell. |
| `ai_relevance_suggestion` and `ai_review_reason` | Already filled; do not edit | Codex's critical suggestion from the project snapshot and selected live sites. Read the reason, then make your own judgment. |
| `relevant_yes_no_unclear` | `Yes`, `No`, or `Unclear` | **Yes:** the candidate actually addresses the query's product, problem, or task. **No:** it does not. **Unclear:** the page gives too little evidence to decide. |
| `assigned_reviewer` | Already filled; do not edit | Tawassul has the first 10 queries; Ayesha has the next 10. This is an assignment, not a completed review. |
| `reviewer` | Your name | Identify who made the judgment. Split the 20 queries roughly 10 per member. |
| `human_query` | Your own wording of the query | Use the same rewrite on all eight rows for that query. It must differ from the AI draft in `query`. |
| `query_author` | Name of the member who wrote `human_query` | Must match one of the named reviewers for that query. Both members should author about ten queries each. |
| `notes` | Short reason when useful | Explain an unclear result, changed site, or replacement card. |

**Example:** For `open source map hosting`, OpenFreeMap is relevant **Yes** because it provides open-source map hosting. Open Logos is relevant **No** even if its website opens: it is about logos, not maps. For a dead link, mark link `No`; do not mark relevance `Yes` based only on the title. The same product can be relevant for one query and irrelevant for another.

The link status is separate from relevance. A working website does **not** mean that its result matches the query. The [link-check notes](link_check_notes.md) identify 13 URLs we could not confirm; open them yourself and use `Unclear` if access remains blocked. If a query has no relevant result in these eight candidates, find and add a real card ID from the snapshot rather than inventing a positive label.

The AI pass found **26 suggested Yes and 134 suggested No** rows. Seven queries have no clear positive candidate in the first eight results: personal budget tracking, Rust database migration, Ruby background jobs, email newsletter publishing, AI code review, team calendar scheduling and local-first task management. This exposes a retrieval/data-coverage problem; do not turn an unrelated result into a `Yes` just to make the baseline pass.

The 20 query texts were AI-drafted. The [project rules](../../docs/rule.md) require **at least 20 human-written queries** with human-judged relevant card IDs. Each member should rewrite approximately ten query texts in `human_query` and enter their name in `query_author`. The importer copies the reviewed rewrites into `queries.jsonl`. AI suggestions are only hints; they are not human labels.

When every row is resolved to `Yes` or `No` and both members are named, run:

```powershell
python -m eval.retrieval.import_review
python -m eval.retrieval.run --write-baseline
```

The importer reads **this CSV by default**, rejects incomplete rows and rejects a `relevant_yes_no_unclear=Yes` result whose link was not confirmed. Keep `Unclear` while reviewing; resolve it before importing. Do not overwrite the yellow human-answer cells in the separate Excel workbook unless you choose to review that workbook instead.
## Prepare the two reviews

Run `python -m eval.retrieval.import_review --status` from the repository root to see open fields in the retrieval CSV. Each person records their own link and relevance decisions after opening the candidate. The AI suggestion is available beside those fields.

For Phase 12, save the completed Validate run state for each selected idea as a local JSON file. Confirm it includes the stored evaluation, idea ID, run ID and CARD phase. From the root run the following in PowerShell.

```powershell
$runs = (Get-ChildItem .\review-input\*.json).FullName
python -m scripts.prepare_label_candidates --output eval/labelled/candidates.jsonl $runs
```

Both members select the reserved idea IDs together. Use the two independent verdict sheets and the disagreement workflow in [the Phase 12 label PR](https://github.com/tawassulAkbr/Go-No-Go/tree/phase-12-labels/eval/labelled). Keep account tokens and raw user exports local.

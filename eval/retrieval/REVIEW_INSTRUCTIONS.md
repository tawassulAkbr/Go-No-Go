# Review the Phase 6 CSV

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

The AI pass found **25 likely relevant, 131 likely irrelevant and 4 unclear** rows. Seven queries have no clear positive candidate in the first eight results: personal budget tracking, Rust database migration, Ruby background jobs, email newsletter publishing, AI code review, team calendar scheduling and local-first task management. This exposes a retrieval/data-coverage problem; do not turn an unrelated result into a `Yes` just to make the baseline pass.

The 20 query texts were AI-drafted. The [project rules](../../docs/rule.md) require **at least 20 human-written queries** with human-judged relevant card IDs. Each member should rewrite approximately ten query texts in `human_query` and enter their name in `query_author`. The importer copies the reviewed rewrites into `queries.jsonl`. AI suggestions are only hints; they are not human labels.

When every row is resolved to `Yes` or `No` and both members are named, run:

```powershell
python -m eval.retrieval.import_review
python -m eval.retrieval.run --write-baseline
```

The importer reads **this CSV by default**, rejects incomplete rows and rejects a `relevant_yes_no_unclear=Yes` result whose link was not confirmed. Keep `Unclear` while reviewing; resolve it before importing. Do not overwrite the yellow human-answer cells in the separate Excel workbook unless you choose to review that workbook instead.

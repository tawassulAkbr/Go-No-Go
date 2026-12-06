# Candidate search for seven uncovered queries — 6 December 2026

These are search leads, not member relevance judgments. The seven direct-source
leads are also in `review_sheet.csv` for member review; six have provisional
`pending_` IDs until ingestion. The snapshot has 2,297
cards. A candidate must have a card ID in `data/snapshot/cards.jsonl.gz`, a
working source page about that card, and a genuine match to the human query.
Paisa and the six external leads have been added to `review_sheet.csv` and
`review_sheet_readable.csv`. The six external rows have blank reviewer cells
and `Unclear` answers. A member must confirm their links and relevance.

| Query | Snapshot lead | Assessment for member review |
|---|---|---|
| personal budget tracking app | `card_418f7f2d` Paisa, <https://paisa.fyi/> | Strong lead: personal finance manager with a Budget feature. Its row is in both retrieval CSVs. `card_242ffad7` ProjectionLab is financial planning, a weaker match for expense tracking. |
| database migration for Rust | [refinery](https://github.com/rust-db/refinery) | Direct Rust migration toolkit. It is not in the snapshot yet. `card_bb8fb2b4` Rwf is only a partial framework match. |
| Ruby background job processing | [Sidekiq](https://github.com/sidekiq/sidekiq) | Direct Ruby background-job framework; not in the snapshot yet. |
| email newsletter publishing | [Buttondown](https://buttondown.com/) | Direct newsletter publishing platform; not in the snapshot yet. |
| AI assisted code review | [CodeRabbit](https://www.coderabbit.ai/) | Direct automated pull-request reviewer; not in the snapshot yet. |
| calendar scheduling for teams | [Cal.com Teams](https://cal.com/teams) | Direct team scheduling product; not in the snapshot yet. |
| local first task management | [Super Productivity](https://super-productivity.com/) | Direct offline task manager; not in the snapshot yet. `card_005f365f` [x]it! is a narrower plain-text task format. |

To locate more snapshot candidates, search the decompressed JSONL by `name`,
`summary`, and `text`, then inspect the exact card ID and open its `url`.
For missing categories, collect a real source through the normal KB ingestion
path and regenerate the snapshot before adding a candidate. Do not assign a
`Yes` label solely to satisfy the benchmark gate. The current review sheet also
needs a member check of `card_1e082241`: its link answer changed during this
review, while its note still says the link opens.

The earlier handoff count of 11 `Unclear` links is stale. At the start of this
review the current CSV had zero `Unclear` values; one `404` value was edited
concurrently. The 20 existing query rewrites had been pasted across unrelated
rows. They were restored consistently from the text already in the sheet;
members must confirm this cross-author attribution. Re-run
`python3 -m eval.retrieval.import_review --status` after the sheet is saved to
check its latest state.

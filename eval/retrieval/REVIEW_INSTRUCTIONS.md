# Review the retrieval candidates

`review_sheet.csv` contains 20 queries and 160 candidate rows. It is the input
to `python -m eval.retrieval.import_review`. The per-member draft files contain
AI suggestions and are not baseline inputs. Current reviewer names and query
rewrites in the main sheet must be confirmed by the named members; their
presence alone does not establish that a person reviewed or authored them.
`query_review_draft.csv` is a 20-row summary of the current candidate decisions.
Its 26 proposed positives and seven queries with no positive are for member
review. The blank `query_author` and `member_confirmed` cells must be completed
by the actual members. This draft is not a verified baseline or an importer
input; after review, update all eight matching rows per query in
`review_sheet.csv` and run the importer below.

For each assigned row, open `candidate_url` and check the card against the
query. Record these decisions independently:

| Column | Required entry |
|---|---|
| `link_works_yes_no_unclear` | `Yes` if the link opens the candidate page, `No` if dead or unrelated, `Unclear` if blocked or uncertain. |
| `relevant_yes_no_unclear` | `Yes` if the candidate addresses the query, otherwise `No`; use the page and card evidence, not link reachability alone. |
| `reviewer` | The name of the member who actually made that row's judgments. |
| `notes` | The reason for an uncertain link, changed destination, or candidate replacement. |
| `human_query` | A query rewrite actually authored by a member, identical on all rows for that query. |
| `query_author` | The name of that rewrite's actual author; it must also appear among the query's reviewers. |

`review_reason` is an existing draft rationale. Verify it against the source
before adopting any decision. The current sheet has no `Unclear` link answers
and no `query_author` entries. Have the members confirm their judgments and
query wording. Both members must
author queries and contribute relevance judgments.

Seven queries have no relevant candidate among the first eight results:
personal budgeting, Rust database migrations, Ruby background jobs, email
newsletters, AI code review, team calendars, and local-first tasks. Find a
genuinely relevant card in the snapshot and have a member review it. Add the
new candidate to both `review_sheet.csv` and `review_sheet_readable.csv` with
the same query and card ID; the importer rejects candidates absent from the
readable source sheet. Do not mark an unrelated result `Yes` just to satisfy
the baseline gate.

Check progress with:

```powershell
python -m eval.retrieval.import_review --status
```

When all 20 queries have member-written wording, at least one confirmed
relevant card, complete `Yes`/`No` link and relevance decisions, and recorded
reviewer and author names, run:

```powershell
python -m eval.retrieval.import_review
python -m eval.retrieval.run --write-baseline
```

The importer refuses unresolved links and missing provenance. An automated
link check or AI suggestion cannot substitute for the member decisions.

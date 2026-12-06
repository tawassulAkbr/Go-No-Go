# Review and evaluation follow-up — 4 December 2026

## Retrieval review diagnostic

The retrieval sheet still has 20 queries and 160 candidate rows. The importer
reports 160 missing link decisions, 160 missing relevance decisions, 160
missing reviewer names, 160 missing member-written query rewrites, and 160
missing query authors. Its 26 AI-suggested relevant rows remain suggestions,
not independent member judgments. Seven queries have no suggested positive
candidate among their first eight results.

`python eval/retrieval/check_links.py` checked 148 distinct URLs across those
160 rows. It found 111 URLs that opened and 19 crate registry entries confirmed
by the registry API. Six URLs were blocked or rate limited, nine had network
errors, and three returned other HTTP errors. Because automated responses can
misclassify a live page, this is a link diagnostic, not a human Yes/No review.
All 26 AI-suggested relevant rows had an opening or registry-confirmed link;
that confirms reachability only, not relevance. Raw results are in
`eval/retrieval/link_check_2026-12-04.csv`.

The review importer stopped at the first blank link decision. The retrieval
baseline runner refused the pending queries because they lack verified,
nonempty relevance labels. No human-rated baseline was written.

## Phase 12 and model runs

The candidate preparation command validated 12 persisted CARD runs with 12
distinct idea IDs and saved a private candidate file in ignored
`review-input/`. All 12 recorded verdicts are `INSUFFICIENT_EVIDENCE`.
Those IDs represent only three recurring idea descriptions: seven offline
research-note runs, four study-planner runs, and one offline-queue run. They
cannot stand in for 30 genuinely different ideas. A private
`review-input/phase12_ai_review_draft.csv` records the engine outcome,
supported-dimension count and an AI rationale for each case. It is explicitly
marked `AI_DRAFT_NOT_MEMBER_LABEL` and does not fill either member sheet.
The Phase 12 template stopped because `ids.txt` has zero reserved IDs; its
minimum is 30. Tuning stopped because the adjudicated label file is absent.

The fine-tuning dataset builder and leakage checker both stopped on the empty
reserved ID list. The three-model comparison stopped because the reviewed test
split does not exist. These are input-gate results, not training or quality
measurements. No GGUF or model comparison is claimed.

## Delivery and live state

The 14 application Deployments and three data StatefulSets were Ready during
this check. PR #39 targets `dev`, has Ayesha requested for review, and all 20
GitHub checks passed. GitHub rejected a direct push to `dev` because repository
rules require a pull request. No new ranked Discover or six-supported-score
Validate result was produced in this follow-up. The previous solo Discover
job saturated the single-node local cluster for 169 minutes without a result,
so it was not repeated as an unbounded run.

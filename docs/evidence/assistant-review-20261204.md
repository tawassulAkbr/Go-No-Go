# Assistant review of project review gates — 4 December 2026

**Reviewer:** Codex (AI assistant; not a project member)

## Follow-up after member confirmation

The member confirmed that Ayesha authored the query rewrites reviewed by
Tawassul, and Tawassul authored the rewrites reviewed by Ayesha. The CSV now
records those cross assignments. Two uncertain candidate URLs were replaced
with verified project pages: the CIA Factbook Archive's maintained repository
and the author's current Super Mail Forward article. Two more were replaced
with the project repositories for Bloom and Noms. Eleven link judgments
remain `Unclear`; the seven queries without a positive candidate still block
the baseline. The review status command now works without importing Qdrant.

This memo records a repository review. The current CSV has reviewer names
entered by the project members; this memo does not independently verify who
made each judgment or authored each query rewrite.

## Phase 6 retrieval sheet

I inspected `eval/retrieval/review_sheet.csv`, the per-member draft sheets,
`eval/retrieval/REVIEW_INSTRUCTIONS.md`, and the 4 December link-check output.
The sheet contains 20 queries and 160 candidates (eight per query). It records
26 relevant and 134 irrelevant candidates, 143 confirmed links, 11 unclear
links, and six failed or unrelated links. The reviewer column is split evenly
between Ayesha and Tawassul. The file is now comma-separated CSV, and three
previously unclear links were confirmed from their current destinations.

The relevance suggestions are generally conservative in the examples
inspected: a working URL is not treated as sufficient evidence of relevance.
For example, the OpenFreeMap card is a direct match for open-source map
hosting, while Open Logos is not. The offline-note candidates Nash and Reor
have plausible matches; the linked offline-browsing tools do not establish
research note-taking. The authentication query has several plausible API
authentication candidates, while general analytics, JSON API helpers, and
cryptographic digest libraries are not equivalent to web-app authentication.
These are recommendations based on the card descriptions and recorded
evidence; a member should still open the source and decide.

Seven queries have no AI-suggested positive among their eight results:

- personal budget tracking app
- database migration for Rust
- Ruby background job processing
- email newsletter publishing
- AI-assisted code review
- calendar scheduling for teams
- local-first task management

Do not force a positive label for these. Find and verify a genuinely relevant
card in the snapshot, or record that the candidate set needs improvement before
running a relevance baseline. The link diagnostic is only reachability
evidence; it does not prove that a page is current or that the product fits a
query. The 13 URLs needing manual link checks in the instructions should be
opened by a reviewer; blocked, timed-out, or ambiguous cases should stay
`Unclear` until resolved.

**Importer status:** the importer still cannot build a verified baseline.
Eleven link answers remain `Unclear`, and seven queries have no positive
candidate. The CSV now records the member-confirmed query authors. The
importer requires Yes/No link answers and at least one relevant candidate per
query. Its status command works without `qdrant_client`; the full retrieval
benchmark still requires that package. No baseline is claimed.

## Other review and acceptance gates

| Area | Current evidence | Review or work still required |
|---|---|---|
| Phase 12 verdict labels | `eval/labelled/ids.txt` contains no reserved IDs. The latest evidence report records 12 saved runs, all `INSUFFICIENT_EVIDENCE`, representing only three recurring idea descriptions. | Both members select at least 30 genuinely distinct completed ideas spanning GO, NO-GO, PIVOT, and INSUFFICIENT_EVIDENCE; independently label and explain them; calculate Cohen's kappa; adjudicate disagreements. The 12 repeated cases cannot satisfy this requirement. |
| Phase 8 scorer examples | No reserved Phase 12 IDs, reviewed annotation set, or train/test split is present. No model comparison evidence is claimed. | Reserve IDs first; produce the required dataset and have both members hand-check at least 60 examples; verify leakage; train/export a model on the GPU workflow; record actual comparison measurements and a non-improvement example. |
| Phase 8 deployment measurements | No released GGUF/checksum, 50-call resource sample, or `kubectl top` evidence is recorded. | Run the actual model and capture the required release and resource evidence. Do not infer performance from code or fixtures. |
| Phase 13 report and contribution record | The handoff and submission plan state that report claims, screenshot coverage, and contribution signatures remain open. | Both members verify every report claim against evidence, check the required screenshots and fresh-clone instructions, and personally complete the contribution table. |
| Verdict rules decision | `docs/decisions/001-verdict-rules.md` calls for both-member review. | Both members confirm the documented edge-case interpretations before these become final project decisions. |
| Retrieval decision | `docs/decisions/002-hybrid-retrieval.md` explicitly says the quality decision is pending. | After human labels are imported, run the benchmark and record actual Recall@5, MRR, and nDCG@10 before accepting the quality claim. |
| Scorer decision | `docs/decisions/003-finetuned-scorer.md` has pending measurements. | Review only after the checked-set comparison exists; then decide using measured accuracy, evidence-citation rate, latency, and cost. |
| Runtime acceptance | The latest handoff does not claim a ranked Discover result or six supported Validate scores. | Capture these from real runs with the required citations; fixture tests and empty/unsupported results do not count as product acceptance. |

## Checks performed for this memo

- Confirmed the current branch is `phase-11`.
- Counted 160 retrieval rows across 20 queries; 80 are assigned to each
  reviewer; all 20 queries have eight candidate rows and consistent rewrites.
- Read the current review instructions, Phase 8/12/13 plans, decision records,
  project handoff, and review-and-run evidence.
- The review status command now runs without Qdrant. No verified importer or
  baseline result is claimed while links and candidate coverage remain open.

## Scope boundary

This memo records Codex's review and the member-confirmed cross-author
assignment. It does not fill `checked_by`, independent verdict sheets,
adjudication, contribution signatures, or any other field without the named
person's decision.

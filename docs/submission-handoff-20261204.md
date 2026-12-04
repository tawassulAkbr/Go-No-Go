# Submission handoff — 4 December 2026

## Acceptance follow-up on 4 December

The live Discover citation boundary, Ideation request timeout and evidence
size, invalid Ideator citation handling, and interrupted Validate recovery were
fixed and tested in the local cluster. The measured attempts and limits are in
[`evidence/acceptance-20261204.md`](evidence/acceptance-20261204.md).

Twelve distinct completed Validate cases are preserved locally in the ignored
`review-input/` directory, with separate pending sheets for Tawassul and
Ayesha. All twelve verdicts were `INSUFFICIENT_EVIDENCE`; none is a confirmed
member label. The real Phase 12 template and fine-tuning dataset gates still
reject the missing reviewed inputs. A ranked Discover result, six supported
Validate scores, a trained GGUF, and its comparison remain unverified.

This is the measured state after PRs #37 and #38 merged into `dev` at
`75db946`. It is a review task for Tawassul and Ayesha, not a claim that
the remaining acceptance experiments are complete.

## Implemented and verified

- The local Kubernetes cluster has 14/14 application Deployments and 3/3
  data StatefulSets ready. The knowledge base reached 2,541 cards in the
  recorded Discover run. Two recurring offline queue gaps have card citations,
  as detailed in `docs/evidence/discover-20261204.md`.
- The scorer rejects model reasons that are absent from their cited evidence;
  both local output and hosted fallback go through the check. A full Validate
  run reached CARD but Critic supported 0/6 preliminary claims, and its final
  verdict was `INSUFFICIENT_EVIDENCE`. A relevance guard was then
  deployed to exclude cards lacking two idea-specific terms. The follow-up
  study-planner run `35233c53-0539-4734-a6b7-addfd6debfcc` reached CARD with
  zero pertinent cards and zero supported scores. This confirms the corpus
  lacks suitable evidence for that particular idea; the verdict correctly
  remains `INSUFFICIENT_EVIDENCE`.
- PR #38's 20 GitHub checks passed before merge. After the relevance fix,
  `ruff check libs services jobs scripts` and the full repository test command
  passed: 294 passed, 5 skipped, verdict engine coverage 100%.
- The QLoRA dataset builder, Kaggle T4 notebook, GGUF export script, model
  comparison runner, Phase 12 adjudication and tuning scripts, and Jenkins
  nightly evaluation configuration are implemented. Those scripts refuse
  missing or invalid acceptance inputs.

## Acceptance evidence still required

| Requirement | Measured state | Next action |
|---|---|---|
| Retrieval baseline | 20 queries, 160 candidate rows; all 160 human link, relevance, reviewer, query rewrite and author fields are empty. No baseline file. | Tawassul and Ayesha independently review assigned rows in `eval/retrieval/review_sheet.csv`; then run the importer and `eval.retrieval.run --write-baseline`. |
| Phase 12 | 10 saved completed Validate runs, all `INSUFFICIENT_EVIDENCE`; no reserved ID set or adjudicated export. | Gather at least 30 distinct completed ideas covering all four verdict classes, complete separate member sheets, jointly adjudicate disagreements, then run `scripts/tune.py` on the export. |
| Fine-tuning | No reviewed training split, 60 member-checked examples, trained GGUF, checksum, or three-model comparison. | Complete annotations; pass dataset and leakage guards; attach the private split to the Kaggle T4 notebook and run it; export/release the GGUF; compare base, tuned and hosted models on the checked set. |
| Discover ranking | Two cited gaps exist; no recorded ranked list of validated generated ideas. | Run the authenticated Discover Ideas path and retain ranked output and citations. |
| Full Validate | The previous run had 21 mostly unrelated cards and 0/6 supported claims. The filtered rerun had zero pertinent cards and zero supported scores. | Gather pertinent independent source evidence and rerun the full smoke until six claims are genuinely supported; retain the run and trace. |
| Jenkins nightly | `eval-labels` and `eval-baseline` ConfigMaps absent. | Populate them from the reviewed sets, run the nightly evaluation and retain the build log. |
| Submission | Core report PDF has five pages with an evidence screenshot appendix; final member review and contribution signatures are pending. | Both members verify every report claim, sign the contribution table, capture missing real result screenshots, and submit. |

## Tomorrow's member review

1. Open `eval/retrieval/REVIEW_INSTRUCTIONS.md` and fill your own assigned
   Yes/No judgments, rewritten queries and reviewer names. AI suggestions
   are beside the empty decision fields; do not copy them without checking.
2. Choose the Phase 12 idea IDs together, then complete the two separate
   sheets and the joint disagreements sheet as specified in
   `eval/labelled/README.md`.
3. Review `docs/Submission_Report_Draft.pdf` and the evidence appendix,
   correct any claim that is not demonstrated, then personally sign the
   contribution table. No signatures or independent human reviews have been
   entered on anyone's behalf.

The current repository is implemented substantially, but the submission
acceptance work above is not yet complete. Automated checks do not substitute
for measured model quality or the two members' actual review.

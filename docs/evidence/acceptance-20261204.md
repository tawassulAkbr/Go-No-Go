# Acceptance verification follow-up — 4 December 2026

## Discover

The live Analyst returned two source-cited offline-queue gaps in `niche_1`.
Both cite `card_8eaaf34f#c0` and `card_f779b57d#c0`. Gateway initially
returned 422 because it checked those recently ingested IDs against its older
bundled snapshot. Gateway now resolves exact citation IDs and quotes against
the live KB. A regression test covers a new KB card absent from the snapshot.

Subsequent authenticated Discover attempts exposed three more boundaries:
the Gateway timed out an Ideation call after eight seconds; a long Gap Analyst
request exceeded the tool service input limit; and the local Ideator returned
an unknown evidence ID. The timeout was raised for Ideation, KB excerpts were
bounded, and Ideator candidates with unknown citations are now dropped. A
ranked, validated Discover result has **not** been measured. The local model
still needs a successful evidence-citing Ideator/Gap Analyst/Skeptic run.
The durable follow-up Job `discover-ranked-retry-20261204` failed when the
single-node local cluster restarted while it and the Validate retry competed
for the CPU model. No ranked output was saved.
A subsequent solo Job `discover-ranked-sequential-20261204` remained active
for 169 minutes without producing a readable result while the local API was
repeatedly unresponsive. It was stopped to restore the single-node cluster.
This also does not establish a ranked result.
After the orphaned test pod was removed, the local k3d node was restarted to
clear the remaining CPU load. The six affected services (KB, Tools,
Ideation, Scorer, Orchestrator, Gateway) returned to their configured ready
replica counts. No further model-heavy jobs were started.

## Validate

An offline-queue idea was submitted as run
`1a675fda-cf7f-4349-b00a-84164ce4cdd1`. The KB returned six relevant
cards from GitHub and RubyGems, but the gateway connection ended during
SCORING. Orchestrator and Gateway now expose an ownership-checked `continue`
action for a persisted active run. Local Job
`resume-validate-offline-20261204` recovered this run to CARD. All six
dimensions abstained because the local scorer timed out and its hosted
fallback was unavailable; the final verdict was `INSUFFICIENT_EVIDENCE`.
This is no evidence of six Critic-supported scores. The scorer's local model
timeout was raised from 120 to 300 seconds for a new durable retry, run
`6052a8ea-f423-46e9-a23f-a625bc926618`.
That durable retry Job also failed during the single-node restart. Its final
CARD state and Critic score count were not observed, so it cannot be counted
as acceptance evidence.

## Phase 12 and model

Twelve persisted completed Validate runs were preserved privately in
`review-input/`; all twelve had `INSUFFICIENT_EVIDENCE` and distinct idea IDs.
Two blind, pending member sheets were prepared there. They are excluded from
Git and contain no member verdicts. The required 30-case, four-class,
independent/adjudicated set is absent, so threshold tuning cannot produce an
acceptance result.

There is no checked 60-example model test set, 300-example reviewed training
split, trained GGUF, checksum, or base/fine-tuned/hosted comparison. The
Kaggle notebook is prepared, but running it without those inputs would not
meet the project brief. No model result is claimed.

The actual Phase 12 template command refused to run with zero reserved IDs:
`need at least 30 reserved idea IDs; found 0`. The fine-tuning dataset builder
refused the same empty ID list, and the leakage guard reported that no
reviewed ideas were reserved. These are verified input gates, not training
or evaluation results.

## Verification

- Focused KB, Gateway, Ideation, and Orchestrator tests: 66 passed after the
  continue-action change.
- Ruff check across `libs services jobs scripts`: passed.
- Fresh full CI-equivalent backend run after the continue-action change:
  296 passed, five skipped, and four Kustomize tests failed because the
  sandbox denied access to `k8s/overlays/local`. Those four passed when
  rerun with filesystem access. Verdict engine branch coverage was 100%.

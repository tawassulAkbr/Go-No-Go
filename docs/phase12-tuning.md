# Phase 12 verdict tuning

The script uses the team's adjudicated `eval/labelled/labelled.jsonl`. It fails
when that file is absent, fewer than 30 ideas are present, or any verdict class
is missing. The checked-in Phase 11 fixture is not a substitute for labels.

```powershell
python -m scripts.tune --labels eval/labelled/labelled.jsonl --output eval/results/tuning-proposal.json
```

The seeded split keeps about 30% of each verdict class untouched while
thresholds and 5-point weight transfers are selected on the other 70%. The
objective rewards agreement and applies a five-point penalty for a `GO` where
humans chose `NO-GO`. The result gives that error separately, plus baseline and
proposal confusion matrices on both training and holdout cases. If fewer than
50 ideas are labelled, the script also reports five-fold cross-validation
spread when every verdict class has at least five examples; otherwise it
explains why the spread is unavailable.

The output is a **proposal**, not a deployed rule. Both members should inspect
the holdout false-GO count, accuracy and cross-validation spread. If a weight
preset changes, record the reason in a short decision note. Only then copy the
reviewed values into `k8s/base/config/verdict.yaml`, increment its version,
render the local overlay and rerun the evaluation, model comparison and
retrieval benchmark. Do not report a tuning gain from training-split accuracy.

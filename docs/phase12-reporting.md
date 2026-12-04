# Phase 12 result review and ConfigMap adoption

After both members produce adjudicated labels, run `scripts/tune.py` to create a
proposal. The proposal records a train/holdout split, baseline and candidate
confusion matrices, false `GO` on human `NO-GO`, and cross-validation spread.
It is not a team accuracy result until the inputs are reviewed human labels.

Render the held-out before/after JSON and standalone PNG plot:

```powershell
python scripts/phase12_report.py render --proposal eval/results/tuning-proposal.json --output-dir eval/results/phase12
```

Inspect those files and record a two-member approval JSON with `approved_by`
equal to `["m1", "m2"]`, a nonempty `rationale`, and the SHA-256 of the exact
proposal file as `proposal_sha256`. If weights changed, add `weight_rationale`
explaining the preset change. The command refuses a changed proposal, a
regressed holdout objective or false-GO count, and changes outside weights and
thresholds.

```powershell
python scripts/phase12_report.py apply --proposal eval/results/tuning-proposal.json --approval eval/labelled/tuning-approval.json --new-version w3
```

`apply` writes only `k8s/base/config/verdict.yaml`. Review that diff, render
`k8s/overlays/local`, deploy the generated ConfigMap, then rerun the target
evaluation Job, model comparison and retrieval benchmark. Save those runtime
outputs separately; the offline plots do not prove the deployed system changed.

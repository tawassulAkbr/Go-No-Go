#!/usr/bin/env bash
set -euo pipefail

namespace="${NS:-idea-validator}"
cluster_registry="${CLUSTER_REG:-k3d-idea-registry:5001}"

if [[ "$(kubectl config current-context)" != "k3d-idea-validator" ]]; then
  echo 'Refusing nightly evaluation outside k3d-idea-validator' >&2
  exit 1
fi

for configmap in eval-labels eval-baseline; do
  kubectl get configmap "$configmap" -n "$namespace" >/dev/null || {
    echo "Required reviewed ConfigMap '$configmap' is missing in namespace '$namespace'." >&2
    exit 1
  }
done
label_bytes="$(kubectl get configmap eval-labels -n "$namespace" \
  -o 'jsonpath={.data.labelled\.jsonl}' | wc -c | tr -d ' ')"
baseline_bytes="$(kubectl get configmap eval-baseline -n "$namespace" \
  -o 'jsonpath={.data.baseline\.json}' | wc -c | tr -d ' ')"
(( label_bytes > 0 )) || { echo 'eval-labels is missing data key labelled.jsonl.' >&2; exit 1; }
(( baseline_bytes > 0 )) || { echo 'eval-baseline is missing data key baseline.json.' >&2; exit 1; }

tag="$(kubectl get configmap delivery-state -n "$namespace" -o 'jsonpath={.data.tag}')"
[[ "$tag" =~ ^[0-9a-f]{7,40}$ ]] || {
  echo 'delivery-state is missing a valid last-successful SHA tag; deploy successfully first.' >&2
  exit 1
}

kubectl delete job verdict-evaluation -n "$namespace" --ignore-not-found --wait=true
sed -e "s|k3d-idea-registry:5001/evaluation:0000000|${cluster_registry}/evaluation:${tag}|g" \
  k8s/base/evaluation-job.yaml | kubectl apply -f -
bash scripts/check_eval.sh verdict-evaluation

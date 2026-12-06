#!/usr/bin/env bash
set -uo pipefail

tag="${1:?usage: rollback.sh COMMIT_SHA}"
[[ "$tag" =~ ^[0-9a-f]{7,40}$ ]] || { echo 'Tag must be a commit SHA' >&2; exit 1; }
namespace="${NS:-idea-validator}"
state_file="${RELEASE_STATE_FILE:-${WORKSPACE:-.}/.release-state/previous-tag}"

if [[ "$(kubectl config current-context 2>/dev/null || true)" != "k3d-idea-validator" ]]; then
  echo 'Refusing rollback outside k3d-idea-validator' >&2
  exit 1
fi
if [[ ! -f "$state_file" ]]; then
  echo 'No deployment attempt recorded; skipping rollback.'
  exit 0
fi

failed=0
rolled_back=()
deployments=(gateway ui profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops)
for service in "${deployments[@]}"; do
  images="$(kubectl get "deployment/${service}" -n "$namespace" \
    -o 'jsonpath={range .spec.template.spec.containers[*]}{.image}{"\n"}{end}{range .spec.template.spec.initContainers[*]}{.image}{"\n"}{end}' \
    2>/dev/null || true)"
  if ! grep -Eq "/${service}:${tag}$" <<<"$images"; then
    continue
  fi
  echo "Rolling back deployment/${service} from ${tag}."
  if kubectl rollout undo "deployment/${service}" -n "$namespace" \
    && kubectl rollout status "deployment/${service}" -n "$namespace" --timeout=180s; then
    rolled_back+=("$service")
  else
    echo "Rollback failed for deployment/${service}." >&2
    failed=1
  fi
done

if (( failed == 0 )); then
  previous_tag=''
  if [[ -f "$state_file" ]]; then previous_tag="$(cat "$state_file")"; fi
  if [[ -n "$previous_tag" ]]; then
    if kubectl create configmap delivery-state -n "$namespace" \
      --from-literal="tag=${previous_tag}" --dry-run=client -o yaml \
      | kubectl apply -f -; then
      echo "Restored delivery-state to ${previous_tag}."
    else
      echo 'Could not restore delivery-state after rollback.' >&2
      failed=1
    fi
  else
    kubectl delete configmap delivery-state -n "$namespace" --ignore-not-found || failed=1
  fi
  if ((${#rolled_back[@]})); then
    printf 'Rolled back: %s\n' "${rolled_back[*]}"
  else
    echo "No deployment was running image tag ${tag}; nothing to roll back."
  fi
else
  echo 'One or more deployments could not be rolled back; inspect rollout history.' >&2
fi
exit "$failed"

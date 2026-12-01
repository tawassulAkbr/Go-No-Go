#!/usr/bin/env bash
set -euo pipefail
namespace=idea-validator
base_url="${SMOKE_BASE_URL:-http://localhost:8080}"
[[ "$(kubectl config current-context)" == "k3d-idea-validator" ]]
deployments="$(kubectl get deployments -n "$namespace" -o name)"
statefulsets="$(kubectl get statefulsets -n "$namespace" -o name)"
deployment_count="$(printf '%s\n' "$deployments" | sed '/^$/d' | wc -l | tr -d ' ')"
statefulset_count="$(printf '%s\n' "$statefulsets" | sed '/^$/d' | wc -l | tr -d ' ')"
[[ "$deployment_count" -ge 14 && "$statefulset_count" -ge 3 ]] || {
  echo "Expected 14 deployments and 3 statefulsets; found ${deployment_count} and ${statefulset_count}" >&2
  exit 1
}
while IFS= read -r workload; do
  [[ -n "$workload" ]] && kubectl rollout status "$workload" -n "$namespace" --timeout=180s
done <<<"$deployments"
while IFS= read -r workload; do
  [[ -n "$workload" ]] && kubectl rollout status "$workload" -n "$namespace" --timeout=180s
done <<<"$statefulsets"
SMOKE_BASE_URL="$base_url" python3 scripts/smoke_gateway.py
printf '%s\n' 'Phase 2 smoke test passed'

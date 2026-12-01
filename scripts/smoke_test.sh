#!/usr/bin/env bash
set -euo pipefail
namespace=idea-validator
base_url="${SMOKE_BASE_URL:-http://localhost:8080}"
[[ "$(kubectl config current-context)" == "k3d-idea-validator" ]]
count="$(kubectl get pods -n "$namespace" --no-headers | wc -l | tr -d ' ')"
[[ "$count" -ge 17 ]] || { echo "Expected at least 17 pods, found $count" >&2; exit 1; }
kubectl wait pod --all --field-selector='status.phase!=Succeeded,status.phase!=Failed' --for=condition=Ready -n "$namespace" --timeout=180s
SMOKE_BASE_URL="$base_url" python3 scripts/smoke_gateway.py
printf '%s\n' 'Phase 2 smoke test passed'

#!/usr/bin/env bash
set -euo pipefail

job="${1:-verdict-evaluation}"
namespace="${NS:-idea-validator}"

if ! kubectl wait --for=condition=complete "job/${job}" -n "$namespace" --timeout=30m; then
  kubectl describe "job/${job}" -n "$namespace" >&2 || true
  kubectl logs "job/${job}" -n "$namespace" --all-containers=true >&2 || true
  exit 1
fi
kubectl logs "job/${job}" -n "$namespace" --all-containers=true
echo "Evaluation job ${job} passed."

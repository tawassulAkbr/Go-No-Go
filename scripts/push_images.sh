#!/usr/bin/env bash
set -euo pipefail
tag="${1:?usage: push_images.sh COMMIT_SHA}"
[[ "$tag" =~ ^[0-9a-f]{7,40}$ ]] || { echo 'Tag must be a commit SHA' >&2; exit 1; }
services=(gateway ui profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ingestion evaluation)
registry="${PUSH_REG:-${REGISTRY:-localhost:5001}}"
for service in "${services[@]}"; do
  docker push "${registry}/${service}:${tag}"
done

#!/usr/bin/env bash
set -euo pipefail

tag="${1:?usage: mark_release.sh COMMIT_SHA}"
[[ "$tag" =~ ^[0-9a-f]{7,40}$ ]] || { echo 'Tag must be a commit SHA' >&2; exit 1; }
namespace="${NS:-idea-validator}"

if [[ "$(kubectl config current-context)" != "k3d-idea-validator" ]]; then
  echo 'Refusing release marking outside k3d-idea-validator' >&2
  exit 1
fi

deployments=(gateway ui profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops)
for service in "${deployments[@]}"; do
  images="$(kubectl get "deployment/${service}" -n "$namespace" \
    -o 'jsonpath={range .spec.template.spec.containers[*]}{.image}{"\n"}{end}{range .spec.template.spec.initContainers[*]}{.image}{"\n"}{end}')"
  if ! grep -Eq "/${service}:${tag}$" <<<"$images"; then
    echo "deployment/${service} is not running release ${tag}; refusing to mark it successful." >&2
    exit 1
  fi
done

kubectl create configmap delivery-state -n "$namespace" \
  --from-literal="tag=${tag}" --dry-run=client -o yaml \
  | kubectl apply -f -
echo "Marked ${tag} as the last release whose deployment and Smoke stage passed."

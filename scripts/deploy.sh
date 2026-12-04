#!/usr/bin/env bash
set -euo pipefail

tag="${1:?usage: deploy.sh COMMIT_SHA}"
[[ "$tag" =~ ^[0-9a-f]{7,40}$ ]] || { echo 'Tag must be a commit SHA' >&2; exit 1; }
if ! cmp -s config/budgets.yaml k8s/base/config/budgets.yaml; then
  echo 'Sync config/budgets.yaml with k8s/base/config/budgets.yaml before deployment.' >&2
  exit 1
fi

namespace="${NS:-idea-validator}"
cluster_registry="${CLUSTER_REG:-k3d-idea-registry:5001}"
state_file="${RELEASE_STATE_FILE:-${WORKSPACE:-.}/.release-state/previous-tag}"
mkdir -p "$(dirname "$state_file")"
rm -f "$state_file"

if [[ "$(kubectl config current-context)" != "k3d-idea-validator" ]]; then
  echo 'Refusing deployment outside k3d-idea-validator' >&2
  exit 1
fi
if ! kubectl get secret platform-secrets -n "$namespace" >/dev/null 2>&1; then
  echo 'Create platform-secrets with POSTGRES_PASSWORD and JWT_SECRET before deployment' >&2
  exit 1
fi
for key in POSTGRES_PASSWORD JWT_SECRET; do
  if [[ -z "$(kubectl get secret platform-secrets -n "$namespace" -o "jsonpath={.data.${key}}")" ]]; then
    echo "platform-secrets is missing ${key}; create/update the secret before deployment" >&2
    exit 1
  fi
done

previous_tag="$(kubectl get configmap delivery-state -n "$namespace" -o 'jsonpath={.data.tag}' 2>/dev/null || true)"
printf '%s' "$previous_tag" > "$state_file"

kubectl kustomize k8s/overlays/local \
  | sed -e "s|k3d-idea-registry:5001/|${cluster_registry}/|g" \
        -e "s|:0000000$|:${tag}|" \
  | kubectl apply -f -

deployments=(gateway ui profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops)
for service in "${deployments[@]}"; do
  kubectl rollout status "deployment/${service}" -n "$namespace" --timeout=180s
done
for database in postgres redis qdrant; do
  kubectl rollout status "statefulset/${database}" -n "$namespace" --timeout=180s
done

echo "Deployment ${tag} rolled out in ${namespace}; release marking waits for the Smoke stage."

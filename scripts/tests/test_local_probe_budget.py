"""The low-memory k3d overlay must not restart services on one slow probe."""

import subprocess
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]


def test_local_deployments_tolerate_short_cpu_stalls():
    rendered = subprocess.check_output(
        ["kubectl", "kustomize", "k8s/overlays/local"],
        cwd=ROOT,
        text=True,
    )
    deployments = [
        resource for resource in yaml.safe_load_all(rendered)
        if resource and resource.get("kind") == "Deployment"
    ]
    assert len(deployments) == 14
    for deployment in deployments:
        for container in deployment["spec"]["template"]["spec"]["containers"]:
            for probe_name in ("readinessProbe", "livenessProbe"):
                probe = container.get(probe_name)
                if probe is None:
                    continue
                assert probe.get("timeoutSeconds", 1) >= 3, (
                    deployment["metadata"]["name"], container["name"], probe_name
                )
            live = container.get("livenessProbe")
            if live is not None:
                assert live.get("failureThreshold", 3) >= 6, (
                    deployment["metadata"]["name"], container["name"]
                )


def test_kb_has_memory_for_reranker_during_parallel_validate():
    rendered = subprocess.check_output(
        ["kubectl", "kustomize", "k8s/overlays/local"],
        cwd=ROOT,
        text=True,
    )
    kb = next(
        resource for resource in yaml.safe_load_all(rendered)
        if resource and resource.get("kind") == "Deployment"
        and resource["metadata"]["name"] == "kb"
    )
    resources = kb["spec"]["template"]["spec"]["containers"][0]["resources"]
    assert resources["limits"]["memory"] == "2Gi"


def test_local_scorer_replaces_ollama_pod_without_requesting_second_copy():
    rendered = subprocess.check_output(
        ["kubectl", "kustomize", "k8s/overlays/local"], cwd=ROOT, text=True
    )
    scorer = next(
        resource for resource in yaml.safe_load_all(rendered)
        if resource and resource.get("kind") == "Deployment"
        and resource["metadata"]["name"] == "scorer"
    )
    assert scorer["spec"]["strategy"] == {"type": "Recreate"}


def test_local_postgres_probe_tolerates_busy_single_node():
    rendered = subprocess.check_output(
        ["kubectl", "kustomize", "k8s/overlays/local"], cwd=ROOT, text=True
    )
    postgres = next(
        resource for resource in yaml.safe_load_all(rendered)
        if resource and resource.get("kind") == "StatefulSet"
        and resource["metadata"]["name"] == "postgres"
    )
    container = postgres["spec"]["template"]["spec"]["containers"][0]
    assert container["readinessProbe"]["timeoutSeconds"] >= 3
    assert container["livenessProbe"]["timeoutSeconds"] >= 3
    assert container["livenessProbe"]["failureThreshold"] >= 6

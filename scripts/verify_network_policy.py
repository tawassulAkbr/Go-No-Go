"""Check that a live k3d cluster enforces the project's M5-only egress rule."""

import subprocess
import sys
import time
from uuid import uuid4

NAMESPACE = "idea-validator"
URL = "http://example.com"


def kubectl(*args, check=True):
    result = subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=90, check=False
    )
    if check and result.returncode:
        raise RuntimeError(f"kubectl {' '.join(args[:3])} failed: {result.stderr.strip()}")
    return result


def wait_for_stable_denial(probe, *, attempts=8, pause=0):
    """Two consecutive denials are required after pod policy rules converge."""
    observed = []
    consecutive_denials = 0
    for index in range(attempts):
        allowed = probe()
        observed.append(allowed)
        consecutive_denials = 0 if allowed else consecutive_denials + 1
        if consecutive_denials == 2:
            return observed
        if index + 1 < attempts:
            time.sleep(pause)
    raise RuntimeError("ordinary pod retained external access or denial was unstable")


def start_pod(name, labels):
    kubectl(
        "run", name, "-n", NAMESPACE, "--image=busybox:1.36",
        "--restart=Never", f"--labels={labels}", "--command", "--", "sleep", "180",
    )
    kubectl(
        "wait", "-n", NAMESPACE, f"pod/{name}", "--for=condition=Ready",
        "--timeout=60s",
    )
    if kubectl("exec", "-n", NAMESPACE, name, "--", "nslookup", "example.com", check=False).returncode:
        raise RuntimeError(f"DNS failed in {name}; egress result would be inconclusive")


def can_reach_internet(name):
    return kubectl(
        "exec", "-n", NAMESPACE, name, "--", "wget", "-q", "-T", "5",
        "-O", "/dev/null", URL, check=False,
    ).returncode == 0


def verify():
    context = kubectl("config", "current-context").stdout.strip()
    if context != "k3d-idea-validator":
        raise RuntimeError(f"refusing policy probe in context {context!r}")
    names = set(kubectl("get", "networkpolicy", "-n", NAMESPACE, "-o", "name").stdout.splitlines())
    required = {
        "networkpolicy.networking.k8s.io/default-deny-egress",
        "networkpolicy.networking.k8s.io/allow-dns-and-internal",
        "networkpolicy.networking.k8s.io/allow-internet-m5",
    }
    if not required <= names:
        raise RuntimeError(f"missing network policies: {sorted(required - names)}")
    suffix = uuid4().hex[:8]
    ordinary, tools = f"egress-denied-{suffix}", f"egress-m5-{suffix}"
    created = []
    try:
        created.append(ordinary)
        start_pod(ordinary, "app=egress-probe")
        ordinary_results = wait_for_stable_denial(
            lambda: can_reach_internet(ordinary), pause=2
        )
        created.append(tools)
        start_pod(tools, "app=tools,egress=internet")
        allowed = False
        for _ in range(4):
            allowed = can_reach_internet(tools)
            if allowed:
                break
            time.sleep(2)
        if not allowed:
            raise RuntimeError("M5-labelled pod could not reach external HTTP")
        print(f"PASS: ordinary pod blocked after {len(ordinary_results)} probes; M5-labelled pod allowed")
        if any(ordinary_results):
            print("NOTE: ordinary pod had an initial policy-convergence window")
    finally:
        if created:
            kubectl("delete", "pod", *created, "-n", NAMESPACE, "--wait=false", check=False)


if __name__ == "__main__":
    try:
        verify()
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)

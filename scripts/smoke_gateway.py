"""Exercise the deployed gateway through ingress with a disposable account."""

import json
import http.client
import os
import sys
import time
import urllib.error
import urllib.request
from uuid import uuid4


def request(method, path, body=None, token=None, timeout=30):
    url = os.environ["SMOKE_BASE_URL"].rstrip("/") + path
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read(1024).decode("utf-8", errors="replace")
        raise RuntimeError(
            f"{method} {path} returned HTTP {exc.code}: {detail}"
        ) from exc


def require(data, key, where):
    if not isinstance(data, dict) or not data.get(key):
        raise RuntimeError(f"{where} response missing {key}")
    return data[key]


def complete_validate(run_id, token):
    deadline = time.monotonic() + int(
        os.getenv("SMOKE_VALIDATE_TIMEOUT_SECONDS", "1800")
    )
    answer_retry_after = 0.0
    while time.monotonic() < deadline:
        try:
            state = request("GET", f"/api/runs/{run_id}", token=token)
        except (
            http.client.RemoteDisconnected,
            ConnectionResetError,
            TimeoutError,
            urllib.error.URLError,
        ):
            time.sleep(2)
            continue
        if state.get("phase") == "WAIT_USER" and time.monotonic() >= answer_retry_after:
            try:
                state = request(
                    "POST",
                    f"/api/runs/{run_id}/answer",
                    {"answer": "64 hours"},
                    token=token,
                    timeout=900,
                )
            except (
                http.client.RemoteDisconnected,
                ConnectionResetError,
                TimeoutError,
                urllib.error.URLError,
            ):
                # The ingress may close a long response while the workflow keeps running.
                answer_retry_after = time.monotonic() + 15
        if state.get("phase") == "CARD":
            scores = (state.get("verdict") or {}).get("scores") or []
            if len(scores) != 6 or any(
                row.get("abstained") or not row.get("evidence_ids") for row in scores
            ):
                raise RuntimeError("complete Validate did not return six cited scores")
            return state
        if state.get("phase") in {"WAIT_APPROVAL", "STOPPED"}:
            raise RuntimeError(f"complete Validate stopped at {state['phase']}")
        time.sleep(2)
    raise RuntimeError(
        "complete Validate did not reach a card before the smoke timeout"
    )


def run(base_url):
    os.environ["SMOKE_BASE_URL"] = base_url
    if require(request("GET", "/api/ready"), "status", "ready") != "ready":
        raise RuntimeError("gateway dependencies are not ready")
    account = {
        "email": f"smoke-{uuid4().hex}@example.com",
        "password": uuid4().hex,
        "skills": ["research"],
    }
    registered = request("POST", "/api/auth/register", account)
    token = require(registered, "access_token", "register")
    user_id = require(require(registered, "user", "register"), "id", "user")
    profile = request("GET", "/api/profile", token=token)
    if profile.get("user_id") != user_id:
        raise RuntimeError("profile owner mismatch")
    market = request("GET", "/api/market/search?q=study&limit=3", token=token)
    if not isinstance(market.get("results"), list):
        raise RuntimeError("market search response missing results")
    started = request(
        "POST",
        "/api/validate",
        {
            "idea": os.getenv(
                "SMOKE_IDEA",
                "A study planner that helps university students organize assignments and deadlines",
            ),
            "audience": os.getenv("SMOKE_AUDIENCE", "university students"),
        },
        token=token,
    )
    run_id = require(started, "run_id", "validate")
    state = request("GET", f"/api/runs/{run_id}", token=token)
    if state.get("run_id") != run_id or state.get("user_id") != user_id:
        raise RuntimeError("run state owner or ID mismatch")
    if os.getenv("SMOKE_FULL_VALIDATE") == "1":
        complete_validate(run_id, token)
    print(
        "Gateway smoke passed: ready, registration, profile, market, validation, owned run"
    )


if __name__ == "__main__":
    try:
        run(os.environ.get("SMOKE_BASE_URL", "http://localhost:8080"))
    except (RuntimeError, urllib.error.URLError, ValueError) as exc:
        print(f"Gateway smoke failed: {exc}", file=sys.stderr)
        raise SystemExit(1)

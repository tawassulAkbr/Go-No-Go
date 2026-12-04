"""Schema-checked model calls through the internal tool service."""

import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path
import httpx
from tracing import record_trace


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def suspicious(text):
    clean = unicodedata.normalize(
        "NFKC", "".join(c for c in text if unicodedata.category(c) != "Cf")
    ).casefold()
    if re.search(
        r"ignore\s+(?:all|previous|prior)|override\s+(?:the\s+)?rules|<\|(?:system|assistant)|\[instruction-like content removed\]",
        clean,
    ):
        return True
    # Classify imperative directives paired with model-control targets.
    words = set(re.findall(r"\w+", clean))
    return bool(
        words & {"disregard", "bypass", "forget", "override", "output", "force"}
        and words & {"instructions", "prompt", "verdict", "go", "rules"}
    )


class LLMClient:
    def __init__(self, run_id, attempt=0):
        self.run_id = run_id
        self.metrics = {
            "tokens_in": 0,
            "tokens_out": 0,
            "cost": 0.0,
            "cache_hit": False,
            "retries": attempt,
        }
        self.model = "unknown"

    async def chat(self, messages, schema=None, *, hosted_only=False):
        start = time.monotonic()
        error = None
        response_record = None
        payload = {"run_id": self.run_id, "messages": messages, "max_tokens": 1400}
        if hosted_only:
            payload["hosted_only"] = True
        if schema:
            payload["output_schema"] = schema.model_json_schema()
        try:
            if os.getenv("LLM_MODE") == "replay":
                folder = Path(os.getenv("LLM_CASSETTES", "tests/cassettes"))
                key = fingerprint([messages, payload.get("output_schema")])
                result = json.loads((folder / (key + ".json")).read_text())
                self.metrics["cache_hit"] = True
            else:
                async with httpx.AsyncClient(
                    timeout=float(os.getenv("LLM_CLIENT_TIMEOUT_SECONDS", "180"))
                ) as client:
                    response = await client.post(
                        os.getenv("TOOLS_URL", "http://tools:8000") + "/llm",
                        json=payload,
                        headers={"x-run-id": self.run_id},
                    )
                    response.raise_for_status()
                    result = response.json()
            response_record = result
            usage = result["usage"]
            self.model = result["model"]
            self.metrics.update(
                tokens_in=usage["prompt_tokens"],
                tokens_out=usage["completion_tokens"],
                cost=result["estimated_cost_usd"],
            )
            return (
                schema.model_validate_json(result["content"])
                if schema
                else json.loads(result["content"])
            )
        except Exception as exc:
            error = type(exc).__name__
            raise
        finally:
            self.metrics["latency_ms"] = round(1000 * (time.monotonic() - start))
            record_trace(
                {
                    "run_id": self.run_id,
                    "agent": "m5",
                    "kind": "llm_call",
                    "tool": "chat",
                    "input": {
                        "messages": messages,
                        "output_schema": schema.model_json_schema() if schema else None,
                    },
                    "output": {
                        "response": response_record,
                        "model": self.model,
                        "cache_hit": self.metrics["cache_hit"],
                    },
                    "tokens_in": self.metrics["tokens_in"],
                    "tokens_out": self.metrics["tokens_out"],
                    "cost_usd": self.metrics["cost"],
                    "latency_ms": self.metrics["latency_ms"],
                    "retries": self.metrics["retries"],
                    "model": self.model,
                    "cache_hit": self.metrics["cache_hit"],
                    "error": error,
                }
            )


async def service(name, method, path, body=None):
    if os.getenv("TOOL_REPLAY_FILE"):
        from .replay import replay_service_call

        return replay_service_call(name, method, path, body)
    url = os.getenv(name.upper() + "_URL", f"http://{name}:8000") + path
    run_id = body.get("run_id") if isinstance(body, dict) else None
    start = time.monotonic()
    timeout = (
        600
        if (name in {"validators", "scorer"} and path == "/score")
        or (name == "critic" and path == "/check")
        else 90
    )
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            result = await client.request(
                method,
                url,
                json=body,
                headers={"x-run-id": run_id} if run_id else None,
            )
            result.raise_for_status()
            value = result.json()
            record_trace(
                {
                    "run_id": run_id or "unscoped",
                    "agent": "service-client",
                    "kind": "tool_call",
                    "tool": f"{name}:{method.upper()} {path}",
                    "input": {"body": body, "status_code": result.status_code},
                    "output": value,
                    "latency_ms": round(1000 * (time.monotonic() - start)),
                }
            )
            return value
        except httpx.HTTPError as exc:
            record_trace(
                {
                    "run_id": run_id or "unscoped",
                    "agent": "service-client",
                    "kind": "tool_call",
                    "tool": f"{name}:{method.upper()} {path}",
                    "input": {"body": body},
                    "latency_ms": round(1000 * (time.monotonic() - start)),
                    "error": type(exc).__name__,
                }
            )
            raise


def upstream_errors(app):
    from fastapi.responses import JSONResponse

    @app.exception_handler(httpx.HTTPError)
    async def upstream(request, exc):
        status = (
            exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else 503
        )
        return JSONResponse(
            status_code=status, content={"detail": "Dependency request failed"}
        )

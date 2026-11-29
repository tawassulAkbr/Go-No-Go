"""Schema-checked model calls through the internal tool service."""

import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path
import httpx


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

    async def chat(self, messages, schema=None):
        start = time.monotonic()
        payload = {"run_id": self.run_id, "messages": messages, "max_tokens": 1400}
        if schema:
            payload["output_schema"] = schema.model_json_schema()
        try:
            if os.getenv("LLM_MODE") == "replay":
                folder = Path(os.getenv("LLM_CASSETTES", "tests/cassettes"))
                key = fingerprint([messages, payload.get("output_schema")])
                result = json.loads((folder / (key + ".json")).read_text())
                self.metrics["cache_hit"] = True
            else:
                async with httpx.AsyncClient(timeout=35) as client:
                    response = await client.post(
                        os.getenv("TOOLS_URL", "http://tools:8000") + "/llm",
                        json=payload,
                    )
                    response.raise_for_status()
                    result = response.json()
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
        finally:
            self.metrics["latency_ms"] = round(1000 * (time.monotonic() - start))
            print(
                json.dumps(
                    {
                        "run_id": self.run_id,
                        "kind": "decision",
                        "step": "model_call",
                        **self.metrics,
                    }
                )
            )


async def service(name, method, path, body=None):
    url = os.getenv(name.upper() + "_URL", f"http://{name}:8000") + path
    async with httpx.AsyncClient(timeout=90) as client:
        result = await client.request(method, url, json=body)
        result.raise_for_status()
        return result.json()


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

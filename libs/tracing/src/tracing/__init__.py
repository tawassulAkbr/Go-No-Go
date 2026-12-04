"""Fail-open stdout and batched M13 tracing helpers."""

import contextvars
import json
import os
import queue
import re
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from itertools import count
from typing import Any, Iterator
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import uuid4

_step_ids = count(1)
_parent_step: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "trace_parent_step", default=None
)
_pending: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=2048)
_worker_lock = threading.Lock()
_worker: threading.Thread | None = None
_REDACT = re.compile(
    r"password|secret|token(?:$|[_-])|authorization|api.?key|credential|email|user_id",
    re.I,
)
_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")


def _safe(value: Any, key: str = "", depth: int = 0) -> Any:
    if _REDACT.search(key):
        return "[REDACTED]"
    if depth > 5:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        return {
            str(k)[:100]: _safe(v, str(k), depth + 1)
            for k, v in list(value.items())[:50]
        }
    if isinstance(value, (list, tuple)):
        return [_safe(item, key, depth + 1) for item in value[:50]]
    if isinstance(value, str):
        return _EMAIL.sub("[REDACTED_EMAIL]", value)[:2048]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:256]


def _send_batches() -> None:
    endpoint = os.getenv("AGENTOPS_TRACE_URL", os.getenv("TRACE_URL", ""))
    while endpoint:
        try:
            first = _pending.get(timeout=1)
        except queue.Empty:
            continue
        records = [first]
        while len(records) < 100:
            try:
                records.append(_pending.get_nowait())
            except queue.Empty:
                break
        try:
            body = json.dumps({"records": records}, separators=(",", ":")).encode()
            request = Request(
                endpoint,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=2) as response:
                if response.status >= 300:
                    raise URLError(f"AgenticOps returned HTTP {response.status}")
        except (OSError, URLError, TimeoutError) as exc:
            print(
                f"AgenticOps trace delivery failed open: {type(exc).__name__}",
                file=sys.stderr,
            )
        finally:
            for _ in records:
                _pending.task_done()


def _start_worker() -> None:
    global _worker
    if not os.getenv("AGENTOPS_TRACE_URL", os.getenv("TRACE_URL", "")):
        return
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(
                target=_send_batches, name="agentops-trace", daemon=True
            )
            _worker.start()


def record_trace(record: dict[str, Any]) -> None:
    """Print every event and enqueue it for M13 without blocking the request path."""
    safe = _safe(record)
    safe.setdefault("step_id", next(_step_ids))
    safe.setdefault("parent_step", _parent_step.get())
    safe.setdefault("ts", datetime.now(timezone.utc).isoformat())
    safe.setdefault("tokens_in", 0)
    safe.setdefault("tokens_out", 0)
    safe.setdefault("cost_usd", 0.0)
    safe.setdefault("latency_ms", 0)
    safe.setdefault("retries", 0)
    safe.setdefault("cache_hit", False)
    safe.setdefault("input", None)
    safe.setdefault("output", None)
    safe.setdefault("tool", None)
    safe.setdefault("model", None)
    safe.setdefault("error", None)
    print(json.dumps(safe, sort_keys=True, separators=(",", ":")))
    if os.getenv("AGENTOPS_TRACE_URL", os.getenv("TRACE_URL", "")):
        _start_worker()
        try:
            _pending.put_nowait(safe)
        except queue.Full:
            print(
                "AgenticOps trace queue full; event retained in stdout only",
                file=sys.stderr,
            )


@contextmanager
def trace_step(
    run_id: str,
    agent: str,
    step: str,
    *,
    input: Any = None,
    output: Any = None,
) -> Iterator[None]:
    step_id = next(_step_ids)
    token = _parent_step.set(step_id)
    start = time.perf_counter()
    error = None
    try:
        yield
    except Exception as exc:
        error = type(exc).__name__
        raise
    finally:
        _parent_step.reset(token)
        record_trace(
            {
                "run_id": run_id,
                "step_id": step_id,
                "parent_step": token.old_value
                if token.old_value is not contextvars.Token.MISSING
                else None,
                "agent": agent,
                "step": step,
                "kind": "decision",
                "input": input,
                "output": output,
                "latency_ms": round((time.perf_counter() - start) * 1000),
                "error": error,
            }
        )


def instrument_fastapi(app: Any, agent: str) -> Any:
    """Trace request-level decisions for FastAPI services using the shared library."""
    from starlette.middleware.base import BaseHTTPMiddleware

    class TraceRequests(BaseHTTPMiddleware):
        async def dispatch(self, request: Any, call_next: Any) -> Any:
            started = time.perf_counter()
            if request.url.path in {"/health", "/ready", "/metrics"}:
                return await call_next(request)
            run_id = request.headers.get("x-run-id") or str(uuid4())
            status = 500
            error = None
            try:
                response = await call_next(request)
                status = response.status_code
                return response
            except Exception as exc:
                error = type(exc).__name__
                raise
            finally:
                record_trace(
                    {
                        "run_id": run_id,
                        "agent": agent,
                        "kind": "decision",
                        "tool": f"{request.method} {request.url.path}",
                        "input": {"method": request.method, "path": request.url.path},
                        "output": {"status_code": status},
                        "latency_ms": round(1000 * (time.perf_counter() - started)),
                        "error": error,
                    }
                )

    app.add_middleware(TraceRequests)
    return app

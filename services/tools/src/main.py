import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from fastapi import HTTPException, Response
from fastapi import FastAPI
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from redis.exceptions import RedisError
from prometheus_client import Counter
from pydantic import BaseModel, Field, model_validator
from redis import Redis
from tracing import instrument_fastapi

from .connectors import CONNECTORS, Params, Request
from .sanitize import clean, wrapped

app = FastAPI(title="Tool layer")
config = Path(os.getenv("CONFIG_DIR", "config"))
limits = json.loads((config / "budgets.yaml").read_text())
domains = set(json.loads((config / "tool_domains.json").read_text()))
UA = "GoNoGoResearch/1.0 (+https://github.com/tawassulAkbr/Go-No-Go)"
blocked = Counter("blocked_injections", "Fetched fields with instruction-like content")
tokens = Counter("hosted_llm_tokens", "Hosted model token usage", ["kind"])
cost = Counter("hosted_llm_cost_usd", "Estimated hosted model cost in USD")
storage = Redis.from_url(
    os.getenv("REDIS_URL", "redis://redis:6379"),
    decode_responses=True,
    socket_timeout=3,
)
client = httpx.Client(timeout=15, headers={"User-Agent": UA}, follow_redirects=False)
BUCKET = """
local t=redis.call('TIME')
local now=tonumber(t[1])+tonumber(t[2])/1000000
local prev=redis.call('HMGET',KEYS[1],'balance','last')
local balance=math.min(ARGV[1],tonumber(prev[1] or ARGV[1])+(now-tonumber(prev[2] or now))*ARGV[2])
if balance<1 then return 0 end
redis.call('HSET',KEYS[1],'balance',balance-1,'last',now)
redis.call('EXPIRE',KEYS[1],60)
return 1
"""
RESERVE = """
local run_used=tonumber(redis.call('GET',KEYS[1]) or '0')
local day_used=tonumber(redis.call('GET',KEYS[2]) or '0')
if run_used+tonumber(ARGV[2])>tonumber(ARGV[1]) or day_used+tonumber(ARGV[2])>tonumber(ARGV[3]) then return 0 end
redis.call('INCRBY',KEYS[1],ARGV[2])
redis.call('INCRBY',KEYS[2],ARGV[2])
redis.call('EXPIRE',KEYS[1],86400)
redis.call('EXPIRE',KEYS[2],172800)
return 1
"""


def daily_budget_key(key):
    group = key.split(":", 1)[0]
    budget_name = {
        "pages": "pages_per_day",
        "llm-budget": "llm_tokens_per_day",
        "cost-micro": "cost_micro_per_day",
    }.get(group)
    if budget_name is None:
        raise ValueError("unknown budget group")
    day = datetime.now(timezone.utc).date().isoformat()
    return f"budget-day:{budget_name}:{day}"


def reserve(key, amount, limit, daily_limit=None):
    multiplier = int(storage.get("budget-allowance:" + key.split(":", 1)[1]) or 1)
    daily_key = daily_budget_key(key)
    if daily_limit is None:
        daily_limit = limits.get(
            {
                "pages": "pages_per_day",
                "llm-budget": "llm_tokens_per_day",
                "cost-micro": "cost_micro_per_day",
            }[key.split(":", 1)[0]],
            limit * 10,
        )
    accepted = storage.eval(
        RESERVE, 2, key, daily_key, limit * multiplier, amount, daily_limit
    )
    if not accepted:
        raise HTTPException(402, "Run or daily budget exceeded")
    return daily_key


def adjust_reservation(key, daily_key, amount):
    storage.incrby(key, amount)
    storage.incrby(daily_key, amount)


def domain(url):
    try:
        u = urlsplit(url)
        if (
            u.scheme == "https"
            and u.hostname in domains
            and u.port in (None, 443)
            and not u.username
            and not u.password
        ):
            return u.hostname
    except ValueError:
        pass
    raise HTTPException(403, "Domain unavailable")


def rate(host):
    if not storage.eval(
        BUCKET, 1, "rate:" + host, limits["burst"], limits["requests_per_second"]
    ):
        raise HTTPException(429, "Domain rate limit", headers={"Retry-After": "1"})


def read_remote(req, cap, timeout=None):
    try:
        with client.stream(
            "POST" if req.body is not None else "GET",
            req.url,
            headers=req.headers,
            json=req.body,
            **({"timeout": timeout} if timeout is not None else {}),
        ) as r:
            buf = bytearray()
            for chunk in r.iter_bytes(chunk_size=16384):
                remaining = cap - len(buf)
                buf.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    return r.status_code, bytes(buf), True, r.headers
            return r.status_code, bytes(buf), False, r.headers
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Source connection failed") from exc


def robots(url, host):
    key = "robots:" + host
    rules = storage.get(key)
    if rules is None:
        rate(host)
        status, body, cut, _ = read_remote(
            Request(f"https://{host}/robots.txt"), 512000
        )
        if status in (404, 410):
            rules = ""
        elif status == 200 and not cut:
            rules = body.decode(errors="replace")
        elif status in (401, 403):
            rules = "User-agent: *\nDisallow: /"
        else:
            raise HTTPException(503, "Robots policy unavailable")
        storage.setex(key, 3600, rules)
    parser = RobotFileParser()
    parser.parse(rules.splitlines())
    if not parser.can_fetch(UA, url):
        raise HTTPException(403, "Robots policy disallows resource")


class Fetch(BaseModel):
    url: str | None = None
    connector: (
        Literal[
            "hn", "hackernews", "github", "producthunt", "reddit", "crates", "rubygems"
        ]
        | None
    ) = None
    params: Params = Field(default_factory=Params)
    run_id: str = Field(min_length=1, max_length=128)
    purpose: str = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def selection(self):
        if bool(self.url) == bool(self.connector):
            raise ValueError("Supply one URL or connector")
        return self


def source_response(req, run_id, host):
    for attempt in range(3):
        if attempt:
            rate(host)
        reserve("pages:" + run_id, 1, limits["pages_per_run"])
        status, body, cut, headers = read_remote(req, limits["max_bytes"])
        if status == 200:
            return body, cut
        if status != 429 and status < 500:
            break
        if attempt < 2:
            delay = headers.get("Retry-After", "")
            if delay and (not delay.isdigit() or int(delay) > 8):
                break
            time.sleep(max(2**attempt, int(delay or 0)))
    raise HTTPException(429 if status == 429 else 502, "Upstream resource unavailable")


@app.post("/fetch")
def fetch(body: Fetch, response: Response):
    source = "hn" if body.connector == "hackernews" else body.connector
    connector = CONNECTORS.get(source)
    search = body.params.operation == "search"
    req = (
        (connector.search(body.params) if search else connector.get(body.params))
        if connector
        else Request(body.url)
    )
    host = domain(req.url)
    robots(req.url, host)
    rate(host)
    key = (
        "fetch:"
        + hashlib.sha256(
            json.dumps(
                [source, body.params.operation, req.url, req.body], sort_keys=True
            ).encode()
        ).hexdigest()
    )
    if cached := storage.get(key):
        response.headers["X-Cache"] = "HIT"
        return json.loads(cached)
    raw, cut = source_response(req, body.run_id, host)
    label = source or host
    result = {
        "source": label,
        "url": req.url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    suspected = False
    if connector and search:
        try:
            rows, cursor = connector.results(json.loads(raw))
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(502, "Incomplete connector response") from exc
        items = []
        for row in rows:
            url = row.get("url") or ""
            if not url.startswith(("https://", "http://")):
                continue
            for field in ("name", "summary"):
                row[field], flag = clean(row[field] or "")
                suspected |= flag
            tags = [clean(tag) for tag in row["niche_tags"]]
            row["niche_tags"] = [tag for tag, flag in tags if not flag and tag]
            suspected |= any(flag for _, flag in tags)
            items.append(row)
        result.update(
            items=items,
            cursor=cursor,
            content=wrapped(json.dumps(items, ensure_ascii=False), label),
        )
    else:
        text, suspected = clean(raw.decode(errors="replace"))
        result["content"] = wrapped(text, label)
    if suspected:
        blocked.inc()
    result["flags"] = {"injection_suspected": suspected, "truncated": cut}
    storage.setex(key, 900, json.dumps(result))
    response.headers["X-Cache"] = "MISS"
    return result


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(max_length=16000)


class LLM(BaseModel):
    run_id: str = Field(min_length=1, max_length=128)
    messages: list[Message] = Field(min_length=1, max_length=20)
    output_schema: dict | None = None
    max_tokens: int = Field(default=256, ge=1, le=2048)
    provider: Literal["ollama", "openai", "xai"] | None = None
    hosted_only: bool = False


def _ollama_base() -> str | None:
    base = os.getenv("OLLAMA_BASE_URL", "").rstrip("/")
    if not base:
        return None
    try:
        parsed = urlsplit(base)
        if (
            parsed.scheme not in {"http", "https"}
            or parsed.hostname
            not in {
                "ollama",
                "scorer",
                "host.docker.internal",
                "host.k3d.internal",
                "localhost",
                "127.0.0.1",
            }
            or parsed.port not in (None, 11434)
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            return None
    except ValueError:
        return None
    return base if parsed.path.endswith("/v1") else base + "/v1"


def _provider_settings(name: str):
    if name == "ollama":
        return ("", (0.0, 0.0)) if _ollama_base() else None
    prefix = "OPENAI" if name == "openai" else "XAI"
    api_key = os.getenv(f"{prefix}_API_KEY") or (
        os.getenv("LLM_API_KEY") if name == "openai" else None
    )
    input_price = os.getenv(f"{prefix}_INPUT_USD_PER_MILLION") or (
        os.getenv("LLM_INPUT_USD_PER_MILLION") if name == "openai" else None
    )
    output_price = os.getenv(f"{prefix}_OUTPUT_USD_PER_MILLION") or (
        os.getenv("LLM_OUTPUT_USD_PER_MILLION") if name == "openai" else None
    )
    if not api_key or not input_price or not output_price:
        return None
    try:
        rates = float(input_price), float(output_price)
    except ValueError as exc:
        raise HTTPException(503, "Model pricing invalid") from exc
    if min(rates) < 0:
        raise HTTPException(503, "Model pricing invalid")
    return api_key, rates


def _provider_request(name: str, body: LLM, api_key: str):
    messages = [m.model_dump() for m in body.messages]
    if name == "ollama":
        base = _ollama_base()
        assert base is not None
        url = base + "/chat/completions"
        payload = {
            "model": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b-instruct"),
            "messages": messages,
            "max_tokens": body.max_tokens,
        }
        if body.output_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "result", "schema": body.output_schema},
            }
        return Request(url, {}, payload)
    if name == "xai":
        url = "https://api.x.ai/v1/responses"
        payload = {
            "model": os.getenv("XAI_MODEL", "grok-4.7"),
            "input": messages,
            "max_output_tokens": body.max_tokens,
        }
        if body.output_schema:
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "result",
                    "schema": body.output_schema,
                }
            }
    else:
        url = "https://api.openai.com/v1/chat/completions"
        payload = {
            "model": os.getenv("OPENAI_MODEL", os.getenv("LLM_MODEL", "gpt-4o-mini")),
            "messages": messages,
            "max_tokens": body.max_tokens,
        }
        if body.output_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "result", "schema": body.output_schema},
            }
    return Request(url, {"Authorization": f"Bearer {api_key}"}, payload)


def _provider_result(name: str, raw: bytes):
    result = json.loads(raw)
    usage = result["usage"]
    if name == "xai":
        content = "".join(
            part["text"]
            for item in result["output"]
            if item.get("type") == "message"
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        )
        usage = {
            "prompt_tokens": usage["input_tokens"],
            "completion_tokens": usage["output_tokens"],
            "total_tokens": usage["total_tokens"],
        }
    else:
        content = result["choices"][0]["message"]["content"]
    if not isinstance(content, str) or not content:
        raise ValueError("Empty model response")
    return result["model"], content, usage


@app.post("/llm")
def llm(body: LLM):
    from math import ceil

    configured = (
        [body.provider]
        if body.provider
        else os.getenv("LLM_PROVIDER_ORDER", "ollama,openai,xai").split(",")
    )
    providers = [
        name.strip()
        for name in configured
        if name.strip() in ("ollama", "openai", "xai")
        and (not body.hosted_only or name.strip() != "ollama")
    ]
    if not providers:
        raise HTTPException(503, "No model provider configured")
    attempted = False
    for name in providers:
        settings = _provider_settings(name)
        if settings is None:
            continue
        attempted = True
        api_key, (rate_in, rate_out) = settings
        req = _provider_request(name, body, api_key)
        if name != "ollama":
            rate(domain(req.url))
        upper = len(json.dumps(req.body).encode()) + body.max_tokens + 128
        key = "llm-budget:" + body.run_id
        cost_key = "cost-micro:" + body.run_id
        ceiling = ceil((upper - body.max_tokens) * rate_in + body.max_tokens * rate_out)
        tokens_day_key = reserve(key, upper, limits["llm_tokens_per_run"])
        try:
            cost_day_key = reserve(
                cost_key, ceiling, limits.get("cost_micro_per_run", 100000)
            )
        except HTTPException:
            adjust_reservation(key, tokens_day_key, -upper)
            raise
        try:
            status, raw, cut, _ = read_remote(
                req,
                limits["max_bytes"],
                timeout=float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
                if name == "ollama"
                else None,
            )
            if status != 200 or cut:
                raise ValueError("Hosted model unavailable")
            model, content, usage = _provider_result(name, raw)
        except (HTTPException, ValueError, KeyError, IndexError, TypeError):
            adjust_reservation(key, tokens_day_key, -upper)
            adjust_reservation(cost_key, cost_day_key, -ceiling)
            continue
        actual = usage["total_tokens"]
        adjust_reservation(key, tokens_day_key, actual - upper)
        for kind in ("prompt_tokens", "completion_tokens"):
            tokens.labels(kind).inc(usage[kind])
        estimate = (
            usage["prompt_tokens"] * rate_in + usage["completion_tokens"] * rate_out
        ) / 1e6
        adjust_reservation(cost_key, cost_day_key, ceil(estimate * 1e6) - ceiling)
        cost.inc(estimate)
        return {
            "content": content,
            "model": model,
            "provider": name,
            "usage": usage,
            "estimated_cost_usd": estimate,
        }
    raise HTTPException(
        502 if attempted else 503,
        "Configured model providers unavailable"
        if attempted
        else "No configured model provider credentials or pricing",
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": "tools"}


@app.get("/ready")
def ready():
    try:
        storage.ping()
    except RedisError as exc:
        raise HTTPException(503, "Tool cache unavailable") from exc
    return {"status": "ready", "service": "tools"}


@app.get("/llm/ready")
def llm_ready():
    ready()
    providers = [
        name.strip()
        for name in os.getenv("LLM_PROVIDER_ORDER", "ollama,openai,xai").split(",")
    ]
    configured = [
        (name, settings)
        for name in providers
        if name in ("ollama", "openai", "xai")
        if (settings := _provider_settings(name)) is not None
    ]
    if not configured:
        raise HTTPException(
            503, "Model credentials, pricing or local endpoint unavailable"
        )
    probes = []
    for name, (api_key, _) in configured:
        model = (
            os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b-instruct")
            if name == "ollama"
            else os.getenv("XAI_MODEL", "grok-4.7")
            if name == "xai"
            else os.getenv("OPENAI_MODEL", os.getenv("LLM_MODEL", "gpt-4o-mini"))
        )
        probes.append(
            (name, api_key, model, _ollama_base() if name == "ollama" else "")
        )
    cache_key = "llm-ready:" + hashlib.sha256(json.dumps(probes).encode()).hexdigest()
    cached = storage.get(cache_key)
    if cached and any(name == cached for name, *_ in probes):
        return {"status": "ready", "service": "llm", "provider": cached}
    for name, api_key, model, base in probes:
        if name == "ollama":
            assert base is not None
            url = base.removesuffix("/v1") + "/api/show"
        else:
            host = "api.x.ai" if name == "xai" else "api.openai.com"
            url = f"https://{host}/v1/models/{quote(model, safe='')}"
        try:
            response = (
                client.post(url, json={"model": model}, timeout=3)
                if name == "ollama"
                else client.get(
                    url, headers={"Authorization": f"Bearer {api_key}"}, timeout=3
                )
            )
            if response.is_success:
                storage.setex(cache_key, 30, name)
                return {"status": "ready", "service": "llm", "provider": name}
        except httpx.HTTPError:
            continue
    raise HTTPException(503, "Configured model providers unavailable")


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


instrument_fastapi(app, "tools")

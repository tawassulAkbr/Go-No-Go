import asyncio
import json
from pathlib import Path

import httpx
import pytest

from services.scorer.src import main

RUBRICS = Path(__file__).resolve().parents[3] / "rubrics"
EVIDENCE = [
    {
        "evidence_id": "card_a#c0",
        "card_id": "card_a",
        "quote": "Users report repeated delays.",
    }
]


def request(group="demand"):
    return main.ScoreRequest(
        group=group,
        run_id="run-test",
        idea="A tool for repeated delays",
        evidence=EVIDENCE,
        features={"n_sources": 1},
    )


def test_local_prompt_bounds_long_evidence_without_losing_citation(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    task = request()
    task.evidence = [
        {
            "evidence_id": "card_a#c0",
            "card_id": "card_a",
            "source": "github",
            "url": "https://example.org/full-record",
            "quote": "Users need offline notes. " + "More detail. " * 160,
        }
    ]

    user = json.loads(main._messages(task)[1]["content"])
    excerpt = user["evidence"][0]
    assert excerpt["evidence_id"] == "card_a#c0"
    assert excerpt["card_id"] == "card_a"
    assert excerpt["source"] == "github"
    assert excerpt["quote"].startswith("Users need offline notes.")
    assert len(excerpt["quote"]) <= 500
    assert "url" not in excerpt
    assert len(task.evidence[0]["quote"]) > len(excerpt["quote"])


def test_local_prompt_requires_critic_verifiable_reasons(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))

    system = main._messages(request())[0]["content"]

    assert "exact, self-contained sentence" in system
    assert "Critic verifies this sentence independently" in system


@pytest.mark.asyncio
async def test_valid_local_result_is_schema_and_citation_checked(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))

    async def completion(_, _schema):
        return '{"demand_pain":{"score":3,"confidence":0.7,"evidence_ids":["card_a#c0"],"reason":"Users report repeated delays."}}'

    monkeypatch.setattr(main, "_local_completion", completion)
    result = await main.score_group(request())
    assert result["scores"][0]["dimension"] == "demand_pain"
    assert result["usage"]["fallback"] is False
    assert result["scores"][0]["evidence_ids"] == ["card_a#c0"]


@pytest.mark.asyncio
async def test_invalid_local_output_retries_then_uses_hosted_fallback(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    attempts = 0

    async def completion(_, _schema):
        nonlocal attempts
        attempts += 1
        return "not json"

    class Hosted:
        model = "hosted-test"
        metrics = {"cost": 0.01, "latency_ms": 12}

    async def hosted(*_):
        return (
            main.SCHEMAS["demand"].model_validate_json(
                '{"demand_pain":{"score":2,"confidence":0.5,"evidence_ids":["card_a#c0"],"reason":"Only one report is available."}}'
            ),
            Hosted(),
        )

    monkeypatch.setattr(main, "_local_completion", completion)
    monkeypatch.setattr(main, "_hosted_fallback", hosted)
    result = await main.score_group(request())
    assert attempts == 2
    assert result["usage"]["fallback"] is True
    assert result["scores"][0]["model"] == "hosted-test"


@pytest.mark.asyncio
async def test_invalid_local_reason_gets_corrective_retry(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    calls = []

    async def completion(messages, _schema):
        calls.append(messages)
        reason = (
            "Users report repeated delays."
            if len(calls) == 2
            else "The delays make the product commercially viable."
        )
        return json.dumps({
            "demand_pain": {
                "score": 3,
                "confidence": 0.7,
                "evidence_ids": ["card_a#c0"],
                "reason": reason,
            }
        })

    async def hosted(*_):
        raise AssertionError("a corrected local response should not fall back")

    monkeypatch.setattr(main, "_local_completion", completion)
    monkeypatch.setattr(main, "_hosted_fallback", hosted)
    result = await main.score_group(request())
    assert len(calls) == 2
    assert len(calls[0]) == 2
    assert "previous response failed validation" in calls[1][-1]["content"]
    assert result["usage"]["fallback"] is False
    assert result["scores"][0]["reason"] == "Users report repeated delays."


@pytest.mark.asyncio
async def test_local_output_with_unretrieved_evidence_is_rejected(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))

    async def completion(_, _schema):
        return '{"demand_pain":{"score":3,"confidence":0.7,"evidence_ids":["invented#c0"],"reason":"Unsupported citation."}}'

    async def hosted(*_):
        raise AssertionError("invalid local citation should fail over only after retry")

    monkeypatch.setattr(main, "_local_completion", completion)
    monkeypatch.setattr(main, "_hosted_fallback", hosted)
    with pytest.raises(Exception):
        await main.score_group(request())


def test_competition_duplicate_requires_a_known_card():
    with pytest.raises(ValueError, match="not supplied"):
        main._validate_content(
            '{"competition":{"score":2,"confidence":0.6,"evidence_ids":["card_a#c0"],"reason":"A close alternative exists."},"differentiation":{"score":2,"confidence":0.6,"evidence_ids":["card_a#c0"],"reason":"Few differences."},"closest_product":"card_unknown","same_core_features":true}',
            "competition",
            EVIDENCE,
        )


def test_inferred_reason_is_rejected_even_with_a_real_citation():
    with pytest.raises(ValueError, match="exact cited evidence excerpt"):
        main._validate_content(
            '{"demand_pain":{"score":3,"confidence":0.7,"evidence_ids":["card_a#c0"],"reason":"The delays make the project commercially viable."}}',
            "demand",
            EVIDENCE,
        )


@pytest.mark.asyncio
async def test_local_completion_calls_ollama_native_chat(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "local-test:latest")
    requests = []
    timeouts = []

    def reply(request):
        requests.append(request)
        return httpx.Response(200, json={"message": {"content": "{}"}})

    original = httpx.AsyncClient

    def client(**kwargs):
        timeouts.append(kwargs["timeout"])
        return original(transport=httpx.MockTransport(reply), **kwargs)

    monkeypatch.setattr(main.httpx, "AsyncClient", client)
    content = await main._local_completion(
        [{"role": "user", "content": "test"}], {"type": "object"}
    )
    assert content == "{}"
    assert requests[0].url.path == "/api/chat"
    assert requests[0].read().decode().find('"local-test:latest"') >= 0
    assert requests[0].read().decode().find('"stream":false') >= 0
    assert requests[0].read().decode().find('"format":{"type":"object"}') >= 0
    assert timeouts == [120.0]


@pytest.mark.asyncio
async def test_local_model_calls_are_serialized(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    active = 0
    peak = 0

    async def completion(_, _schema):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return '{"demand_pain":{"score":3,"confidence":0.7,"evidence_ids":["card_a#c0"],"reason":"Users report repeated delays."}}'

    monkeypatch.setattr(main, "_local_completion", completion)
    await asyncio.gather(main.score_group(request()), main.score_group(request()))
    assert peak == 1


@pytest.mark.asyncio
async def test_local_timeout_falls_back_without_repeating_slow_call(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    attempts = 0

    async def completion(_, _schema):
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("local model was too slow")

    class Hosted:
        model = "hosted-test"
        metrics = {"cost": 0.01, "latency_ms": 12}

    async def hosted(*_):
        return (
            main.SCHEMAS["demand"].model_validate_json(
                '{"demand_pain":{"score":2,"confidence":0.5,"evidence_ids":["card_a#c0"],"reason":"Users report repeated delays."}}'
            ),
            Hosted(),
        )

    monkeypatch.setattr(main, "_local_completion", completion)
    monkeypatch.setattr(main, "_hosted_fallback", hosted)
    result = await main.score_group(request())
    assert attempts == 1
    assert result["usage"]["fallback"] is True


@pytest.mark.asyncio
async def test_scorer_hosted_fallback_asks_m5_to_skip_local_model(monkeypatch):
    calls = []

    class HostedClient:
        def __init__(self, run_id):
            self.run_id = run_id

        async def chat(self, messages, schema, *, hosted_only=False):
            calls.append(hosted_only)
            return schema.model_validate_json(
                '{"demand_pain":{"score":2,"confidence":0.5,"evidence_ids":["card_a#c0"],"reason":"Users report repeated delays."}}'
            )

    monkeypatch.setattr(main, "LLMClient", HostedClient)
    await main._hosted_fallback([], "demand", EVIDENCE, "test")
    assert calls == [True]


def test_local_messages_respects_evidence_and_quote_bounds(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    monkeypatch.setenv("SCORER_MAX_EVIDENCE", "2")
    monkeypatch.setenv("SCORER_MAX_QUOTE_CHARS", "90")
    evidence = [
        {"evidence_id": f"card_{i}#c0", "card_id": f"card_{i}", "source": "hn", "quote": "x" * 300}
        for i in range(5)
    ]
    req = main.ScoreRequest(run_id="test", idea="Test idea", group="demand", evidence=evidence, features={}, profile={})
    messages = main._messages(req)
    payload = json.loads(messages[1]["content"])
    assert len(payload["evidence"]) == 2
    assert all(len(row["quote"]) == 90 for row in payload["evidence"])


@pytest.mark.asyncio
async def test_scorer_local_attempts_env_caps_retries(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    monkeypatch.setenv("LLM_MODE", "hosted")
    monkeypatch.setenv("SCORER_LOCAL_ATTEMPTS", "1")
    local_calls = 0

    async def fake_local(messages, schema):
        nonlocal local_calls
        local_calls += 1
        raise ValueError("bad json")

    class HostedMeta:
        model = "hosted"
        metrics = {"tokens_in": 10, "tokens_out": 5, "cost_usd": 0.0}

    async def fake_hosted(messages, group, evidence, run_id):
        parsed = main.SCHEMAS[group].model_validate(
            {
                "demand_pain": {
                    "score": 2,
                    "confidence": 0.5,
                    "evidence_ids": ["card_a#c0"],
                    "reason": "Users report repeated delays.",
                }
            }
        )
        return parsed, HostedMeta()

    monkeypatch.setattr(main, "_local_completion", fake_local)
    monkeypatch.setattr(main, "_hosted_fallback", fake_hosted)
    req = main.ScoreRequest(run_id="test", idea="Test idea", group="demand", evidence=EVIDENCE, features={}, profile={})
    result = await main.score_group(req)
    assert local_calls == 1
    assert result["scores"][0]["model"] == "hosted"


@pytest.mark.asyncio
async def test_legacy_grounding_flag_cannot_replace_unsupported_reason(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))
    monkeypatch.setenv("LLM_MODE", "hosted")
    monkeypatch.setenv("SCORER_GROUND_REASON", "true")

    async def fake_local(messages, schema):
        return json.dumps(
            {
                "demand_pain": {
                    "score": 3,
                    "confidence": 0.7,
                    "evidence_ids": ["card_a#c0"],
                    "reason": "Paraphrased summary from a small local model.",
                }
            }
        )

    monkeypatch.setattr(main, "_local_completion", fake_local)
    req = main.ScoreRequest(run_id="test", idea="Test idea", group="demand", evidence=EVIDENCE, features={}, profile={})
    async def unavailable(*args):
        raise ValueError("No supported rating")

    monkeypatch.setattr(main, "_hosted_fallback", unavailable)
    with pytest.raises(main.HTTPException) as exc:
        await main.score_group(req)
    assert exc.value.status_code == 503

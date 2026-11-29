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


@pytest.mark.asyncio
async def test_valid_local_result_is_schema_and_citation_checked(monkeypatch):
    monkeypatch.setenv("RUBRICS_DIR", str(RUBRICS))

    async def completion(_, _schema):
        return '{"demand_pain":{"score":3,"confidence":0.7,"evidence_ids":["card_a#c0"],"reason":"The source reports repeated delays."}}'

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


@pytest.mark.asyncio
async def test_local_completion_calls_ollama_native_chat(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "local-test:latest")
    requests = []

    def reply(request):
        requests.append(request)
        return httpx.Response(200, json={"message": {"content": "{}"}})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        main.httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(reply), **kwargs),
    )
    content = await main._local_completion(
        [{"role": "user", "content": "test"}], {"type": "object"}
    )
    assert content == "{}"
    assert requests[0].url.path == "/api/chat"
    assert requests[0].read().decode().find('"local-test:latest"') >= 0
    assert requests[0].read().decode().find('"stream":false') >= 0
    assert requests[0].read().decode().find('"format":{"type":"object"}') >= 0

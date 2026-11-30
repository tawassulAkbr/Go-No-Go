import asyncio
import json

import pytest

from jobs.evaluation import compare_models
from jobs.evaluation.compare_models import _record, scoring_messages, summarize


def example():
    return {
        "idea_id": "idea-1",
        "dimension": "demand_pain",
        "score": 3,
        "available_evidence_ids": ["card-a#c0"],
        "messages": [
            {
                "role": "system",
                "content": "Score the idea using rubric demand_pain@v1. Reply with JSON only.",
            },
            {
                "role": "user",
                "content": "IDEA: research archive EVIDENCE: [card-a#c0] Users need this.",
            },
            {
                "role": "assistant",
                "content": '{"score":3,"confidence":0.8,"evidence_ids":["card-a#c0"],"reason":"The source supports demand."}',
            },
        ],
    }


def test_evaluation_uses_versioned_rubric_content():
    messages = scoring_messages(example())
    assert "Rubric:" in messages[0]["content"]
    assert "Strong, repeated evidence" in messages[0]["content"]
    assert messages[1]["content"].startswith("IDEA:")


def test_metrics_report_schema_validity_and_real_citations_separately():
    row = example()
    valid = _record(
        row,
        {"score": 3},
        {"card-a#c0"},
        '{"score":3,"confidence":0.8,"evidence_ids":["invented#c0"],"reason":"Valid JSON but invalid citation."}',
        12,
        0,
    )
    result = summarize([row], [valid])
    assert result["valid_json_rate"] == 1
    assert result["share_real_evidence_ids"] == 0


def test_full_comparison_reads_gold_from_checked_example(tmp_path, monkeypatch):
    rows = []
    for index in range(60):
        row = example()
        row["idea_id"] = f"idea-{index}"
        row["checked"] = True
        row["checked_by"] = "m1" if index % 2 == 0 else "m2"
        rows.append(row)
    test_path = tmp_path / "test.jsonl"
    test_path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    content = rows[0]["messages"][2]["content"]

    async def local_call(_url, _model, _messages):
        return content, 10.0

    async def hosted_call(_messages, _run_id):
        return content, 15.0, 0.01, "test-hosted"

    monkeypatch.setenv("BASE_SCORER_URL", "http://base")
    monkeypatch.setenv("TUNED_SCORER_URL", "http://tuned")
    monkeypatch.setattr(compare_models, "local_call", local_call)
    monkeypatch.setattr(compare_models, "hosted_call", hosted_call)
    output = tmp_path / "comparison.json"
    result = asyncio.run(
        compare_models.compare(test_path, output, "No improvement in this fixture")
    )
    assert result["checked_examples"] == 60
    assert result["metrics"]["base"]["mae_vs_human"] == 0
    assert result["metrics"]["fine_tuned"]["valid_json_rate"] == 1
    assert len(result["predictions"]["base"]) == 60
    assert result["predictions"]["hosted"][0]["model"] == "test-hosted"
    assert len(result["evaluation_set_sha256"]) == 64
    assert output.exists()


def test_comparison_rejects_one_member_only(tmp_path):
    rows = []
    for index in range(60):
        row = example()
        row["idea_id"] = f"idea-{index}"
        row["checked"] = True
        row["checked_by"] = "m1"
        rows.append(row)
    test_path = tmp_path / "test.jsonl"
    test_path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="both members"):
        asyncio.run(compare_models.compare(test_path, tmp_path / "result.json", None))


@pytest.mark.parametrize("problem", ["replay", "bad_gold"])
def test_invalid_comparison_fails_before_requiring_endpoints(
    tmp_path, monkeypatch, problem
):
    rows = [
        dict(
            example(),
            idea_id=f"idea-{i}",
            checked=True,
            checked_by="m1" if i % 2 else "m2",
        )
        for i in range(60)
    ]
    monkeypatch.delenv("BASE_SCORER_URL", raising=False)
    monkeypatch.delenv("LLM_MODE", raising=False)
    if problem == "replay":
        monkeypatch.setenv("LLM_MODE", "replay")
        expected = "requires live"
    else:
        rows[-1]["available_evidence_ids"] = ["another#c0"]
        expected = "unknown evidence"
    path = tmp_path / "checked.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(ValueError, match=expected):
        asyncio.run(compare_models.compare(path, tmp_path / "result.json", None))

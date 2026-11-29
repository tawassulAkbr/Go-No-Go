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

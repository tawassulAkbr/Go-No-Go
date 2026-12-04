import json

import pytest

from eval.retrieval.run import load_queries, metrics


def test_retrieval_metrics():
    result = metrics([["a", "b", "c"], ["x", "y", "z"]], [{"b", "c"}, {"x"}])
    assert result["recall_at_5"] == 1
    assert result["mrr"] == 0.75
    assert result["ndcg_at_10"] > 0.8


@pytest.mark.parametrize(
    "rankings,relevant", [([], []), ([["a"]], []), ([["a"]], [set()])]
)
def test_metrics_reject_incomplete_review(rankings, relevant):
    with pytest.raises(ValueError):
        metrics(rankings, relevant)


def test_pending_human_labels_cannot_become_baseline(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_text(
        "".join(
            json.dumps(
                {
                    "query": f"topic {i}",
                    "relevant_card_ids": [],
                    "review_status": "pending",
                }
            )
            + "\n"
            for i in range(20)
        )
    )
    with pytest.raises(ValueError, match="verified"):
        load_queries(path)

from eval.retrieval.run import metrics


def test_retrieval_metrics():
    result = metrics([["a", "b", "c"], ["x", "y", "z"]], [{"b", "c"}, {"x"}])
    assert result["recall_at_5"] == 1
    assert result["mrr"] == 0.75
    assert result["ndcg_at_10"] > 0.8

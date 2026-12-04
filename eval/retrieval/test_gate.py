"""Compare measured retrieval quality with the reviewed baseline."""

import json

from eval.retrieval.run import BASELINE, build_index, evaluate, load_queries

TOLERANCE = 0.02


def test_retrieval_quality_gate():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    report = evaluate(build_index(), load_queries())
    assert report["snapshot_version"] == baseline["snapshot_version"]
    assert report["query_set_sha256"] == baseline["query_set_sha256"]
    for mode, expected in baseline["results"].items():
        for metric in ("recall_at_5", "mrr"):
            assert report["results"][mode][metric] >= expected[metric] - TOLERANCE

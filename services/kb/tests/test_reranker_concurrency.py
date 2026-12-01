"""The large reranker must have one model and one inference in flight."""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
from types import ModuleType

from services.kb.src.main import CrossEncoder


def test_concurrent_searches_share_one_reranker_without_parallel_inference(monkeypatch):
    counters = {"loads": 0, "active": 0, "peak": 0}
    guard = Lock()

    class FakeTextCrossEncoder:
        def __init__(self, *_args, **_kwargs):
            with guard:
                counters["loads"] += 1
            time.sleep(0.03)

        def rerank(self, _query, documents):
            with guard:
                counters["active"] += 1
                counters["peak"] = max(counters["peak"], counters["active"])
            time.sleep(0.02)
            with guard:
                counters["active"] -= 1
            return [1.0] * len(documents)

    fake_module = ModuleType("fastembed.rerank.cross_encoder")
    fake_module.TextCrossEncoder = FakeTextCrossEncoder
    monkeypatch.setitem(sys.modules, "fastembed.rerank.cross_encoder", fake_module)

    reranker = CrossEncoder()
    start = Barrier(6)

    def search():
        start.wait()
        return reranker.score([("student planner", "project evidence")])

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert list(pool.map(lambda _: search(), range(6))) == [[1.0]] * 6

    assert counters["loads"] == 1
    assert counters["peak"] == 1

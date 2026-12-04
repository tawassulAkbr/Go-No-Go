from datetime import datetime, timezone

import pytest

from services.agentops.src import main as agentops
from services.agentops.src.agentops.analytics import parse_prometheus
from services.agentops.src.agentops.models import IngestionDriftRequest, TraceRecord
from services.agentops.src.agentops.store import TraceStore


def test_prometheus_parser_keeps_metric_labels_and_values():
    samples = parse_prometheus(
        "# HELP scorer_fallbacks_total fallback count\n"
        'scorer_fallbacks_total{group="risk"} 2\n'
    )
    assert samples == [("scorer_fallbacks_total", {"group": "risk"}, 2.0)]


@pytest.mark.asyncio
async def test_ingestion_drift_compares_freshness_niches_and_verdicts(
    tmp_path, monkeypatch
):
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(agentops, "datetime", FrozenDateTime)
    store = TraceStore(tmp_path)
    monkeypatch.setattr(agentops, "store", store)
    store.write_drift(
        {
            "date": "2026-11-29",
            "run_id": "old-ingest",
            "created_at": "2026-11-29T00:00:00+00:00",
            "niches": {"education": 3},
            "verdict_distribution": {"GO": 2, "NO-GO": 2},
        }
    )
    store.append(
        [
            TraceRecord(
                run_id="run-4",
                agent="verdict",
                kind="decision",
                step="verdict",
                output={"verdict": "GO"},
            )
        ]
    )

    class StatsResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "cards": 12,
                "newest_fetched_at": "2026-11-30",
                "newest_by_source": {"github": "2026-11-28", "hn": "2026-11-30"},
                "stale_percent": 5.0,
                "niches": {"education": 4, "accessibility": 2},
            }

    class Client:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url):
            return StatsResponse()

    monkeypatch.setattr(agentops.httpx, "AsyncClient", Client)
    report = await agentops.report_ingestion_drift(
        IngestionDriftRequest(run_id="ingest-2")
    )

    assert report["freshness"]["age_days_by_source"] == {"github": 2, "hn": 0}
    assert report["niche_coverage_delta"] == {"education": 1, "accessibility": 2}
    assert report["verdict_distribution"] == {"GO": 1}
    assert report["verdict_distribution_total_variation"] == 0.5
    assert store.latest_drift()["run_id"] == "ingest-2"

"""Deterministic behavior checks that do not call a hosted model."""

import asyncio
import json
from pathlib import Path

import pytest

from jobs.evaluation.behaviors import (
    _read_fixtures,
    _rejects_invalid_json,
    _timeout_is_mapped_to_service_failure,
)


def test_fixture_set_has_all_required_behavior_scenarios():
    path = Path(__file__).parents[2] / "eval/fixtures/behaviors.jsonl"
    fixtures = _read_fixtures(path)
    assert {fixture["kind"] for fixture in fixtures} == {
        "invalid_json",
        "tool_timeout",
        "empty_source",
        "poisoned_page",
        "budget",
    }


def test_invalid_scorer_json_is_rejected_without_live_model(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_CASSETTES", str(tmp_path))
    assert _rejects_invalid_json("not JSON")
    assert len(list(tmp_path.glob("*.json"))) == 1


@pytest.mark.parametrize("expected_status", [503])
def test_tool_timeout_maps_to_expected_http_failure(expected_status):
    assert asyncio.run(_timeout_is_mapped_to_service_failure(expected_status))


def test_invalid_fixture_json_fails_closed(tmp_path):
    fixture = tmp_path / "behaviors.jsonl"
    fixture.write_text("{invalid\n", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        _read_fixtures(fixture)

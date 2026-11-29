import pytest

from services.validators.src import main
from llm.scoring import Task


@pytest.mark.asyncio
async def test_validator_passes_rubric_and_computed_features_to_m10(monkeypatch):
    calls = []

    async def service(name, method, path, body=None):
        calls.append((name, method, path, body))
        if name == "analyst":
            return {"niches": []}
        return {"scores": [], "gates": {}, "usage": {"model": "test"}}

    monkeypatch.setattr(main, "service", service)
    task = Task(
        group="demand",
        run_id="run1",
        idea="An archive for research teams",
        evidence=[
            {
                "evidence_id": "card1#c0",
                "card_id": "card1",
                "source": "hn",
                "quote": "Teams lose time on repeated work.",
            }
        ],
        profile={},
        rubric_version="v1",
    )
    await main.score(task)
    scorer_call = next(call for call in calls if call[0] == "scorer")
    assert scorer_call[2] == "/score"
    assert scorer_call[3]["rubric_version"] == "v1"
    assert scorer_call[3]["features"]["n_sources"] == 1


def test_scoring_task_keeps_rubric_version():
    task = Task(
        group="risk",
        run_id="run1",
        idea="A safe idea",
        evidence=[{"evidence_id": "card1#c0", "quote": "source"}],
        profile={},
        rubric_version="v2",
    )
    assert task.rubric_version == "v2"

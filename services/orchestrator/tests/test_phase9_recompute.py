import pytest
from fastapi import HTTPException

from services.orchestrator.src.main import recompute_group


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("Raise demand_pain by +1 to 4", ("demand", None)),
        ("Raise competition by +0.5 to 3.5", ("competition", None)),
        ("Raise differentiation by +1 to 4", ("competition", None)),
        ("Raise feasibility by +1 to 4", ("feasibility", None)),
        ("Raise learning by +1 to 4", ("feasibility", None)),
        ("Raise risk by +1 to 4", ("risk", None)),
        ("Reduce estimated effort by 12 hours", ("feasibility", 12.0)),
    ],
)
def test_whatif_recomputes_only_the_dependent_scorer_group(change, expected):
    assert recompute_group(change) == expected


def test_whatif_rejects_changes_not_proposed_by_the_verdict_engine():
    with pytest.raises(HTTPException) as error:
        recompute_group("Make this idea a GO")
    assert error.value.status_code == 422

import csv
import json
import sys
from pathlib import Path

import pytest

from scripts.phase12_labels import (
    cohen_kappa,
    main,
    read_candidate_cases,
    read_member_labels,
    read_resolutions,
    validate_final_distribution,
    read_reserved_ids,
    write_label_template,
    write_disagreement_template,
    write_adjudicated_cases,
)


def test_reserved_ids_require_at_least_thirty_unique_ideas(tmp_path: Path):
    path = tmp_path / "ids.txt"
    path.write_text("# P12 ideas\n" + "\n".join(f"idea-{n}" for n in range(30)))
    assert len(read_reserved_ids(path)) == 30
    with pytest.raises(ValueError, match="at least 31"):
        read_reserved_ids(path, minimum=31)
    path.write_text("idea-1\nidea-1\n")
    with pytest.raises(ValueError, match="unique"):
        read_reserved_ids(path)


def test_candidate_cases_must_match_reserved_ideas(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    fixture["case_id"] = "idea-1"
    fixture["evaluation"]["idea_id"] = "idea-1"
    fixture.pop("expected_verdict")
    fixture.pop("required_tools")
    fixture.pop("budget_used")
    path = tmp_path / "candidates.jsonl"
    path.write_text(json.dumps(fixture) + "\n")
    assert read_candidate_cases(path, ["idea-1"])[0].evaluation.idea_id == "idea-1"
    with pytest.raises(ValueError, match="candidate IDs differ"):
        read_candidate_cases(path, ["idea-2"])
    duplicate = dict(fixture, case_id="idea-2")
    path.write_text(json.dumps(fixture) + "\n" + json.dumps(duplicate) + "\n")
    with pytest.raises(ValueError, match="one profile per idea"):
        read_candidate_cases(path, ["idea-1", "idea-2"])


def test_label_template_contains_profiles_but_no_invented_verdict(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    for key in ("expected_verdict", "required_tools", "budget_used"):
        fixture.pop(key)
    path = tmp_path / "candidates.jsonl"
    path.write_text(json.dumps(fixture) + "\n")
    cases = read_candidate_cases(path, [fixture["evaluation"]["idea_id"]])
    destination = tmp_path / "labels_m1.csv"
    write_label_template(cases, destination)
    with destination.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert rows == [
        {
            "idea_id": fixture["evaluation"]["idea_id"],
            "profile_id": fixture["evaluation"]["profile"]["user_id"],
            "verdict": "",
            "rationale": "",
        }
    ]


def test_member_labels_require_real_verdict_rationale_and_matching_profile(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    for key in ("expected_verdict", "required_tools", "budget_used"):
        fixture.pop(key)
    candidate_path = tmp_path / "candidates.jsonl"
    candidate_path.write_text(json.dumps(fixture) + "\n")
    cases = read_candidate_cases(candidate_path, [fixture["evaluation"]["idea_id"]])
    sheet = tmp_path / "labels.csv"
    write_label_template(cases, sheet)
    with pytest.raises(ValueError, match="verdict and rationale"):
        read_member_labels(sheet, cases)
    sheet.write_text(
        "idea_id,profile_id,verdict,rationale\n"
        f"{fixture['evaluation']['idea_id']},wrong,GO,Reviewed evidence\n"
    )
    with pytest.raises(ValueError, match="wrong profile"):
        read_member_labels(sheet, cases)
    sheet.write_text(
        "idea_id,profile_id,verdict,rationale\n"
        f"{fixture['evaluation']['idea_id']},agentops-fixture,NO-GO,Reviewed evidence\n"
    )
    assert read_member_labels(sheet, cases)[fixture["evaluation"]["idea_id"]][
        "verdict"
    ] == "NO-GO"


def test_cohen_kappa_accounts_for_chance_agreement():
    first = {
        "a": {"verdict": "GO"},
        "b": {"verdict": "GO"},
        "c": {"verdict": "NO-GO"},
        "d": {"verdict": "NO-GO"},
    }
    second = {
        "a": {"verdict": "GO"},
        "b": {"verdict": "NO-GO"},
        "c": {"verdict": "NO-GO"},
        "d": {"verdict": "GO"},
    }
    assert cohen_kappa(first, second) == 0
    assert cohen_kappa(first, first) == 1
    with pytest.raises(ValueError, match="same nonempty"):
        cohen_kappa(first, {"a": {"verdict": "GO"}})


def test_disagreement_sheet_only_lists_conflicts(tmp_path: Path):
    first = {
        "a": {"profile_id": "p", "verdict": "GO"},
        "b": {"profile_id": "p", "verdict": "NO-GO"},
    }
    second = {
        "a": {"profile_id": "p", "verdict": "GO"},
        "b": {"profile_id": "p", "verdict": "PIVOT"},
    }
    destination = tmp_path / "resolution.csv"
    assert write_disagreement_template(first, second, destination) == 1
    with destination.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert rows == [
        {
            "idea_id": "b",
            "profile_id": "p",
            "verdict": "",
            "rationale": "",
            "resolved_by": "",
        }
    ]


def test_resolutions_require_both_members_and_all_conflicts(tmp_path: Path):
    first = {"a": {"profile_id": "p", "verdict": "GO"}}
    second = {"a": {"profile_id": "p", "verdict": "NO-GO"}}
    with pytest.raises(ValueError, match="required"):
        read_resolutions(None, first, second)
    path = tmp_path / "resolution.csv"
    path.write_text("idea_id,profile_id,verdict,rationale,resolved_by\n")
    with pytest.raises(ValueError, match="unresolved"):
        read_resolutions(path, first, second)
    path.write_text(
        "idea_id,profile_id,verdict,rationale,resolved_by\n"
        "a,p,PIVOT,Joint evidence review,m1\n"
    )
    with pytest.raises(ValueError, match=r"m1\+m2"):
        read_resolutions(path, first, second)
    path.write_text(
        "idea_id,profile_id,verdict,rationale,resolved_by\n"
        "a,p,PIVOT,Joint evidence review,m1+m2\n"
    )
    assert read_resolutions(path, first, second)["a"]["verdict"] == "PIVOT"
    assert read_resolutions(tmp_path / "absent.csv", first, first) == {}


def test_adjudicated_export_keeps_both_member_decisions(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    for key in ("expected_verdict", "required_tools", "budget_used"):
        fixture.pop(key)
    candidate_path = tmp_path / "candidates.jsonl"
    candidate_path.write_text(json.dumps(fixture) + "\n")
    cases = read_candidate_cases(candidate_path, [fixture["evaluation"]["idea_id"]])
    idea_id = cases[0].evaluation.idea_id
    first = {idea_id: {"profile_id": "agentops-fixture", "verdict": "GO", "rationale": "m1 review"}}
    second = {idea_id: {"profile_id": "agentops-fixture", "verdict": "NO-GO", "rationale": "m2 review"}}
    resolutions = {idea_id: {"verdict": "PIVOT", "rationale": "Joint review", "resolved_by": "m1+m2"}}
    output = tmp_path / "labelled.jsonl"
    provenance = tmp_path / "provenance.json"
    summary = write_adjudicated_cases(cases, first, second, resolutions, output, provenance)
    assert summary == {"cases": 1, "disagreements": 1, "cohen_kappa": 0.0}
    assert json.loads(output.read_text())["expected_verdict"] == "PIVOT"
    assert json.loads(provenance.read_text())[0]["member_2"]["rationale"] == "m2 review"


def test_final_distribution_requires_all_outcomes_and_minimum_size():
    with pytest.raises(ValueError, match="at least 30"):
        validate_final_distribution(["GO"] * 29)
    with pytest.raises(ValueError, match="all four outcomes"):
        validate_final_distribution(["GO"] * 30)
    validate_final_distribution(
        ["GO"] * 27 + ["PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]
    )


def test_cli_creates_blank_sheet_for_thirty_reserved_cases(tmp_path: Path, monkeypatch):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    for key in ("expected_verdict", "required_tools", "budget_used"):
        fixture.pop(key)
    rows = []
    for index in range(30):
        row = json.loads(json.dumps(fixture))
        row["case_id"] = f"case-{index}"
        row["evaluation"]["idea_id"] = f"idea-{index}"
        rows.append(row)
    ids = tmp_path / "ids.txt"
    ids.write_text("\n".join(row["evaluation"]["idea_id"] for row in rows))
    candidates = tmp_path / "candidates.jsonl"
    candidates.write_text("".join(json.dumps(row) + "\n" for row in rows))
    output = tmp_path / "labels_m1.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        ["phase12_labels", "template", "--ids", str(ids), "--candidates", str(candidates), "--output", str(output)],
    )
    main()
    with output.open(newline="", encoding="utf-8") as source:
        assert len(list(csv.DictReader(source))) == 30
    with pytest.raises(ValueError, match="refusing to overwrite"):
        main()

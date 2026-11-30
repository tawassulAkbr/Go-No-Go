"""Prepare and verify human verdict labels for Phase 12."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from jobs.evaluation.runner import Evaluation


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    evaluation: Evaluation


LABEL_COLUMNS = ("idea_id", "profile_id", "verdict", "rationale")
RESOLUTION_COLUMNS = (*LABEL_COLUMNS, "resolved_by")
VERDICTS = frozenset({"GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"})


def require_new_outputs(*paths: Path) -> None:
    existing = [str(path) for path in paths if path.exists()]
    if existing:
        raise ValueError(f"refusing to overwrite existing files: {existing}")


def validate_final_distribution(verdicts: list[str], minimum: int = 30) -> None:
    if len(verdicts) < minimum:
        raise ValueError(f"need at least {minimum} adjudicated ideas")
    missing = VERDICTS - set(verdicts)
    if missing:
        raise ValueError(f"final labels need all four outcomes; missing {sorted(missing)}")


def read_reserved_ids(path: Path, minimum: int = 30) -> list[str]:
    if not path.is_file():
        raise ValueError(f"reserved ID file is missing: {path}")
    ids = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if len(ids) != len(set(ids)):
        raise ValueError("reserved idea IDs must be unique")
    if any(any(char.isspace() for char in idea_id) for idea_id in ids):
        raise ValueError("reserved idea IDs cannot contain whitespace")
    if len(ids) < minimum:
        raise ValueError(f"need at least {minimum} reserved idea IDs; found {len(ids)}")
    return ids


def read_candidate_cases(path: Path, reserved_ids: list[str]) -> list[Candidate]:
    if not path.is_file():
        raise ValueError(f"candidate evaluation file is missing: {path}")
    cases = [
        Candidate.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len({case.case_id for case in cases}) != len(cases):
        raise ValueError("candidate case IDs must be unique")
    idea_ids = [case.evaluation.idea_id for case in cases]
    if len(idea_ids) != len(set(idea_ids)):
        raise ValueError("candidate evaluations must contain one profile per idea")
    if set(idea_ids) != set(reserved_ids):
        missing = sorted(set(reserved_ids) - set(idea_ids))
        unexpected = sorted(set(idea_ids) - set(reserved_ids))
        raise ValueError(f"candidate IDs differ from reserved IDs: missing={missing}, unexpected={unexpected}")
    return cases


def write_label_template(cases: list[Candidate], destination: Path) -> None:
    require_new_outputs(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=LABEL_COLUMNS)
        writer.writeheader()
        for case in cases:
            writer.writerow(
                {
                    "idea_id": case.evaluation.idea_id,
                    "profile_id": case.evaluation.profile.user_id,
                    "verdict": "",
                    "rationale": "",
                }
            )


def read_member_labels(path: Path, cases: list[Candidate]) -> dict[str, dict[str, str]]:
    if not path.is_file():
        raise ValueError(f"member label sheet is missing: {path}")
    expected = {
        case.evaluation.idea_id: case.evaluation.profile.user_id for case in cases
    }
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != LABEL_COLUMNS:
            raise ValueError(f"label sheet needs columns {LABEL_COLUMNS}")
        labels: dict[str, dict[str, str]] = {}
        for line, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}:{line}: malformed CSV row")
            idea_id = row["idea_id"].strip()
            if idea_id in labels:
                raise ValueError(f"{path}:{line}: duplicate idea ID {idea_id}")
            if idea_id not in expected or row["profile_id"].strip() != expected[idea_id]:
                raise ValueError(f"{path}:{line}: unknown idea or wrong profile")
            verdict = row["verdict"].strip()
            rationale = row["rationale"].strip()
            if verdict not in VERDICTS or not rationale:
                raise ValueError(f"{path}:{line}: verdict and rationale are required")
            labels[idea_id] = {
                "idea_id": idea_id,
                "profile_id": expected[idea_id],
                "verdict": verdict,
                "rationale": rationale,
            }
    missing = sorted(set(expected) - set(labels))
    if missing:
        raise ValueError(f"{path}: missing labels for {missing}")
    return labels


def cohen_kappa(first: dict[str, dict[str, str]], second: dict[str, dict[str, str]]) -> float:
    if not first or set(first) != set(second):
        raise ValueError("kappa requires the same nonempty idea IDs from both members")
    n = len(first)
    observed = sum(first[key]["verdict"] == second[key]["verdict"] for key in first) / n
    first_counts = Counter(row["verdict"] for row in first.values())
    second_counts = Counter(row["verdict"] for row in second.values())
    chance = sum(
        first_counts[label] * second_counts[label] for label in VERDICTS
    ) / (n * n)
    if chance == 1:
        return 1.0 if observed == 1 else 0.0
    return (observed - chance) / (1 - chance)


def write_disagreement_template(
    first: dict[str, dict[str, str]],
    second: dict[str, dict[str, str]],
    destination: Path,
) -> int:
    require_new_outputs(destination)
    if set(first) != set(second):
        raise ValueError("both members must label the same idea IDs")
    disagreements = [
        idea_id
        for idea_id in sorted(first)
        if first[idea_id]["verdict"] != second[idea_id]["verdict"]
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=RESOLUTION_COLUMNS)
        writer.writeheader()
        for idea_id in disagreements:
            writer.writerow(
                {
                    "idea_id": idea_id,
                    "profile_id": first[idea_id]["profile_id"],
                    "verdict": "",
                    "rationale": "",
                    "resolved_by": "",
                }
            )
    return len(disagreements)


def read_resolutions(
    path: Path | None,
    first: dict[str, dict[str, str]],
    second: dict[str, dict[str, str]],
) -> dict[str, dict[str, str]]:
    if set(first) != set(second):
        raise ValueError("both members must label the same idea IDs")
    disagreements = {
        idea_id
        for idea_id in first
        if first[idea_id]["verdict"] != second[idea_id]["verdict"]
    }
    if not disagreements and (path is None or not path.exists()):
        return {}
    if path is None or not path.is_file():
        raise ValueError("joint resolution sheet is required for disagreements")
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != RESOLUTION_COLUMNS:
            raise ValueError(f"resolution sheet needs columns {RESOLUTION_COLUMNS}")
        rows: dict[str, dict[str, str]] = {}
        for line, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}:{line}: malformed CSV row")
            idea_id = row["idea_id"].strip()
            if idea_id in rows or idea_id not in disagreements:
                raise ValueError(f"{path}:{line}: duplicate or unexpected idea ID")
            if row["profile_id"].strip() != first[idea_id]["profile_id"]:
                raise ValueError(f"{path}:{line}: wrong profile")
            if (
                row["verdict"].strip() not in VERDICTS
                or not row["rationale"].strip()
                or row["resolved_by"].strip() != "m1+m2"
            ):
                raise ValueError(f"{path}:{line}: joint verdict, rationale and m1+m2 are required")
            rows[idea_id] = {key: value.strip() for key, value in row.items()}
    if set(rows) != disagreements:
        raise ValueError(f"unresolved disagreements: {sorted(disagreements - set(rows))}")
    return rows


def write_adjudicated_cases(
    cases: list[Candidate],
    first: dict[str, dict[str, str]],
    second: dict[str, dict[str, str]],
    resolutions: dict[str, dict[str, str]],
    destination: Path,
    provenance_path: Path,
) -> dict[str, object]:
    require_new_outputs(destination, provenance_path)
    if set(first) != set(second) or set(first) != {
        case.evaluation.idea_id for case in cases
    }:
        raise ValueError("both member sheets must cover every candidate")
    expected_conflicts = {
        idea_id for idea_id in first if first[idea_id]["verdict"] != second[idea_id]["verdict"]
    }
    if set(resolutions) != expected_conflicts:
        raise ValueError("every disagreement needs a joint resolution")
    records = []
    provenance = []
    for case in cases:
        idea_id = case.evaluation.idea_id
        final = resolutions.get(idea_id, first[idea_id])
        records.append(
            {
                "case_id": case.case_id,
                "evaluation": case.evaluation.model_dump(mode="json"),
                "expected_verdict": final["verdict"],
                "required_tools": ["verdict"],
                "budget_used": {"pages": 0, "tokens": 0, "cost_micro": 0, "steps": 0},
            }
        )
        provenance.append(
            {
                "idea_id": idea_id,
                "profile_id": case.evaluation.profile.user_id,
                "member_1": first[idea_id],
                "member_2": second[idea_id],
                "resolution": resolutions.get(idea_id),
            }
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    provenance_path.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in records),
        encoding="utf-8",
    )
    provenance_path.write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "cases": len(cases),
        "disagreements": len(expected_conflicts),
        "cohen_kappa": cohen_kappa(first, second),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("template", "disagreements", "export"))
    parser.add_argument("--ids", type=Path, default=Path("eval/labelled/ids.txt"))
    parser.add_argument("--candidates", type=Path, default=Path("eval/labelled/candidates.jsonl"))
    parser.add_argument("--m1", type=Path, default=Path("eval/labelled/labels_m1.csv"))
    parser.add_argument("--m2", type=Path, default=Path("eval/labelled/labels_m2.csv"))
    parser.add_argument("--resolutions", type=Path, default=Path("eval/labelled/resolutions.csv"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--provenance", type=Path)
    args = parser.parse_args()
    ids = read_reserved_ids(args.ids)
    cases = read_candidate_cases(args.candidates, ids)
    if args.action == "template":
        write_label_template(cases, args.output)
        return
    first = read_member_labels(args.m1, cases)
    second = read_member_labels(args.m2, cases)
    if args.action == "disagreements":
        count = write_disagreement_template(first, second, args.output)
        print(f"disagreements={count} kappa={cohen_kappa(first, second):.4f}")
        return
    resolutions = read_resolutions(args.resolutions, first, second)
    validate_final_distribution(
        [resolutions.get(idea_id, first[idea_id])["verdict"] for idea_id in first]
    )
    if args.provenance is None:
        parser.error("--provenance is required for export")
    result = write_adjudicated_cases(
        cases, first, second, resolutions, args.output, args.provenance
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()

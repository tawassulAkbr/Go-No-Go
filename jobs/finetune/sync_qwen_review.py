"""Copy unchecked Qwen drafts into blank rows of the scoring review sheet."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRAFT = ROOT / "jobs/finetune/annotations_draft.jsonl"
REVIEW = ROOT / "jobs/finetune/scoring_review.csv"


def main() -> None:
    drafts = {}
    for line in DRAFT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item["checked"] or item["checked_by"] is not None:
            raise ValueError("draft file contains a checked row")
        key = (item["idea_id"], item["dimension"])
        if key in drafts:
            raise ValueError(f"duplicate draft: {key}")
        drafts[key] = item
    with REVIEW.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        columns = reader.fieldnames
        rows = list(reader)
    if columns is None:
        raise ValueError("review sheet is empty")
    updated = 0
    for row in rows:
        item = drafts.get((row["idea_id"], row["dimension"]))
        if item is None or row["score"] or row["checked_by"]:
            continue
        row.update(
            score=str(item["score"]),
            confidence=str(item["confidence"]),
            reason=item["reason"],
            case_type=item["case_type"],
            score_review_status="drafted",
        )
        updated += 1
    temporary = REVIEW.with_suffix(".csv.tmp")
    with temporary.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(REVIEW)
    print(f"Copied {updated} unchecked ratings into {REVIEW}")


if __name__ == "__main__":
    main()

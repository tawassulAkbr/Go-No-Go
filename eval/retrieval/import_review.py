"""Convert completed human judgments into the versioned query set."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from eval.retrieval.run import QUERIES

SHEET = Path(__file__).with_name("review_sheet_readable.csv")


def import_rows(path: Path = SHEET) -> list[dict]:
    current = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines() if line]
    judged = defaultdict(list)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            judged[row["search_query"]].append(row)
    output = []
    for item in current:
        rows = judged[item["query"]]
        if not rows or any(row["your_answer_yes_no"].strip().lower() not in {"yes", "no"} for row in rows):
            raise ValueError(f"Unreviewed candidates for: {item['query']}")
        reviewers = sorted({name.strip() for row in rows for name in row["your_name"].split(",") if name.strip()})
        if not reviewers:
            raise ValueError(f"Missing reviewer for: {item['query']}")
        relevant = sorted({row["card_id"] for row in rows if row["your_answer_yes_no"].strip().lower() == "yes"})
        if not relevant:
            raise ValueError(f"No relevant card selected for: {item['query']}")
        output.append({"query": item["query"], "relevant_card_ids": relevant,
                       "review_status": "verified", "reviewers": reviewers})
    if len({name for item in output for name in item["reviewers"]}) < 2:
        raise ValueError("Judgments must include both team members")
    return output


def main():
    rows = import_rows()
    QUERIES.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


if __name__ == "__main__":
    main()

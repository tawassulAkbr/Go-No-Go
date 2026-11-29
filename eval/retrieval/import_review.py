"""Convert completed human judgments into the versioned query set."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

from eval.retrieval.run import QUERIES

SHEET = Path(__file__).with_name("review_sheet.csv")


def read_sheet(path: Path):
    if path.suffix.lower() == ".xlsx":
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook["Review"]
        for values in sheet.iter_rows(min_row=5, values_only=True):
            if values[0]:
                yield {"search_query": values[0], "result_title": values[1],
                       "your_answer_yes_no": values[2] or "", "your_name": values[3] or "",
                       "card_id": values[5]}
        workbook.close()
    else:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                yield {
                    "search_query": row.get("query") or row.get("search_query") or "",
                    "result_title": row.get("candidate_name") or row.get("result_title") or "",
                    "your_answer_yes_no": row.get("relevant_yes_no_unclear") or row.get("relevant_yes_no") or row.get("your_answer_yes_no") or "",
                    "your_name": row.get("reviewer") or row.get("your_name") or "",
                    "card_id": row.get("candidate_card_id") or row.get("card_id") or "",
                    "link_works": row.get("link_works_yes_no_unclear"),
                }


def import_rows(path: Path = SHEET) -> list[dict]:
    current = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines() if line]
    judged = defaultdict(list)
    for row in read_sheet(path):
        judged[row["search_query"]].append(row)
    output = []
    for item in current:
        rows = judged[item["query"]]
        if path.suffix.lower() == ".csv" and any(
            row["link_works"] is not None
            and row["link_works"].strip().lower() not in {"yes", "no"}
            for row in rows
        ):
            raise ValueError(f"Unreviewed link status for: {item['query']}")
        if not rows or any(row["your_answer_yes_no"].strip().lower() not in {"yes", "no"} for row in rows):
            raise ValueError(f"Unreviewed candidates for: {item['query']}")
        if any(
            row.get("link_works") is not None
            and row["your_answer_yes_no"].strip().lower() == "yes"
            and row["link_works"].strip().lower() != "yes"
            for row in rows
        ):
            raise ValueError(f"A relevant card has an unconfirmed link for: {item['query']}")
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

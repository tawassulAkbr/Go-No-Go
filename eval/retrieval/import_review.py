"""Convert completed human judgments into the versioned query set."""

import csv
import json
import argparse
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

from eval.retrieval.run import QUERIES

SHEET = Path(__file__).with_name("review_sheet.xlsx")
CANDIDATES = Path(__file__).with_name("review_sheet_readable.csv")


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
                    "search_query": row.get("search_query") or row.get("query") or "",
                    "card_id": row.get("card_id") or row.get("candidate_card_id") or "",
                    "your_answer_yes_no": row.get("your_answer_yes_no")
                    or row.get("relevant_yes_no")
                    or row.get("relevant_yes_no_unclear") or "",
                    "your_name": row.get("your_name") or row.get("reviewer") or "",
                }


def import_rows(path: Path = SHEET, *, candidates_path: Path = CANDIDATES) -> list[dict]:
    current = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines() if line]
    expected = defaultdict(set)
    with candidates_path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            expected[row["search_query"]].add(row["card_id"])
    judged = defaultdict(list)
    seen = set()
    for row in read_sheet(path):
        query = str(row["search_query"]).strip()
        card_id = str(row["card_id"]).strip()
        pair = (query, card_id)
        if card_id not in expected[query]:
            raise ValueError(f"Unknown candidate for {query}: {card_id}")
        if pair in seen:
            raise ValueError(f"Duplicate candidate review for {query}: {card_id}")
        seen.add(pair)
        judged[query].append(row)
    output = []
    for item in current:
        query = item["query"]
        rows = judged[query]
        missing = expected[query] - {str(row["card_id"]).strip() for row in rows}
        if missing:
            raise ValueError(f"Missing candidate review for {query}: {sorted(missing)}")
        if not rows or any(row["your_answer_yes_no"].strip().lower() not in {"yes", "no"} for row in rows):
            raise ValueError(f"Unreviewed candidates for: {query}")
        reviewers = sorted({name.strip() for row in rows for name in row["your_name"].split(",") if name.strip()})
        if not reviewers:
            raise ValueError(f"Missing reviewer for: {query}")
        relevant = sorted({row["card_id"] for row in rows if row["your_answer_yes_no"].strip().lower() == "yes"})
        if not relevant:
            raise ValueError(f"No relevant card selected for: {query}")
        output.append({"query": query, "relevant_card_ids": relevant,
                       "review_status": "verified", "reviewers": reviewers})
    if len({name for item in output for name in item["reviewers"]}) < 2:
        raise ValueError("Judgments must include both team members")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sheet", nargs="?", type=Path, default=SHEET)
    args = parser.parse_args()
    rows = import_rows(args.sheet)
    QUERIES.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


if __name__ == "__main__":
    main()

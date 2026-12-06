"""Convert completed, human-reviewed CSV or Excel judgments to the query set."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

SHEET = Path(__file__).with_name("review_sheet.csv")
CANDIDATES = Path(__file__).with_name("review_sheet_readable.csv")
QUERIES = Path(__file__).with_name("queries.jsonl")


def read_sheet(path: Path):
    if path.suffix.lower() == ".xlsx":
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook["Review"]
        try:
            for values in sheet.iter_rows(min_row=5, values_only=True):
                if values[0]:
                    yield {
                        "search_query": values[0],
                        "result_title": values[1],
                        "your_answer_yes_no": values[2] or "",
                        "your_name": values[3] or "",
                        "card_id": values[5],
                        "link_works": (values[9] or "") if len(values) > 9 else "",
                        "human_query": (values[7] or "") if len(values) > 7 else "",
                        "query_author": (values[8] or "") if len(values) > 8 else "",
                    }
        finally:
            workbook.close()
        return

    with path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            yield {
                "search_query": row.get("query") or row.get("search_query") or "",
                "result_title": row.get("candidate_name")
                or row.get("result_title")
                or "",
                "your_answer_yes_no": row.get("relevant_yes_no_unclear")
                or row.get("relevant_yes_no")
                or row.get("your_answer_yes_no")
                or "",
                "your_name": row.get("reviewer") or row.get("your_name") or "",
                "card_id": row.get("candidate_card_id") or row.get("card_id") or "",
                "link_works": row.get("link_works_yes_no_unclear") or "",
                "human_query": row.get("human_query") or "",
                "query_author": row.get("query_author") or "",
            }


def import_rows(
    path: Path = SHEET, *, candidates_path: Path = CANDIDATES
) -> list[dict]:
    current = [
        json.loads(line)
        for line in QUERIES.read_text(encoding="utf-8").splitlines()
        if line
    ]
    expected = defaultdict(set)
    with candidates_path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            expected[row["search_query"]].add(row["card_id"])

    judged = defaultdict(list)
    seen = set()
    for row in read_sheet(path):
        query, card_id = str(row["search_query"]).strip(), str(row["card_id"]).strip()
        if card_id.startswith("pending_"):
            raise ValueError(
                f"External candidate for {query} still needs a snapshot card ID: {card_id}"
            )
        pair = (query, card_id)
        if card_id not in expected[query]:
            raise ValueError(f"Unknown candidate for {query}: {card_id}")
        if pair in seen:
            raise ValueError(f"Duplicate candidate review for {query}: {card_id}")
        seen.add(pair)
        judged[query].append(row)

    output = []
    for item in current:
        query = item.get("draft_query", item["query"])
        rows = judged[query]
        missing = expected[query] - {str(row["card_id"]).strip() for row in rows}
        if missing:
            raise ValueError(f"Missing candidate review for {query}: {sorted(missing)}")
        if any(
            row["link_works"] is not None
            and row["link_works"].strip().lower() not in {"yes", "no"}
            for row in rows
        ):
            raise ValueError(f"Unreviewed link status for: {query}")
        if not rows or any(
            row["your_answer_yes_no"].strip().lower() not in {"yes", "no"}
            for row in rows
        ):
            raise ValueError(f"Unreviewed candidates for: {query}")
        if any(
            row["link_works"] is not None
            and row["your_answer_yes_no"].strip().lower() == "yes"
            and row["link_works"].strip().lower() != "yes"
            for row in rows
        ):
            raise ValueError(f"A relevant card has an unconfirmed link for: {query}")
        reviewers = sorted(
            {
                name.strip()
                for row in rows
                for name in row["your_name"].split(",")
                if name.strip()
            }
        )
        if any(not row["your_name"].strip() for row in rows) or not reviewers:
            raise ValueError(f"Missing reviewer for: {query}")
        rewrites = {row["human_query"].strip() for row in rows}
        authors = {row["query_author"].strip() for row in rows}
        if len(rewrites) != 1 or "" in rewrites or query in rewrites:
            raise ValueError(
                f"Missing or inconsistent human query rewrite for: {query}"
            )
        if len(authors) != 1 or "" in authors:
            raise ValueError(f"Missing or inconsistent query author for: {query}")
        relevant = sorted(
            {
                row["card_id"]
                for row in rows
                if row["your_answer_yes_no"].strip().lower() == "yes"
            }
        )
        if not relevant:
            raise ValueError(f"No relevant card selected for: {query}")
        output.append(
            {
                "query": rewrites.pop(),
                "draft_query": query,
                "relevant_card_ids": relevant,
                "review_status": "verified",
                "reviewers": reviewers,
                "query_author": authors.pop(),
            }
        )

    if len({name.casefold() for item in output for name in item["reviewers"]}) < 2:
        raise ValueError("Judgments must include both team members")
    reviewer_names = {name.casefold() for item in output for name in item["reviewers"]}
    if any(item["query_author"].casefold() not in reviewer_names for item in output):
        raise ValueError("Query authors must be project reviewers")
    if len({item["query"].casefold() for item in output}) != len(output):
        raise ValueError("Human query rewrites must be unique")
    if (
        len(output) >= 20
        and len({item["query_author"].casefold() for item in output}) < 2
    ):
        raise ValueError("Both team members must author queries")
    return output


def review_status(path: Path = SHEET) -> dict[str, int]:
    rows = list(read_sheet(path))
    checks = {
        "link": lambda row: row["link_works"] is None
        or str(row["link_works"]).strip().lower() in {"yes", "no"},
        "relevance": lambda row: str(row["your_answer_yes_no"]).strip().lower()
        in {"yes", "no"},
        "reviewer": lambda row: bool(str(row["your_name"]).strip()),
        "human_query": lambda row: bool(str(row["human_query"]).strip())
        and row["human_query"].strip() != row["search_query"].strip(),
        "query_author": lambda row: bool(str(row["query_author"]).strip()),
    }
    missing = {
        f"missing_{name}": sum(not check(row) for row in rows)
        for name, check in checks.items()
    }
    return {
        "queries": len({row["search_query"] for row in rows}),
        "candidate_rows": len(rows),
        "pending_snapshot_cards": sum(
            str(row["card_id"]).startswith("pending_") for row in rows
        ),
        **missing,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sheet", nargs="?", type=Path, default=SHEET)
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show unfinished human review fields without changing labels",
    )
    args = parser.parse_args()
    if args.status:
        print(json.dumps(review_status(args.sheet), indent=2))
        return
    rows = import_rows(args.sheet)
    QUERIES.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


if __name__ == "__main__":
    main()

"""The CSV review must protect human labels before writing a retrieval baseline."""

import csv
import json

import pytest

from eval.retrieval.import_review import import_rows
from eval.retrieval.run import QUERIES


FIELDS = [
    "query",
    "candidate_card_id",
    "candidate_name",
    "candidate_url",
    "automated_link_status",
    "ai_link_suggestion",
    "link_works_yes_no_unclear",
    "ai_relevance_suggestion",
    "relevant_yes_no_unclear",
    "ai_review_reason",
    "ai_evidence_basis",
    "assigned_reviewer",
    "reviewer",
    "notes",
]


def _write_sheet(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def test_csv_review_import_requires_confirmed_human_labels(tmp_path):
    queries = [json.loads(line)["query"] for line in QUERIES.read_text(encoding="utf-8").splitlines() if line]
    rows = [
        {
            "query": query,
            "candidate_card_id": f"card_{index:08x}",
            "candidate_name": "Reviewed result",
            "candidate_url": "https://example.org/",
            "automated_link_status": "Opened",
            "link_works_yes_no_unclear": "Yes",
            "relevant_yes_no_unclear": "Yes",
            "reviewer": "member one" if index % 2 else "member two",
            "notes": "",
        }
        for index, query in enumerate(queries, 1)
    ]
    path = tmp_path / "review.csv"
    _write_sheet(path, rows)
    imported = import_rows(path)
    assert len(imported) == len(queries)
    assert all(item["review_status"] == "verified" for item in imported)

    rows[0]["link_works_yes_no_unclear"] = "No"
    _write_sheet(path, rows)
    with pytest.raises(ValueError, match="unconfirmed link"):
        import_rows(path)

    rows[0]["link_works_yes_no_unclear"] = "Unclear"
    _write_sheet(path, rows)
    with pytest.raises(ValueError, match="Unreviewed link status"):
        import_rows(path)

    rows[0]["link_works_yes_no_unclear"] = "Yes"
    rows[0]["relevant_yes_no_unclear"] = ""
    rows[0]["ai_relevance_suggestion"] = "Yes"
    rows[0]["assigned_reviewer"] = "Tawassul"
    _write_sheet(path, rows)
    with pytest.raises(ValueError, match="Unreviewed candidates"):
        import_rows(path)

"""The review importer fails closed until every human judgment is complete."""

import csv
import json

import pytest

from eval.retrieval import import_review


def fixture(tmp_path, monkeypatch, *, include_second=True):
    queries = tmp_path / "queries.jsonl"
    queries.write_text(
        json.dumps(
            {
                "query": "map hosting",
                "review_status": "pending",
                "relevant_card_ids": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    candidates = tmp_path / "candidates.csv"
    with candidates.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["search_query", "card_id"])
        writer.writeheader()
        writer.writerows(
            [
                {"search_query": "map hosting", "card_id": "card_a"},
                {"search_query": "map hosting", "card_id": "card_b"},
            ]
        )
    answers = tmp_path / "answers.csv"
    fields = [
        "query",
        "candidate_card_id",
        "relevant_yes_no_unclear",
        "link_works_yes_no_unclear",
        "reviewer",
        "human_query",
        "query_author",
    ]
    with answers.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(
            {
                "query": "map hosting",
                "candidate_card_id": "card_a",
                "relevant_yes_no_unclear": "Yes",
                "link_works_yes_no_unclear": "Yes",
                "reviewer": "Tawassul",
                "human_query": "hosting maps with open source software",
                "query_author": "Tawassul",
            }
        )
        if include_second:
            writer.writerow(
                {
                    "query": "map hosting",
                    "candidate_card_id": "card_b",
                    "relevant_yes_no_unclear": "No",
                    "link_works_yes_no_unclear": "Yes",
                    "reviewer": "Ayesha",
                    "human_query": "hosting maps with open source software",
                    "query_author": "Tawassul",
                }
            )
    monkeypatch.setattr(import_review, "QUERIES", queries)
    return answers, candidates


def test_csv_import_requires_human_link_and_relevance_for_every_candidate(
    tmp_path, monkeypatch
):
    answers, candidates = fixture(tmp_path, monkeypatch)
    result = import_review.import_rows(answers, candidates_path=candidates)
    assert result == [
        {
            "query": "hosting maps with open source software",
            "draft_query": "map hosting",
            "relevant_card_ids": ["card_a"],
            "review_status": "verified",
            "reviewers": ["Ayesha", "Tawassul"],
            "query_author": "Tawassul",
        }
    ]

    rows = list(csv.DictReader(answers.open(encoding="utf-8")))
    rows[0]["link_works_yes_no_unclear"] = "No"
    with answers.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="unconfirmed link"):
        import_review.import_rows(answers, candidates_path=candidates)


def test_missing_candidate_cannot_become_verified(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch, include_second=False)
    with pytest.raises(ValueError, match="Missing candidate review"):
        import_review.import_rows(answers, candidates_path=candidates)


def test_unknown_candidate_cannot_become_verified(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch)
    with answers.open("a", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerow(
            ["map hosting", "card_fake", "yes", "yes", "Tawassul"]
        )
    with pytest.raises(ValueError, match="Unknown candidate"):
        import_review.import_rows(answers, candidates_path=candidates)


def test_external_lead_needs_snapshot_card_before_import(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch)
    rows = list(csv.DictReader(answers.open(encoding="utf-8")))
    rows.append(
        {
            **rows[0],
            "candidate_card_id": "pending_map_product",
            "relevant_yes_no_unclear": "Yes",
        }
    )
    with answers.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    with candidates.open("a", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerow(["map hosting", "pending_map_product"])

    assert import_review.review_status(answers)["pending_snapshot_cards"] == 1
    with pytest.raises(ValueError, match="needs a snapshot card ID"):
        import_review.import_rows(answers, candidates_path=candidates)


def test_original_ai_query_cannot_be_imported_as_human_written(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch)
    rows = list(csv.DictReader(answers.open(encoding="utf-8")))
    for row in rows:
        row["human_query"] = "map hosting"
    with answers.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="human query rewrite"):
        import_review.import_rows(answers, candidates_path=candidates)


def test_status_reports_unfinished_fields_without_importing(tmp_path, monkeypatch):
    answers, _ = fixture(tmp_path, monkeypatch)
    status = import_review.review_status(answers)
    assert status["queries"] == 1
    assert status["candidate_rows"] == 2
    assert all(
        value == 0 for key, value in status.items() if key.startswith("missing_")
    )


def test_query_author_may_be_the_other_member(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch)
    rows = list(csv.DictReader(answers.open(encoding="utf-8")))
    for row in rows:
        row["reviewer"] = "Tawassul"
        row["query_author"] = "Ayesha"
    rows.append(
        {
            **rows[0],
            "query": "book catalog",
            "candidate_card_id": "card_c",
            "human_query": "catalog books for readers",
            "reviewer": "Ayesha",
            "query_author": "Tawassul",
        }
    )
    with answers.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    with candidates.open("a", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerow(["book catalog", "card_c"])
    with import_review.QUERIES.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"query": "book catalog"}) + "\n")

    result = import_review.import_rows(answers, candidates_path=candidates)
    assert [item["query_author"] for item in result] == ["Ayesha", "Tawassul"]

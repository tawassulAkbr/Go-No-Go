import csv
import json

import pytest

from eval.retrieval import import_review


def fixture(tmp_path, monkeypatch, *, include_second=True):
    queries = tmp_path / "queries.jsonl"
    queries.write_text(json.dumps({"query": "map hosting", "review_status": "pending",
                                   "relevant_card_ids": []}) + "\n", encoding="utf-8")
    candidates = tmp_path / "candidates.csv"
    with candidates.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["search_query", "card_id"])
        writer.writeheader()
        writer.writerows([{"search_query": "map hosting", "card_id": "card_a"},
                          {"search_query": "map hosting", "card_id": "card_b"}])
    answers = tmp_path / "answers.csv"
    with answers.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["query", "candidate_card_id",
                                                    "relevant_yes_no", "reviewer"])
        writer.writeheader()
        writer.writerow({"query": "map hosting", "candidate_card_id": "card_a",
                         "relevant_yes_no": "yes", "reviewer": "Tawassul"})
        if include_second:
            writer.writerow({"query": "map hosting", "candidate_card_id": "card_b",
                             "relevant_yes_no": "no", "reviewer": "Ayesha"})
    monkeypatch.setattr(import_review, "QUERIES", queries)
    return answers, candidates


def test_current_csv_columns_import_with_complete_candidate_coverage(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch)
    result = import_review.import_rows(answers, candidates_path=candidates)
    assert result == [{"query": "map hosting", "relevant_card_ids": ["card_a"],
                       "review_status": "verified", "reviewers": ["Ayesha", "Tawassul"]}]


def test_missing_candidate_cannot_become_verified(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch, include_second=False)
    with pytest.raises(ValueError, match="Missing candidate review"):
        import_review.import_rows(answers, candidates_path=candidates)


def test_unknown_candidate_cannot_become_verified(tmp_path, monkeypatch):
    answers, candidates = fixture(tmp_path, monkeypatch)
    with answers.open("a", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["map hosting", "card_fake", "yes", "Tawassul"])
    with pytest.raises(ValueError, match="Unknown candidate"):
        import_review.import_rows(answers, candidates_path=candidates)

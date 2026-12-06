import csv
import json

import pytest
import httpx

from jobs.finetune.draft_labels_direct import (
    DIMENSIONS,
    ROOT,
    check_ollama_model,
    draft_card,
    ensure_review_queue,
    parse_ratings,
    select_cards,
    write_review_queue,
)


def test_provisional_queue_is_source_diverse_and_requires_human_review(tmp_path):
    cards = select_cards(ROOT / "data/snapshot/cards.jsonl.gz", set(), 75)
    assert len({card["id"] for card in cards}) == 75
    output = tmp_path / "review.csv"
    write_review_queue(cards, output)
    with output.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 75
    assert {row["source"] for row in rows} == {"hn", "crates", "rubygems"}
    assert {row["human_review_status"] for row in rows} == {"pending"}


def test_existing_review_queue_is_preserved(tmp_path):
    cards = [
        {
            "id": "card_one",
            "problem": "Problem",
            "text": "Some evidence",
            "source": "hn",
        }
    ]
    output = tmp_path / "review.csv"
    write_review_queue(cards, output)
    text = output.read_text(encoding="utf-8").replace("pending", "completed")
    output.write_text(text, encoding="utf-8")
    ensure_review_queue(cards, output)
    assert output.read_text(encoding="utf-8") == text
    with pytest.raises(ValueError, match="refusing to overwrite"):
        ensure_review_queue([{"id": "other"}], output)


def test_draft_rejects_unsupplied_evidence_id():
    ratings = {
        dimension: {
            "score": 1,
            "confidence": 0.2,
            "evidence_ids": ["made_up#c0"],
            "reason": "Sparse evidence.",
        }
        for dimension in DIMENSIONS
    }
    with pytest.raises(ValueError, match="invalid values"):
        parse_ratings(json.dumps(ratings), "card_real#c0")


def test_ollama_drafts_remain_unchecked():
    def respond(request):
        assert str(request.url) == "http://127.0.0.1:11434/api/chat"
        payload = json.loads(request.content)
        assert payload["stream"] is False
        assert set(payload["format"]["properties"]) == set(DIMENSIONS)
        evidence_id = "card_one#c0"
        ratings = {
            dimension: {
                "score": 1,
                "confidence": 0.2,
                "evidence_ids": [evidence_id],
                "reason": f"Single source for {dimension}.",
            }
            for dimension in DIMENSIONS
        }
        return httpx.Response(200, json={"message": {"content": json.dumps(ratings)}})

    card = {
        "id": "card_one",
        "name": "Example product",
        "problem": "Example problem",
        "text": "A maker describes a possible problem.",
    }
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        rows = draft_card(
            client, card, "qwen2.5:1.5b-instruct", "ollama", "http://127.0.0.1:11434"
        )
    assert len(rows) == 6
    assert all(row["checked"] is False and row["checked_by"] is None for row in rows)


def test_rejects_overconfident_single_source_draft():
    ratings = {
        dimension: {
            "score": 5,
            "confidence": 1,
            "evidence_ids": ["card_one#c0"],
            "reason": f"Claim for {dimension}.",
        }
        for dimension in DIMENSIONS
    }
    with pytest.raises(ValueError, match="invalid values"):
        parse_ratings(json.dumps(ratings), "card_one#c0")


def test_ollama_preflight_requires_selected_model():
    def respond(request):
        assert str(request.url) == "http://127.0.0.1:11434/api/tags"
        return httpx.Response(200, json={"models": []})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(ValueError, match="ollama pull"):
            check_ollama_model(
                client, "http://127.0.0.1:11434", "qwen2.5:1.5b-instruct"
            )

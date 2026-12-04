from datetime import date

from contracts import Card

from services.analyst.src.analysis import detect_gaps, embedding, recompute


def card(name, day, text=None):
    return Card(
        id="card_" + name.lower().replace(" ", "_"),
        name=name,
        summary=name,
        problem=name,
        customer="developers",
        niche_tags=[],
        stage="unknown",
        funding_usd=None,
        source="hn",
        url="https://example.org/" + name.replace(" ", "-"),
        published_at=date.fromisoformat(day),
        fetched_at=date.fromisoformat(day),
        text=text or name,
    )


def test_toy_niches_have_named_trends_and_monthly_counts():
    cards = [
        card("Budget tracker", "2026-01-01"),
        card("Budget planner", "2026-02-01"),
        card("Budget calendar", "2026-03-01"),
        card("Budget report", "2026-04-01"),
    ]
    result = recompute(cards, cluster_count=1)
    niche = result["niches"][0]
    assert niche["size"] == 4
    assert "Budget" in niche["name"]
    assert niche["trend_label"] in {"rising", "flat", "saturated"}
    monthly = result["trends"][niche["id"]]["months"]
    assert monthly[-1]["launches"] == 1
    assert monthly[-1]["mentions"] == 0
    assert len(monthly) == 12


def test_recurring_explicit_gap_has_evidence_ids():
    cards = [
        card(
            "Request one",
            "2026-01-01",
            "I wish there was offline syncing for research.",
        ),
        card(
            "Request two",
            "2026-02-01",
            "I wish there was offline syncing for research.",
        ),
    ]
    result = detect_gaps(cards, [0, 0])
    assert len(result) == 1
    assert result[0]["evidence_ids"] == ["card_request_one#c0", "card_request_two#c0"]
    assert result[0]["strength"] == 2


def test_generated_audit_and_generic_feedback_are_not_market_gaps():
    cards = [
        card(
            "Seed audit - 1",
            "2026-01-01",
            "Auto-generated: I wish there was a way to hear your feedback.",
        ),
        card(
            "Seed audit - 2",
            "2026-02-01",
            "Auto-generated: I wish there was a way to hear your feedback.",
        ),
        card(
            "Real request one",
            "2026-03-01",
            "I am frustrated with losing offline edits after reconnecting.",
        ),
        card(
            "Real request two",
            "2026-04-01",
            "I am frustrated with losing offline edits after reconnecting.",
        ),
    ]

    result = detect_gaps(cards, [0, 0, 0, 0])

    assert len(result) == 1
    assert result[0]["evidence_ids"] == [
        "card_real_request_one#c0",
        "card_real_request_two#c0",
    ]


def test_embedding_is_deterministic():
    assert (embedding("Research notes") == embedding("Research notes")).all()

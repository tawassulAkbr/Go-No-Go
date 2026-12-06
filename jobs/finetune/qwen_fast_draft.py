"""Draft compact, unchecked six-dimension labels from a reviewed card queue."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from jobs.finetune.prepare_dataset import validate_annotation  # noqa: E402

DIMENSIONS = (
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
)
MAX_SCORE = (2, 2, 2, 2, 2, 2)
SCHEMA = {
    "type": "object",
    "properties": {
        "ratings": {
            "type": "array",
            "minItems": 6,
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "score": {"type": "integer", "minimum": 0, "maximum": 5},
                    "reason": {"type": "string", "minLength": 8, "maxLength": 85},
                },
                "required": ["score", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["ratings"],
    "additionalProperties": False,
}


def draft(client: httpx.Client, card: dict, model: str, url: str) -> list[dict]:
    evidence_id = card["evidence_id"]
    descriptions = "\n".join(
        f"{dimension}: "
        + next(
            line.removeprefix("description: ")
            for line in (ROOT / "rubrics" / f"{dimension}@v1.yaml")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.startswith("description: ")
        )
        for dimension in DIMENSIONS
    )
    prompt = (
        "Draft six conservative rubric scores from ONE source card. No independent "
        "corroboration or student profile is supplied. Do not invent facts. "
        "Return JSON with ratings array in exactly this order: "
        + ", ".join(DIMENSIONS)
        + ". Each item has score and a distinct, evidence-specific reason of 5-12 words. "
        "Maximum scores in order: 2,2,2,2,2,2. Use 0 for no support, 1 for "
        "an assertion, 2 for limited direct support; risk follows its rubric "
        "(higher means lower risk).\n"
        + descriptions
        + "\nIDEA: "
        + card["idea"][:180]
        + "\nEVIDENCE: ["
        + evidence_id
        + "] "
        + card["evidence_quote"][:500]
    )
    response = client.post(
        url.rstrip("/") + "/api/chat",
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "format": SCHEMA,
            "options": {"temperature": 0, "num_predict": 420},
        },
    )
    response.raise_for_status()
    value = json.loads(response.json()["message"]["content"])
    ratings = value["ratings"]
    if len(ratings) != 6:
        raise ValueError("Qwen returned a wrong number of ratings")
    reasons = [rating["reason"].strip() for rating in ratings]
    repeated_reasons = len({reason.casefold() for reason in reasons}) != 6
    rows = []
    for index, (dimension, rating) in enumerate(
        zip(DIMENSIONS, ratings, strict=True), 1
    ):
        score = rating["score"]
        if type(score) is not int or not 0 <= score <= 5:
            raise ValueError(f"invalid score for {dimension}: {score}")
        capped = score > MAX_SCORE[index - 1]
        if capped:
            score = MAX_SCORE[index - 1]
        reason = (
            f"Single-source evidence cannot establish {dimension} at high confidence."
            if capped or repeated_reasons
            else rating["reason"].strip()
        )
        row = {
            "idea_id": card["idea_id"],
            "dimension": dimension,
            "idea": card["idea"],
            "evidence": [
                {
                    "evidence_id": evidence_id,
                    "card_id": card["idea_id"],
                    "quote": card["evidence_quote"],
                }
            ],
            "case_type": "thin_evidence",
            "score": score,
            "confidence": 0.3,
            "evidence_ids": [evidence_id],
            "reason": reason,
            "checked": False,
            "checked_by": None,
            "rubric_version": "v1",
        }
        validate_annotation(row, index)
        rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--queue", type=Path, default=ROOT / "jobs/finetune/review_queue.csv"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "jobs/finetune/annotations_draft.jsonl"
    )
    parser.add_argument("--url", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default="qwen2.5:1.5b-instruct")
    parser.add_argument("--limit", type=int, default=75)
    args = parser.parse_args()
    with args.queue.open(newline="", encoding="utf-8-sig") as source:
        cards = list(csv.DictReader(source))
    if any(card.get("human_review_status") != "completed" for card in cards):
        parser.error("review queue has incomplete cards")
    if args.limit <= 0:
        parser.error("--limit must be positive")
    cards = cards[: args.limit]
    completed = set()
    if args.output.exists():
        for line in args.output.read_text(encoding="utf-8").splitlines():
            if line.strip():
                completed.add(json.loads(line)["idea_id"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with (
        httpx.Client(timeout=180) as client,
        args.output.open("a", encoding="utf-8") as target,
    ):
        for index, card in enumerate(cards, 1):
            if card["idea_id"] in completed:
                continue
            try:
                rows = draft(client, card, args.model, args.url)
            except (
                httpx.HTTPError,
                ValueError,
                KeyError,
                TypeError,
                json.JSONDecodeError,
            ) as exc:
                print(
                    f"draft stopped at {index}/{len(cards)} {card['idea_id']}: {exc}",
                    file=sys.stderr,
                )
                return 1
            target.write(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
            )
            target.flush()
            print(f"drafted {index}/{len(cards)} {card['idea_id']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

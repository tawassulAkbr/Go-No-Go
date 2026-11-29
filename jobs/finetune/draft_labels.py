"""Draft six rubric labels per KB card through the internal M5 LLM service."""

import argparse
import asyncio
import gzip
import json
from pathlib import Path

from pydantic import create_model

from llm import LLMClient
from llm.scoring import Rating

ROOT = Path(__file__).resolve().parents[2]
DIMENSIONS = (
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
)


async def draft(card: dict, dimension: str, rubrics_dir: Path) -> dict:
    evidence_id = f"{card['id']}#c0"
    quote = card.get("text") or card.get("summary") or card["name"]
    evidence = [
        {"evidence_id": evidence_id, "card_id": card["id"], "quote": quote[:1200]}
    ]
    rubric = (rubrics_dir / f"{dimension}@v1.yaml").read_text(encoding="utf-8")
    schema = create_model(f"{dimension.title()}Draft", rating=(Rating, ...))
    client = LLMClient(f"draft-{card['id']}-{dimension}")
    result = await client.chat(
        [
            {
                "role": "system",
                "content": "Draft a conservative label for the opportunity represented by the idea and its evidence. This is a draft for human review, not a final truth. Apply the rubric. Cite only supplied evidence IDs. Return JSON only.\n"
                + rubric,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "idea": card.get("problem") or card.get("name"),
                        "evidence": evidence,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        schema,
    )
    rating = result.rating
    if not set(rating.evidence_ids) <= {evidence_id}:
        raise ValueError(f"M5 draft cited an unknown evidence ID for {card['id']}")
    return {
        "idea_id": card["id"],
        "dimension": dimension,
        "idea": card.get("problem") or card.get("name"),
        "evidence": evidence,
        "case_type": "thin_evidence",
        **rating.model_dump(),
        "checked": False,
        "checked_by": None,
        "rubric_version": "v1",
    }


async def run(
    snapshot: Path,
    rubric_dir: Path,
    output: Path,
    card_limit: int,
    offset: int,
    append: bool,
) -> int:
    if card_limit <= 0:
        raise ValueError("--cards must be positive")
    ids_path = ROOT / "eval/labelled/ids.txt"
    if not ids_path.exists():
        raise ValueError(f"Add reserved P12 IDs before drafting: {ids_path}")
    reserved_ids = {
        line.strip()
        for line in ids_path.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }
    if not reserved_ids:
        raise ValueError(
            "Both members must reserve P12 idea IDs before drafting labels"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    eligible = 0
    drafted_cards = 0
    mode = "a" if append else "w"
    with (
        gzip.open(snapshot, "rt", encoding="utf-8") as source,
        output.open(mode, encoding="utf-8") as target,
    ):
        for raw in source:
            card = json.loads(raw)
            if not card.get("id") or not (
                card.get("text") or card.get("summary") or card.get("name")
            ):
                continue
            if card["id"] in reserved_ids:
                continue
            if eligible < offset:
                eligible += 1
                continue
            eligible += 1
            for dimension in DIMENSIONS:
                record = await draft(card, dimension, rubric_dir)
                target.write(json.dumps(record, ensure_ascii=False) + "\n")
                count += 1
            drafted_cards += 1
            if drafted_cards >= card_limit:
                break
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot", type=Path, default=ROOT / "data/snapshot/cards.jsonl.gz"
    )
    parser.add_argument("--rubrics", type=Path, default=ROOT / "rubrics")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "jobs/finetune/annotations.jsonl"
    )
    parser.add_argument(
        "--cards", type=int, default=75, help="75 cards produce about 450 hosted drafts"
    )
    parser.add_argument(
        "--offset-cards",
        type=int,
        default=0,
        help="skip eligible cards for a later batch",
    )
    parser.add_argument(
        "--append", action="store_true", help="append this batch to existing drafts"
    )
    args = parser.parse_args()
    count = asyncio.run(
        run(
            args.snapshot,
            args.rubrics,
            args.output,
            args.cards,
            args.offset_cards,
            args.append,
        )
    )
    print(
        f"Wrote {count} unchecked drafts to {args.output}. Members must review and correct them."
    )


if __name__ == "__main__":
    main()

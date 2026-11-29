"""Build a human-review sheet with search candidates, never automatic labels."""

import csv
import json
from pathlib import Path

from services.kb.src.retrieval import Retrieval, load_cards

ROOT = Path(__file__).resolve().parents[2]
QUERIES = Path(__file__).with_name("queries.jsonl")
OUTPUT = Path(__file__).with_name("review_sheet.csv")


def main():
    index = Retrieval(load_cards(ROOT / "data/snapshot/cards.jsonl.gz"))
    queries = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines() if line]
    with OUTPUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["query", "candidate_card_id", "candidate_name", "candidate_url", "relevant_yes_no", "reviewer", "notes"])
        writer.writeheader()
        for item in queries:
            for chunk_id in index.keyword(item["query"], {}, 8):
                card, _ = index.by_id[chunk_id]
                writer.writerow({"query": item["query"], "candidate_card_id": card.id,
                                 "candidate_name": card.name, "candidate_url": str(card.url),
                                 "relevant_yes_no": "", "reviewer": "", "notes": ""})
    print(OUTPUT)


if __name__ == "__main__":
    main()

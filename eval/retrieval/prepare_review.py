"""Build a human-review sheet with search candidates, never automatic labels."""

import csv
import json
from pathlib import Path

from services.kb.src.retrieval import Retrieval, load_cards

ROOT = Path(__file__).resolve().parents[2]
QUERIES = Path(__file__).with_name("queries.jsonl")
OUTPUT = Path(__file__).with_name("review_sheet_readable.csv")


def main():
    index = Retrieval(load_cards(ROOT / "data/snapshot/cards.jsonl.gz"))
    queries = [json.loads(line) for line in QUERIES.read_text(encoding="utf-8").splitlines() if line]
    # Excel on Windows recognises the UTF-8 BOM and displays card titles correctly.
    with OUTPUT.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=["search_query", "result_title", "your_answer_yes_no", "your_name", "result_link", "card_id", "notes"])
        writer.writeheader()
        for item in queries:
            for chunk_id in index.keyword(item["query"], {}, 8):
                card, _ = index.by_id[chunk_id]
                writer.writerow({"search_query": item["query"], "result_title": card.name,
                                 "your_answer_yes_no": "", "your_name": "",
                                 "result_link": str(card.url), "card_id": card.id, "notes": ""})
    print(OUTPUT)


if __name__ == "__main__":
    main()

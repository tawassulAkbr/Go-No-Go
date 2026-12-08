"""Measure retrieval quality on the human-labelled snapshot query set."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from services.kb.src.main import CrossEncoder
from services.kb.src.retrieval import COLLECTION, Retrieval, load_cards, vector

ROOT = Path(__file__).resolve().parents[2]
QUERIES = Path(__file__).with_name("queries.jsonl")
BASELINE = Path(__file__).with_name("baseline.json")
MODES = ("vector", "keyword", "hybrid", "reranked")


def load_queries(path: Path = QUERIES) -> list[dict]:
    queries = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(queries) < 20:
        raise ValueError("At least 20 human-reviewed queries are required")
    for item in queries:
        if item.get("review_status") != "verified" or not item.get("relevant_card_ids"):
            raise ValueError("All queries require verified, non-empty relevance labels")
        if not item.get("reviewers"):
            raise ValueError("Each query needs a named human reviewer")
        reviewers = item["reviewers"]
        if not isinstance(reviewers, list) or not all(
            isinstance(name, str) and name.strip() for name in reviewers
        ):
            raise ValueError("Reviewer names must be a list")
        if (
            not isinstance(item.get("query_author"), str)
            or not item["query_author"].strip()
        ):
            raise ValueError("Each query needs an attributed author")
    if len({item["query"].strip().casefold() for item in queries}) != len(queries):
        raise ValueError("Duplicate query in evaluation set")
    author_names = {item["query_author"].strip().casefold() for item in queries}
    if len(author_names) < 2:
        raise ValueError("Both team members must author queries")
    reviewer_names = {
        name.strip().casefold() for item in queries for name in item["reviewers"]
    }
    if len(reviewer_names) < 2:
        raise ValueError("Both team members must contribute relevance judgments")
    if not author_names <= reviewer_names:
        raise ValueError("Query authors must be project reviewers")
    return queries


def build_index(snapshot: Path = ROOT / "data/snapshot/cards.jsonl.gz") -> Retrieval:
    cards = load_cards(snapshot)
    client = QdrantClient(":memory:")
    client.create_collection(
        COLLECTION,
        vectors_config=models.VectorParams(size=512, distance=models.Distance.COSINE),
    )
    for start in range(0, len(cards), 100):
        points = []
        for card in cards[start : start + 100]:
            for number, chunk_start in enumerate(range(0, len(card.text.split()), 240)):
                chunk_id = f"{card.id}#c{number}"
                quote = " ".join(card.text.split()[chunk_start : chunk_start + 240])
                points.append(
                    models.PointStruct(
                        id=str(uuid5(NAMESPACE_URL, chunk_id)),
                        vector=vector(quote),
                        payload={
                            "chunk_id": chunk_id,
                            "card_id": card.id,
                            "text": quote,
                            "source": card.source,
                            "niche": card.niche_tags,
                            "published_at": card.published_at.isoformat()
                            if card.published_at
                            else None,
                        },
                    )
                )
        client.upsert(COLLECTION, points, wait=True)
    return Retrieval(cards, client)


def metrics(rankings: list[list[str]], relevant: list[set[str]]) -> dict[str, float]:
    if not rankings or len(rankings) != len(relevant):
        raise ValueError(
            "Rankings and relevance judgments must have the same nonzero length"
        )
    if any(not truth for truth in relevant):
        raise ValueError("Every query needs at least one relevant card")
    recall = []
    reciprocal = []
    ndcg = []
    for result, truth in zip(rankings, relevant):
        result = list(dict.fromkeys(result))
        recall.append(len(set(result[:5]) & truth) / len(truth))
        reciprocal.append(
            next(
                (1 / (i + 1) for i, card_id in enumerate(result) if card_id in truth), 0
            )
        )
        dcg = sum(
            1 / math.log2(i + 2)
            for i, card_id in enumerate(result[:10])
            if card_id in truth
        )
        ideal = sum(1 / math.log2(i + 2) for i in range(min(len(truth), 10)))
        ndcg.append(dcg / ideal if ideal else 0)
    size = len(rankings)
    return {
        "recall_at_5": round(sum(recall) / size, 4),
        "mrr": round(sum(reciprocal) / size, 4),
        "ndcg_at_10": round(sum(ndcg) / size, 4),
    }


def evaluate(index: Retrieval, queries: list[dict], reranker=None) -> dict:
    if reranker is None:
        reranker = CrossEncoder()
    results = {}
    relevant = [set(item["relevant_card_ids"]) for item in queries]
    for mode in MODES:
        rankings = [
            [
                row["card_id"]
                for row in index.search(
                    item["query"], 10, {}, mode=mode, reranker=reranker
                )
            ]
            for item in queries
        ]
        results[mode] = metrics(rankings, relevant)
    query_set = hashlib.sha256(
        json.dumps(queries, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {
        "snapshot_version": index.version,
        "query_set_sha256": query_set,
        "queries": len(queries),
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-baseline", action="store_true")
    args = parser.parse_args()
    queries = load_queries()
    report = evaluate(build_index(), queries)
    if args.write_baseline:
        BASELINE.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

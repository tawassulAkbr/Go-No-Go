"""Reproducible niche candidates and trend signals over public idea cards."""

import hashlib
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime

import numpy as np
from contracts import Card

TOKEN = re.compile(r"[a-z][a-z0-9]{2,}")
STOP = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "your",
    "you",
    "are",
    "app",
    "new",
    "using",
    "show",
    "made",
    "tool",
    "code",
    "open",
    "source",
    "can",
    "was",
    "has",
    "have",
    "how",
    "all",
    "one",
    "its",
    "our",
    "but",
    "not",
    "use",
    "used",
    "some",
    "more",
    "into",
    "what",
    "why",
    "who",
    "when",
    "where",
    "now",
    "get",
    "just",
    "like",
    "any",
    "about",
    "than",
    "out",
    "here",
    "https",
    "http",
    "www",
    "com",
    "org",
    "net",
    "github",
    "gitlab",
    "html",
    "readme",
}
DIMENSIONS = 512


def embedding(text: str) -> np.ndarray:
    values = np.zeros(DIMENSIONS, dtype=np.float32)
    for token in re.findall(r"\w+", text.casefold()):
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        values[int.from_bytes(digest, "big") % DIMENSIONS] += 1 if digest[0] & 1 else -1
    norm = np.linalg.norm(values)
    return values / (norm or 1)


def _month(value: date | datetime | None) -> str | None:
    return value.strftime("%Y-%m") if value else None


def _slope(counts: list[int]) -> float:
    x = np.arange(len(counts), dtype=float)
    if len(counts) < 2:
        return 0.0
    return float(np.polyfit(x, counts, 1)[0])


def _recent_months(last: str | None, count: int = 12) -> list[str]:
    if last is None:
        return []
    year, month = map(int, last.split("-"))
    result = []
    for offset in range(count - 1, -1, -1):
        index = year * 12 + month - 1 - offset
        result.append(f"{index // 12:04d}-{index % 12 + 1:02d}")
    return result


def recompute(cards: list[Card], cluster_count: int = 8) -> dict:
    """Cluster ingestion-compatible embeddings, then derive explainable signals."""
    if not cards:
        return {"niches": [], "trends": {}, "gaps": [], "cards": 0}
    vectors = np.stack([embedding(card.text) for card in cards])
    count = min(cluster_count, len(cards))
    # Seed with diverse points so a fixed snapshot always gives fixed clusters.
    seeds = [0]
    for _ in range(1, count):
        similarity = vectors @ vectors[seeds].T
        seeds.append(int(np.argmin(similarity.max(axis=1))))
    centroids = vectors[seeds].copy()
    for _ in range(12):
        labels = (vectors @ centroids.T).argmax(axis=1)
        updated = np.stack(
            [
                vectors[labels == n].mean(axis=0)
                if np.any(labels == n)
                else centroids[n]
                for n in range(count)
            ]
        )
        norms = np.linalg.norm(updated, axis=1, keepdims=True)
        updated /= np.where(norms == 0, 1, norms)
        if np.allclose(updated, centroids, atol=1e-5):
            break
        centroids = updated
    labels = (vectors @ centroids.T).argmax(axis=1)
    all_terms = Counter(
        token
        for card in cards
        for token in set(TOKEN.findall(card.text.lower()))
        if token not in STOP
    )
    newest = max(
        (_month(card.published_at) for card in cards if card.published_at), default=None
    )
    niches = []
    trends = {}
    for n in range(count):
        members = [card for i, card in enumerate(cards) if labels[i] == n]
        if not members:
            continue
        terms = Counter(
            token
            for card in members
            for token in set(TOKEN.findall(card.text.lower()))
            if token not in STOP
        )
        distinctive = sorted(
            (term for term in terms if terms[term] >= 3),
            key=lambda term: (
                -terms[term] * math.log1p(len(cards) / all_terms[term]),
                term,
            ),
        )
        name = " / ".join(distinctive[:2]).title() or f"Niche {n + 1}"
        niche_id = f"niche_{n + 1}"
        monthly = Counter(
            _month(card.published_at) for card in members if card.published_at
        )
        months = _recent_months(newest)
        # This snapshot contains launches/listings but no independent mention counts.
        series = [
            {"month": month, "launches": monthly[month], "mentions": 0}
            for month in months
        ]
        slope = _slope([monthly[month] for month in months])
        label = (
            "saturated"
            if len(members) >= 100 and slope <= 0
            else "rising"
            if slope > 0.25
            else "flat"
        )
        niches.append(
            {
                "id": niche_id,
                "name": name,
                "size": len(members),
                "trend_slope": round(slope, 3),
                "trend_label": label,
            }
        )
        trends[niche_id] = {
            "niche_id": niche_id,
            "as_of": newest,
            "months": series,
            "mentions_available": False,
            "trend_label": label,
            "trend_slope": round(slope, 3),
        }
    gaps = detect_gaps(cards, labels)
    return {"niches": niches, "trends": trends, "gaps": gaps, "cards": len(cards)}


def detect_gaps(cards: list[Card], labels: np.ndarray) -> list[dict]:
    """Only recurring explicit requests become candidate gaps; evidence is mandatory."""
    patterns = [
        re.compile(
            r"\b(?:i wish there (?:was|were)|looking for|missing feature|need a way to|"
            r"would love (?:a|an|to)|i need (?:a|an|to)|i needed (?:a|an|to))\s+"
            r"([^.!?]{8,100})",
            re.I,
        ),
        re.compile(
            r"\b(?:i am|i'm|we are|we're) (?:tired|frustrated) (?:of|with)\s+"
            r"([^.!?]{8,100})",
            re.I,
        ),
    ]
    # People can describe the same time sink with different words. Require
    # first-person intent, an unwanted activity and an explicit duration.
    time_loss = re.compile(
        r"\bi (?:want(?:ed)?|need(?:ed)?|wish)\b[^.!?]{0,120}?"
        r"(?:without (?:ending up )?|stop |avoid |cut down on |change the habit of [^.!?]{0,80}?and )"
        r"([a-z]{3,}ing) (?:away |for )?(?:(?:an?|one|two|three|several|\d+) )?"
        r"(?:hours?|minutes?|days?)\b", re.I,
    )
    requests = defaultdict(list)
    for index, card in enumerate(cards):
        text = card.text.casefold()
        name = card.name.casefold()
        if (
            "auto-generated" in text
            or "seed audit" in name
            or "seed audit" in text[:300]
        ):
            continue
        # The ideator receives the first 500 characters of the first chunk.
        for loss in time_loss.finditer(text[:500]):
            activity = loss[1].removeprefix("doom")
            phrase = f"Reduce time lost to {activity}"
            requests[(int(labels[index]), phrase.lower())].append((card, phrase))
        for pattern in patterns:
            for match in pattern.finditer(card.text[:500]):
                phrase = match.group(1).strip()
                if {"feedback", "thoughts", "suggestions"} & set(
                    TOKEN.findall(phrase.casefold())
                ):
                    continue
                key = (int(labels[index]), " ".join(TOKEN.findall(phrase.lower())[:5]))
                if key[1]:
                    requests[key].append((card, phrase))
    gaps = []
    for (niche, phrase_key), matches in sorted(requests.items()):
        unique = {card.id: (card, phrase) for card, phrase in matches}
        if len(unique) < 2 or len({str(card.url) for card, _ in unique.values()}) < 2:
            continue
        # A matching product title weakens the claimed absence; omit the gap.
        keywords = set(phrase_key.split())
        if any(
            keywords.issubset(set(TOKEN.findall(card.name.lower())))
            for card in cards
            if card.id not in unique
        ):
            continue
        evidence = sorted(card.id + "#c0" for card, _ in unique.values())
        gaps.append(
            {
                "gap_id": "gap_"
                + hashlib.sha1(
                    (str(niche) + phrase_key).encode(), usedforsecurity=False
                ).hexdigest()[:10],
                "niche": f"niche_{niche + 1}",
                "description": matches[0][1],
                "evidence_ids": evidence,
                "strength": len(evidence),
            }
        )
    return gaps

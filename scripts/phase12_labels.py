"""Prepare and verify human verdict labels for Phase 12."""

from __future__ import annotations

from pathlib import Path


def read_reserved_ids(path: Path, minimum: int = 30) -> list[str]:
    if not path.is_file():
        raise ValueError(f"reserved ID file is missing: {path}")
    ids = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if len(ids) != len(set(ids)):
        raise ValueError("reserved idea IDs must be unique")
    if any(any(char.isspace() for char in idea_id) for idea_id in ids):
        raise ValueError("reserved idea IDs cannot contain whitespace")
    if len(ids) < minimum:
        raise ValueError(f"need at least {minimum} reserved idea IDs; found {len(ids)}")
    return ids

"""Fail closed when Phase 12 verdict ideas appear in fine-tuning training data."""

from __future__ import annotations

from pathlib import Path


def read_reserved_ids(path: Path) -> set[str]:
    if not path.is_file():
        raise ValueError(f"reserved idea ID file is missing: {path}")
    ids = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not ids:
        raise ValueError("reserved idea ID file contains no reviewed ideas")
    if len(ids) != len(set(ids)):
        raise ValueError("reserved idea IDs must be unique")
    return set(ids)

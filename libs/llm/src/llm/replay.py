"""Deterministic replay of recorded internal-service results."""

import json
import os
from pathlib import Path
from typing import Any


class ToolReplay:
    def __init__(self, path: str | Path):
        self.records = [
            json.loads(line)
            for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.calls = [
            record for record in self.records if record.get("kind") == "tool_call"
        ]
        self.cursor = 0

    def call(self, name: str, method: str, path: str, body: Any = None) -> Any:
        expected = f"{name}:{method.upper()} {path}"
        while self.cursor < len(self.calls):
            record = self.calls[self.cursor]
            self.cursor += 1
            if record.get("tool") != expected:
                continue
            if record.get("error"):
                raise RuntimeError(f"Recorded tool call failed: {record['error']}")
            return record.get("output")
        raise RuntimeError(f"No recorded result remains for {expected}")


_tapes: dict[str, ToolReplay] = {}


def replay_service_call(name: str, method: str, path: str, body: Any = None) -> Any:
    location = os.getenv("TOOL_REPLAY_FILE")
    if not location:
        raise RuntimeError(
            "TOOL_REPLAY_FILE is required for deterministic service replay"
        )
    tape = _tapes.get(location)
    if tape is None:
        tape = _tapes[location] = ToolReplay(location)
    return tape.call(name, method, path, body)

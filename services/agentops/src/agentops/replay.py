"""Prepare and optionally execute a deterministic replay from a stored run."""

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _cassette_key(messages: Any, schema: Any) -> str:
    encoded = json.dumps(
        [messages, schema], sort_keys=True, ensure_ascii=False
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def prepare_replay(records: list[dict[str, Any]], cassette_dir: Path) -> dict[str, int]:
    cassette_dir.mkdir(parents=True, exist_ok=True)
    llm_calls = tool_calls = 0
    for record in records:
        if record.get("kind") == "llm_call":
            request = record.get("input") or {}
            response = (record.get("output") or {}).get("response")
            if not isinstance(request.get("messages"), list) or not isinstance(
                response, dict
            ):
                continue
            key = _cassette_key(request["messages"], request.get("output_schema"))
            (cassette_dir / f"{key}.json").write_text(
                json.dumps(response, sort_keys=True), encoding="utf-8"
            )
            llm_calls += 1
        elif record.get("kind") == "tool_call":
            tool_calls += 1
    return {"llm_cassettes": llm_calls, "tool_results": tool_calls}


def load_run(run_id: str, trace_dir: Path) -> list[dict[str, Any]]:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", run_id):
        raise ValueError("run ID contains unsupported characters")
    path = trace_dir / f"{run_id}.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"trace not found for run {run_id}")
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        raise ValueError("trace contains no replay records")
    return records


def replay(run_id: str, command: list[str] | None = None) -> int:
    trace_dir = Path(os.getenv("AGENTOPS_TRACE_DIR", "/data/agentops/traces"))
    records = load_run(run_id, trace_dir)
    with tempfile.TemporaryDirectory(prefix="agentops-replay-") as temporary:
        cassette_dir = Path(temporary) / "llm-cassettes"
        counts = prepare_replay(records, cassette_dir)
        env = os.environ.copy()
        env.update(
            LLM_MODE="replay",
            LLM_CASSETTES=str(cassette_dir),
            TOOL_REPLAY_FILE=str(trace_dir / f"{run_id}.jsonl"),
        )
        if command:
            return subprocess.run(command, env=env, check=False).returncode
        print(
            json.dumps(
                {
                    "run_id": run_id,
                    "records": len(records),
                    **counts,
                    "replay_ready": True,
                    "next_step": "Set AGENTOPS_REPLAY_COMMAND or pass `-- <command>` to execute the workflow against recorded responses.",
                },
                sort_keys=True,
            )
        )
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command and os.getenv("AGENTOPS_REPLAY_COMMAND"):
        command = shlex.split(os.environ["AGENTOPS_REPLAY_COMMAND"])
    try:
        return replay(args.run_id, command or None)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"replay failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

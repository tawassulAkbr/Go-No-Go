import json

import pytest

from libs.llm.src.llm.replay import ToolReplay
from services.agentops.src.agentops.replay import load_run, prepare_replay


def test_tool_replay_returns_recorded_value_instead_of_calling_network(tmp_path):
    path = tmp_path / "run.jsonl"
    path.write_text(
        json.dumps(
            {
                "kind": "tool_call",
                "tool": "profile:GET /runs/run-1",
                "output": {"state": "done"},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    assert ToolReplay(path).call("profile", "GET", "/runs/run-1") == {"state": "done"}


def test_replay_cassettes_are_keyed_like_llm_client(tmp_path):
    from libs.llm.src.llm import fingerprint

    messages = [{"role": "user", "content": "review this"}]
    schema = {"type": "object"}
    records = [
        {
            "kind": "llm_call",
            "input": {"messages": messages, "output_schema": schema},
            "output": {"response": {"model": "fixture", "content": "{}", "usage": {}}},
        }
    ]
    result = prepare_replay(records, tmp_path)

    assert result["llm_cassettes"] == 1
    assert (
        json.loads((tmp_path / f"{fingerprint([messages, schema])}.json").read_text())[
            "model"
        ]
        == "fixture"
    )


def test_replay_rejects_traversal_and_missing_run(tmp_path):
    with pytest.raises(ValueError, match="unsupported"):
        load_run("../other", tmp_path)
    with pytest.raises(FileNotFoundError):
        load_run("run-404", tmp_path)

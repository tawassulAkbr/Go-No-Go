"""Review status can run without the retrieval engine's optional packages."""

import json
import subprocess
import sys


def test_status_cli_without_qdrant_dependency():
    script = """
import builtins
import runpy
import sys
original_import = builtins.__import__
def block_qdrant(name, *args, **kwargs):
    if name == "qdrant_client" or name.startswith("qdrant_client."):
        raise ModuleNotFoundError("qdrant_client intentionally unavailable")
    return original_import(name, *args, **kwargs)
builtins.__import__ = block_qdrant
sys.argv = ["eval.retrieval.import_review", "--status"]
runpy.run_module("eval.retrieval.import_review", run_name="__main__")
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=True,
    )
    status = json.loads(result.stdout)
    assert status["queries"] == 20
    assert status["candidate_rows"] >= 160
    assert "pending_snapshot_cards" in status

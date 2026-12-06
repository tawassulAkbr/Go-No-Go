import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from tracing import record_trace, trace_step


class TraceStepTests(unittest.TestCase):
    def test_prints_a_record_under_the_run_id(self):
        output = io.StringIO()
        with redirect_stdout(output):
            with trace_step("run-1", "gateway", "demo"):
                pass
        record = json.loads(output.getvalue())
        self.assertEqual(record["run_id"], "run-1")
        self.assertEqual(record["agent"], "gateway")
        self.assertEqual(record["kind"], "decision")

    def test_configured_agentops_endpoint_queues_trace(self):
        output = io.StringIO()
        with (
            patch.dict("tracing.os.environ", {"AGENTOPS_TRACE_URL": "http://agentops:8000/trace"}, clear=True),
            patch("tracing._start_worker") as start_worker,
            patch("tracing._pending") as pending,
            redirect_stdout(output),
        ):
            record_trace({"run_id": "run-2", "agent": "verdict", "kind": "decision"})
        start_worker.assert_called_once()
        pending.put_nowait.assert_called_once()
        self.assertEqual(pending.put_nowait.call_args.args[0]["run_id"], "run-2")

    def test_token_usage_counts_remain_numeric_but_credentials_are_redacted(self):
        output = io.StringIO()
        with redirect_stdout(output):
            record_trace({
                "run_id": "run-3",
                "agent": "m5",
                "kind": "llm_call",
                "tokens_in": 12,
                "tokens_out": 7,
                "input": {"api_token": "private-value"},
                "output": {"usage": {"prompt_tokens": 12, "completion_tokens": 7}},
            })
        record = json.loads(output.getvalue())
        self.assertEqual(record["tokens_in"], 12)
        self.assertEqual(record["tokens_out"], 7)
        self.assertEqual(record["output"]["usage"]["prompt_tokens"], 12)
        self.assertEqual(record["output"]["usage"]["completion_tokens"], 7)
        self.assertEqual(record["input"]["api_token"], "[REDACTED]")


if __name__ == "__main__":
    unittest.main()

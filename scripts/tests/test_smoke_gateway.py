import unittest
import http.client
from unittest.mock import patch

from scripts import smoke_gateway


class SmokeGatewayTests(unittest.TestCase):
    def test_full_validate_retries_transient_state_poll_timeout(self):
        cited = [
            {"dimension": f"d{i}", "abstained": False, "evidence_ids": ["card#c0"]}
            for i in range(6)
        ]
        calls = 0

        def request(method, path, body=None, token=None, timeout=30):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise TimeoutError("gateway busy")
            return {"phase": "CARD", "verdict": {"scores": cited}}

        with patch.object(smoke_gateway, "request", side_effect=request):
            state = smoke_gateway.complete_validate("run-1", "token")
        self.assertEqual(state["phase"], "CARD")

    def test_full_validate_polls_card_after_long_answer_connection_closes(self):
        calls = []
        cited = [
            {"dimension": f"d{i}", "abstained": False, "evidence_ids": ["card#c0"]}
            for i in range(6)
        ]

        def request(method, path, body=None, token=None, timeout=30):
            calls.append((method, path))
            if method == "POST":
                raise http.client.RemoteDisconnected("upstream closed long request")
            if len(calls) == 1:
                return {"phase": "WAIT_USER"}
            return {"phase": "CARD", "verdict": {"scores": cited}}

        with patch.object(smoke_gateway, "request", side_effect=request):
            state = smoke_gateway.complete_validate("run-1", "token")
        self.assertEqual(state["phase"], "CARD")

    def test_custom_validation_idea_for_reproducible_evidence_case(self):
        calls = []

        def request(method, path, body=None, token=None):
            calls.append((path, body))
            if path == "/api/ready":
                return {"status": "ready"}
            if path == "/api/auth/register":
                return {"access_token": "test-token", "user": {"id": "u-1"}}
            if path == "/api/profile":
                return {"user_id": "u-1"}
            if path.startswith("/api/market/search"):
                return {"results": []}
            return {"run_id": "run-1", "user_id": "u-1", "phase": "INTAKE"}

        with (
            patch.dict(
                smoke_gateway.os.environ,
                {
                    "SMOKE_IDEA": "Offline note-taking app for researchers",
                    "SMOKE_AUDIENCE": "researchers",
                },
            ),
            patch.object(smoke_gateway, "request", side_effect=request),
        ):
            smoke_gateway.run("http://localhost:8080")
        self.assertIn(
            (
                "/api/validate",
                {
                    "idea": "Offline note-taking app for researchers",
                    "audience": "researchers",
                },
            ),
            calls,
        )

    def test_real_authenticated_flow(self):
        calls = []

        def request(method, path, body=None, token=None):
            calls.append((method, path, body, token))
            if path == "/api/auth/register":
                self.assertTrue(body["email"].endswith("@example.com"))
                return {"access_token": "test-token", "user": {"id": "u-1"}}
            if path == "/api/profile":
                return {"user_id": "u-1", "skills": ["research"]}
            if path == "/api/market/search?q=study&limit=3":
                return {"source": "project_snapshot", "results": []}
            if path == "/api/validate":
                return {"run_id": "run-1", "user_id": "u-1"}
            if path == "/api/runs/run-1":
                return {"run_id": "run-1", "user_id": "u-1", "phase": "INTAKE"}
            if path == "/api/ready":
                return {"status": "ready"}
            raise AssertionError(path)

        with patch.object(smoke_gateway, "request", side_effect=request):
            smoke_gateway.run("http://localhost:8080")
        self.assertEqual(
            [row[1] for row in calls],
            [
                "/api/ready",
                "/api/auth/register",
                "/api/profile",
                "/api/market/search?q=study&limit=3",
                "/api/validate",
                "/api/runs/run-1",
            ],
        )
        self.assertEqual(calls[4][3], "test-token")

    def test_rejects_missing_run_id(self):
        def request(method, path, body=None, token=None):
            if path == "/api/ready":
                return {"status": "ready"}
            if path == "/api/auth/register":
                return {"access_token": "test-token", "user": {"id": "u-1"}}
            if path == "/api/profile":
                return {"user_id": "u-1"}
            if path.startswith("/api/market/search"):
                return {"results": []}
            return {"error": "bad response"}

        with patch.object(smoke_gateway, "request", side_effect=request):
            with self.assertRaisesRegex(RuntimeError, "run_id"):
                smoke_gateway.run("http://localhost:8080")

    def test_full_validate_answers_clarifier_and_requires_cited_scores(self):
        calls = []

        def request(method, path, body=None, token=None, timeout=30):
            calls.append((method, path, body, timeout))
            if path.endswith("/answer"):
                return {
                    "phase": "CARD",
                    "verdict": {
                        "scores": [
                            {
                                "dimension": str(i),
                                "abstained": False,
                                "evidence_ids": ["card#c0"],
                            }
                            for i in range(6)
                        ]
                    },
                }
            return {"phase": "WAIT_USER"}

        with patch.object(smoke_gateway, "request", side_effect=request):
            smoke_gateway.complete_validate("run-1", "test-token")
        self.assertEqual(calls[-1][1], "/api/runs/run-1/answer")
        self.assertEqual(calls[-1][2], {"answer": "64 hours"})
        self.assertGreaterEqual(calls[-1][3], 600)

    def test_full_validate_rejects_all_score_abstention(self):
        with patch.object(
            smoke_gateway,
            "request",
            return_value={
                "phase": "CARD",
                "verdict": {
                    "scores": [
                        {"dimension": str(i), "abstained": True, "evidence_ids": []}
                        for i in range(6)
                    ]
                },
            },
        ):
            with self.assertRaisesRegex(RuntimeError, "six cited scores"):
                smoke_gateway.complete_validate("run-1", "test-token")


if __name__ == "__main__":
    unittest.main()

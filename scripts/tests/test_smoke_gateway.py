import unittest
from unittest.mock import patch

from scripts import smoke_gateway


class SmokeGatewayTests(unittest.TestCase):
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
        self.assertEqual([row[1] for row in calls], [
            "/api/ready", "/api/auth/register", "/api/profile",
            "/api/market/search?q=study&limit=3", "/api/validate",
            "/api/runs/run-1",
        ])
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


if __name__ == "__main__":
    unittest.main()

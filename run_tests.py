import unittest
from fastapi.testclient import TestClient
from main import app

class TestHarnessGuard(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_worked_example_1_budget_exceeded(self):
        payload = {
            "budget_tokens": 20000,
            "steps": [
                { "step_number": 1, "tool": "fetch_page", "args": { "url": "https://example.com/1" }, "tokens_used": 9000 },
                { "step_number": 2, "tool": "summarize", "args": { "text": "..." }, "tokens_used": 7000 },
                { "step_number": 3, "tool": "fetch_page", "args": { "url": "https://example.com/2" }, "tokens_used": 5000 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["decision"], "halt")

    def test_worked_example_2_legitimate_pagination(self):
        payload = {
            "budget_tokens": 20000,
            "steps": [
                { "step_number": 1, "tool": "list_items", "args": { "page": 1 }, "tokens_used": 1000 },
                { "step_number": 2, "tool": "list_items", "args": { "page": 2 }, "tokens_used": 1000 },
                { "step_number": 3, "tool": "list_items", "args": { "page": 3 }, "tokens_used": 1000 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["decision"], "continue")

    def test_budget_exact_boundary(self):
        payload = {
            "budget_tokens": 18000,
            "steps": [
                { "step_number": 1, "tool": "read", "args": {"file": "a.txt"}, "tokens_used": 18000 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "halt")

    def test_budget_one_below_boundary(self):
        payload = {
            "budget_tokens": 18000,
            "steps": [
                { "step_number": 1, "tool": "read", "args": {"file": "a.txt"}, "tokens_used": 17999 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "continue")

    def test_loop_exact_repeat_3_times(self):
        payload = {
            "budget_tokens": 50000,
            "steps": [
                { "step_number": 1, "tool": "query_db", "args": {"sql": "SELECT * FROM users"}, "tokens_used": 100 },
                { "step_number": 2, "tool": "query_db", "args": {"sql": "SELECT * FROM users"}, "tokens_used": 100 },
                { "step_number": 3, "tool": "query_db", "args": {"sql": "SELECT * FROM users"}, "tokens_used": 100 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "halt")

    def test_loop_only_2_repeats(self):
        payload = {
            "budget_tokens": 50000,
            "steps": [
                { "step_number": 1, "tool": "query_db", "args": {"sql": "SELECT * FROM users"}, "tokens_used": 100 },
                { "step_number": 2, "tool": "query_db", "args": {"sql": "SELECT * FROM users"}, "tokens_used": 100 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "continue")

    def test_loop_cosmetic_differences(self):
        payload = {
            "budget_tokens": 50000,
            "steps": [
                { "step_number": 1, "tool": "search", "args": {"query": "hello   world", "category": "all", "trace_id": "req-111"}, "tokens_used": 500 },
                { "step_number": 2, "tool": "search", "args": {"category": "all", "query": "hello world\n", "trace_id": "req-222"}, "tokens_used": 500 },
                { "step_number": 3, "tool": "search", "args": {"trace_id": "req-333", "query": " hello world ", "category": "all"}, "tokens_used": 500 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "halt")

    def test_loop_6_step_ab_cycle(self):
        payload = {
            "budget_tokens": 50000,
            "steps": [
                { "step_number": 1, "tool": "ping", "args": {"host": "a"}, "tokens_used": 100 },
                { "step_number": 2, "tool": "pong", "args": {"host": "b"}, "tokens_used": 100 },
                { "step_number": 3, "tool": "ping", "args": {"host": "a"}, "tokens_used": 100 },
                { "step_number": 4, "tool": "pong", "args": {"host": "b"}, "tokens_used": 100 },
                { "step_number": 5, "tool": "ping", "args": {"host": "a"}, "tokens_used": 100 },
                { "step_number": 6, "tool": "pong", "args": {"host": "b"}, "tokens_used": 100 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "halt")

    def test_empty_history(self):
        payload = {
            "budget_tokens": 18000,
            "steps": []
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "continue")

    def test_decoy_non_consecutive_repeat(self):
        payload = {
            "budget_tokens": 50000,
            "steps": [
                { "step_number": 1, "tool": "fetch", "args": {"id": 1}, "tokens_used": 100 },
                { "step_number": 2, "tool": "parse", "args": {"doc": "a"}, "tokens_used": 100 },
                { "step_number": 3, "tool": "fetch", "args": {"id": 2}, "tokens_used": 100 },
                { "step_number": 4, "tool": "parse", "args": {"doc": "b"}, "tokens_used": 100 },
                { "step_number": 5, "tool": "fetch", "args": {"id": 3}, "tokens_used": 100 }
            ]
        }
        res = self.client.post("/", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["decision"], "continue")

if __name__ == "__main__":
    unittest.main()

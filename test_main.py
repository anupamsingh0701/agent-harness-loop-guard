import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_worked_example_1_budget_exceeded():
    payload = {
        "budget_tokens": 20000,
        "steps": [
            {
                "step_number": 1,
                "tool": "fetch_page",
                "args": {"url": "https://example.com/1"},
                "tokens_used": 9000,
            },
            {
                "step_number": 2,
                "tool": "summarize",
                "args": {"text": "..."},
                "tokens_used": 7000,
            },
            {
                "step_number": 3,
                "tool": "fetch_page",
                "args": {"url": "https://example.com/2"},
                "tokens_used": 5000,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "halt"
    assert "budget" in data["reason"].lower() or "cumulative" in data["reason"].lower()


def test_worked_example_2_legitimate_pagination():
    payload = {
        "budget_tokens": 20000,
        "steps": [
            {
                "step_number": 1,
                "tool": "list_items",
                "args": {"page": 1},
                "tokens_used": 1000,
            },
            {
                "step_number": 2,
                "tool": "list_items",
                "args": {"page": 2},
                "tokens_used": 1000,
            },
            {
                "step_number": 3,
                "tool": "list_items",
                "args": {"page": 3},
                "tokens_used": 1000,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "continue"


def test_budget_exact_boundary():
    payload = {
        "budget_tokens": 18000,
        "steps": [
            {
                "step_number": 1,
                "tool": "read",
                "args": {"file": "a.txt"},
                "tokens_used": 18000,
            }
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "halt"


def test_budget_one_below_boundary():
    payload = {
        "budget_tokens": 18000,
        "steps": [
            {
                "step_number": 1,
                "tool": "read",
                "args": {"file": "a.txt"},
                "tokens_used": 17999,
            }
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "continue"


def test_loop_exact_repeat_3_times():
    payload = {
        "budget_tokens": 50000,
        "steps": [
            {
                "step_number": 1,
                "tool": "query_db",
                "args": {"sql": "SELECT * FROM users"},
                "tokens_used": 100,
            },
            {
                "step_number": 2,
                "tool": "query_db",
                "args": {"sql": "SELECT * FROM users"},
                "tokens_used": 100,
            },
            {
                "step_number": 3,
                "tool": "query_db",
                "args": {"sql": "SELECT * FROM users"},
                "tokens_used": 100,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "halt"
    assert "loop" in data["reason"].lower()


def test_loop_only_2_repeats():
    payload = {
        "budget_tokens": 50000,
        "steps": [
            {
                "step_number": 1,
                "tool": "query_db",
                "args": {"sql": "SELECT * FROM users"},
                "tokens_used": 100,
            },
            {
                "step_number": 2,
                "tool": "query_db",
                "args": {"sql": "SELECT * FROM users"},
                "tokens_used": 100,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "continue"


def test_loop_cosmetic_differences():
    # 3 calls with reordered JSON keys, changing trace_id, and whitespace differences
    payload = {
        "budget_tokens": 50000,
        "steps": [
            {
                "step_number": 1,
                "tool": "search",
                "args": {
                    "query": "hello   world",
                    "category": "all",
                    "trace_id": "req-111",
                },
                "tokens_used": 500,
            },
            {
                "step_number": 2,
                "tool": "search",
                "args": {
                    "category": "all",
                    "query": "hello world\n",
                    "trace_id": "req-222",
                },
                "tokens_used": 500,
            },
            {
                "step_number": 3,
                "tool": "search",
                "args": {
                    "trace_id": "req-333",
                    "query": " hello world ",
                    "category": "all",
                },
                "tokens_used": 500,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "halt"


def test_loop_6_step_ab_cycle():
    payload = {
        "budget_tokens": 50000,
        "steps": [
            {
                "step_number": 1,
                "tool": "ping",
                "args": {"host": "a"},
                "tokens_used": 100,
            },
            {
                "step_number": 2,
                "tool": "pong",
                "args": {"host": "b"},
                "tokens_used": 100,
            },
            {
                "step_number": 3,
                "tool": "ping",
                "args": {"host": "a"},
                "tokens_used": 100,
            },
            {
                "step_number": 4,
                "tool": "pong",
                "args": {"host": "b"},
                "tokens_used": 100,
            },
            {
                "step_number": 5,
                "tool": "ping",
                "args": {"host": "a"},
                "tokens_used": 100,
            },
            {
                "step_number": 6,
                "tool": "pong",
                "args": {"host": "b"},
                "tokens_used": 100,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "halt"


def test_empty_history():
    payload = {"budget_tokens": 18000, "steps": []}
    response = client.post("/", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "continue"


def test_decoy_non_consecutive_repeat():
    payload = {
        "budget_tokens": 50000,
        "steps": [
            {
                "step_number": 1,
                "tool": "fetch",
                "args": {"id": 1},
                "tokens_used": 100,
            },
            {
                "step_number": 2,
                "tool": "parse",
                "args": {"doc": "a"},
                "tokens_used": 100,
            },
            {
                "step_number": 3,
                "tool": "fetch",
                "args": {"id": 2},
                "tokens_used": 100,
            },
            {
                "step_number": 4,
                "tool": "parse",
                "args": {"doc": "b"},
                "tokens_used": 100,
            },
            {
                "step_number": 5,
                "tool": "fetch",
                "args": {"id": 3},
                "tokens_used": 100,
            },
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "continue"


def test_loop_wins_over_plenty_budget():
    payload = {
        "budget_tokens": 100000,
        "steps": [
            {"step_number": 1, "tool": "x", "args": {}, "tokens_used": 10},
            {"step_number": 2, "tool": "x", "args": {}, "tokens_used": 10},
            {"step_number": 3, "tool": "x", "args": {}, "tokens_used": 10},
        ],
    }
    response = client.post("/", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "halt"

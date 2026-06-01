import os

import pytest
from fastapi.testclient import TestClient

os.environ["KILO_API_KEY"] = "your_test_key"

from app.core.database import init_db
from app.main import app
from app.services import market_data


init_db()
client = TestClient(app)


@pytest.fixture(autouse=True)
def use_synthetic_market_data(monkeypatch):
    monkeypatch.setattr(market_data, "_download_symbol", market_data._synthetic_prices)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_agent_fallback_creates_strategy_and_backtest():
    response = client.post(
        "/api/agent/run",
        json={
            "prompt": "Create a simple RSI mean reversion strategy for big tech.",
            "date_range": {"start": "2024-01-01", "end": "2024-03-01"},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["strategy"]["spec"]["kind"] == "rsi_reversion"
    assert payload["backtest"]["metrics"]["exposure"] >= 0


def _parse_sse_events(text: str) -> list[dict]:
    import json

    events = []
    for block in text.strip().split("\n\n"):
        data_line = next((line for line in block.splitlines() if line.startswith("data: ")), None)
        if data_line:
            events.append(json.loads(data_line.removeprefix("data: ")))
    return events


def test_chat_stream_fallback_emits_session_widgets_and_done():
    response = client.post(
        "/api/chat/stream",
        json={
            "message": "Generate and backtest an RSI mean reversion strategy for big tech.",
            "date_range": {"start": "2024-01-01", "end": "2024-03-01"},
        },
    )

    assert response.status_code == 200
    events = _parse_sse_events(response.text)
    event_types = [event["type"] for event in events]
    assert "session" in event_types
    assert "progress" in event_types
    assert "text_delta" in event_types
    assert "widget" in event_types
    assert event_types[-1] == "done"

    widgets = [event["data"]["widget"] for event in events if event["type"] == "widget"]
    assert {widget["type"] for widget in widgets} >= {
        "strategy_summary",
        "backtest_result",
        "equity_curve",
    }


def test_chat_session_persists_messages():
    stream = client.post(
        "/api/chat/stream",
        json={
            "message": "Create a simple momentum breakout strategy.",
            "date_range": {"start": "2024-01-01", "end": "2024-03-01"},
        },
    )
    events = _parse_sse_events(stream.text)
    session_id = next(event["data"]["session"]["id"] for event in events if event["type"] == "session")

    response = client.get(f"/api/chat/sessions/{session_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == session_id
    assert [message["role"] for message in payload["messages"]] == ["user", "assistant"]
    assert payload["messages"][1]["parts"][0]["type"] == "widget"


def test_chat_order_proposal_requires_approval_and_rejection_does_not_mutate():
    stream = client.post(
        "/api/chat/stream",
        json={
            "message": "Generate a strategy and propose a rebalance order.",
            "date_range": {"start": "2024-01-01", "end": "2024-03-01"},
        },
    )

    assert stream.status_code == 200
    events = _parse_sse_events(stream.text)
    action = next(event["data"] for event in events if event["type"] == "action_required")
    proposal = next(
        event["data"]["widget"]["data"]
        for event in events
        if event["type"] == "widget" and event["data"]["widget"]["type"] == "order_proposal"
    )
    portfolio_id = proposal["portfolio"]["id"]
    before = client.get(f"/api/portfolios/{portfolio_id}").json()

    rejection = client.post(
        f"/api/chat/approvals/{action['approval_id']}",
        json={"approved": False},
    )

    assert rejection.status_code == 200
    assert rejection.json()["status"] == "rejected"
    after = client.get(f"/api/portfolios/{portfolio_id}").json()
    assert len(after["orders"]) == len(before["orders"])

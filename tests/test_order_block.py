"""Unit & API tests for Order-Block 218 F&O Market Flow Terminal."""

from fastapi.testclient import TestClient

from app.main import app
from app.order_block import FNO_SYMBOLS, compute_order_block_flow


def test_order_block_218_flow_engine():
    assert len(FNO_SYMBOLS) >= 200
    quotes = {
        "NSE:KAYNES-EQ": {"ltp": 6420.0, "change": 262.0, "change_pct": 4.27, "low": 6120.0, "high": 6450.0},
        "NSE:MAXHEALTH-EQ": {"ltp": 1120.0, "change": 37.6, "change_pct": 3.48, "low": 1075.0, "high": 1128.0},
        "NSE:SWIGGY-EQ": {"ltp": 485.0, "change": -19.8, "change_pct": -3.92, "low": 482.0, "high": 510.0},
        "NSE:FEDERALBNK-EQ": {"ltp": 192.5, "change": -5.6, "change_pct": -2.81, "low": 191.0, "high": 199.0},
    }
    res = compute_order_block_flow(quotes)
    assert res["total_stocks"] == 4
    assert res["bullish_count"] == 2
    assert res["bearish_count"] == 2
    assert res["bullish_top"][0]["label"] == "KAYNES"
    assert res["bullish_top"][0]["buildup"] == "LONG BUILD-UP"
    assert res["bearish_top"][0]["label"] == "SWIGGY"
    assert res["bearish_top"][0]["buildup"] == "SHORT BUILD-UP"
    assert len(res["sectors"]) >= 3


def test_order_block_api_endpoint():
    client = TestClient(app)
    r = client.get("/api/order-block")
    assert r.status_code == 200
    body = r.json()
    assert body["total_stocks"] >= 190
    assert body["bullish_count"] + body["bearish_count"] == body["total_stocks"]
    assert len(body["sectors"]) >= 15
    assert len(body["bullish_top"]) >= 1
    assert len(body["bearish_top"]) >= 1

"""Unit & API tests for Order-Block 218 F&O Market Flow Terminal."""

from fastapi.testclient import TestClient

from app.main import app
from app.order_block import FNO_SYMBOLS, compute_order_block_flow


def test_order_block_218_flow_engine():
    assert len(FNO_SYMBOLS) >= 200
    quotes = {
        "NSE:KAYNES-EQ": {"ltp": 6420.0, "change": 262.0, "change_pct": 4.27, "low": 6120.0, "high": 6450.0, "volume": 1250000, "atp": 6350.0},
        "NSE:MAXHEALTH-EQ": {"ltp": 1120.0, "change": 37.6, "change_pct": 3.48, "low": 1075.0, "high": 1128.0, "volume": 900000, "atp": 1105.0},
        "NSE:SWIGGY-EQ": {"ltp": 485.0, "change": -19.8, "change_pct": -3.92, "low": 482.0, "high": 510.0, "volume": 2400000, "atp": 495.0},
        "NSE:FEDERALBNK-EQ": {"ltp": 192.5, "change": -5.6, "change_pct": -2.81, "low": 191.0, "high": 199.0, "volume": 3100000, "atp": 195.0},
    }
    res = compute_order_block_flow(quotes)
    assert res["total_stocks"] == 4
    assert res["bullish_count"] == 2
    assert res["bearish_count"] == 2
    assert res["total_inflow_cr"] > 0
    assert res["total_outflow_cr"] > 0
    assert res["bullish_top"][0]["label"] == "KAYNES"
    assert res["bullish_top"][0]["net_flow_cr"] > 0
    assert res["inflow_leaders"][0]["net_flow_cr"] >= res["inflow_leaders"][1]["net_flow_cr"]
    assert res["bearish_top"][0]["label"] == "SWIGGY"
    assert res["bearish_top"][0]["net_flow_cr"] < 0
    assert len(res["sectors"]) >= 3


def test_order_block_api_endpoint(monkeypatch):
    import app.main as main_mod

    monkeypatch.setattr(main_mod.config, "data_source", "simulator")
    client = TestClient(app)
    r = client.get("/api/order-block")
    assert r.status_code == 200
    body = r.json()
    assert body["total_stocks"] >= 190
    assert body["bullish_count"] + body["bearish_count"] == body["total_stocks"]
    assert "total_inflow_cr" in body and "total_outflow_cr" in body and "net_market_flow_cr" in body
    assert len(body["sectors"]) >= 15
    assert len(body["inflow_leaders"]) >= 1
    assert len(body["outflow_leaders"]) >= 1
    assert len(body["indices"]) == 2

    rd = client.get("/api/order-block/detail?symbol=NSE:RELIANCE-EQ")
    assert rd.status_code == 200
    d = rd.json()
    assert d["label"] == "RELIANCE"
    assert d["ob_high"] >= d["ob_low"]
    assert len(d["candles"]) >= 15

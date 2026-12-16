"""Unit & API tests for Order-Block detection and Session Money Flow In/Out analytics."""

from fastapi.testclient import TestClient

from app.main import app
from app.order_block import compute_order_block_analysis


def test_order_block_detection_and_money_flow():
    # Craft deterministic candles with a sharp bullish displacement (Demand OB) and bearish displacement (Supply OB)
    candles = []
    p = 25000.0
    for i in range(30):
        op = p
        cl = p + 12.0
        vol = 10000
        if i == 10:
            # Bearish base candle before bullish displacement
            op, cl, vol = p + 10.0, p - 15.0, 14000
        elif i == 11:
            # Strong bullish displacement breaking base high
            op, cl, vol = p - 14.0, p + 140.0, 48000
        elif i == 20:
            # Bullish base candle before bearish displacement
            op, cl, vol = p - 10.0, p + 18.0, 13000
        elif i == 21:
            # Strong bearish displacement breaking base low
            op, cl, vol = p + 16.0, p - 135.0, 52000
        hi = max(op, cl) + 8.0
        lo = min(op, cl) - 8.0
        candles.append(
            {
                "ts": 1797400000 + i * 300,
                "time": f"16 Dec {10 + i // 12:02d}:{(i * 5) % 60:02d}",
                "open": op,
                "high": hi,
                "low": lo,
                "close": cl,
                "volume": vol,
            }
        )
        p = cl

    quotes = {
        "NSE:RELIANCE-EQ": {"ltp": 1275.0, "low": 1250.0, "high": 1278.0, "change_pct": 1.4},
        "NSE:TCS-EQ": {"ltp": 2580.0, "low": 2575.0, "high": 2640.0, "change_pct": -1.6},
    }
    res = compute_order_block_analysis("NSE:NIFTY50-INDEX", "NIFTY", "5m", candles, quotes)

    assert len(res["candles"]) == 30
    assert len(res["flow_bars"]) == 30
    assert len(res["blocks"]) >= 2
    types = {b["type"] for b in res["blocks"]}
    assert "DEMAND" in types and "SUPPLY" in types
    assert 0.0 <= res["mfi"] <= 100.0
    assert res["inflow_pct"] + res["outflow_pct"] == 100.0
    assert res["scanner"]["scanned_count"] == 2
    assert res["scanner"]["inflows"][0]["label"] == "RELIANCE"
    assert res["scanner"]["outflows"][0]["label"] == "TCS"


def test_order_block_api_endpoint():
    client = TestClient(app)
    r = client.get("/api/order-block?symbol=NIFTY&interval=5m")
    assert r.status_code == 200
    body = r.json()
    assert body["symbol"] == "NSE:NIFTY50-INDEX"
    assert len(body["candles"]) >= 20
    assert len(body["blocks"]) >= 1
    assert "scanner" in body

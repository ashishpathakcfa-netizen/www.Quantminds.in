"""Integration tests for FastAPI routes and WebSocket stream."""

import os

import pytest
from fastapi.testclient import TestClient

os.environ["STRATDESK_DISABLE_FYERS_NETWORK"] = "1"

import app.main as main_mod  # noqa: E402
from app.config import RuntimeConfig  # noqa: E402
from app.data_hub import DataHub  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_sim_hub(monkeypatch):
    """Run API route tests against an isolated in-memory simulator hub without writing disk settings."""
    test_cfg = RuntimeConfig(data_source="simulator", poll_interval_seconds=0.5)
    test_hub = DataHub(test_cfg)
    monkeypatch.setattr(main_mod, "config", test_cfg)
    monkeypatch.setattr(main_mod, "hub", test_hub)
    yield


def test_health_and_html():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    home = client.get("/")
    assert home.status_code == 200
    assert "Quant" in home.text and "minds" in home.text

    chart_pg = client.get("/chart?symbol=NSE:RELIANCE-EQ&label=RELIANCE")
    assert chart_pg.status_code == 200
    assert "Quantminds Charts" in chart_pg.text


def test_state_payoff_and_screener():
    client = TestClient(app)
    state_res = client.get("/api/state?index=NIFTY")
    assert state_res.status_code == 200
    data = state_res.json()
    assert data["active_index"] == "NIFTY"
    assert data["lot_size"] == 65
    assert len(data["watchlist"]) == 6
    assert set(data["matrices"].keys()) == {
        "ratio",
        "custom_butterfly",
        "broken_wing_butterfly",
        "calendar",
        "iron_fly",
        "straddle_strangle",
    }
    for k in (
        "current_straddle",
        "next_straddle",
        "straddle_diff",
        "vix",
        "vix_chg",
        "pcr",
    ):
        assert k in data

    atm = data["atm_strike"]
    payoff_res = client.get(
        f"/api/payoff?index=NIFTY&strategy=custom_butterfly&side=CE&strike={atm}&width=50&ratio=1:4:3"
    )
    assert payoff_res.status_code == 200
    payoff = payoff_res.json()
    assert len(payoff["legs"]) == 3
    assert len(payoff["curve"]) == 61

    quick_res = client.get(
        f"/api/payoff?index=NIFTY&strategy=custom_butterfly&side=CE&strike={atm}&width=50&ratio=1:4:3&include_margin=false"
    )
    assert quick_res.status_code == 200
    assert len(quick_res.json()["legs"]) == 3

    scr_res = client.get("/api/screener")
    assert scr_res.status_code == 200
    assert "opportunities" in scr_res.json()


def test_websocket_stream():
    client = TestClient(app)
    with client.websocket_connect("/ws") as ws:
        msg = ws.receive_json()
        assert msg["active_index"] == "NIFTY"
        ws.send_json({"index": "BANKNIFTY", "params": {"c_bfly_ratio": "1:3:2"}})
        msg2 = ws.receive_json()
        assert msg2["active_index"] == "BANKNIFTY"
        assert msg2["matrices"]["custom_butterfly"]["ratio"] == "1:3:2"
        assert "custom_watchlist" in msg2
        assert len(msg2["custom_watchlist"]["slots"]) == 5


def test_watchlists_crud():
    client = TestClient(app)
    r1 = client.get("/api/watchlists")
    assert r1.status_code == 200
    wl = r1.json()
    assert len(wl["slots"]) == 5
    cat_keys = {c["key"] for c in wl["categories"]}
    for expected in (
        "INDIAN_INDEX",
        "INDIAN_STOCK",
        "GLOBAL_INDEX",
        "GLOBAL_STOCK",
        "COMMODITY",
        "CRYPTO",
        "FOREX",
        "VOLATILITY",
    ):
        assert expected in cat_keys

    r_cat = client.post("/api/watchlists/5/category?category=CRYPTO")
    assert r_cat.status_code == 200
    assert any(it["symbol"] == "BTCUSDT" for it in r_cat.json()["items"])

    r_add = client.post("/api/watchlists/5/items", json={"symbol": "TATAPOWER"})
    assert r_add.status_code == 200
    items_added = r_add.json()["items"]
    syms = [it["symbol"] for it in items_added]
    assert "NSE:TATAPOWER-EQ" in syms

    r_add_dup = client.post("/api/watchlists/5/items", json={"symbol": "nse:tatapower-eq"})
    assert r_add_dup.status_code == 200
    assert [it["symbol"] for it in r_add_dup.json()["items"]].count("NSE:TATAPOWER-EQ") == 1
    tp_item = next(it for it in items_added if it["symbol"] == "NSE:TATAPOWER-EQ")
    for field in ("ltp", "low", "high", "change", "change_pct", "full_name"):
        assert field in tp_item

    rev_syms = list(reversed(syms))
    r_reord = client.put("/api/watchlists/5/reorder", json={"symbols": rev_syms})
    assert r_reord.status_code == 200
    assert [it["symbol"] for it in r_reord.json()["items"]] == rev_syms

    r_del = client.delete("/api/watchlists/5/items?symbol=NSE:TATAPOWER-EQ")
    assert r_del.status_code == 200
    syms_after = [it["symbol"] for it in r_del.json()["items"]]
    assert "NSE:TATAPOWER-EQ" not in syms_after


def test_fii_dii_endpoint():
    client = TestClient(app)
    res = client.get("/api/fii-dii")
    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] >= 10
    row = body["rows"][0]
    for col in ("date", "fii_buy", "fii_sell", "fii_net", "in_market", "dii_net", "dii_buy", "dii_sell"):
        assert col in row


def test_sectors_endpoint():
    client = TestClient(app)
    res = client.get("/api/sectors")
    assert res.status_code == 200
    body = res.json()
    assert body["total_sectors"] == 11
    assert body["total_up"] + body["total_down"] + body["total_flat"] > 50
    sec = body["sectors"][0]
    assert sec["up"] + sec["down"] + sec["flat"] == sec["total"]
    assert "score" in sec and "stocks" in sec


def test_trading_journal_crud():
    client = TestClient(app)
    r_add = client.post(
        "/api/journal/trades",
        json={
            "date": "2026-12-15",
            "symbol": "NIFTY",
            "strategy": "Ratio",
            "side": "BUY",
            "qty": 75,
            "pnl": 4500.0,
            "notes": "Test win",
        },
    )
    assert r_add.status_code == 200
    tid = r_add.json()["created"]
    stats = r_add.json()["journal"]["statistics"]
    assert stats["total_trades"] >= 1
    assert len(r_add.json()["journal"]["tradebook_months"]) == 12

    r_del = client.delete(f"/api/journal/trades/{tid}")
    assert r_del.status_code == 200


def test_option_chain_and_download():
    client = TestClient(app)
    r_idx = client.get("/api/optionchain?symbol=NIFTY")
    assert r_idx.status_code == 200
    b_idx = r_idx.json()
    assert len(b_idx["strikes"]) >= 70
    assert "call_delta" in b_idx["strikes"][0]
    assert "call_bid" in b_idx["strikes"][0]

    r_stk = client.get("/api/optionchain?symbol=RELIANCE")
    assert r_stk.status_code == 200
    assert r_stk.json()["symbol"] == "RELIANCE"
    assert len(r_stk.json()["strikes"]) >= 50

    r_csv = client.get("/api/optionchain/download?symbol=NIFTY&scope=all_expiries")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.headers["content-type"]
    assert "CALL_Delta" in r_csv.text


def test_chart_ohlcv_endpoint():
    client = TestClient(app)
    for sym in ("NIFTY", "^GSPC", "BTCUSDT", "GC=F"):
        res = client.get(f"/api/chart/ohlcv?symbol={sym}&interval=1D")
        assert res.status_code == 200
        body = res.json()
        assert len(body["candles"]) >= 2000
        assert "open" in body["candles"][0] and "close" in body["candles"][0]

    for tf, min_bars in (("1W", 400), ("1M", 100), ("30m", 50)):
        r_tf = client.get(f"/api/chart/ohlcv?symbol=NSE:RELIANCE-EQ&interval={tf}")
        assert r_tf.status_code == 200
        assert len(r_tf.json()["candles"]) >= min_bars


def test_equities_and_futures_normalization():
    from app.watchlist import normalize_symbol, infer_kind

    nf = normalize_symbol("NIFTY FUTURES")
    assert nf.startswith("NSE:NIFTY") and nf.endswith("FUT")
    assert infer_kind(nf) == "INDIAN_FUTURE"

    healed = normalize_symbol("NSE:NIFTY FUTURES-EQ")
    assert healed == nf

    sf = normalize_symbol("SENSEX FUT")
    assert sf.startswith("BSE:SENSEX") and sf.endswith("FUT")

    rf = normalize_symbol("RELIANCE FUT")
    assert rf.startswith("NSE:RELIANCE") and rf.endswith("FUT")

    eq = normalize_symbol("BAJFINANCE")
    assert eq == "NSE:BAJFINANCE-EQ"
    assert infer_kind(eq) == "INDIAN_STOCK"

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
    for kept in ("Data Sheets", "Paper Trade", "Live Trade", "Trading Journal"):
        assert kept in home.text
    for removed_id in (
        "railToolsGroup",
        "railOrderBlockBtn",
        "railSectorsCard",
        "railWatchlistBtn",
        "railMoversBtn",
        "railFiiDiiCard",
    ):
        assert removed_id not in home.text
    for removed_api in (
        "/api/tools/analytics",
        "/api/order-block",
        "/api/sectors",
        "/api/watchlists",
        "/api/movers",
        "/api/fii-dii",
    ):
        assert client.get(removed_api).status_code == 404

    # Guard against dangling .addEventListener / direct DOM calls to removed HTML IDs in static/app.js
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    html_ids = set(re.findall(r'id="([^"]+)"', (root / "static" / "index.html").read_text(encoding="utf-8")))
    js_lines = (root / "static" / "app.js").read_text(encoding="utf-8").splitlines()
    for idx, ln in enumerate(js_lines, 1):
        m = re.search(r'document\.getElementById\("([^"]+)"\)\.addEventListener\(', ln)
        if m:
            assert m.group(1) in html_ids, f"Missing HTML id #{m.group(1)} referenced at app.js:{idx}"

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
    from app.symbols import normalize_symbol, infer_kind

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


def test_strategy_chart_endpoint_and_popover_ui():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert 'id="copChartBtn"' in home.text
    assert 'id="copRatioStrip"' in home.text
    assert 'id="copLeg1Val"' in home.text
    assert 'id="copStratVal"' in home.text
    assert 'id="copPctVal"' in home.text
    assert 'id="copRatioVal"' in home.text
    assert 'id="fullScreenChartOverlay"' in home.text
    assert 'id="copCopyBtn"' not in home.text
    assert 'id="posTabExpensesBtn"' in home.text
    assert 'id="posExpensesPane"' in home.text
    assert home.text.index('id="posRefreshBtn"') < home.text.index('id="posTabExpensesBtn"')

    r_pos = client.get("/api/positions")
    assert r_pos.status_code == 200
    assert "consolidated_expenses" in r_pos.json()
    assert set(r_pos.json()["consolidated_expenses"].keys()) == {"paper", "live", "all"}
    assert (
        home.text.index('data-card="broken_wing_butterfly"')
        < home.text.index('data-card="custom_butterfly"')
        < home.text.index('data-card="ratio"')
    )

    chart_page = client.get("/chart?mode=strategy&embedded=1")
    assert chart_page.status_code == 200
    assert 'id="ctCloseBtn"' in chart_page.text

    snap = main_mod.hub.get_snapshot("NIFTY")
    atm = snap.atm_strike
    r_bwb = client.get(
        f"/api/chart/strategy-ohlcv?index=NIFTY&strategy=broken_wing_butterfly&side=PE&strike={atm}&width=100&ratio=1:3:2&third_leg_offset=0&interval=5m"
    )
    assert r_bwb.status_code == 200
    body = r_bwb.json()
    assert body["kind"] == "STRATEGY"
    assert body["allow_negative"] is True
    assert body["first_leg_ltp"] > 0
    assert body["leg1_label"]
    assert len(body["legs"]) == 3
    assert len(body["candles"]) >= 50
    last_bar = body["candles"][-1]
    assert last_bar["close"] == body["last"]
    assert last_bar["leg1"] == body["first_leg_ltp"]
    assert len(last_bar["leg_prices"]) == 3
    assert last_bar["leg_prices"][0] == body["first_leg_ltp"]
    assert last_bar["low"] <= last_bar["close"] <= last_bar["high"]

    r_cb = client.get(
        f"/api/chart/strategy-ohlcv?index=NIFTY&strategy=custom_butterfly&side=CE&strike={atm}&width=50&ratio=1:4:3&interval=15m"
    )
    assert r_cb.status_code == 200
    assert len(r_cb.json()["candles"]) >= 50

"""Tests for Black-Scholes Greeks I/II, Dealer GEX Profile, and Intraday Vol Surface."""

import os

from fastapi.testclient import TestClient

os.environ["STRATDESK_DISABLE_FYERS_NETWORK"] = "1"

import app.main as main_mod  # noqa: E402
from app.charting import _synth_ohlcv  # noqa: E402
from app.config import RuntimeConfig  # noqa: E402
from app.data_hub import DataHub  # noqa: E402
from app.main import app  # noqa: E402
from app.providers.simulator import MarketSimulator  # noqa: E402
from app.tools import bs_all_greeks, compute_tools_payload  # noqa: E402


def test_bs_greeks_and_tools_analytics():
    sim = MarketSimulator()
    snap = sim.get_chain("NIFTY")
    candles = _synth_ohlcv("NIFTY", snap.spot, "5m")

    cg = bs_all_greeks(25900, 25900, 7, 15.0, "CE")
    pg = bs_all_greeks(25900, 25900, 7, 15.0, "PE")
    assert 0.45 <= cg["delta"] <= 0.65
    assert -0.60 <= pg["delta"] <= -0.35
    assert cg["gamma"] > 0 and cg["vega"] > 0 and cg["theta"] < 0
    assert abs(cg["gamma"] - pg["gamma"]) < 1e-6

    payload = compute_tools_payload(snap, candles)
    assert len(payload["chain_rows"]) >= 15
    assert "delta" in payload["chain_rows"][0]["call_greeks"]
    assert "vanna" in payload["chain_rows"][0]["call_greeks"]
    assert len(payload["gex"]["by_strike"]) >= 15
    assert len(payload["gex"]["profile"]) == 45
    assert payload["gex"]["call_wall"]["strike"] > 0
    assert payload["gex"]["put_wall"]["strike"] > 0
    assert payload["vol_surface"]["has_data"] is True
    assert len(payload["vol_surface"]["strikes"]) == 9
    assert len(payload["vol_surface"]["slices"]) >= 5


def test_tools_analytics_endpoint(monkeypatch):
    cfg = RuntimeConfig(data_source="simulator", poll_interval_seconds=0.5)
    hub = DataHub(cfg)
    monkeypatch.setattr(main_mod, "config", cfg)
    monkeypatch.setattr(main_mod, "hub", hub)

    client = TestClient(app)
    res = client.get("/api/tools/analytics?symbol=NIFTY")
    assert res.status_code == 200
    body = res.json()
    assert body["symbol"] == "NIFTY"
    assert "gex" in body and "vol_surface" in body and "chain_rows" in body
    assert body["vol_surface"]["has_data"] is True
    assert "symbols_catalog" in body

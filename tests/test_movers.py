"""Tests for Index Movers contribution attribution across all 6 indices."""

import os

from fastapi.testclient import TestClient

os.environ["STRATDESK_DISABLE_FYERS_NETWORK"] = "1"

import app.main as main_mod  # noqa: E402
from app.config import RuntimeConfig  # noqa: E402
from app.data_hub import DataHub  # noqa: E402
from app.main import app  # noqa: E402
from app.movers import MOVER_INDEX_ORDER, build_index_movers_payload, get_mover_symbols  # noqa: E402


def test_index_movers_attribution_math():
    quotes = {
        "NSE:LT-EQ": {"ltp": 3800.0, "change": 85.6, "change_pct": 2.0},
        "NSE:INFY-EQ": {"ltp": 1910.0, "change": -25.1, "change_pct": -1.5},
        "NSE:RELIANCE-EQ": {"ltp": 1280.0, "change": -12.7, "change_pct": -1.0},
    }
    res = build_index_movers_payload("NIFTY50", quotes, spot_override=25900.0)
    assert res["title"] == "NIFTY 50"
    assert res["gainers"] == 1
    assert res["losers"] == 2
    assert len(res["indices"]) == 6
    assert [i["key"] for i in res["indices"]] == MOVER_INDEX_ORDER

    lt_drv = next(d for d in res["drivers"] if d["label"] == "LT")
    assert lt_drv["pts"] > 0
    infy_drv = next(d for d in res["drivers"] if d["label"] == "INFY")
    assert infy_drv["pts"] < 0
    assert any(s["label"] == "OTHERS" for s in res["donut"])


def test_movers_endpoint_all_indices(monkeypatch):
    cfg = RuntimeConfig(data_source="simulator", poll_interval_seconds=0.5)
    hub = DataHub(cfg)
    monkeypatch.setattr(main_mod, "config", cfg)
    monkeypatch.setattr(main_mod, "hub", hub)

    client = TestClient(app)
    for key in MOVER_INDEX_ORDER:
        assert len(get_mover_symbols(key)) >= 10
        r = client.get(f"/api/movers?index={key}")
        assert r.status_code == 200
        body = r.json()
        assert body["index_key"] == key
        assert len(body["drivers"]) >= 10
        assert len(body["donut"]) >= 5

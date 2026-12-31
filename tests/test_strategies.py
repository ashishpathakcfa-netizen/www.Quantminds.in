"""Unit tests verifying option strategy matrix calculations against known values."""

from app.strategies import (
    ExpiryInfo,
    OptionChainSnapshot,
    StrikeData,
    compute_all_matrices,
    compute_matrix,
    compute_payoff,
    compute_straddle_matrix,
    compute_strangle_matrix,
)


def make_test_chain() -> OptionChainSnapshot:
    """Build a NIFTY-like 0-DTE option chain matching the reference screenshot."""
    # Prices matching the reference screenshot around ATM 25900
    call_prices = {
        25550: 370.0,
        25600: 320.0,
        25650: 270.0,
        25700: 219.90,
        25750: 169.50,
        25800: 119.35,
        25850: 69.95,
        25900: 19.50,
        25950: 0.10,
        26000: 0.10,
        26050: 0.10,
        26100: 0.10,
        26150: 1.30,
        26200: 1.40,
        26250: 0.20,
        26300: 1.50,
        26350: 0.10,
        26400: 0.10,
        26450: 0.10,
        26500: 0.10,
        26550: 0.10,
        26600: 0.10,
    }
    put_prices = {
        25200: 0.10,
        25250: 0.10,
        25300: 0.10,
        25350: 0.10,
        25400: 0.10,
        25450: 0.10,
        25500: 0.10,
        25550: 0.10,
        25600: 0.10,
        25650: 0.10,
        25700: 0.10,
        25750: 0.10,
        25800: 0.10,
        25850: 0.10,
        25900: 0.05,
        25950: 31.0,
        26000: 80.5,
        26050: 131.0,
        26100: 181.0,
        26150: 231.0,
    }
    all_strikes = sorted(set(call_prices) | set(put_prices))
    strikes = {}
    for k in all_strikes:
        strikes[k] = StrikeData(
            strike=k,
            call_ltp=call_prices.get(k, 0.10),
            put_ltp=put_prices.get(k, 0.10),
            call_symbol=f"NSE:NIFTY26DEC{k}CE",
            put_symbol=f"NSE:NIFTY26DEC{k}PE",
        )
    return OptionChainSnapshot(
        index_key="NIFTY",
        exchange="NSE",
        spot=25936.45,
        change=4.95,
        change_pct=0.02,
        atm_strike=25900,
        atm_straddle=19.55,
        dte=0,
        step=50,
        lot_size=65,
        vix=13.5,
        pcr=1.08,
        selected_expiry="15 Dec - 0d",
        expiries=[ExpiryInfo(label="15 Dec - 0d", dte=0, token="1797342512")],
        strikes=strikes,
    )


def _cell(matrix: dict, strike: int, width: int) -> dict:
    for row in matrix["rows"]:
        if row["strike"] == strike:
            for c in row["cells"]:
                if c["width"] == width:
                    return c
    raise KeyError((strike, width))


def test_call_butterfly_1_4_3():
    chain = make_test_chain()
    m = compute_matrix(chain, "custom_butterfly", "CE", 50, 300, "1:4:3")
    # K=25850, W=50 => -C(25850) + 4*C(25900) - 3*C(25950) = -69.95 + 78 - 0.30 = +7.75 (~8)
    assert round(_cell(m, 25850, 50)["value"]) == 8
    # K=25800, W=50 => -119.35 + 4*69.95 - 3*19.50 = +101.95 (~102)
    assert 98 <= _cell(m, 25800, 50)["value"] <= 103
    # K=25900, W=100 => -19.50 + 4*0.10 - 3*0.10 = -19.4 (~-19/-20)
    assert -21 <= _cell(m, 25900, 100)["value"] <= -19


def test_put_butterfly_1_4_3():
    chain = make_test_chain()
    m = compute_matrix(chain, "custom_butterfly", "PE", 50, 300, "1:4:3")
    # K=26150, W=50 => -P(26150) + 4*P(26100) - 3*P(26050) = -231 + 724 - 393 = +100
    assert round(_cell(m, 26150, 50)["value"]) == 100
    # K=26150, W=100 => -231 + 4*131 - 3*31 = +200
    assert round(_cell(m, 26150, 100)["value"]) == 200
    # K=26150, W=150 => -231 + 4*80.5 - 3*0.1 = +90.7
    assert 88 <= _cell(m, 26150, 150)["value"] <= 92


def test_broken_wing_butterfly_and_calendar():
    chain = make_test_chain()
    # Broken Wing Butterfly with 3rd leg offset +50:
    # K=25850 (69.95), W=50 => 25900 (19.50), K+2W+50 = 26000 (0.10)
    # Net cashflow (matching Custom Butterfly) = -C(25850) + 2*C(25900) - C(26000) = -69.95 + 39.0 - 0.10 = -31.05
    bwb = compute_matrix(
        chain, "broken_wing_butterfly", "CE", 50, 300, "1:2:1", third_leg_offset=50
    )
    bwb_cell = _cell(bwb, 25850, 50)
    assert round(bwb_cell["value"], 2) == -31.05
    assert bwb_cell["highlight"] is True

    # Diagonal with Far = 2*Near simulated
    far_chain = make_test_chain()
    far_chain.strikes[25900].call_ltp = 45.0
    diag = compute_matrix(chain, "diagonal", "CE", 50, 300, "1:1", far_chain=far_chain)
    # K=25850 (Near=69.95), W=50 => Far(25900)=45.0 => Far - Near = -24.95
    assert round(_cell(diag, 25850, 50)["value"], 2) == -24.95

    # Calendar same strike
    cal = compute_matrix(chain, "calendar", "CE", 50, 300, "1:1", far_chain=far_chain)
    # K=25900: Far(45.0) - Near(19.50) = 25.50
    assert round(_cell(cal, 25900, 0)["value"], 2) == 25.50


def test_compute_payoff_butterfly():
    chain = make_test_chain()
    payoff = compute_payoff(chain, "broken_wing_butterfly", "CE", 25850, 50, "1:2:1", third_leg_offset=50)
    assert len(payoff["legs"]) == 3
    assert payoff["lot_size"] == 65
    assert isinstance(payoff["max_profit_unit"], float)
    assert isinstance(payoff["max_loss_unit"], float)
    assert len(payoff["curve"]) == 61
    all_m = compute_all_matrices(chain)
    assert set(all_m.keys()) == {
        "ratio",
        "custom_butterfly",
        "broken_wing_butterfly",
        "calendar",
        "iron_fly",
        "straddle_strangle",
    }

    # With a 49-strike chain (ATM +- 24), all strategy matrices render 21 strikes (1 ATM + 10 ITM + 10 OTM)
    from app.providers.simulator import MarketSimulator

    full_chain = MarketSimulator().get_chain("NIFTY")
    full_m = compute_all_matrices(full_chain)
    assert len(full_m["ratio"]["call"]["rows"]) == 21
    assert len(full_m["ratio"]["put"]["rows"]) == 21
    assert len(full_m["custom_butterfly"]["call"]["rows"]) == 21
    assert len(full_m["custom_butterfly"]["put"]["rows"]) == 21
    assert len(full_m["broken_wing_butterfly"]["call"]["rows"]) == 21
    assert len(full_m["broken_wing_butterfly"]["put"]["rows"]) == 21
    assert len(full_m["calendar"]["call"]["rows"]) == 21
    assert len(full_m["calendar"]["put"]["rows"]) == 21
    assert len(full_m["iron_fly"]["week1"]["rows"]) == 21
    assert len(full_m["iron_fly"]["week2"]["rows"]) == 21
    assert sum(1 for r in full_m["ratio"]["call"]["rows"] if r["is_atm"]) == 1
    assert len(full_m["ratio"]["call"]["widths"]) == 5
    assert len(full_m["custom_butterfly"]["call"]["widths"]) == 5
    assert len(full_m["broken_wing_butterfly"]["call"]["widths"]) == 5
    assert len(full_m["calendar"]["call"]["widths"]) == 5
    assert len(full_m["iron_fly"]["week1"]["widths"]) == 5
    assert len(full_m["straddle_strangle"]["strangle"]["widths"]) == 5


def test_iron_fly_two_weeks():
    week1 = make_test_chain()
    week2 = make_test_chain()
    week2.selected_expiry = "29 Dec 2026"
    week2.dte = "14d"
    # Bump week2 premiums cleanly so Week 2 net credit differs from Week 1
    for node in week2.strikes.values():
        node.call_ltp = round(node.call_ltp * 1.25, 2)
        node.put_ltp = round(node.put_ltp * 1.25, 2)

    all_risk = compute_all_matrices(
        week1,
        {"ifly_min_w": 100, "ifly_max_w": 200, "ifly_mode": "risk"},
        near_chain=week1,
        far_chain=week2,
    )
    ifly = all_risk["iron_fly"]
    assert ifly["week1_label"] == week1.selected_expiry
    assert ifly["week2_label"] == "29 Dec 2026"
    assert ifly["sample"]["strike"] == 25900
    atm_row = next(r for r in ifly["week1"]["rows"] if r["strike"] == 25900)
    assert atm_row["call_ltp"] == 19.50
    assert atm_row["put_ltp"] == 0.05

    # At K=25900, W=100: Sell CE(25900) 19.50 + Sell PE(25900) 0.05 = 19.55;
    # Buy CE(26000) 0.10 + Buy PE(25800) 0.10 = 0.20 => Net Credit = 19.35, Risk = 19.35 - 100 = -80.65
    w1_risk_cell = _cell(ifly["week1"], 25900, 100)
    assert round(w1_risk_cell["value"], 2) == -80.65

    all_credit = compute_all_matrices(
        week1,
        {"ifly_min_w": 100, "ifly_max_w": 200, "ifly_mode": "credit"},
        near_chain=week1,
        far_chain=week2,
    )
    assert round(_cell(all_credit["iron_fly"]["week1"], 25900, 100)["value"], 2) == 19.35
    assert _cell(all_credit["iron_fly"]["week2"], 25900, 100)["value"] > 19.35

    fly_payoff = compute_payoff(week1, "iron_fly", "CE", 25900, 100, "risk")
    assert len(fly_payoff["legs"]) == 4
    assert round(fly_payoff["net_credit_unit"], 2) == 19.35


def test_ratio_presets_and_strike_offset():
    chain = make_test_chain()
    # 1:4 Call Ratio: K=25850 (LTP=69.95), W=50 => 25900 (LTP=19.50) -> -69.95 + 4*19.50 = +8.05
    m14 = compute_matrix(chain, "ratio", "CE", 50, 300, "1:4")
    assert round(_cell(m14, 25850, 50)["value"], 2) == 8.05

    # 1:1.5 Call Ratio: K=25850 (69.95), W=50 => 25900 (19.50) -> -69.95 + 1.5*19.50 = -40.70
    m115 = compute_matrix(chain, "ratio", "CE", 50, 300, "1:1.5")
    assert round(_cell(m115, 25850, 50)["value"], 2) == -40.70

    # 2:3 Call Ratio: K=25850 (69.95), W=50 => 25900 (19.50) -> -2*69.95 + 3*19.50 = -81.40
    m23 = compute_matrix(chain, "ratio", "CE", 50, 300, "2:3")
    assert round(_cell(m23, 25850, 50)["value"], 2) == -81.40

    # Strike offset shifts visible rows
    m_base = compute_matrix(chain, "ratio", "CE", 50, 300, "1:4", rows_each_side=4, strike_offset=0)
    m_up = compute_matrix(chain, "ratio", "CE", 50, 300, "1:4", rows_each_side=4, strike_offset=-2)
    assert m_up["rows"][0]["strike"] < m_base["rows"][0]["strike"]

    # Minus/zero rates (<= 0) highlight green and positive rates (> 0) remain unhighlighted across sheets
    for strat_key, ratio_v in [("ratio", "1:4"), ("custom_butterfly", "1:4:3"), ("broken_wing_butterfly", "1:2:1")]:
        mat = compute_matrix(chain, strat_key, "CE", 50, 300, ratio_v)
        for r in mat["rows"]:
            for c in r["cells"]:
                if c["value"] is not None:
                    assert c["highlight"] is (c["value"] <= 0)


def test_straddle_and_strangle_bid_ask():
    chain = make_test_chain()
    # Assign explicit bid/ask on ATM 25900 and +/-50 wings, leaving other strikes at bid=0/ask=0 (LTP fallback)
    chain.strikes[25900].call_bid = 19.0
    chain.strikes[25900].call_ask = 20.0
    chain.strikes[25900].put_bid = 4.0
    chain.strikes[25900].put_ask = 5.0

    chain.strikes[25950].call_bid = 9.0
    chain.strikes[25950].call_ask = 11.0
    chain.strikes[25850].put_bid = 7.0
    chain.strikes[25850].put_ask = 8.0

    st = compute_straddle_matrix(chain, rows_each_side=10, strike_offset=0)
    assert len(st["rows"]) == 21
    atm = next(r for r in st["rows"] if r["strike"] == 25900)
    assert atm["call_bid"] == 19
    assert atm["call_ask"] == 20
    assert atm["put_bid"] == 4
    assert atm["put_ask"] == 5
    assert atm["buy"] == 25   # CE_ASK (20) + PE_ASK (5)
    assert atm["sell"] == 23  # CE_BID (19) + PE_BID (4)

    # Strike with zero bid/ask falls back cleanly to LTP
    r25800 = next(r for r in st["rows"] if r["strike"] == 25800)
    assert r25800["call_bid"] == 119
    assert r25800["call_ask"] == 119

    sg = compute_strangle_matrix(chain, min_w=50, max_w=100, rows_each_side=10, strike_offset=0)
    assert sg["widths"] == [100, 50]
    sg_atm = next(r for r in sg["rows"] if r["strike"] == 25900)
    c50 = next(c for c in sg_atm["cells"] if c["width"] == 50)
    # CE_ASK(25950)=11 + PE_ASK(25850)=8 => BUY=19; CE_BID(25950)=9 + PE_BID(25850)=7 => SELL=16
    assert c50["buy"] == 19
    assert c50["sell"] == 16

    p_straddle = compute_payoff(chain, "straddle", "SELL", 25900, 0, "1:1")
    assert len(p_straddle["legs"]) == 2
    assert p_straddle["net_credit_unit"] == 23.0

    p_strangle = compute_payoff(chain, "strangle", "BUY", 25900, 50, "1:1")
    assert len(p_strangle["legs"]) == 2
    assert p_strangle["net_credit_unit"] == -19.0


def test_combination_margin_risk_reward_and_execute(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    import app.main as main_mod
    from app.config import RuntimeConfig
    from app.data_hub import DataHub
    from app.journal import TradingJournalStore

    chain = make_test_chain()
    p1 = compute_payoff(chain, "custom_butterfly", "CE", 25850, 50, "1:2:1", lots=1)
    p2 = compute_payoff(chain, "custom_butterfly", "CE", 25850, 50, "1:2:1", lots=2)
    assert p1["required_margin"] > 0
    assert p1["margin_benefit"] > 0  # hedged wings save margin vs unhedged shorts
    assert abs(p2["required_margin"] - p1["required_margin"] * 2) < 5.0
    assert p1["legs"][0]["total_qty"] == 65
    assert p2["legs"][0]["total_qty"] == 130
    assert p1["risk_reward_text"]

    # Endpoint security + BUY-first multi-leg execution + paper logging
    monkeypatch.setenv("STRATDESK_DISABLE_FYERS_NETWORK", "1")
    cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token="tok_live_valid",
        data_source="simulator",
        public_view_mode=True,
        admin_key="adm-secret",
    )
    t_hub = DataHub(cfg)
    t_journal = TradingJournalStore(path=tmp_path / "journal.json")
    from app.positions import LiveComboStore, PaperPositionStore

    t_paper = PaperPositionStore(path=tmp_path / "paper_positions.json")
    t_live = LiveComboStore(path=tmp_path / "live_combos.json")
    monkeypatch.setattr(main_mod, "config", cfg)
    monkeypatch.setattr(main_mod, "hub", t_hub)
    monkeypatch.setattr(main_mod, "journal", t_journal)
    monkeypatch.setattr(main_mod, "paper_positions", t_paper)
    monkeypatch.setattr(main_mod, "live_combos", t_live)

    placed_orders = []

    class _FakeFyersClient:
        def place_basket_orders(self, data):
            placed_orders.extend(data)
            return {
                "s": "ok",
                "data": [{"statusCode": 200, "body": {"s": "ok", "id": f"ORD{i+1}", "message": "Placed"}} for i in range(len(data))],
            }

    t_hub.fyers._client = _FakeFyersClient()

    client = TestClient(main_mod.app)
    snap = client.get("/api/state?index=NIFTY").json()
    atm = snap["atm_strike"]

    # Non-admin visitor in public_view_mode cannot execute live order on admin broker
    r_denied = client.post(
        "/api/trade/execute",
        json={
            "index": "NIFTY",
            "strategy": "custom_butterfly",
            "side": "CE",
            "strike": atm,
            "width": 50,
            "ratio": "1:2:1",
            "lots": 1,
            "mode": "live",
        },
    )
    assert r_denied.status_code == 403

    # Authorized admin executes 3-leg butterfly basket order (BUY legs ordered first)
    r_live = client.post(
        "/api/trade/execute",
        headers={"X-Admin-Key": "adm-secret"},
        json={
            "index": "NIFTY",
            "strategy": "custom_butterfly",
            "side": "CE",
            "strike": atm,
            "width": 50,
            "ratio": "1:2:1",
            "lots": 2,
            "product_type": "MARGIN",
            "order_type": "MARKET",
            "mode": "live",
        },
    )
    assert r_live.status_code == 200
    body = r_live.json()
    assert body["ok"] is True
    assert body["placed"] == 3
    assert body["journal_id"]
    live_combo_id = body["combo_id"]
    assert live_combo_id
    # Verify BUY legs (side == 1) placed before SELL legs (side == -1)
    assert [o["side"] for o in placed_orders] == [1, 1, -1]
    assert [o["qty"] for o in placed_orders] == [130, 130, 260]

    # Paper mode logs cleanly
    r_paper = client.post(
        "/api/trade/execute",
        headers={"X-Admin-Key": "adm-secret"},
        json={
            "index": "NIFTY",
            "strategy": "iron_fly",
            "side": "CE",
            "strike": atm,
            "width": 100,
            "ratio": "risk",
            "lots": 1,
            "mode": "paper",
        },
    )
    assert r_paper.status_code == 200
    assert r_paper.json()["mode"] == "paper"
    pos_id = r_paper.json()["position_id"]

    # Positions endpoint returns live-marked Paper position & respects Live security isolation
    r_pos_anon = client.get("/api/positions").json()
    assert r_pos_anon["paper"]["open_count"] == 1
    assert r_pos_anon["live"]["connected"] is False

    r_pos_adm = client.get("/api/positions", headers={"X-Admin-Key": "adm-secret"}).json()
    p0 = r_pos_adm["paper"]["positions"][0]
    assert p0["id"] == pos_id
    assert p0["traded_qty"] == 65
    assert p0["entry_time"]
    assert p0["exit_time"] == ""
    assert "executed_price" in p0 and "current_price" in p0 and "points_pnl" in p0
    assert r_pos_adm["live"]["connected"] is True
    lc0 = r_pos_adm["live"]["combos"][0]
    assert lc0["id"] == live_combo_id
    assert lc0["traded_qty"] == 130
    assert lc0["entry_time"] and lc0["exit_time"] == ""
    assert len(lc0["legs"]) == 3
    hl_modes = {h["mode"] for h in r_pos_adm["active_highlights"]}
    assert hl_modes == {"paper", "live"}

    # Square off Live FYERS combination -> covers short leg FIRST (BUY before SELL), logs exit_time
    placed_orders.clear()
    r_live_close = client.post(
        f"/api/positions/live/combo/{live_combo_id}/close",
        headers={"X-Admin-Key": "adm-secret"},
    )
    assert r_live_close.status_code == 200
    assert r_live_close.json()["ok"] is True
    assert r_live_close.json()["exit_time"]
    # Reversing [BUY, SELL, BUY] must place BUY-to-cover short FIRST [1, -1, -1]
    assert [o["side"] for o in placed_orders] == [1, -1, -1]
    r_live_del = client.delete(
        f"/api/positions/live/combo/{live_combo_id}",
        headers={"X-Admin-Key": "adm-secret"},
    )
    assert r_live_del.status_code == 200

    # Square off & delete paper position -> removed from active_highlights immediately & exit_time logged
    r_close = client.post(f"/api/positions/paper/{pos_id}/close", headers={"X-Admin-Key": "adm-secret"})
    assert r_close.status_code == 200
    assert r_close.json()["entry_time"]
    assert r_close.json()["exit_time"]
    r_pos_after = client.get("/api/positions").json()
    assert r_pos_after["paper"]["open_count"] == 0
    assert r_pos_after["paper"]["positions"][0]["status"] == "CLOSED"
    assert r_pos_after["paper"]["positions"][0]["exit_time"]
    assert not any(h["mode"] == "paper" for h in r_pos_after["active_highlights"])
    j_trades = client.get("/api/journal").json()["trades"]
    paper_j = next(t for t in j_trades if f"#{pos_id}" in t["notes"])
    assert paper_j["entry_time"] and paper_j["exit_time"]

    r_del = client.delete(f"/api/positions/paper/{pos_id}", headers={"X-Admin-Key": "adm-secret"})
    assert r_del.status_code == 200


def test_order_proxy_and_relay_fallback(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_mod
    from app.config import RuntimeConfig
    from app.data_hub import DataHub

    cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token="tok_live_valid",
        fyers_order_proxy_url="http://127.0.0.1:8888",
        data_source="simulator",
        admin_key="adm-secret",
    )
    t_hub = DataHub(cfg)
    assert t_hub.fyers._order_client is not None
    assert t_hub.fyers._order_client is not t_hub.fyers._client

    # Verify /ws/order-relay rejects unauthorized and relays whitelisted-IP fallback when connected
    monkeypatch.setattr(main_mod, "config", cfg)
    monkeypatch.setattr(main_mod, "hub", t_hub)

    def _reject_ip(*args, **kwargs):
        raise RuntimeError("Fyers basket order failed: Orders are only allowed from whitelisted IP addresses.")

    monkeypatch.setattr(t_hub.fyers, "place_combination_orders", _reject_ip)

    async def _fake_dispatch(action, payload, *, timeout=20.0):
        return {
            "ok": True,
            "placed": 3,
            "total": 3,
            "results": [{"symbol": l["symbol"], "action": l["action"], "qty": l["total_qty"], "status": "OK", "order_id": "RLY1", "message": "Relayed"} for l in payload["legs"]],
            "relayed_via": "local_relay (49.36.144.110)",
        }

    monkeypatch.setattr(main_mod._order_relay, "_ws", object())
    monkeypatch.setattr(main_mod._order_relay, "dispatch", _fake_dispatch)

    client = TestClient(main_mod.app)
    atm = client.get("/api/state?index=NIFTY").json()["atm_strike"]
    r_rel = client.post(
        "/api/trade/execute",
        headers={"X-Admin-Key": "adm-secret"},
        json={
            "index": "NIFTY",
            "strategy": "custom_butterfly",
            "side": "CE",
            "strike": atm,
            "width": 50,
            "ratio": "1:2:1",
            "lots": 1,
            "mode": "live",
        },
    )
    monkeypatch.setattr(main_mod._order_relay, "_ws", None)
    assert r_rel.status_code == 200
    assert r_rel.json()["ok"] is True
    assert r_rel.json()["placed"] == 3
    assert "relayed" in r_rel.json()["results"][0]["message"].lower()


def test_target_limit_pricing_and_live_combo_sync(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    import app.main as main_mod
    from app.config import RuntimeConfig
    from app.data_hub import DataHub
    from app.positions import LiveComboStore

    cfg = RuntimeConfig(
        fyers_app_id="TESTAPP-100",
        fyers_access_token="tok_valid_1234567890",
        data_source="simulator",
        admin_key="adm-secret",
    )
    t_hub = DataHub(cfg)
    captured_orders = []

    class _FakeOrderClient:
        def place_basket_orders(self, data):
            captured_orders.extend(data)
            return {
                "s": "ok",
                "data": [{"statusCode": 200, "body": {"s": "ok", "id": f"LIM{i}", "message": "Placed"}} for i, _ in enumerate(data)],
            }

    t_hub.fyers._client = _FakeOrderClient()
    t_hub.fyers._order_client = None
    monkeypatch.setattr(t_hub.fyers, "token_expiry_error", lambda: None)

    legs = [
        {"symbol": "NSE:NIFTY26D2225800CE", "action": "BUY", "qty": 1, "total_qty": 65, "ltp": 120.0},
        {"symbol": "NSE:NIFTY26D2225900CE", "action": "SELL", "qty": 2, "total_qty": 130, "ltp": 50.0},
        {"symbol": "NSE:NIFTY26D2226000CE", "action": "BUY", "qty": 1, "total_qty": 65, "ltp": 10.0},
    ]
    # Current net_credit_unit = -120 + 2*50 - 10 = -30.0. Target = -26.0 (diff = +4.0 across 4 ratio units => +1.0/unit).
    res = t_hub.fyers.place_combination_orders(
        legs,
        product_type="MARGIN",
        order_type="LIMIT",
        target_net_credit=-26.0,
    )
    assert res["ok"] is True
    assert len(captured_orders) == 3
    assert all(o["type"] == 1 for o in captured_orders)
    by_sym = {o["symbol"]: o["limitPrice"] for o in captured_orders}
    assert by_sym["NSE:NIFTY26D2225800CE"] == 119.0
    assert by_sym["NSE:NIFTY26D2225900CE"] == 51.0
    assert by_sym["NSE:NIFTY26D2226000CE"] == 9.0

    # LiveComboStore sync endpoint preserves open combinations across ephemeral restarts
    lc1 = LiveComboStore(path=tmp_path / "lc1.json")
    monkeypatch.setattr(main_mod, "config", cfg)
    monkeypatch.setattr(main_mod, "hub", t_hub)
    monkeypatch.setattr(main_mod, "live_combos", lc1)

    payoff_sample = compute_payoff(make_test_chain(), "custom_butterfly", "CE", 25850, 50, "1:2:1")
    added = lc1.add_combo(
        payoff_sample,
        owner="admin",
        product_type="MARGIN",
        order_type="LIMIT",
        results=res["results"],
    )

    client = TestClient(main_mod.app)
    exported = client.get("/api/admin/live-combos/sync", headers={"X-Admin-Key": "adm-secret"}).json()["combos"]
    assert any(c["id"] == added["id"] for c in exported)

    lc2 = LiveComboStore(path=tmp_path / "lc2.json")
    monkeypatch.setattr(main_mod, "live_combos", lc2)
    r_imp = client.post(
        "/api/admin/live-combos/sync",
        headers={"X-Admin-Key": "adm-secret"},
        json={"combos": exported},
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["count"] == 1
    assert lc2.get_combo(added["id"]) is not None


def test_position_payoff_curve_risk_reward_and_times(tmp_path):
    from app.positions import LiveComboStore, PaperPositionStore, compute_legs_payoff_summary

    legs = [
        {"symbol": "NSE:NIFTY26DEC25350CE", "action": "BUY", "qty": 1, "total_qty": 650, "strike": 25350, "option_type": "CE", "entry_ltp": 107.65},
        {"symbol": "NSE:NIFTY26DEC25600CE", "action": "SELL", "qty": 3, "total_qty": 1950, "strike": 25600, "option_type": "CE", "entry_ltp": 30.90},
        {"symbol": "NSE:NIFTY26DEC25850CE", "action": "BUY", "qty": 2, "total_qty": 1300, "strike": 25850, "option_type": "CE", "entry_ltp": 8.65},
    ]
    summary = compute_legs_payoff_summary(legs, current_spot=25500.0)
    assert len(summary["curve"]) == 49
    assert summary["spot"] == 25500.0
    assert len(summary["breakevens"]) == 2
    assert isinstance(summary["max_profit_lot"], float) and summary["max_profit_lot"] > 100000
    assert isinstance(summary["max_loss_lot"], float) and summary["max_loss_lot"] < -150000
    assert summary["risk_reward_text"] == "1 : 0.77"

    pp = PaperPositionStore(path=tmp_path / "pp.json")
    payoff = compute_payoff(make_test_chain(), "custom_butterfly", "CE", 25850, 50, "1:2:1")
    opened = pp.open_combination(payoff)
    snap = pp.mark_snapshot({}, spots_by_index={"NIFTY": 25900.0})
    row = snap["positions"][0]
    assert row["id"] == opened.id
    assert row["entry_time"]
    assert row["exit_time"] == ""
    assert len(row["curve"]) == 49
    assert row["spot"] == 25900.0
    assert "max_profit_lot" in row and "max_loss_lot" in row

    pp.close_position(opened.id, {})
    snap2 = pp.mark_snapshot({}, spots_by_index={"NIFTY": 25900.0})
    assert snap2["positions"][0]["exit_time"]

    lc = LiveComboStore(path=tmp_path / "lc.json")
    lc.add_combo(payoff, owner="admin", product_type="MARGIN", order_type="MARKET", results=[])
    lsnap = lc.mark_snapshot({}, [], owner="admin", spots_by_index={"NIFTY": 25900.0})
    lrow = lsnap["combos"][0]
    assert lrow["entry_time"]
    assert len(lrow["curve"]) == 49
    full_m = compute_all_matrices(make_test_chain(), {})
    assert "1:3:3" in full_m["custom_butterfly"]["ratios"]
    p133 = compute_payoff(make_test_chain(), "custom_butterfly", "CE", 25850, 50, "1:3:3", lots=1)
    assert [(l["action"], l["qty"], l["strike"]) for l in p133["legs"]] == [
        ("BUY", 1, 25850),
        ("SELL", 3, 25900),
        ("BUY", 3, 25950),
    ]
    assert "1:3:2" in full_m["broken_wing_butterfly"]["ratios"]
    pbwb132 = compute_payoff(
        make_test_chain(), "broken_wing_butterfly", "CE", 25850, 50, "1:3:2", third_leg_offset=50, lots=1
    )
    assert [(l["action"], l["qty"], l["strike"]) for l in pbwb132["legs"]] == [
        ("BUY", 1, 25850),
        ("SELL", 3, 25900),
        ("BUY", 2, 26000),
    ]

    assert "risk_amount" in lrow and "reward_amount" in lrow
    from app.positions import compute_trade_expenses, consolidate_trade_expenses
    import pathlib

    exp = row["expenses"]
    # 3-leg strategy complete trade => 3 entry + 3 exit = 6 orders * Rs 20 = Rs 120
    assert exp["orders_count"] == 6
    assert exp["brokerage"] == 120.0
    assert exp["clearing_charges"] == 0.0
    assert exp["central_gst"] == 0.0
    assert exp["state_gst"] == 0.0
    assert exp["integrated_gst"] == round(
        (exp["brokerage"] + exp["exchange_txn_charges"] + exp["sebi_charges"] + exp["ipft_charges"]) * 0.18,
        2,
    )
    assert exp["total_expenses"] == round(
        exp["brokerage"]
        + exp["exchange_txn_charges"]
        + exp["clearing_charges"]
        + exp["central_gst"]
        + exp["state_gst"]
        + exp["integrated_gst"]
        + exp["stt"]
        + exp["sebi_charges"]
        + exp["stamp_duty"]
        + exp["ipft_charges"],
        2,
    )
    assert row["total_expenses"] == exp["total_expenses"]
    assert lrow["total_expenses"] == lrow["expenses"]["total_expenses"]
    bse_exp = compute_trade_expenses("SENSEX", row["legs"])
    assert bse_exp["exchange"] == "BSE"
    assert bse_exp["ipft_charges"] == 0.0

    app_js = pathlib.Path("static/app.js").read_text(encoding="utf-8")
    assert "Complete Expenses" in app_js
    assert "Expense Breakup" in app_js
    assert "Strategy Details" not in app_js
    paper_kpi_block = (
        app_js.split('const kpiRow = document.getElementById("posKpisRow");')[1]
        .split('if (mode === "paper") {')[1]
        .split('else if (mode === "expenses")')[0]
    )
    assert paper_kpi_block.index("Realized P&L") < paper_kpi_block.index("Trading Expense") < paper_kpi_block.index("Net P&L")

    cons = consolidate_trade_expenses([row, lrow])
    assert cons["trades_count"] == 2
    assert cons["orders_count"] == exp["orders_count"] + lrow["expenses"]["orders_count"]
    assert cons["brokerage"] == round(exp["brokerage"] + lrow["expenses"]["brokerage"], 2)
    assert cons["total_expenses"] == round(exp["total_expenses"] + lrow["total_expenses"], 2)

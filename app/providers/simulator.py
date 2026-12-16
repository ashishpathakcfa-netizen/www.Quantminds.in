"""Realistic Black-Scholes + IV smile live tick simulator for NSE/BSE indices."""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

from app.config import INDICES, IndexSpec
from app.sectors import seed_sector_sim_prices
from app.strategies import ExpiryInfo, OptionChainSnapshot, StrikeData
from app.watchlist import STOCK_BASE_MAP

IST = timezone(timedelta(hours=5, minutes=30))


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _bs_price_and_delta(
    spot: float,
    strike: float,
    dte_days: float,
    iv_pct: float,
    side: str,
    rate: float = 0.065,
) -> tuple[float, float]:
    t = max(dte_days, 0.12) / 365.0
    sigma = max(iv_pct / 100.0, 0.05)
    vol_sqrt_t = sigma * math.sqrt(t)
    d1 = (math.log(spot / strike) + (rate + 0.5 * sigma * sigma) * t) / vol_sqrt_t
    d2 = d1 - vol_sqrt_t
    disc = math.exp(-rate * t)
    n_d1 = _norm_cdf(d1)
    if side == "CE":
        val = spot * n_d1 - strike * disc * _norm_cdf(d2)
        delta = n_d1
    else:
        val = strike * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
        delta = n_d1 - 1.0
    ticked = round(max(0.05, val) * 20) / 20.0
    return round(ticked, 2), round(delta, 2)


def _bs_price(
    spot: float,
    strike: float,
    dte_days: float,
    iv_pct: float,
    side: str,
    rate: float = 0.065,
) -> float:
    p, _ = _bs_price_and_delta(spot, strike, dte_days, iv_pct, side, rate)
    return p


def _stock_step(price: float) -> int:
    if price < 250:
        return 5
    if price < 1000:
        return 10
    if price < 2500:
        return 20
    if price < 6000:
        return 50
    return 100


class MarketSimulator:
    """Maintains evolving spot prices and produces live option chains."""

    def __init__(self) -> None:
        self._spots: dict[str, float] = {
            k: spec.default_spot for k, spec in INDICES.items()
        }
        self._opens: dict[str, float] = {
            k: round(spec.default_spot * (1.0 - random.uniform(-0.002, 0.002)), 2)
            for k, spec in INDICES.items()
        }
        self._vix: float = 15.16
        self._vix_open: float = 15.06
        self._baselines: dict[str, dict[str, float]] = {}
        self._quote_prices: dict[str, float] = dict(STOCK_BASE_MAP)
        self._quote_opens: dict[str, float] = {
            k: round(v * (1.0 - random.uniform(-0.009, 0.009)), 2)
            for k, v in STOCK_BASE_MAP.items()
        }
        sec_prices, sec_opens = seed_sector_sim_prices()
        for sym, p in sec_prices.items():
            if sym not in self._quote_prices:
                self._quote_prices[sym] = p
                self._quote_opens[sym] = sec_opens[sym]

    def tick(self) -> None:
        for key, spec in INDICES.items():
            drift = random.gauss(0, spec.default_spot * 0.00022)
            self._spots[key] = round(max(100.0, self._spots[key] + drift), 2)
        self._vix = round(max(9.0, min(28.0, self._vix + random.gauss(0, 0.04))), 2)
        for sym, price in list(self._quote_prices.items()):
            step_drift = random.gauss(0, price * 0.00045)
            self._quote_prices[sym] = round(max(1.0, price + step_drift), 2)

    def get_quotes(
        self,
        symbols: list[str],
        chains: dict[str, OptionChainSnapshot] | None = None,
    ) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        index_by_fyers = {spec.fyers_symbol: key for key, spec in INDICES.items()}
        option_lookup: dict[str, float] = {}
        if chains:
            for snap in chains.values():
                for row in snap.strikes.values():
                    if row.call_symbol:
                        option_lookup[row.call_symbol.upper()] = row.call_ltp
                    if row.put_symbol:
                        option_lookup[row.put_symbol.upper()] = row.put_ltp

        for sym in symbols:
            u_sym = sym.upper()
            if u_sym in index_by_fyers and chains and index_by_fyers[u_sym] in chains:
                snap = chains[index_by_fyers[u_sym]]
                out[sym] = {
                    "ltp": round(snap.spot, 2),
                    "change": round(snap.change, 2),
                    "change_pct": round(snap.change_pct, 2),
                    "low": round(snap.spot * 0.994, 2),
                    "high": round(snap.spot * 1.006, 2),
                }
                continue
            if u_sym in option_lookup:
                ltp = option_lookup[u_sym]
                out[sym] = {
                    "ltp": round(ltp, 2),
                    "change": 0.0,
                    "change_pct": 0.0,
                    "low": round(ltp * 0.95, 2),
                    "high": round(ltp * 1.05, 2),
                }
                continue
            if u_sym.endswith("FUT") and u_sym not in self._quote_prices:
                import re
                core = u_sym.split(":", 1)[-1]
                m_fut = re.match(r"^([A-Z0-9&\-]+?)\d{2}[A-Z]{3}FUT$", core)
                under = m_fut.group(1) if m_fut else core.replace("FUT", "")
                if under in INDICES and chains and under in chains:
                    sp = chains[under].spot * 1.0032
                    chg = chains[under].change * 1.003
                    self._quote_prices[u_sym] = round(sp, 2)
                    self._quote_opens[u_sym] = round(sp - chg, 2)
                else:
                    eq_sym = f"NSE:{under}-EQ"
                    if eq_sym in self._quote_prices:
                        self._quote_prices[u_sym] = round(self._quote_prices[eq_sym] * 1.0032, 2)
                        self._quote_opens[u_sym] = round(self._quote_opens.get(eq_sym, self._quote_prices[u_sym]) * 1.0032, 2)
            if u_sym not in self._quote_prices:
                # Deterministic realistic seed across both bullish & bearish % moves
                h_seed = sum((idx + 1) * ord(ch) for idx, ch in enumerate(u_sym))
                seed = float((h_seed % 2400) + 120)
                offset_pct = ((h_seed % 61) - 34) / 1000.0
                self._quote_prices[u_sym] = seed
                self._quote_opens[u_sym] = round(seed / (1.0 + offset_pct), 2)
            ltp = self._quote_prices[u_sym]
            op = self._quote_opens.get(u_sym, ltp)
            chg = round(ltp - op, 2)
            pct = round((chg / op) * 100.0, 2) if op else 0.0
            lo = round(min(op, ltp) * 0.996, 2)
            hi = round(max(op, ltp) * 1.005, 2)
            h_vol = sum((idx + 1) * ord(ch) for idx, ch in enumerate(u_sym))
            sim_vol = int((450000 + (h_vol % 3200000)) * (1.0 + min(2.0, abs(pct) * 0.35)))
            out[sym] = {
                "ltp": round(ltp, 2),
                "change": chg,
                "change_pct": pct,
                "low": lo,
                "high": hi,
                "volume": sim_vol,
                "atp": round((lo + hi + ltp) / 3.0, 2),
            }
        return out

    def _build_expiries(self, spec: IndexSpec) -> list[ExpiryInfo]:
        now = datetime.now(IST)
        base_dte = spec.default_dte
        expiries: list[ExpiryInfo] = []
        for i in range(3):
            dte = base_dte + i * 7
            dt = now + timedelta(days=dte)
            label = f"{dt.strftime('%d %b')} - {dte}d"
            expiries.append(
                ExpiryInfo(
                    label=label,
                    dte=dte,
                    token=f"sim_{dte}",
                    flag="M" if i == 2 else "W",
                )
            )
        return expiries

    def get_chain(
        self,
        index_key: str,
        expiry_token: str | None = None,
        strike_radius: int = 24,
    ) -> OptionChainSnapshot:
        u_key = index_key.upper()
        if u_key in INDICES:
            spec = INDICES[u_key]
            spot = self._spots[u_key]
            open_p = self._opens[u_key]
            step = spec.step
            lot_size = spec.lot_size
            exchange = spec.exchange
            default_iv = spec.default_iv
            expiries = self._build_expiries(spec)
            sym_label = u_key
        else:
            # F&O Stock option chain synthesis
            fyers_sym = u_key if ":" in u_key else f"NSE:{u_key}-EQ"
            if fyers_sym not in self._quote_prices:
                fyers_sym = f"NSE:{u_key}-EQ"
            base = self._quote_prices.get(fyers_sym, STOCK_BASE_MAP.get(fyers_sym, 1500.0))
            open_p = self._quote_opens.get(fyers_sym, base * 0.995)
            spot = base
            step = _stock_step(spot)
            lot_size = max(50, int(round(500000.0 / max(100.0, spot) / 25.0) * 25))
            exchange = "NSE"
            default_iv = 22.5
            now = datetime.now(IST)
            expiries = [
                ExpiryInfo(
                    label=f"{(now + timedelta(days=10 + i * 30)).strftime('%d %b')} - {10 + i * 30}d",
                    dte=10 + i * 30,
                    token=f"sim_{10 + i * 30}",
                    flag="M",
                )
                for i in range(3)
            ]
            sym_label = u_key.replace("NSE:", "").replace("-EQ", "")

        change = round(spot - open_p, 2)
        change_pct = round((change / open_p) * 100.0, 2) if open_p else 0.0

        chosen = expiries[0]
        if expiry_token:
            for exp in expiries:
                if exp.token == expiry_token or exp.label == expiry_token:
                    chosen = exp
                    break

        atm = int(round(spot / step) * step)
        strikes: dict[int, StrikeData] = {}
        total_call_oi = 0
        total_put_oi = 0

        for offset in range(-strike_radius, strike_radius + 1):
            k = atm + offset * step
            if k <= 0:
                continue
            moneyness = abs(k - spot) / spot
            smile_iv = default_iv + (moneyness * 65.0) + (0.6 if k < spot else 0.0)
            c_ltp, c_delta = _bs_price_and_delta(spot, k, max(chosen.dte, 0.25), smile_iv, "CE")
            p_ltp, p_delta = _bs_price_and_delta(spot, k, max(chosen.dte, 0.25), smile_iv + 0.35, "PE")

            if c_ltp > 0.25:
                c_ltp = round(max(0.05, c_ltp + random.choice([-0.05, 0.0, 0.05])), 2)
            if p_ltp > 0.25:
                p_ltp = round(max(0.05, p_ltp + random.choice([-0.05, 0.0, 0.05])), 2)

            c_spread = max(0.05, round(max(0.05, c_ltp * 0.004) * 20) / 20.0)
            p_spread = max(0.05, round(max(0.05, p_ltp * 0.004) * 20) / 20.0)

            dist_factor = math.exp(-((offset / 5.5) ** 2))
            c_oi = int(1500 + 280000 * dist_factor * (1.25 if k >= atm else 0.45))
            p_oi = int(1500 + 295000 * dist_factor * (1.25 if k <= atm else 0.45))
            c_oich = int(c_oi * random.uniform(-0.04, 0.08))
            p_oich = int(p_oi * random.uniform(-0.04, 0.08))
            c_vol = int(c_oi * random.uniform(0.9, 1.4))
            p_vol = int(p_oi * random.uniform(0.9, 1.4))
            total_call_oi += c_oi
            total_put_oi += p_oi

            strikes[k] = StrikeData(
                strike=k,
                call_ltp=c_ltp,
                put_ltp=p_ltp,
                call_chg=round(c_delta * change, 2),
                put_chg=round(p_delta * change, 2),
                call_bid=round(max(0.05, c_ltp - c_spread), 2),
                call_ask=round(c_ltp + c_spread, 2),
                put_bid=round(max(0.05, p_ltp - p_spread), 2),
                put_ask=round(p_ltp + p_spread, 2),
                call_delta=c_delta,
                put_delta=p_delta,
                call_oi=c_oi,
                put_oi=p_oi,
                call_oich=c_oich,
                put_oich=p_oich,
                call_iv=round(smile_iv, 2),
                put_iv=round(smile_iv + 0.35, 2),
                call_volume=c_vol,
                put_volume=p_vol,
                call_symbol=f"{exchange}:{sym_label}SIM{k}CE",
                put_symbol=f"{exchange}:{sym_label}SIM{k}PE",
            )

        atm_row = strikes.get(atm)
        atm_straddle = atm_row.straddle if atm_row else 0.0
        pcr = round(total_put_oi / max(1, total_call_oi), 2)

        cur_dte = max(expiries[0].dte, 0.25)
        nxt_dte = max(expiries[1].dte, cur_dte + 7) if len(expiries) > 1 else cur_dte + 7
        cur_straddle = round(
            _bs_price(spot, atm, cur_dte, default_iv, "CE")
            + _bs_price(spot, atm, cur_dte, default_iv + 0.35, "PE"),
            2,
        )
        nxt_straddle = round(
            _bs_price(spot, atm, nxt_dte, default_iv, "CE")
            + _bs_price(spot, atm, nxt_dte, default_iv + 0.35, "PE"),
            2,
        )
        diff_straddle = round(nxt_straddle - cur_straddle, 2)

        if sym_label not in self._baselines:
            base_cur = round(cur_straddle * 1.045, 2)
            base_nxt = round(nxt_straddle * 1.025, 2)
            self._baselines[sym_label] = {
                "cur": base_cur,
                "nxt": base_nxt,
                "diff": round(base_nxt - base_cur, 2),
                "pcr": round(max(0.5, pcr - 0.04), 2),
            }

        base = self._baselines[sym_label]
        cur_chg = round(cur_straddle - base["cur"], 2)
        cur_chg_pct = round((cur_chg / base["cur"]) * 100.0, 2) if base["cur"] else 0.0
        nxt_chg = round(nxt_straddle - base["nxt"], 2)
        nxt_chg_pct = round((nxt_chg / base["nxt"]) * 100.0, 2) if base["nxt"] else 0.0
        diff_chg = round(diff_straddle - base["diff"], 2)
        diff_chg_pct = round((diff_chg / abs(base["diff"])) * 100.0, 2) if base["diff"] else 0.0
        vix_chg = round(self._vix - self._vix_open, 2)
        vix_chg_pct = round((vix_chg / self._vix_open) * 100.0, 2) if self._vix_open else 0.0
        pcr_chg = round(pcr - base["pcr"], 2)

        return OptionChainSnapshot(
            index_key=sym_label,
            exchange=exchange,
            spot=spot,
            change=change,
            change_pct=change_pct,
            atm_strike=atm,
            atm_straddle=atm_straddle,
            dte=chosen.dte,
            step=step,
            lot_size=lot_size,
            vix=self._vix,
            pcr=pcr,
            selected_expiry=chosen.label,
            current_straddle=cur_straddle,
            current_straddle_chg=cur_chg,
            current_straddle_chg_pct=cur_chg_pct,
            next_straddle=nxt_straddle,
            next_straddle_chg=nxt_chg,
            next_straddle_chg_pct=nxt_chg_pct,
            straddle_diff=diff_straddle,
            straddle_diff_chg=diff_chg,
            straddle_diff_chg_pct=diff_chg_pct,
            vix_chg=vix_chg,
            vix_chg_pct=vix_chg_pct,
            pcr_chg=pcr_chg,
            expiries=expiries,
            strikes=strikes,
            source="simulator",
            timestamp=datetime.now(IST).strftime("%I:%M:%S %p"),
            market_open=False,
        )

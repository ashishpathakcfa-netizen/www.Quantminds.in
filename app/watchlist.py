"""5-slot Watchlist Store across 8 global & Indian asset categories."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app.config import BASE_DIR, INDICES

WATCHLIST_PATH = BASE_DIR / "watchlist_store.json"

CATEGORIES: list[dict[str, str]] = [
    {"key": "INDIAN_INDEX", "label": "Indian Indices"},
    {"key": "INDIAN_STOCK", "label": "Indian Stocks"},
    {"key": "GLOBAL_INDEX", "label": "Global Indices"},
    {"key": "GLOBAL_STOCK", "label": "Global Stocks"},
    {"key": "COMMODITY", "label": "Commodities"},
    {"key": "CRYPTO", "label": "Cryptocurrencies"},
    {"key": "FOREX", "label": "Forex"},
    {"key": "VOLATILITY", "label": "Volatility Indexes"},
    {"key": "OPTION", "label": "Options"},
]

POPULAR_STOCKS: list[dict[str, Any]] = [
    {"symbol": "NSE:RELIANCE-EQ", "label": "RELIANCE", "full_name": "Reliance Industries Limited", "kind": "INDIAN_STOCK", "base": 1295.40, "ccy": "INR"},
    {"symbol": "NSE:HDFCBANK-EQ", "label": "HDFCBANK", "full_name": "HDFC Bank Limited", "kind": "INDIAN_STOCK", "base": 875.20, "ccy": "INR"},
    {"symbol": "NSE:ICICIBANK-EQ", "label": "ICICIBANK", "full_name": "ICICI Bank Limited", "kind": "INDIAN_STOCK", "base": 1312.65, "ccy": "INR"},
    {"symbol": "NSE:INFY-EQ", "label": "INFY", "full_name": "Infosys Limited", "kind": "INDIAN_STOCK", "base": 1942.80, "ccy": "INR"},
    {"symbol": "NSE:TCS-EQ", "label": "TCS", "full_name": "Tata Consultancy Services Limited", "kind": "INDIAN_STOCK", "base": 4285.10, "ccy": "INR"},
    {"symbol": "NSE:SBIN-EQ", "label": "SBIN", "full_name": "State Bank of India", "kind": "INDIAN_STOCK", "base": 1126.35, "ccy": "INR"},
    {"symbol": "NSE:BHARTIARTL-EQ", "label": "BHARTIARTL", "full_name": "Bharti Airtel Limited", "kind": "INDIAN_STOCK", "base": 1648.90, "ccy": "INR"},
    {"symbol": "NSE:LT-EQ", "label": "L&T", "full_name": "Larsen & Toubro Limited", "kind": "INDIAN_STOCK", "base": 3745.00, "ccy": "INR"},
    {"symbol": "NSE:AXISBANK-EQ", "label": "AXISBANK", "full_name": "Axis Bank Limited", "kind": "INDIAN_STOCK", "base": 1176.50, "ccy": "INR"},
    {"symbol": "NSE:KOTAKBANK-EQ", "label": "KOTAKBANK", "full_name": "Kotak Mahindra Bank Limited", "kind": "INDIAN_STOCK", "base": 1798.40, "ccy": "INR"},
    {"symbol": "NSE:BAJFINANCE-EQ", "label": "BAJFINANCE", "full_name": "Bajaj Finance Limited", "kind": "INDIAN_STOCK", "base": 7120.00, "ccy": "INR"},
    {"symbol": "NSE:TATAMOTORS-EQ", "label": "TATAMOTORS", "full_name": "Tata Motors Limited", "kind": "INDIAN_STOCK", "base": 798.25, "ccy": "INR"},
    {"symbol": "NSE:ITC-EQ", "label": "ITC", "full_name": "ITC Limited", "kind": "INDIAN_STOCK", "base": 472.60, "ccy": "INR"},
    {"symbol": "NSE:MARUTI-EQ", "label": "MARUTI", "full_name": "Maruti Suzuki India Limited", "kind": "INDIAN_STOCK", "base": 11420.00, "ccy": "INR"},
    {"symbol": "NSE:SUNPHARMA-EQ", "label": "SUNPHARMA", "full_name": "Sun Pharmaceutical Industries Limited", "kind": "INDIAN_STOCK", "base": 1812.75, "ccy": "INR"},
    {"symbol": "NSE:HINDUNILVR-EQ", "label": "HINDUNILVR", "full_name": "Hindustan Unilever Limited", "kind": "INDIAN_STOCK", "base": 2415.30, "ccy": "INR"},
    {"symbol": "NSE:ADANIENT-EQ", "label": "ADANIENT", "full_name": "Adani Enterprises Limited", "kind": "INDIAN_STOCK", "base": 2498.10, "ccy": "INR"},
    {"symbol": "NSE:TITAN-EQ", "label": "TITAN", "full_name": "Titan Company Limited", "kind": "INDIAN_STOCK", "base": 4750.00, "ccy": "INR"},
    {"symbol": "NSE:TATASTEEL-EQ", "label": "TATASTEEL", "full_name": "Tata Steel Limited", "kind": "INDIAN_STOCK", "base": 146.85, "ccy": "INR"},
    {"symbol": "NSE:BAJAJFINSV-EQ", "label": "BAJAJFINSV", "full_name": "Bajaj Finserv Limited", "kind": "INDIAN_STOCK", "base": 1665.40, "ccy": "INR"},
    {"symbol": "NSE:TRENT-EQ", "label": "TRENT", "full_name": "Trent Limited", "kind": "INDIAN_STOCK", "base": 6890.00, "ccy": "INR"},
]

GLOBAL_INDICES: list[dict[str, Any]] = [
    {"symbol": "^GSPC", "label": "S&P 500", "kind": "GLOBAL_INDEX", "base": 6051.20, "ccy": ""},
    {"symbol": "^NDX", "label": "NASDAQ 100", "kind": "GLOBAL_INDEX", "base": 21780.40, "ccy": ""},
    {"symbol": "^DJI", "label": "DOW JONES", "kind": "GLOBAL_INDEX", "base": 43828.10, "ccy": ""},
    {"symbol": "^FTSE", "label": "FTSE 100", "kind": "GLOBAL_INDEX", "base": 8262.50, "ccy": ""},
    {"symbol": "^GDAXI", "label": "DAX", "kind": "GLOBAL_INDEX", "base": 20314.80, "ccy": ""},
    {"symbol": "^N225", "label": "NIKKEI 225", "kind": "GLOBAL_INDEX", "base": 39457.30, "ccy": ""},
    {"symbol": "^HSI", "label": "HANG SENG", "kind": "GLOBAL_INDEX", "base": 19795.50, "ccy": ""},
    {"symbol": "GIFT:NIFTY", "label": "GIFT NIFTY", "kind": "GLOBAL_INDEX", "base": 25985.00, "ccy": ""},
]

GLOBAL_STOCKS: list[dict[str, Any]] = [
    {"symbol": "AAPL", "label": "APPLE (AAPL)", "kind": "GLOBAL_STOCK", "base": 248.15, "ccy": "USD"},
    {"symbol": "NVDA", "label": "NVIDIA (NVDA)", "kind": "GLOBAL_STOCK", "base": 134.25, "ccy": "USD"},
    {"symbol": "MSFT", "label": "MICROSOFT (MSFT)", "kind": "GLOBAL_STOCK", "base": 447.30, "ccy": "USD"},
    {"symbol": "GOOGL", "label": "ALPHABET (GOOGL)", "kind": "GLOBAL_STOCK", "base": 191.40, "ccy": "USD"},
    {"symbol": "AMZN", "label": "AMAZON (AMZN)", "kind": "GLOBAL_STOCK", "base": 227.50, "ccy": "USD"},
    {"symbol": "META", "label": "META (META)", "kind": "GLOBAL_STOCK", "base": 620.35, "ccy": "USD"},
    {"symbol": "TSLA", "label": "TESLA (TSLA)", "kind": "GLOBAL_STOCK", "base": 436.20, "ccy": "USD"},
    {"symbol": "NFLX", "label": "NETFLIX (NFLX)", "kind": "GLOBAL_STOCK", "base": 918.90, "ccy": "USD"},
    {"symbol": "AMD", "label": "AMD", "kind": "GLOBAL_STOCK", "base": 126.90, "ccy": "USD"},
    {"symbol": "TSM", "label": "TSMC (TSM)", "kind": "GLOBAL_STOCK", "base": 201.10, "ccy": "USD"},
]

COMMODITIES_LIST: list[dict[str, Any]] = [
    {"symbol": "GC=F", "label": "GOLD (COMEX)", "kind": "COMMODITY", "base": 2665.80, "ccy": "USD"},
    {"symbol": "SI=F", "label": "SILVER (COMEX)", "kind": "COMMODITY", "base": 31.05, "ccy": "USD"},
    {"symbol": "CL=F", "label": "CRUDE OIL WTI", "kind": "COMMODITY", "base": 70.95, "ccy": "USD"},
    {"symbol": "BZ=F", "label": "BRENT CRUDE", "kind": "COMMODITY", "base": 74.15, "ccy": "USD"},
    {"symbol": "NG=F", "label": "NATURAL GAS", "kind": "COMMODITY", "base": 3.28, "ccy": "USD"},
    {"symbol": "HG=F", "label": "COPPER", "kind": "COMMODITY", "base": 4.19, "ccy": "USD"},
    {"symbol": "MCX:GOLDM", "label": "MCX GOLD (10g)", "kind": "COMMODITY", "base": 77180.00, "ccy": "INR"},
    {"symbol": "MCX:CRUDEOIL", "label": "MCX CRUDE OIL", "kind": "COMMODITY", "base": 6018.00, "ccy": "INR"},
]

CRYPTO_LIST: list[dict[str, Any]] = [
    {"symbol": "BTCUSDT", "label": "BITCOIN (BTC)", "kind": "CRYPTO", "base": 96420.00, "ccy": "USD"},
    {"symbol": "ETHUSDT", "label": "ETHEREUM (ETH)", "kind": "CRYPTO", "base": 3485.00, "ccy": "USD"},
    {"symbol": "SOLUSDT", "label": "SOLANA (SOL)", "kind": "CRYPTO", "base": 218.50, "ccy": "USD"},
    {"symbol": "BNBUSDT", "label": "BNB", "kind": "CRYPTO", "base": 692.00, "ccy": "USD"},
    {"symbol": "XRPUSDT", "label": "XRP", "kind": "CRYPTO", "base": 2.42, "ccy": "USD"},
    {"symbol": "DOGEUSDT", "label": "DOGECOIN (DOGE)", "kind": "CRYPTO", "base": 0.39, "ccy": "USD"},
    {"symbol": "ADAUSDT", "label": "CARDANO (ADA)", "kind": "CRYPTO", "base": 1.04, "ccy": "USD"},
    {"symbol": "AVAXUSDT", "label": "AVALANCHE (AVAX)", "kind": "CRYPTO", "base": 46.80, "ccy": "USD"},
]

FOREX_LIST: list[dict[str, Any]] = [
    {"symbol": "USDINR=X", "label": "USD / INR", "kind": "FOREX", "base": 84.88, "ccy": "INR"},
    {"symbol": "EURINR=X", "label": "EUR / INR", "kind": "FOREX", "base": 89.12, "ccy": "INR"},
    {"symbol": "GBPINR=X", "label": "GBP / INR", "kind": "FOREX", "base": 107.65, "ccy": "INR"},
    {"symbol": "EURUSD=X", "label": "EUR / USD", "kind": "FOREX", "base": 1.0502, "ccy": "USD"},
    {"symbol": "GBPUSD=X", "label": "GBP / USD", "kind": "FOREX", "base": 1.2684, "ccy": "USD"},
    {"symbol": "USDJPY=X", "label": "USD / JPY", "kind": "FOREX", "base": 153.65, "ccy": ""},
    {"symbol": "DX-Y.NYB", "label": "DXY (DOLLAR INDEX)", "kind": "FOREX", "base": 106.92, "ccy": ""},
]

VOLATILITY_LIST: list[dict[str, Any]] = [
    {"symbol": "NSE:INDIAVIX-INDEX", "label": "INDIA VIX", "kind": "VOLATILITY", "base": 15.16, "ccy": ""},
    {"symbol": "^VIX", "label": "CBOE VIX (US)", "kind": "VOLATILITY", "base": 14.28, "ccy": ""},
    {"symbol": "^VXN", "label": "NASDAQ VXN", "kind": "VOLATILITY", "base": 18.45, "ccy": ""},
    {"symbol": "^OVX", "label": "CRUDE OIL VIX (OVX)", "kind": "VOLATILITY", "base": 33.12, "ccy": ""},
    {"symbol": "^GVZ", "label": "GOLD VIX (GVZ)", "kind": "VOLATILITY", "base": 16.05, "ccy": ""},
]

ALL_CATALOG_ITEMS: list[dict[str, Any]] = (
    [
        {
            "symbol": spec.fyers_symbol,
            "label": spec.name,
            "kind": "INDIAN_INDEX",
            "base": spec.default_spot,
            "ccy": "",
        }
        for spec in INDICES.values()
    ]
    + POPULAR_STOCKS
    + GLOBAL_INDICES
    + GLOBAL_STOCKS
    + COMMODITIES_LIST
    + CRYPTO_LIST
    + FOREX_LIST
    + VOLATILITY_LIST
)

STOCK_BASE_MAP: dict[str, float] = {it["symbol"]: float(it["base"]) for it in ALL_CATALOG_ITEMS}
CATALOG_BY_SYMBOL: dict[str, dict[str, Any]] = {it["symbol"].upper(): it for it in ALL_CATALOG_ITEMS}


def infer_kind(symbol: str) -> str:
    s = symbol.upper()
    if s in CATALOG_BY_SYMBOL:
        return CATALOG_BY_SYMBOL[s]["kind"]
    if s.endswith("CE") or s.endswith("PE"):
        return "OPTION"
    if s.endswith("-INDEX"):
        return "VOLATILITY" if "VIX" in s else "INDIAN_INDEX"
    if s.endswith("USDT"):
        return "CRYPTO"
    if s.endswith("=X") or "DXY" in s:
        return "FOREX"
    if s.endswith("=F") or s.startswith("MCX:"):
        return "COMMODITY"
    if s.startswith("^"):
        return "VOLATILITY" if "VX" in s or "VIX" in s else "GLOBAL_INDEX"
    if ":" not in s:
        return "GLOBAL_STOCK"
    return "INDIAN_STOCK"


def infer_label(symbol: str) -> str:
    u = symbol.strip().upper()
    if u in CATALOG_BY_SYMBOL:
        return CATALOG_BY_SYMBOL[u]["label"]
    s = u
    if ":" in s:
        s = s.split(":", 1)[1]
    for suffix in ("-EQ", "-INDEX", "=X", "=F"):
        if s.endswith(suffix):
            s = s[: -len(suffix)]
    return s


def infer_full_name(symbol: str) -> str:
    u = symbol.strip().upper()
    if u in CATALOG_BY_SYMBOL:
        return str(CATALOG_BY_SYMBOL[u].get("full_name") or CATALOG_BY_SYMBOL[u]["label"])
    return infer_label(symbol)


def normalize_symbol(raw: str) -> str:
    s = raw.strip().upper()
    if not s:
        return ""
    if s in CATALOG_BY_SYMBOL:
        return CATALOG_BY_SYMBOL[s]["symbol"]
    if s in INDICES:
        return INDICES[s].fyers_symbol
    # Match by catalog label
    for it in ALL_CATALOG_ITEMS:
        if it["label"].upper() == s:
            return it["symbol"]
    if ":" not in s and not s.startswith("^") and not s.endswith("=X") and not s.endswith("=F") and not s.endswith("USDT"):
        if s.endswith("CE") or s.endswith("PE"):
            return f"NSE:{s}"
        if s.endswith("-INDEX"):
            return f"NSE:{s}"
        if not s.endswith("-EQ"):
            return f"NSE:{s}-EQ"
        return f"NSE:{s}"
    return s


@dataclass
class WatchlistItem:
    symbol: str
    label: str
    kind: str


@dataclass
class WatchlistSlot:
    slot: int
    name: str
    items: list[WatchlistItem] = field(default_factory=list)


DEFAULT_SLOTS: list[dict[str, Any]] = [
    {
        "slot": 1,
        "name": "Watchlist 1 · Indian Heavyweights",
        "items": [
            {"symbol": "NSE:RELIANCE-EQ", "label": "RELIANCE", "kind": "INDIAN_STOCK"},
            {"symbol": "NSE:HDFCBANK-EQ", "label": "HDFCBANK", "kind": "INDIAN_STOCK"},
            {"symbol": "NSE:ICICIBANK-EQ", "label": "ICICIBANK", "kind": "INDIAN_STOCK"},
            {"symbol": "NSE:INFY-EQ", "label": "INFY", "kind": "INDIAN_STOCK"},
            {"symbol": "NSE:TCS-EQ", "label": "TCS", "kind": "INDIAN_STOCK"},
            {"symbol": "NSE:NIFTY50-INDEX", "label": "NIFTY", "kind": "INDIAN_INDEX"},
        ],
    },
    {
        "slot": 2,
        "name": "Watchlist 2 · Global Indices & Vol",
        "items": [
            {"symbol": "^GSPC", "label": "S&P 500", "kind": "GLOBAL_INDEX"},
            {"symbol": "^NDX", "label": "NASDAQ 100", "kind": "GLOBAL_INDEX"},
            {"symbol": "^DJI", "label": "DOW JONES", "kind": "GLOBAL_INDEX"},
            {"symbol": "NSE:INDIAVIX-INDEX", "label": "INDIA VIX", "kind": "VOLATILITY"},
            {"symbol": "^VIX", "label": "CBOE VIX (US)", "kind": "VOLATILITY"},
        ],
    },
    {
        "slot": 3,
        "name": "Watchlist 3 · Global Stocks",
        "items": [
            {"symbol": "AAPL", "label": "APPLE (AAPL)", "kind": "GLOBAL_STOCK"},
            {"symbol": "NVDA", "label": "NVIDIA (NVDA)", "kind": "GLOBAL_STOCK"},
            {"symbol": "MSFT", "label": "MICROSOFT (MSFT)", "kind": "GLOBAL_STOCK"},
            {"symbol": "TSLA", "label": "TESLA (TSLA)", "kind": "GLOBAL_STOCK"},
        ],
    },
    {
        "slot": 4,
        "name": "Watchlist 4 · Commodities & Forex",
        "items": [
            {"symbol": "GC=F", "label": "GOLD (COMEX)", "kind": "COMMODITY"},
            {"symbol": "CL=F", "label": "CRUDE OIL WTI", "kind": "COMMODITY"},
            {"symbol": "USDINR=X", "label": "USD / INR", "kind": "FOREX"},
            {"symbol": "DX-Y.NYB", "label": "DXY (DOLLAR INDEX)", "kind": "FOREX"},
        ],
    },
    {
        "slot": 5,
        "name": "Watchlist 5 · Crypto & Custom",
        "items": [
            {"symbol": "BTCUSDT", "label": "BITCOIN (BTC)", "kind": "CRYPTO"},
            {"symbol": "ETHUSDT", "label": "ETHEREUM (ETH)", "kind": "CRYPTO"},
            {"symbol": "SOLUSDT", "label": "SOLANA (SOL)", "kind": "CRYPTO"},
        ],
    },
]


class WatchlistStore:
    """Manages 5 persistent watchlists."""

    def __init__(self, path: Path = WATCHLIST_PATH) -> None:
        self._path = path
        self.active_slot: int = 1
        self.slots: dict[int, WatchlistSlot] = {}
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                self.active_slot = int(raw.get("active_slot", 1))
                for s in raw.get("slots", []):
                    slot_num = int(s["slot"])
                    items = [WatchlistItem(**it) for it in s.get("items", [])]
                    self.slots[slot_num] = WatchlistSlot(
                        slot=slot_num, name=str(s["name"]), items=items
                    )
                if len(self.slots) == 5:
                    return
            except Exception:
                pass

        self.slots = {}
        for d in DEFAULT_SLOTS:
            items = [WatchlistItem(**it) for it in d["items"]]
            self.slots[d["slot"]] = WatchlistSlot(slot=d["slot"], name=d["name"], items=items)
        self._save()

    def _save(self) -> None:
        payload = {
            "active_slot": self.active_slot,
            "slots": [
                {
                    "slot": sl.slot,
                    "name": sl.name,
                    "items": [asdict(it) for it in sl.items],
                }
                for sl in [self.slots[i] for i in range(1, 6)]
            ],
        }
        self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def get_slot(self, slot: int) -> WatchlistSlot:
        if slot not in self.slots:
            raise ValueError(f"Watchlist slot must be between 1 and 5 (got {slot})")
        return self.slots[slot]

    def set_active_slot(self, slot: int) -> WatchlistSlot:
        wl = self.get_slot(slot)
        self.active_slot = slot
        self._save()
        return wl

    def rename_slot(self, slot: int, name: str) -> WatchlistSlot:
        wl = self.get_slot(slot)
        clean = name.strip()
        if clean:
            wl.name = clean[:40]
            self._save()
        return wl

    def add_item(
        self,
        slot: int,
        raw_symbol: str,
        label: str | None = None,
        kind: str | None = None,
    ) -> WatchlistSlot:
        wl = self.get_slot(slot)
        sym = normalize_symbol(raw_symbol)
        if not sym:
            raise ValueError("Symbol cannot be empty")
        if any(it.symbol == sym for it in wl.items):
            return wl
        wl.items.append(
            WatchlistItem(
                symbol=sym,
                label=(label.strip().upper() if label else infer_label(sym)),
                kind=(kind.upper() if kind else infer_kind(sym)),
            )
        )
        self._save()
        return wl

    def add_category(self, slot: int, category_key: str) -> WatchlistSlot:
        wl = self.get_slot(slot)
        cat_u = category_key.strip().upper()
        for it in ALL_CATALOG_ITEMS:
            if it["kind"] == cat_u and not any(x.symbol == it["symbol"] for x in wl.items):
                wl.items.append(
                    WatchlistItem(symbol=it["symbol"], label=it["label"], kind=it["kind"])
                )
        self._save()
        return wl

    def remove_item(self, slot: int, symbol: str) -> WatchlistSlot:
        wl = self.get_slot(slot)
        target = symbol.strip().upper()
        wl.items = [it for it in wl.items if it.symbol.upper() != target]
        self._save()
        return wl

    def reorder_items(self, slot: int, ordered_symbols: list[str]) -> WatchlistSlot:
        wl = self.get_slot(slot)
        by_sym = {it.symbol.upper(): it for it in wl.items}
        reordered: list[WatchlistItem] = []
        seen: set[str] = set()
        for raw in ordered_symbols:
            k = raw.strip().upper()
            if k in by_sym and k not in seen:
                reordered.append(by_sym[k])
                seen.add(k)
        for it in wl.items:
            if it.symbol.upper() not in seen:
                reordered.append(it)
        wl.items = reordered
        self._save()
        return wl

    def all_summary(self) -> dict[str, Any]:
        return {
            "active_slot": self.active_slot,
            "slots": [
                {
                    "slot": sl.slot,
                    "name": sl.name,
                    "count": len(sl.items),
                    "items": [asdict(it) for it in sl.items],
                }
                for sl in [self.slots[i] for i in range(1, 6)]
            ],
            "categories": CATEGORIES,
            "catalog": self.catalog(),
        }

    def catalog(self) -> list[dict[str, str]]:
        return [
            {
                "symbol": it["symbol"],
                "label": it["label"],
                "full_name": str(it.get("full_name") or it["label"]),
                "kind": it["kind"],
                "ccy": it.get("ccy", ""),
            }
            for it in ALL_CATALOG_ITEMS
        ]

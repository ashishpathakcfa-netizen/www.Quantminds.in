/* Quantminds Standalone TradingView Charting Platform + Custom Watchlist Breadth */

const qs = new URLSearchParams(window.location.search);
const hasExplicitSlot = qs.has("slot");
const hasExplicitSymbol = qs.has("symbol");
const chartMode = qs.get("mode") || "symbol";
const isEmbeddedChart = qs.get("embedded") === "1" || window.parent !== window;
const WL_COLORS = ["#2962ff", "#089981", "#f59e0b", "#7c3aed", "#e11d48", "#0284c7", "#059669", "#db2777"];

function avatarColor(name) {
  const s = String(name || "");
  let h = 0;
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return WL_COLORS[h % WL_COLORS.length];
}

const ct = {
  mode: chartMode,
  embedded: isEmbeddedChart,
  allowNegative: chartMode === "strategy",
  strategyParams:
    chartMode === "strategy"
      ? {
          index: qs.get("index") || "NIFTY",
          strategy: qs.get("strategy") || "custom_butterfly",
          side: qs.get("side") || "CE",
          strike: qs.get("strike") || "25000",
          width: qs.get("width") || "100",
          ratio: qs.get("ratio") || "1:2:1",
          third_leg_offset: qs.get("third_leg_offset") || "0",
          near_expiry: qs.get("near_expiry") || "",
          far_expiry: qs.get("far_expiry") || "",
        }
      : null,
  symbol: qs.get("symbol") || "NSE:RELIANCE-EQ",
  label: qs.get("label") || "RELIANCE",
  slot: Number(qs.get("slot") || 1),
  interval: qs.get("interval") || (chartMode === "strategy" ? "5m" : "1D"),
  chartType: "candles",
  orderFlow: false,
  orderFlowMode: "footprint",
  _ofStats: [],
  barsLimit: 240,
  viewOffset: -16, // Default right-side whitespace margin for future projections
  logScale: false,
  autoScale: true,
  yManualSpan: null, // [lo, hi] when user manually drags Y price axis
  magnet: false,
  locked: false,
  hideDrawings: false,
  tool: "crosshair",
  pendingPt: null,
  brushDraft: null,
  hover: null,
  pinnedCrosshair: null,
  leg1Label: "",
  leg1Ltp: 0,
  wlVisible: (isEmbeddedChart || chartMode === "strategy") ? false : localStorage.getItem("ql_chart_wl") !== "0",
  wlWidth: Math.max(220, Math.min(540, Number(localStorage.getItem("ql_chart_wl_width") || 295))),
  candles: [],
  replayCutIdx: null, // Index into candles when replay mode is active
  replayTimer: null,
  alerts: {},
  redoStack: [],
  source: "simulated",
  last: 0,
  change: 0,
  changePct: 0,
  catalog: [],
  wlData: null,
  drawings: {},
  indicators: {
    ema5: false,
    ema9: true,
    ema21: true,
    ema50: false,
    ema200: false,
    sma20: false,
    sma50: false,
    sma200: false,
    bb: false,
    vwap: false,
    supertrend: false,
    pivots: false,
    vol: true,
    rsi: false,
    macd: false,
    stoch: false,
    atr: false,
  },
};

try {
  const savedInd = JSON.parse(localStorage.getItem("ql_chart_inds") || "null");
  if (savedInd && typeof savedInd === "object") ct.indicators = { ...ct.indicators, ...savedInd };
  ct.drawings = JSON.parse(localStorage.getItem("ql_chart_drawings") || "{}");
  ct.alerts = JSON.parse(localStorage.getItem("ql_chart_alerts") || "{}");
} catch {
  ct.drawings = {};
  ct.alerts = {};
}

function saveInds() {
  localStorage.setItem("ql_chart_inds", JSON.stringify(ct.indicators));
  updateIndBadge();
}

function saveDrawings() {
  localStorage.setItem("ql_chart_drawings", JSON.stringify(ct.drawings));
}

function saveAlerts() {
  localStorage.setItem("ql_chart_alerts", JSON.stringify(ct.alerts));
}

function fmtNum(v, dec = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "--";
  return Number(v).toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function fmtVol(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return "0";
  const a = Math.abs(v);
  if (a >= 1e7) return `${(v / 1e7).toFixed(2)}Cr`;
  if (a >= 1e5) return `${(v / 1e5).toFixed(2)}L`;
  if (a >= 1e3) return `${(v / 1e3).toFixed(2)}K`;
  return String(Math.round(v));
}

function fmtSignedVol(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return "0";
  const sign = v > 0 ? "+" : "";
  return `${sign}${fmtVol(v)}`;
}

/* Compute deterministic Bid x Ask Order Flow footprint clusters & cumulative delta per candle */
function computeOrderFlowSeries(candles) {
  const N_LEVELS = 12;
  const out = [];
  let cumDelta = 0;

  for (let i = 0; i < candles.length; i += 1) {
    const c = candles[i];
    const rng = Math.max(0.05, c.high - c.low);
    const baseVol = Math.max(120, Math.round(Number(c.volume) || 1200));
    const bullish = c.close >= c.open;
    const bodyLo = Math.min(c.open, c.close);
    const bodyHi = Math.max(c.open, c.close);
    const levels = [];
    const rawWeights = [];
    let wSum = 0;

    for (let k = 0; k < N_LEVELS; k += 1) {
      // Top-down or bottom-up: k = 0 at high down to N_LEVELS - 1 at low
      const fracTop = 1 - k / N_LEVELS;
      const fracBot = 1 - (k + 1) / N_LEVELS;
      const pTop = c.low + rng * fracTop;
      const pBot = c.low + rng * fracBot;
      const pMid = (pTop + pBot) * 0.5;
      const inBody = pMid >= bodyLo && pMid <= bodyHi;
      const h1 = Math.abs(Math.sin((i + 1) * 19.31 + (k + 1) * 7.13));
      const h2 = Math.abs(Math.cos((i + 1) * 11.77 + (k + 1) * 13.49));
      const bell = 0.55 + Math.sin(((k + 0.5) / N_LEVELS) * Math.PI) * 0.75;
      const w = (inBody ? 1.45 : 0.65) * bell * (0.35 + h1);
      rawWeights.push({ pTop, pBot, pMid, w, h1, h2 });
      wSum += w;
    }

    let totalBuy = 0;
    let totalSell = 0;
    let maxCell = 1;
    const closeBias = Math.max(-0.34, Math.min(0.34, (c.close - c.open) / rng * 0.45));

    for (let k = 0; k < N_LEVELS; k += 1) {
      const rw = rawWeights[k];
      const lvVol = Math.max(0, Math.round((rw.w / Math.max(1e-6, wSum)) * baseVol));
      // Positional tilt: top wicks attract ask exhaustion / sell resistance, lower body bid absorption
      const posFrac = 1 - (k + 0.5) / N_LEVELS;
      let buyRatio = 0.48 + closeBias + (rw.h2 - 0.5) * 0.55 + (bullish ? 0.06 : -0.06);
      if (posFrac > 0.75 && !bullish) buyRatio -= 0.14;
      if (posFrac < 0.25 && bullish) buyRatio += 0.12;
      buyRatio = Math.max(0.05, Math.min(0.95, buyRatio));

      let ask = Math.round((lvVol * buyRatio) / 10) * 10;
      let bid = Math.max(0, Math.round((lvVol - ask) / 10) * 10);
      if (ask === 0 && bid === 0 && lvVol >= 60) {
        if (bullish) ask = 120;
        else bid = 120;
      }
      totalBuy += ask;
      totalSell += bid;
      maxCell = Math.max(maxCell, bid, ask);
      levels.push({ pTop: rw.pTop, pBot: rw.pBot, pMid: rw.pMid, bid, ask });
    }

    const delta = totalBuy - totalSell;
    cumDelta += delta;
    out.push({ levels, totalBuy, totalSell, totalVol: totalBuy + totalSell, delta, cumDelta, maxCell });
  }
  return out;
}

function mergeFootprintRows(levels, targetRows) {
  if (levels.length <= targetRows) return levels;
  const rows = [];
  const step = levels.length / targetRows;
  for (let r = 0; r < targetRows; r += 1) {
    const start = Math.floor(r * step);
    const end = Math.min(levels.length, Math.floor((r + 1) * step));
    let bid = 0;
    let ask = 0;
    for (let j = start; j < end; j += 1) {
      bid += levels[j].bid;
      ask += levels[j].ask;
    }
    rows.push({
      pTop: levels[start].pTop,
      pBot: levels[Math.max(start, end - 1)].pBot,
      bid,
      ask,
    });
  }
  return rows;
}

function drawOrderFlowFootprints(ctx, dispCandles, ofSeries, visStart, visEnd, xAtAbs, yPrice, stepX, isLight, upCol, dnCol) {
  const showText = stepX >= 58;
  const colW = Math.min(54, Math.max(10, (stepX - 16) * 0.42));
  const candleW = Math.max(4, Math.min(8, stepX * 0.08));
  const gap = Math.max(2, candleW * 0.55 + 2);
  const cellDivCol = isLight ? "rgba(255,255,255,0.72)" : "rgba(19,23,34,0.75)";
  const mutTextCol = isLight ? "#64748b" : "#94a3b8";

  for (let idx = visStart; idx < visEnd; idx += 1) {
    const c = dispCandles[idx];
    const of = ofSeries[idx];
    if (!of) continue;

    const xm = xAtAbs(idx);
    const yH = yPrice(c.high);
    const yL = yPrice(c.low);
    const yO = yPrice(c.open);
    const yC = yPrice(c.close);
    const barH = Math.max(18, yL - yH);

    // Pick visual row count so each cell is at least ~11px high and text never collides
    const maxFitRows = Math.max(3, Math.min(of.levels.length, Math.floor(barH / 12)));
    const rows = mergeFootprintRows(of.levels, maxFitRows);
    const rowH = barH / rows.length;
    const rowMax = rows.reduce((m, r) => Math.max(m, r.bid, r.ask, Math.abs(r.ask - r.bid)), 1);

    const leftX = xm - gap - colW;
    const rightX = xm + gap;

    for (let r = 0; r < rows.length; r += 1) {
      const lv = rows[r];
      const ry = yH + r * rowH;

      if (ct.orderFlowMode === "delta") {
        // Delta Profile mode: net (Ask - Bid) centered per price level
        const lvDelta = lv.ask - lv.bid;
        const frac = Math.min(1, Math.abs(lvDelta) / Math.max(1, rowMax));
        const alpha = lvDelta === 0 ? 0.06 : 0.16 + frac * 0.62;
        const spanW = colW * 2 + gap * 2;
        ctx.fillStyle = lvDelta >= 0 ? `rgba(8, 153, 129, ${alpha})` : `rgba(242, 54, 69, ${alpha})`;
        ctx.fillRect(leftX, ry, spanW, Math.max(1, rowH - 1));
        ctx.strokeStyle = cellDivCol;
        ctx.strokeRect(leftX, ry, spanW, Math.max(1, rowH - 1));

        if (showText && rowH >= 11) {
          ctx.fillStyle = alpha > 0.5 ? "#ffffff" : lvDelta >= 0 ? (isLight ? "#0f5132" : "#6ee7b7") : (isLight ? "#842029" : "#fca5a5");
          ctx.font = 'bold 9.5px "JetBrains Mono", monospace';
          ctx.textAlign = "center";
          ctx.fillText(fmtSignedVol(lvDelta), xm, ry + rowH * 0.5 + 3.2);
        }
      } else {
        // Bid x Ask Footprint mode
        const bidRatio = lv.bid / Math.max(1, rowMax);
        const askRatio = lv.ask / Math.max(1, rowMax);
        const bidImb = lv.bid > lv.ask * 2.1 && lv.bid > 0;
        const askImb = lv.ask > lv.bid * 2.1 && lv.ask > 0;

        const bidAlpha = lv.bid === 0 ? 0.05 : bidImb ? Math.min(0.84, 0.35 + bidRatio * 0.49) : 0.10 + bidRatio * 0.48;
        const askAlpha = lv.ask === 0 ? 0.05 : askImb ? Math.min(0.84, 0.35 + askRatio * 0.49) : 0.10 + askRatio * 0.48;

        ctx.fillStyle = `rgba(242, 54, 69, ${bidAlpha})`;
        ctx.fillRect(leftX, ry, colW, Math.max(1, rowH - 1));
        ctx.strokeStyle = cellDivCol;
        ctx.strokeRect(leftX, ry, colW, Math.max(1, rowH - 1));

        ctx.fillStyle = `rgba(8, 153, 129, ${askAlpha})`;
        ctx.fillRect(rightX, ry, colW, Math.max(1, rowH - 1));
        ctx.strokeRect(rightX, ry, colW, Math.max(1, rowH - 1));

        if (showText && rowH >= 11) {
          ctx.font = `${bidImb ? "bold " : ""}9.5px "JetBrains Mono", monospace`;
          ctx.textAlign = "center";
          ctx.fillStyle = bidAlpha > 0.54 ? "#ffffff" : lv.bid === 0 ? mutTextCol : isLight ? "#7f1d1d" : "#fecaca";
          ctx.fillText(fmtVol(lv.bid), leftX + colW * 0.5, ry + rowH * 0.5 + 3.2);

          ctx.font = `${askImb ? "bold " : ""}9.5px "JetBrains Mono", monospace`;
          ctx.fillStyle = askAlpha > 0.54 ? "#ffffff" : lv.ask === 0 ? mutTextCol : isLight ? "#064e3b" : "#a7f3d0";
          ctx.fillText(fmtVol(lv.ask), rightX + colW * 0.5, ry + rowH * 0.5 + 3.2);
        }
      }
    }

    // Centered OHLC candle stick between Bid and Ask columns
    const bull = c.close >= c.open;
    const col = bull ? upCol : dnCol;
    ctx.strokeStyle = col;
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.moveTo(xm, yH);
    ctx.lineTo(xm, yH + barH);
    ctx.stroke();

    const bTop = Math.min(yO, yC);
    const bH = Math.max(2, Math.abs(yO - yC));
    ctx.fillStyle = col;
    ctx.fillRect(xm - candleW * 0.5, bTop, candleW, bH);

    // Top Header (Delta | Cum Δ) & Bottom Footer (Total Sell | Total Buy)
    if (showText) {
      ctx.textAlign = "center";
      ctx.font = '9px "Inter", sans-serif';
      ctx.fillStyle = mutTextCol;
      ctx.fillText("Delta", leftX + colW * 0.5, yH - 17);
      ctx.fillText("Cum Δ", rightX + colW * 0.5, yH - 17);

      ctx.font = 'bold 9.5px "JetBrains Mono", monospace';
      ctx.fillStyle = of.delta >= 0 ? upCol : dnCol;
      ctx.fillText(fmtSignedVol(of.delta), leftX + colW * 0.5, yH - 6);
      ctx.fillStyle = of.cumDelta >= 0 ? upCol : dnCol;
      ctx.fillText(fmtSignedVol(of.cumDelta), rightX + colW * 0.5, yH - 6);

      const footY = yH + barH + 11;
      ctx.font = '9px "Inter", sans-serif';
      ctx.fillStyle = mutTextCol;
      ctx.fillText("Total Sell", leftX + colW * 0.5, footY);
      ctx.fillText("Total Buy", rightX + colW * 0.5, footY);

      ctx.font = 'bold 9.5px "JetBrains Mono", monospace';
      ctx.fillStyle = dnCol;
      ctx.fillText(fmtVol(of.totalSell), leftX + colW * 0.5, footY + 12);
      ctx.fillStyle = upCol;
      ctx.fillText(fmtVol(of.totalBuy), rightX + colW * 0.5, footY + 12);
    }
  }
}

function setWatchlistBreadth(px) {
  const clamped = Math.max(210, Math.min(560, Math.round(px)));
  ct.wlWidth = clamped;
  document.documentElement.style.setProperty("--wl-width", `${clamped}px`);
  const lbl = document.getElementById("ctWlWidthLbl");
  if (lbl) lbl.textContent = String(clamped);
  localStorage.setItem("ql_chart_wl_width", String(clamped));
  requestAnimationFrame(() => drawChart());
}

function updateIndBadge() {
  const activeCount = Object.values(ct.indicators).filter(Boolean).length;
  const b = document.getElementById("indCountBadge");
  if (b) b.textContent = activeCount;
  document.querySelectorAll('#indModal input[type="checkbox"][data-ind]').forEach((cb) => {
    cb.checked = Boolean(ct.indicators[cb.dataset.ind]);
  });
}

/* ================= TECHNICAL INDICATORS ================= */
function calcEMA(values, period) {
  const out = new Array(values.length).fill(null);
  if (values.length < period) return out;
  const k = 2 / (period + 1);
  let sum = 0;
  for (let i = 0; i < period; i += 1) sum += values[i];
  let prev = sum / period;
  out[period - 1] = prev;
  for (let i = period; i < values.length; i += 1) {
    prev = values[i] * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}

function calcSMA(values, period) {
  const out = new Array(values.length).fill(null);
  let sum = 0;
  for (let i = 0; i < values.length; i += 1) {
    sum += values[i];
    if (i >= period) sum -= values[i - period];
    if (i >= period - 1) out[i] = sum / period;
  }
  return out;
}

function calcBB(closes, period = 20, mult = 2) {
  const mid = calcSMA(closes, period);
  const up = new Array(closes.length).fill(null);
  const dn = new Array(closes.length).fill(null);
  for (let i = period - 1; i < closes.length; i += 1) {
    const m = mid[i];
    let v = 0;
    for (let j = i - period + 1; j <= i; j += 1) v += (closes[j] - m) ** 2;
    const sd = Math.sqrt(v / period);
    up[i] = m + mult * sd;
    dn[i] = m - mult * sd;
  }
  return { mid, up, dn };
}

function calcVWAP(candles) {
  const out = [];
  let cumPV = 0;
  let cumV = 0;
  for (const c of candles) {
    const tp = (c.high + c.low + c.close) / 3;
    const vol = Math.max(1, c.volume || 1);
    cumPV += tp * vol;
    cumV += vol;
    out.push(cumPV / cumV);
  }
  return out;
}

function calcATR(candles, period = 14) {
  const tr = candles.map((c, i) => {
    if (i === 0) return c.high - c.low;
    const pc = candles[i - 1].close;
    return Math.max(c.high - c.low, Math.abs(c.high - pc), Math.abs(c.low - pc));
  });
  const atr = new Array(candles.length).fill(null);
  if (candles.length < period) return atr;
  let sum = 0;
  for (let i = 0; i < period; i += 1) sum += tr[i];
  let prev = sum / period;
  atr[period - 1] = prev;
  for (let i = period; i < candles.length; i += 1) {
    prev = (prev * (period - 1) + tr[i]) / period;
    atr[i] = prev;
  }
  return atr;
}

function calcSupertrend(candles, period = 10, mult = 3) {
  const atr = calcATR(candles, period);
  const line = new Array(candles.length).fill(null);
  const dir = new Array(candles.length).fill(1);
  let fUpper = 0;
  let fLower = 0;
  let trend = 1;
  for (let i = 0; i < candles.length; i += 1) {
    if (atr[i] === null) continue;
    const hl2 = (candles[i].high + candles[i].low) / 2;
    const bUpper = hl2 + mult * atr[i];
    const bLower = hl2 - mult * atr[i];
    if (i === period - 1) {
      fUpper = bUpper;
      fLower = bLower;
    } else {
      const pc = candles[i - 1].close;
      fUpper = bUpper < fUpper || pc > fUpper ? bUpper : fUpper;
      fLower = bLower > fLower || pc < fLower ? bLower : fLower;
      if (trend === 1 && candles[i].close < fLower) trend = -1;
      else if (trend === -1 && candles[i].close > fUpper) trend = 1;
    }
    dir[i] = trend;
    line[i] = trend === 1 ? fLower : fUpper;
  }
  return { line, dir };
}

function calcRSI(closes, period = 14) {
  const out = new Array(closes.length).fill(null);
  if (closes.length <= period) return out;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i <= period; i += 1) {
    const d = closes[i] - closes[i - 1];
    if (d >= 0) gain += d;
    else loss -= d;
  }
  let avgG = gain / period;
  let avgL = loss / period;
  out[period] = avgL === 0 ? 100 : 100 - 100 / (1 + avgG / avgL);
  for (let i = period + 1; i < closes.length; i += 1) {
    const d = closes[i] - closes[i - 1];
    avgG = (avgG * (period - 1) + (d > 0 ? d : 0)) / period;
    avgL = (avgL * (period - 1) + (d < 0 ? -d : 0)) / period;
    out[i] = avgL === 0 ? 100 : 100 - 100 / (1 + avgG / avgL);
  }
  return out;
}

function calcMACD(closes) {
  const e12 = calcEMA(closes, 12);
  const e26 = calcEMA(closes, 26);
  const macd = closes.map((_, i) => (e12[i] !== null && e26[i] !== null ? e12[i] - e26[i] : null));
  const validStart = macd.findIndex((v) => v !== null);
  const sig = new Array(closes.length).fill(null);
  if (validStart >= 0) {
    const sub = calcEMA(macd.slice(validStart), 9);
    for (let i = 0; i < sub.length; i += 1) sig[validStart + i] = sub[i];
  }
  const hist = macd.map((m, i) => (m !== null && sig[i] !== null ? m - sig[i] : null));
  return { macd, sig, hist };
}

function calcStoch(candles, kLen = 14, dLen = 3) {
  const k = new Array(candles.length).fill(null);
  for (let i = kLen - 1; i < candles.length; i += 1) {
    let hi = -Infinity;
    let lo = Infinity;
    for (let j = i - kLen + 1; j <= i; j += 1) {
      if (candles[j].high > hi) hi = candles[j].high;
      if (candles[j].low < lo) lo = candles[j].low;
    }
    k[i] = hi > lo ? ((candles[i].close - lo) / (hi - lo)) * 100 : 50;
  }
  const validStart = k.findIndex((v) => v !== null);
  const d = new Array(candles.length).fill(null);
  if (validStart >= 0) {
    const sub = calcSMA(k.slice(validStart), dLen);
    for (let i = 0; i < sub.length; i += 1) d[validStart + i] = sub[i];
  }
  return { k, d };
}

function toHeikinAshi(candles) {
  const out = [];
  for (let i = 0; i < candles.length; i += 1) {
    const c = candles[i];
    const haClose = (c.open + c.high + c.low + c.close) / 4;
    const haOpen = i === 0 ? (c.open + c.close) / 2 : (out[i - 1].open + out[i - 1].close) / 2;
    out.push({
      ...c,
      open: haOpen,
      close: haClose,
      high: Math.max(c.high, haOpen, haClose),
      low: Math.min(c.low, haOpen, haClose),
    });
  }
  return out;
}

/* ================= DATA LOADING & LIVE REFRESH ================= */
async function loadChartData(preserveOffset = false) {
  let url = `/api/chart/ohlcv?symbol=${encodeURIComponent(ct.symbol)}&interval=${encodeURIComponent(ct.interval)}`;
  if (ct.mode === "strategy" && ct.strategyParams) {
    const sqs = new URLSearchParams({
      ...ct.strategyParams,
      interval: ct.interval,
      label: ct.label || "",
    });
    if (!ct.strategyParams.near_expiry) sqs.delete("near_expiry");
    if (!ct.strategyParams.far_expiry) sqs.delete("far_expiry");
    url = `/api/chart/strategy-ohlcv?${sqs.toString()}`;
  }
  const res = await fetch(url);
  if (!res.ok) return;
  const data = await res.json();
  ct.candles = data.candles || [];
  ct.source = data.source || "simulated";
  ct.allowNegative = Boolean(data.allow_negative || ct.mode === "strategy");
  ct.leg1Label = data.leg1_label || (Array.isArray(data.legs) && data.legs[0] ? `${data.legs[0].strike} ${data.legs[0].option_type}` : "");
  ct.leg1Ltp = Number(data.first_leg_ltp || 0);
  ct.strategyLegs = Array.isArray(data.legs) ? data.legs : [];
  ct.last = Number(data.last || 0);
  ct.change = Number(data.change || 0);
  ct.changePct = Number(data.change_pct || 0);
  if (data.symbol && ct.mode === "strategy") ct.symbol = data.symbol;
  if (!ct.label || ct.label === ct.symbol) ct.label = data.label || ct.symbol;
  if (!preserveOffset) {
    ct.viewOffset = -14;
    ct.yManualSpan = null;
  }

  const titleDec = Math.abs(ct.last) > 0 && Math.abs(ct.last) < 10 ? 4 : 2;
  document.title = `${ct.label} (${fmtNum(ct.last, titleDec)}) — Quantminds Charts`;
  document.getElementById("ctActiveLabel").textContent = ct.label;
  if (ct.mode === "strategy" && ct.strategyParams) {
    const sp = ct.strategyParams;
    const legStr = Array.isArray(data.legs) && data.legs.length
      ? data.legs.map((l) => `${l.action} ${l.qty}x ${l.strike}${l.option_type}`).join(" | ")
      : `${sp.index} · ${sp.strike} · W${sp.width}`;
    document.getElementById("ctActiveSym").textContent = legStr;
  } else {
    document.getElementById("ctActiveSym").textContent = ct.symbol;
  }
  document.getElementById("ctLegendTitle").textContent = `${ct.label} · ${ct.interval} · Quantminds`;
  updateSpreadAndStats();
  drawChart();
}

function updateSpreadAndStats() {
  const absLast = Math.abs(ct.last);
  const dec = !ct.allowNegative && absLast > 0 && absLast < 10 ? 4 : 2;
  const isPos = ct.change >= 0;
  const sign = isPos ? "+" : "";
  const dEl = document.getElementById("ctLegDelta");
  const srcEl = document.getElementById("ctFeedBadge");
  if (dEl) {
    dEl.textContent = `${sign}${fmtNum(ct.change, dec)} (${sign}${fmtNum(ct.changePct, 2)}%)`;
    dEl.className = `ct-delta mono ${isPos ? "pos" : "neg"}`;
  }
  if (srcEl) srcEl.textContent = ct.source === "fyers" ? "FYERS LIVE" : ct.source.toUpperCase();

  // Compute crisp Bid / Ask spread pill matching TradingView top-left box
  const spread = ct.mode === "strategy"
    ? 0.1
    : (absLast < 10 ? 0.002 : absLast < 500 ? 0.2 : absLast < 3000 ? 0.5 : 1.0);
  const bid = ct.allowNegative ? ct.last - spread / 2 : Math.max(0, ct.last - spread / 2);
  const ask = ct.last + spread / 2;
  const bidEl = document.getElementById("ctBidPx");
  const askEl = document.getElementById("ctAskPx");
  const sprEl = document.getElementById("ctSpreadVal");
  if (bidEl) bidEl.textContent = fmtNum(bid, dec);
  if (askEl) askEl.textContent = fmtNum(ask, dec);
  if (sprEl) sprEl.textContent = fmtNum(spread, ct.mode === "strategy" ? 1 : (absLast < 10 ? 3 : 1));
}

async function loadWatchlistSidebar() {
  const url = ct._slotSynced || hasExplicitSlot ? `/api/watchlists?slot=${ct.slot}` : "/api/watchlists";
  const res = await fetch(url);
  if (!res.ok) return;
  const wl = await res.json();
  ct._slotSynced = true;
  ct.slot = Number(wl.active_slot || ct.slot || 1);
  ct.wlData = wl;
  ct.catalog = wl.catalog || [];
  renderWatchlistSidebar(wl);

  const match = (wl.items || []).find((x) => x.symbol.toUpperCase() === ct.symbol.toUpperCase());
  if (match && match.ltp > 0 && ct.candles.length && ct.replayCutIdx === null) {
    ct.last = match.ltp;
    ct.change = match.change;
    ct.changePct = match.change_pct;
    const lc = ct.candles[ct.candles.length - 1];
    lc.close = match.ltp;
    lc.high = Math.max(lc.high, match.ltp);
    lc.low = Math.min(lc.low, match.ltp);
    updateSpreadAndStats();
    drawChart();
  }
}

async function ensureSymbolInWatchlist(symbol, label = null) {
  const sym = String(symbol || "").trim();
  if (!sym) return;
  const already = (ct.wlData?.items || []).some(
    (it) => String(it.symbol || "").toUpperCase() === sym.toUpperCase()
  );
  if (already) return;
  const res = await fetch(`/api/watchlists/${ct.slot}/items`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol: sym, label: label || null }),
  });
  if (res.ok) {
    const wl = await res.json();
    ct.wlData = wl;
    ct.catalog = wl.catalog || ct.catalog || [];
    renderWatchlistSidebar(wl);
  }
}

function renderWatchlistSidebar(wl) {
  const slotSel = document.getElementById("ctWlSlotSelect");
  if (slotSel) {
    if (Array.isArray(wl.slots) && wl.slots.length) {
      slotSel.innerHTML = wl.slots
        .map((s) => `<option value="${s.slot}">${s.name || `Watchlist ${s.slot}`}</option>`)
        .join("");
    }
    slotSel.value = String(wl.active_slot || ct.slot);
  }
  const listEl = document.getElementById("ctWlList");
  const items = wl.items || [];
  listEl.innerHTML = items
    .map((it) => {
      const cls = it.change >= 0 ? "pos-txt" : "neg-txt";
      const sign = it.change >= 0 ? "+" : "";
      const dec = it.ltp > 0 && it.ltp < 10 ? 4 : 2;
      const act = it.symbol.toUpperCase() === ct.symbol.toUpperCase() ? "active" : "";
      const bg = avatarColor(it.label || it.symbol);
      const init = String(it.label || "ST").replace(/[^A-Z0-9]/gi, "").slice(0, 2).toUpperCase();
      return `
        <div class="ct-wl-row ${act}" draggable="true" data-symbol="${it.symbol}" data-label="${it.label}" title="Click to load chart · Drag up/down to reorder">
          <div class="ct-wl-row-sym"><span class="ct-wl-avatar" style="background:${bg}">${init}</span><span class="ct-wl-symtxt">${it.label}</span></div>
          <div class="mono">${fmtNum(it.ltp, dec)}</div>
          <div class="${cls} mono">${sign}${fmtNum(it.change, dec)}</div>
          <div class="${cls} mono">${sign}${fmtNum(it.change_pct, 2)}%</div>
          <button class="ct-wl-del" data-symbol="${it.symbol}" type="button" title="Delete ${it.label} from Watchlist">🗑</button>
        </div>
      `;
    })
    .join("");
}

function barCountdownText() {
  const secMap = { "1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1D": 86400, "1W": 604800, "1M": 2592000 };
  const period = secMap[ct.interval] || 86400;
  const nowSec = Math.floor(Date.now() / 1000);
  const rem = period - (nowSec % period);
  const h = Math.floor(rem / 3600);
  const m = Math.floor((rem % 3600) / 60);
  const s = rem % 60;
  if (h > 0) return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

/* ================= MAIN CHART RENDERER ================= */
function drawChart() {
  const canvas = document.getElementById("ctCanvas");
  const stage = document.getElementById("ctCanvasStage");
  if (!canvas || !stage) return;

  const rect = stage.getBoundingClientRect();
  if (rect.width < 20 || rect.height < 20) return;

  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(rect.width * dpr);
  canvas.height = Math.floor(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const W = rect.width;
  const H = rect.height;
  const isLight = document.documentElement.dataset.theme === "light";
  const gridCol = isLight ? "rgba(19,23,34,0.06)" : "rgba(255,255,255,0.055)";
  const textCol = isLight ? "#787b86" : "#868993";
  const borderCol = isLight ? "#e0e3eb" : "#2a2e39";
  const upCol = "#089981";
  const dnCol = "#f23645";

  ctx.clearRect(0, 0, W, H);

  const sourceSeries = ct.replayCutIdx !== null ? ct.candles.slice(0, ct.replayCutIdx + 1) : ct.candles;
  if (!sourceSeries.length) return;

  const dispCandles = ct.chartType === "heikin_ashi" ? toHeikinAshi(sourceSeries) : sourceSeries;
  const total = dispCandles.length;
  const ofSeries = ct.orderFlow ? computeOrderFlowSeries(dispCandles) : null;
  ct._ofStats = ofSeries || [];
  const visCount = Math.max(ct.orderFlow ? 5 : 10, ct.barsLimit);
  // Allow panning into future right whitespace (-40..total-5)
  ct.viewOffset = Math.max(-55, Math.min(Math.max(0, total - 5), ct.viewOffset));
  const rawStart = total - visCount - ct.viewOffset;
  const rawEnd = rawStart + visCount; // May exceed total -> empty right future whitespace

  const padL = 8;
  const padR = 74;
  const padT = 16;
  const padB = 26;
  const plotW = Math.max(40, W - padL - padR);

  const subPanes = [];
  if (ct.indicators.vol) subPanes.push("vol");
  if (ct.indicators.rsi) subPanes.push("rsi");
  if (ct.indicators.macd) subPanes.push("macd");
  if (ct.indicators.stoch) subPanes.push("stoch");
  if (ct.indicators.atr) subPanes.push("atr");

  const availH = Math.max(180, H - padT - padB);
  const subH = subPanes.length ? Math.min(92, Math.floor((availH * 0.40) / subPanes.length)) : 0;
  const priceH = availH - subH * subPanes.length;

  // Compute indicators on full sourceSeries
  const closes = sourceSeries.map((c) => c.close);
  const ema5 = ct.indicators.ema5 ? calcEMA(closes, 5) : null;
  const ema9 = ct.indicators.ema9 ? calcEMA(closes, 9) : null;
  const ema21 = ct.indicators.ema21 ? calcEMA(closes, 21) : null;
  const ema50 = ct.indicators.ema50 ? calcEMA(closes, 50) : null;
  const ema200 = ct.indicators.ema200 ? calcEMA(closes, 200) : null;
  const sma20 = ct.indicators.sma20 ? calcSMA(closes, 20) : null;
  const sma50 = ct.indicators.sma50 ? calcSMA(closes, 50) : null;
  const sma200 = ct.indicators.sma200 ? calcSMA(closes, 200) : null;
  const bb = ct.indicators.bb ? calcBB(closes, 20, 2) : null;
  const vwap = ct.indicators.vwap ? calcVWAP(sourceSeries) : null;
  const supertrend = ct.indicators.supertrend ? calcSupertrend(sourceSeries, 10, 3) : null;
  const rsiArr = ct.indicators.rsi ? calcRSI(closes, 14) : null;
  const macdObj = ct.indicators.macd ? calcMACD(closes) : null;
  const stochObj = ct.indicators.stoch ? calcStoch(sourceSeries, 14, 3) : null;
  const atrArr = ct.indicators.atr ? calcATR(sourceSeries, 14) : null;

  const visStart = Math.max(0, rawStart);
  const visEnd = Math.min(total, rawEnd);

  let hiP = -Infinity;
  let loP = Infinity;
  if (!ct.autoScale && ct.yManualSpan) {
    [loP, hiP] = ct.yManualSpan;
  } else {
    for (let idx = visStart; idx < visEnd; idx += 1) {
      const c = dispCandles[idx];
      if (c.high > hiP) hiP = c.high;
      if (c.low < loP) loP = c.low;
      if (bb && bb.up[idx] !== null) {
        hiP = Math.max(hiP, bb.up[idx]);
        loP = Math.min(loP, bb.dn[idx]);
      }
      if (supertrend && supertrend.line[idx] !== null) {
        hiP = Math.max(hiP, supertrend.line[idx]);
        loP = Math.min(loP, supertrend.line[idx]);
      }
    }
    if (!Number.isFinite(hiP) || !Number.isFinite(loP)) {
      hiP = ct.last * 1.02 || 100;
      loP = ct.last * 0.98 || 90;
    }
    const padFrac = ct.orderFlow ? 0.24 : 0.12;
    const scaleMag = Math.max(Math.abs(hiP), Math.abs(loP), 1);
    const padRange = Math.max((hiP - loP) * padFrac, scaleMag * 0.002);
    hiP += padRange;
    loP = ct.allowNegative ? (loP - padRange) : Math.max(0.0001, loP - padRange);
  }

  const useLog = ct.logScale && loP > 0 && hiP > 0;
  const mapP = (p) => {
    if (useLog) {
      return (Math.log(Math.max(0.0001, p)) - Math.log(loP)) / Math.max(1e-9, Math.log(hiP) - Math.log(loP));
    }
    return (p - loP) / Math.max(1e-9, hiP - loP);
  };
  const invMapP = (frac) => {
    if (useLog) {
      return Math.exp(Math.log(loP) + frac * (Math.log(hiP) - Math.log(loP)));
    }
    return loP + frac * (hiP - loP);
  };

  const yPrice = (p) => padT + priceH - mapP(p) * priceH;
  const yToPrice = (y) => invMapP((padT + priceH - y) / priceH);
  const stepX = plotW / visCount;
  const xAtAbs = (absIdx) => padL + (absIdx - rawStart + 0.5) * stepX;

  ct._geo = { rawStart, rawEnd, padL, padR, padT, plotW, priceH, H, W, stepX, loP, hiP, xAtAbs, yPrice, yToPrice, total, sourceSeries };

  // Price Grid Lines + Right Y-Axis
  ctx.strokeStyle = gridCol;
  ctx.fillStyle = textCol;
  ctx.font = '10.5px "JetBrains Mono", monospace';
  ctx.textAlign = "left";
  const dec = !ct.allowNegative && Math.max(Math.abs(hiP), Math.abs(loP)) < 10 ? 4 : 2;

  for (let g = 0; g <= 7; g += 1) {
    const frac = g / 7;
    const y = padT + priceH - frac * priceH;
    const pVal = invMapP(frac);
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.fillText(fmtNum(pVal, dec), W - padR + 6, y + 3.5);
  }

  if (loP < 0 && hiP > 0) {
    const zeroY = yPrice(0);
    ctx.save();
    ctx.strokeStyle = isLight ? "rgba(100, 116, 139, 0.5)" : "rgba(148, 163, 184, 0.45)";
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(padL, zeroY);
    ctx.lineTo(W - padR, zeroY);
    ctx.stroke();
    ctx.restore();
  }

  // Time Axis grid lines & bottom labels
  const xTickStep = Math.max(1, Math.floor(visCount / 9));
  ctx.textAlign = "center";
  for (let abs = Math.max(0, rawStart); abs < Math.min(total, rawEnd); abs += xTickStep) {
    const x = xAtAbs(abs);
    ctx.beginPath();
    ctx.moveTo(x, padT);
    ctx.lineTo(x, H - padB);
    ctx.stroke();
    ctx.fillText(dispCandles[abs].time, x, H - 8);
  }

  // Axis separator borders
  ctx.strokeStyle = borderCol;
  ctx.beginPath();
  ctx.moveTo(W - padR, 0);
  ctx.lineTo(W - padR, H - padB);
  ctx.moveTo(0, H - padB);
  ctx.lineTo(W, H - padB);
  ctx.stroke();

  // Subtle TradingView Watermark in bottom-left
  ctx.save();
  ctx.fillStyle = isLight ? "rgba(19, 23, 34, 0.16)" : "rgba(255, 255, 255, 0.14)";
  ctx.font = 'bold 12px "Inter", sans-serif';
  ctx.textAlign = "left";
  ctx.fillText("Quantminds Charting", padL + 12, padT + priceH - 12);
  ctx.restore();

  // Clip main price region
  ctx.save();
  ctx.beginPath();
  ctx.rect(padL, padT, plotW, priceH);
  ctx.clip();

  // Pivot Points
  if (ct.indicators.pivots && sourceSeries.length >= 2) {
    const ref = sourceSeries[Math.max(0, sourceSeries.length - 2)];
    const pp = (ref.high + ref.low + ref.close) / 3;
    const levels = [
      { lbl: "R2", v: pp + (ref.high - ref.low), col: "#ef4444" },
      { lbl: "R1", v: 2 * pp - ref.low, col: "#f87171" },
      { lbl: "PP", v: pp, col: "#64748b" },
      { lbl: "S1", v: 2 * pp - ref.high, col: "#16a34a" },
      { lbl: "S2", v: pp - (ref.high - ref.low), col: "#15803d" },
    ];
    ctx.setLineDash([3, 3]);
    ctx.font = '9.5px "JetBrains Mono", monospace';
    ctx.textAlign = "left";
    for (const lv of levels) {
      const y = yPrice(lv.v);
      ctx.strokeStyle = lv.col;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.fillStyle = lv.col;
      ctx.fillText(`${lv.lbl} ${fmtNum(lv.v, dec)}`, padL + 8, y - 3);
    }
    ctx.setLineDash([]);
  }

  // Price Alerts Lines
  const symAlerts = ct.alerts[ct.symbol] || [];
  for (const ap of symAlerts) {
    const ya = yPrice(ap);
    ctx.save();
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 1.4;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(padL, ya);
    ctx.lineTo(padL + plotW, ya);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "#f59e0b";
    ctx.font = 'bold 10px "JetBrains Mono", monospace';
    ctx.textAlign = "left";
    ctx.fillText(`🔔 Alert ${fmtNum(ap, dec)}`, padL + 8, ya - 4);
    ctx.restore();
  }

  // Bollinger Bands
  if (bb) {
    ctx.fillStyle = "rgba(41, 98, 255, 0.06)";
    ctx.beginPath();
    let started = false;
    for (let i = visStart; i < visEnd; i += 1) {
      if (bb.up[i] === null) continue;
      if (!started) {
        ctx.moveTo(xAtAbs(i), yPrice(bb.up[i]));
        started = true;
      } else ctx.lineTo(xAtAbs(i), yPrice(bb.up[i]));
    }
    for (let i = visEnd - 1; i >= visStart; i -= 1) {
      if (bb.dn[i] !== null) ctx.lineTo(xAtAbs(i), yPrice(bb.dn[i]));
    }
    ctx.closePath();
    ctx.fill();
    drawLineAbs(ctx, bb.up, visStart, visEnd, xAtAbs, yPrice, "#60a5fa", 1.1);
    drawLineAbs(ctx, bb.mid, visStart, visEnd, xAtAbs, yPrice, "#93c5fd", 1, [3, 3]);
    drawLineAbs(ctx, bb.dn, visStart, visEnd, xAtAbs, yPrice, "#60a5fa", 1.1);
  }

  // Candles / Order Flow Footprint / Bars / Line / Area (bucket-downsample at extreme zoom for 60fps MAX view)
  const drawStride = Math.max(1, Math.floor((visEnd - visStart) / Math.max(450, Math.floor(plotW * 1.35))));
  const cw = Math.max(0.8, Math.min(13, stepX * drawStride * 0.72));
  if (ct.orderFlow && ofSeries) {
    drawOrderFlowFootprints(ctx, dispCandles, ofSeries, visStart, visEnd, xAtAbs, yPrice, stepX, isLight, upCol, dnCol);
  } else if (ct.chartType === "line" || ct.chartType === "area") {
    ctx.beginPath();
    let st = false;
    for (let i = visStart; i < visEnd; i += drawStride) {
      const c = dispCandles[i];
      if (!st) { ctx.moveTo(xAtAbs(i), yPrice(c.close)); st = true; }
      else ctx.lineTo(xAtAbs(i), yPrice(c.close));
    }
    if (drawStride > 1 && visEnd > visStart) {
      ctx.lineTo(xAtAbs(visEnd - 1), yPrice(dispCandles[visEnd - 1].close));
    }
    ctx.strokeStyle = "#2962ff";
    ctx.lineWidth = 2;
    ctx.stroke();
    if (ct.chartType === "area" && visEnd > visStart) {
      ctx.lineTo(xAtAbs(visEnd - 1), padT + priceH);
      ctx.lineTo(xAtAbs(visStart), padT + priceH);
      ctx.closePath();
      const grad = ctx.createLinearGradient(0, padT, 0, padT + priceH);
      grad.addColorStop(0, "rgba(41, 98, 255, 0.28)");
      grad.addColorStop(1, "rgba(41, 98, 255, 0.0)");
      ctx.fillStyle = grad;
      ctx.fill();
    }
  } else if (ct.chartType === "bars") {
    ctx.lineWidth = 1.4;
    for (let i = visStart; i < visEnd; i += drawStride) {
      const end = Math.min(visEnd, i + drawStride);
      let hi = -Infinity, lo = Infinity;
      for (let k = i; k < end; k += 1) {
        if (dispCandles[k].high > hi) hi = dispCandles[k].high;
        if (dispCandles[k].low < lo) lo = dispCandles[k].low;
      }
      const op = dispCandles[i].open;
      const cl = dispCandles[end - 1].close;
      const x = xAtAbs((i + end - 1) * 0.5);
      const col = cl >= op ? upCol : dnCol;
      ctx.strokeStyle = col;
      ctx.beginPath();
      ctx.moveTo(x, yPrice(hi));
      ctx.lineTo(x, yPrice(lo));
      ctx.moveTo(x - cw / 2, yPrice(op));
      ctx.lineTo(x, yPrice(op));
      ctx.moveTo(x, yPrice(cl));
      ctx.lineTo(x + cw / 2, yPrice(cl));
      ctx.stroke();
    }
  } else {
    for (let i = visStart; i < visEnd; i += drawStride) {
      const end = Math.min(visEnd, i + drawStride);
      let hi = -Infinity, lo = Infinity;
      for (let k = i; k < end; k += 1) {
        if (dispCandles[k].high > hi) hi = dispCandles[k].high;
        if (dispCandles[k].low < lo) lo = dispCandles[k].low;
      }
      const op = dispCandles[i].open;
      const cl = dispCandles[end - 1].close;
      const x = xAtAbs((i + end - 1) * 0.5);
      const isUp = cl >= op;
      const col = isUp ? upCol : dnCol;
      const yO = yPrice(op);
      const yC = yPrice(cl);
      ctx.strokeStyle = col;
      ctx.lineWidth = 1.15;
      ctx.beginPath();
      ctx.moveTo(x, yPrice(hi));
      ctx.lineTo(x, yPrice(lo));
      ctx.stroke();
      const top = Math.min(yO, yC);
      const bh = Math.max(1.5, Math.abs(yC - yO));
      if (ct.chartType === "hollow" && isUp) {
        ctx.strokeRect(x - cw / 2, top, cw, bh);
      } else {
        ctx.fillStyle = col;
        ctx.fillRect(x - cw / 2, top, cw, bh);
      }
    }
  }

  // Overlays
  if (ema5) drawLineAbs(ctx, ema5, visStart, visEnd, xAtAbs, yPrice, "#2962ff", 1.35);
  if (ema9) drawLineAbs(ctx, ema9, visStart, visEnd, xAtAbs, yPrice, "#0ea5e9", 1.35);
  if (ema21) drawLineAbs(ctx, ema21, visStart, visEnd, xAtAbs, yPrice, "#f59e0b", 1.35);
  if (ema50) drawLineAbs(ctx, ema50, visStart, visEnd, xAtAbs, yPrice, "#a855f7", 1.35);
  if (ema200) drawLineAbs(ctx, ema200, visStart, visEnd, xAtAbs, yPrice, "#ec4899", 1.5);
  if (sma20) drawLineAbs(ctx, sma20, visStart, visEnd, xAtAbs, yPrice, "#14b8a6", 1.3);
  if (sma50) drawLineAbs(ctx, sma50, visStart, visEnd, xAtAbs, yPrice, "#eab308", 1.3);
  if (sma200) drawLineAbs(ctx, sma200, visStart, visEnd, xAtAbs, yPrice, "#ef4444", 1.45);
  if (vwap) drawLineAbs(ctx, vwap, visStart, visEnd, xAtAbs, yPrice, "#fb923c", 1.4, [4, 2]);

  if (supertrend) {
    for (let i = Math.max(1, visStart); i < visEnd; i += 1) {
      const v0 = supertrend.line[i - 1];
      const v1 = supertrend.line[i];
      if (v0 === null || v1 === null) continue;
      ctx.strokeStyle = supertrend.dir[i] === 1 ? "#16a34a" : "#ef4444";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(xAtAbs(i - 1), yPrice(v0));
      ctx.lineTo(xAtAbs(i), yPrice(v1));
      ctx.stroke();
    }
  }

  if (!ct.hideDrawings) {
    renderDrawings(ctx, xAtAbs, yPrice, padL, plotW, padT, priceH, dec, rawEnd);
  }
  ctx.restore();

  // Last Price Dashed Line + Axis Pill with Countdown Timer
  const lastC = dispCandles[total - 1];
  const yLast = Math.max(padT + 12, Math.min(padT + priceH - 12, yPrice(lastC.close)));
  const lastCol = lastC.close >= lastC.open ? upCol : dnCol;
  ctx.save();
  ctx.strokeStyle = lastCol;
  ctx.setLineDash([3, 3]);
  ctx.beginPath();
  ctx.moveTo(padL, yLast);
  ctx.lineTo(W - padR, yLast);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = lastCol;
  ctx.fillRect(W - padR, yLast - 13, padR - 2, 26);
  ctx.fillStyle = "#ffffff";
  ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
  ctx.textAlign = "left";
  ctx.fillText(fmtNum(lastC.close, dec), W - padR + 5, yLast - 1);
  ctx.font = '9px "JetBrains Mono", monospace';
  ctx.fillStyle = "rgba(255,255,255,0.88)";
  ctx.fillText(barCountdownText(), W - padR + 5, yLast + 10);
  ctx.restore();

  // Lower Oscillator Sub-Panes
  subPanes.forEach((paneName, idx) => {
    const pTop = padT + priceH + idx * subH;
    ctx.strokeStyle = borderCol;
    ctx.beginPath();
    ctx.moveTo(padL, pTop);
    ctx.lineTo(W, pTop);
    ctx.stroke();

    if (paneName === "vol") {
      let maxV = 1;
      for (let i = visStart; i < visEnd; i += 1) if (dispCandles[i].volume > maxV) maxV = dispCandles[i].volume;
      for (let i = visStart; i < visEnd; i += drawStride) {
        const end = Math.min(visEnd, i + drawStride);
        let bVol = 0;
        for (let k = i; k < end; k += 1) if (dispCandles[k].volume > bVol) bVol = dispCandles[k].volume;
        const vh = (bVol / maxV) * (subH - 18);
        ctx.fillStyle = dispCandles[end - 1].close >= dispCandles[i].open ? "rgba(8,153,129,0.42)" : "rgba(242,54,69,0.42)";
        ctx.fillRect(xAtAbs((i + end - 1) * 0.5) - cw / 2, pTop + subH - 2 - vh, cw, vh);
      }
      drawPaneLabel(ctx, padL + 8, pTop + 12, "Volume", textCol);
    } else if (paneName === "rsi" && rsiArr) {
      drawOscBounds(ctx, pTop, subH, padL, W - padR, 0, 100, [70, 30], borderCol, textCol);
      drawLineAbs(ctx, rsiArr, visStart, visEnd, xAtAbs, (v) => pTop + subH - 6 - ((v / 100) * (subH - 16)), "#7c3aed", 1.5);
      const lastRsi = rsiArr[total - 1];
      drawPaneLabel(ctx, padL + 8, pTop + 12, `RSI(14) ${lastRsi !== null ? lastRsi.toFixed(1) : "--"}`, "#7c3aed");
    } else if (paneName === "macd" && macdObj) {
      let mMax = 0.01;
      for (let i = visStart; i < visEnd; i += 1) {
        mMax = Math.max(mMax, Math.abs(macdObj.macd[i] || 0), Math.abs(macdObj.sig[i] || 0), Math.abs(macdObj.hist[i] || 0));
      }
      const midY = pTop + subH / 2;
      const yM = (v) => midY - (v / mMax) * (subH * 0.38);
      for (let i = visStart; i < visEnd; i += 1) {
        const h = macdObj.hist[i];
        if (h === null) continue;
        ctx.fillStyle = h >= 0 ? "rgba(8,153,129,0.6)" : "rgba(242,54,69,0.6)";
        const yh = yM(h);
        ctx.fillRect(xAtAbs(i) - cw / 2, Math.min(midY, yh), cw, Math.max(1, Math.abs(yh - midY)));
      }
      drawLineAbs(ctx, macdObj.macd, visStart, visEnd, xAtAbs, yM, "#2962ff", 1.3);
      drawLineAbs(ctx, macdObj.sig, visStart, visEnd, xAtAbs, yM, "#f97316", 1.3);
      drawPaneLabel(ctx, padL + 8, pTop + 12, "MACD(12,26,9)", "#2962ff");
    } else if (paneName === "stoch" && stochObj) {
      drawOscBounds(ctx, pTop, subH, padL, W - padR, 0, 100, [80, 20], borderCol, textCol);
      const yS = (v) => pTop + subH - 6 - ((v / 100) * (subH - 16));
      drawLineAbs(ctx, stochObj.k, visStart, visEnd, xAtAbs, yS, "#2962ff", 1.35);
      drawLineAbs(ctx, stochObj.d, visStart, visEnd, xAtAbs, yS, "#f59e0b", 1.35);
      drawPaneLabel(ctx, padL + 8, pTop + 12, "Stoch(14,3)", "#2962ff");
    } else if (paneName === "atr" && atrArr) {
      let aMax = 0.001;
      for (let i = visStart; i < visEnd; i += 1) if (atrArr[i] !== null) aMax = Math.max(aMax, atrArr[i]);
      drawLineAbs(ctx, atrArr, visStart, visEnd, xAtAbs, (v) => pTop + subH - 6 - ((v / aMax) * (subH - 20)), "#ea580c", 1.5);
      const la = atrArr[total - 1];
      drawPaneLabel(ctx, padL + 8, pTop + 12, `ATR(14) ${la !== null ? fmtNum(la, dec) : "--"}`, "#ea580c");
    }
  });

  // Update OHLC & Indicator Chips
  const refCandIdx = ct.hover && ct.hover.absIdx >= 0 && ct.hover.absIdx < total
    ? ct.hover.absIdx
    : (ct.pinnedCrosshair && ct.pinnedCrosshair.absIdx >= 0 && ct.pinnedCrosshair.absIdx < total
        ? ct.pinnedCrosshair.absIdx
        : total - 1);
  const refAbs = refCandIdx;
  const hc = dispCandles[refAbs];
  const ohlcEl = document.getElementById("ctOhlcLine");
  if (ohlcEl && hc) {
    let txt = `O${fmtNum(hc.open, dec)} H${fmtNum(hc.high, dec)} L${fmtNum(hc.low, dec)} C${fmtNum(hc.close, dec)}`;
    if (ct.mode === "strategy") {
      const l1 = Number.isFinite(Number(hc.leg1)) ? Number(hc.leg1) : Number(ct.leg1Ltp || 0);
      const pct = Math.abs(l1) >= 0.01 ? `${((Number(hc.close) / l1) * 100).toFixed(2)}%` : "--";
      const rat = Math.abs(Number(hc.close)) >= 0.01 ? `${(l1 / Number(hc.close)).toFixed(2)}x` : "--";
      txt += `   1stLeg:${fmtNum(l1, 2)} (${pct} | ${rat})`;
    }
    if (ct.orderFlow && ct._ofStats?.[refAbs]) {
      const st = ct._ofStats[refAbs];
      txt += `   V ${fmtVol(st.totalVol)}   Δ ${fmtSignedVol(st.delta)}   CΔ ${fmtSignedVol(st.cumDelta)}`;
    }
    ohlcEl.textContent = txt;
    ohlcEl.style.color = hc.close >= hc.open ? upCol : dnCol;
  }

  const chipBox = document.getElementById("ctIndLegend");
  if (chipBox) {
    const chips = [];
    if (ema5 && ema5[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#2962ff">EMA 5 close ${fmtNum(ema5[refAbs], dec)}</span>`);
    if (ema9 && ema9[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#0ea5e9">EMA 9 ${fmtNum(ema9[refAbs], dec)}</span>`);
    if (ema21 && ema21[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#f59e0b">EMA 21 ${fmtNum(ema21[refAbs], dec)}</span>`);
    if (ema50 && ema50[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#a855f7">EMA 50 ${fmtNum(ema50[refAbs], dec)}</span>`);
    if (ema200 && ema200[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#ec4899">EMA 200 ${fmtNum(ema200[refAbs], dec)}</span>`);
    if (sma20 && sma20[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#14b8a6">SMA 20 ${fmtNum(sma20[refAbs], dec)}</span>`);
    if (vwap && vwap[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:#fb923c">VWAP ${fmtNum(vwap[refAbs], dec)}</span>`);
    if (supertrend && supertrend.line[refAbs] !== null) chips.push(`<span class="ct-ind-chip" style="color:${supertrend.dir[refAbs] === 1 ? "#16a34a" : "#ef4444"}">ST ${fmtNum(supertrend.line[refAbs], dec)}</span>`);
    chipBox.innerHTML = chips.join("");
  }

  const drawCrosshairAndReadout = (ch, isPinned) => {
    const { x, y, absIdx } = ch;
    if (x < padL || x > W - padR || y < padT || y > H - padB) return;
    ctx.save();
    ctx.strokeStyle = isPinned
      ? "#2563eb"
      : (isLight ? "rgba(19,23,34,0.35)" : "rgba(255,255,255,0.35)");
    ctx.lineWidth = isPinned ? 1.25 : 1;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(x, padT);
    ctx.lineTo(x, H - padB);
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.setLineDash([]);

    if (isPinned) {
      ctx.fillStyle = "#2563eb";
      ctx.beginPath();
      ctx.arc(x, y, 4, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }

    if (y <= padT + priceH) {
      const hp = yToPrice(y);
      ctx.fillStyle = isPinned ? "#2563eb" : (isLight ? "#131722" : "#2962ff");
      ctx.fillRect(W - padR, y - 9, padR - 2, 18);
      ctx.fillStyle = "#fff";
      ctx.font = 'bold 10px "JetBrains Mono", monospace';
      ctx.textAlign = "left";
      ctx.fillText(fmtNum(hp, dec), W - padR + 5, y + 3.5);
    }
    if (absIdx >= 0 && absIdx < total) {
      ctx.fillStyle = isPinned ? "#2563eb" : (isLight ? "#131722" : "#2962ff");
      ctx.fillRect(x - 42, H - padB, 84, 20);
      ctx.fillStyle = "#fff";
      ctx.font = 'bold 9.5px "JetBrains Mono", monospace';
      ctx.textAlign = "center";
      ctx.fillText(dispCandles[absIdx].time, x, H - padB + 13);
    }

    if (ct.mode === "strategy" && total > 0 && (!ct.pinnedCrosshair || isPinned)) {
      const bIdx = Math.max(0, Math.min(total - 1, absIdx));
      const bar = dispCandles[bIdx];
      const barLegPrices = Array.isArray(bar.leg_prices) ? bar.leg_prices : [];
      const legsMeta = Array.isArray(ct.strategyLegs) ? ct.strategyLegs : [];
      const legRows = [];
      if (legsMeta.length && barLegPrices.length) {
        legsMeta.forEach((leg, idx) => {
          const pVal = Number(barLegPrices[idx]);
          if (!Number.isFinite(pVal)) return;
          const isBuy = String(leg.action || "").toUpperCase() === "BUY";
          legRows.push({
            label: `${leg.action} ${leg.qty}x ${leg.strike} ${leg.option_type}`,
            value: `₹${fmtNum(pVal, 2)}`,
            lblColor: isBuy ? (isLight ? "#15803d" : "#34d399") : (isLight ? "#dc2626" : "#f87171"),
            valColor: isLight ? "#0f172a" : "#f8fafc",
          });
        });
      }
      const leg1Val = Number.isFinite(Number(barLegPrices[0]))
        ? Number(barLegPrices[0])
        : (Number.isFinite(Number(bar.leg1)) ? Number(bar.leg1) : Number(ct.leg1Ltp || 0));
      if (!legRows.length) {
        legRows.push({
          label: ct.leg1Label ? `1st Leg (${ct.leg1Label})` : "1st Leg Value",
          value: `₹${fmtNum(leg1Val, 2)}`,
          lblColor: isLight ? "#334155" : "#cbd5e1",
          valColor: isLight ? "#0f172a" : "#f8fafc",
        });
      }

      const stratVal = Number(bar.close);
      const pctNum = Math.abs(leg1Val) >= 0.01 ? (stratVal / leg1Val) * 100 : null;
      const pctStr = pctNum !== null ? `${pctNum >= 0 ? "+" : ""}${pctNum.toFixed(2)}%` : "--";
      const ratioNum = Math.abs(stratVal) >= 0.01 ? (leg1Val / stratVal) : null;
      const ratioStr = ratioNum !== null ? `${ratioNum.toFixed(2)}x` : "--";

      const rowH = 18;
      const boxW = 264;
      const boxH = 26 + legRows.length * rowH + 8 + 36 + 6;
      let bx = x + 14;
      if (bx + boxW > W - padR - 6) bx = x - boxW - 14;
      bx = Math.max(padL + 6, Math.min(W - padR - boxW - 6, bx));
      let by = y - boxH - 12;
      if (by < padT + 6) by = y + 14;
      by = Math.max(padT + 6, Math.min(padT + priceH - boxH - 6, by));

      ctx.fillStyle = isLight ? "rgba(255, 255, 255, 0.96)" : "rgba(19, 23, 34, 0.95)";
      ctx.strokeStyle = isPinned ? "#2563eb" : (isLight ? "rgba(148, 163, 184, 0.65)" : "rgba(71, 85, 105, 0.8)");
      ctx.lineWidth = isPinned ? 1.5 : 1;
      ctx.beginPath();
      ctx.roundRect(bx, by, boxW, boxH, 7);
      ctx.fill();
      ctx.stroke();

      ctx.textAlign = "left";
      ctx.font = '600 10px "Inter", sans-serif';
      ctx.fillStyle = isLight ? "#64748b" : "#94a3b8";
      ctx.fillText(`${bar.time}${isPinned ? " · Pinned" : ""}`, bx + 10, by + 16);

      const drawRow = (rowY, lbl, valTxt, lblColor, valColor) => {
        ctx.textAlign = "left";
        ctx.font = '700 10.5px "Inter", sans-serif';
        ctx.fillStyle = lblColor;
        ctx.fillText(lbl, bx + 10, rowY);
        ctx.textAlign = "right";
        ctx.font = '700 11px "JetBrains Mono", monospace';
        ctx.fillStyle = valColor;
        ctx.fillText(valTxt, bx + boxW - 10, rowY);
      };

      let curY = by + 34;
      for (const r of legRows) {
        drawRow(curY, r.label, r.value, r.lblColor, r.valColor);
        curY += rowH;
      }

      const sepY = curY - 10;
      ctx.strokeStyle = isLight ? "rgba(148, 163, 184, 0.35)" : "rgba(71, 85, 105, 0.5)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(bx + 10, sepY);
      ctx.lineTo(bx + boxW - 10, sepY);
      ctx.stroke();

      curY += 6;
      const baseLblCol = isLight ? "#334155" : "#cbd5e1";
      const stratCol = stratVal <= 0 ? (isLight ? "#15803d" : "#4ade80") : (isLight ? "#1d4ed8" : "#60a5fa");
      const pctCol = pctNum === null
        ? (isLight ? "#64748b" : "#94a3b8")
        : (pctNum <= 0 ? (isLight ? "#0f766e" : "#2dd4bf") : (isLight ? "#d97706" : "#fbbf24"));

      drawRow(curY, "Strategy Value", fmtNum(stratVal, 2), baseLblCol, stratCol);
      drawRow(curY + rowH, "% / 1st÷Strat", `${pctStr} (${ratioStr})`, baseLblCol, pctCol);
    }
    ctx.restore();
  };

  // Crosshair (live hover + optional click-pinned crosshair in strategy mode)
  if (ct.hover) {
    drawCrosshairAndReadout(ct.hover, false);
  }
  if (ct.pinnedCrosshair && ct.mode === "strategy") {
    const px = xAtAbs(ct.pinnedCrosshair.absIdx);
    const py = yPrice(ct.pinnedCrosshair.p);
    drawCrosshairAndReadout({ x: px, y: py, absIdx: ct.pinnedCrosshair.absIdx }, true);
  }
}

function drawPaneLabel(ctx, x, y, text, color) {
  ctx.save();
  ctx.fillStyle = color;
  ctx.font = 'bold 10px "JetBrains Mono", monospace';
  ctx.textAlign = "left";
  ctx.fillText(text, x, y);
  ctx.restore();
}

function drawOscBounds(ctx, pTop, subH, x1, x2, minV, maxV, levels, borderCol, textCol) {
  ctx.save();
  ctx.strokeStyle = borderCol;
  ctx.setLineDash([3, 3]);
  ctx.font = '9px "JetBrains Mono", monospace';
  ctx.fillStyle = textCol;
  ctx.textAlign = "left";
  for (const lv of levels) {
    const y = pTop + subH - 6 - ((lv - minV) / (maxV - minV)) * (subH - 16);
    ctx.beginPath();
    ctx.moveTo(x1, y);
    ctx.lineTo(x2, y);
    ctx.stroke();
    ctx.fillText(String(lv), x2 + 6, y + 3);
  }
  ctx.restore();
}

function drawLineAbs(ctx, arr, visStart, visEnd, xAtAbs, yMap, color, width = 1.4, dash = null) {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  if (dash) ctx.setLineDash(dash);
  ctx.beginPath();
  let started = false;
  for (let i = visStart; i < visEnd; i += 1) {
    const v = arr[i];
    if (v === null || v === undefined) continue;
    const x = xAtAbs(i);
    const y = yMap(v);
    if (!started) { ctx.moveTo(x, y); started = true; }
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.restore();
}

function renderDrawings(ctx, xAtAbs, yPrice, padL, plotW, padT, priceH, dec, rawEnd) {
  const list = ct.drawings[ct.symbol] || [];
  const allItems = [];
  allItems.push(...list);
  if (ct.pendingPt) allItems.push({ ...ct.pendingPt });
  if (ct.brushDraft) allItems.push(ct.brushDraft);

  for (const d of allItems) {
    if (d.type === "brush" && d.pts?.length) {
      ctx.strokeStyle = "#2962ff";
      ctx.lineWidth = 2;
      ctx.lineJoin = "round";
      ctx.beginPath();
      d.pts.forEach((pt, idx) => (idx === 0 ? ctx.moveTo(xAtAbs(pt.i), yPrice(pt.p)) : ctx.lineTo(xAtAbs(pt.i), yPrice(pt.p))));
      ctx.stroke();
    } else if (d.type === "hline") {
      const y = yPrice(d.p1);
      ctx.strokeStyle = "#2962ff";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.fillStyle = "#2962ff";
      ctx.font = 'bold 10px "JetBrains Mono", monospace';
      ctx.fillText(fmtNum(d.p1, dec), padL + 8, y - 4);
    } else if (d.type === "vline") {
      const x = xAtAbs(d.i1);
      ctx.strokeStyle = "#2962ff";
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(x, padT);
      ctx.lineTo(x, padT + priceH);
      ctx.stroke();
      ctx.setLineDash([]);
    } else if (d.type === "text") {
      ctx.fillStyle = "#2962ff";
      ctx.font = 'bold 12px "Inter", sans-serif';
      ctx.fillText(d.text || "Note", xAtAbs(d.i1), yPrice(d.p1));
    } else if (d.i2 !== undefined) {
      const x1 = xAtAbs(d.i1);
      const x2 = xAtAbs(d.i2);
      const y1 = yPrice(d.p1);
      const y2 = yPrice(d.p2);
      if (d.type === "trendline") {
        ctx.strokeStyle = "#2962ff";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
      } else if (d.type === "ray") {
        const dx = x2 - x1;
        const dy = y2 - y1;
        const xEnd = xAtAbs(rawEnd + 20);
        const yEnd = Math.abs(dx) > 1 ? y1 + (dy / dx) * (xEnd - x1) : y2;
        ctx.strokeStyle = "#2962ff";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(xEnd, yEnd);
        ctx.stroke();
      } else if (d.type === "box") {
        ctx.fillStyle = "rgba(41, 98, 255, 0.14)";
        ctx.strokeStyle = "#2962ff";
        ctx.lineWidth = 1.3;
        ctx.fillRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
        ctx.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
      } else if (d.type === "longpos") {
        const wBox = Math.max(40, Math.abs(x2 - x1));
        const lx = Math.min(x1, x2);
        const yEntry = y1;
        const yTgt = Math.min(y1, y2);
        const slPts = Math.abs(d.p2 - d.p1) * 0.5;
        const ySl = yPrice(d.p1 - slPts);
        ctx.fillStyle = "rgba(8, 153, 129, 0.22)";
        ctx.fillRect(lx, yTgt, wBox, Math.abs(yEntry - yTgt));
        ctx.fillStyle = "rgba(242, 54, 69, 0.22)";
        ctx.fillRect(lx, yEntry, wBox, Math.abs(ySl - yEntry));
        ctx.fillStyle = "#089981";
        ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
        ctx.fillText(`Target ${fmtNum(Math.max(d.p1, d.p2), dec)} | R:R 2.0`, lx + 6, yTgt + 14);
      } else if (d.type === "fib") {
        const lx1 = Math.min(x1, x2);
        const lx2 = Math.max(x1, x2, lx1 + 80);
        const fibs = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
        ctx.font = '9.5px "JetBrains Mono", monospace';
        ctx.textAlign = "left";
        for (const r of fibs) {
          const p = d.p1 + (d.p2 - d.p1) * r;
          const yf = yPrice(p);
          ctx.strokeStyle = r === 0.618 || r === 0.5 ? "#f59e0b" : "#787b86";
          ctx.beginPath();
          ctx.moveTo(lx1, yf);
          ctx.lineTo(lx2, yf);
          ctx.stroke();
          ctx.fillStyle = ctx.strokeStyle;
          ctx.fillText(`${(r * 100).toFixed(1)}% (${fmtNum(p, dec)})`, lx1 + 4, yf - 2);
        }
      } else if (d.type === "measure") {
        ctx.fillStyle = "rgba(41, 98, 255, 0.12)";
        ctx.strokeStyle = "#2962ff";
        ctx.fillRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
        ctx.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
        const dp = d.p2 - d.p1;
        const pct = d.p1 ? (dp / d.p1) * 100 : 0;
        const bars = Math.abs(d.i2 - d.i1);
        ctx.fillStyle = "#2962ff";
        ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
        ctx.fillText(`${dp >= 0 ? "+" : ""}${fmtNum(dp, dec)} (${pct.toFixed(2)}%) · ${bars}b`, Math.min(x1, x2) + 6, Math.min(y1, y2) - 6);
      }
    }
  }
}

/* ================= INTERACTIONS ================= */
function setupCanvasEvents() {
  const canvas = document.getElementById("ctCanvas");
  let panDrag = false;
  let yAxisDrag = false;
  let brushDrag = false;
  let dragStartX = 0;
  let dragStartY = 0;
  let dragStartOff = 0;
  let startSpan = null;

  const snapPt = (ev) => {
    const g = ct._geo;
    if (!g) return null;
    const r = canvas.getBoundingClientRect();
    const mx = ev.clientX - r.left;
    const my = ev.clientY - r.top;
    const relBar = (mx - g.padL) / g.stepX - 0.5;
    const absIdx = Math.round(g.rawStart + relBar);
    let p = g.yToPrice(my);
    if (ct.magnet && absIdx >= 0 && absIdx < g.sourceSeries.length) {
      const c = g.sourceSeries[absIdx];
      const candidates = [c.open, c.high, c.low, c.close];
      p = candidates.reduce((best, v) => (Math.abs(v - p) < Math.abs(best - p) ? v : best), candidates[0]);
    }
    return { absIdx, p, x: mx, y: my };
  };

  canvas.addEventListener("mousedown", (ev) => {
    const g = ct._geo;
    if (!g) return;
    const r = canvas.getBoundingClientRect();
    const mx = ev.clientX - r.left;

    // Clicking & dragging on Right Price Axis stretches/compresses Y scale
    if (mx >= g.W - g.padR) {
      yAxisDrag = true;
      dragStartY = ev.clientY;
      startSpan = [g.loP, g.hiP];
      ct.autoScale = false;
      document.getElementById("ctAutoBtn")?.classList.remove("active");
      return;
    }

    if (ct.replayCutIdx === -1) {
      const pt = snapPt(ev);
      if (pt) {
        ct.replayCutIdx = Math.max(10, Math.min(ct.candles.length - 2, pt.absIdx));
        drawChart();
      }
      return;
    }

    if (ct.tool === "crosshair" || ct.locked) {
      panDrag = true;
      dragStartX = ev.clientX;
      dragStartY = ev.clientY;
      dragStartOff = ct.viewOffset;
      return;
    }

    const pt = snapPt(ev);
    if (!pt) return;
    if (!ct.drawings[ct.symbol]) ct.drawings[ct.symbol] = [];
    ct.redoStack = [];

    if (ct.tool === "brush") {
      brushDrag = true;
      ct.brushDraft = { type: "brush", pts: [{ i: pt.absIdx, p: pt.p }] };
      return;
    }
    if (ct.tool === "hline") {
      ct.drawings[ct.symbol].push({ type: "hline", p1: pt.p });
      saveDrawings();
      drawChart();
      return;
    }
    if (ct.tool === "vline") {
      ct.drawings[ct.symbol].push({ type: "vline", i1: pt.absIdx });
      saveDrawings();
      drawChart();
      return;
    }
    if (ct.tool === "text") {
      const txt = prompt("Enter chart note:");
      if (txt && txt.trim()) {
        ct.drawings[ct.symbol].push({ type: "text", i1: pt.absIdx, p1: pt.p, text: txt.trim() });
        saveDrawings();
        drawChart();
      }
      return;
    }
    if (!ct.pendingPt) {
      ct.pendingPt = { type: ct.tool, i1: pt.absIdx, p1: pt.p, i2: pt.absIdx, p2: pt.p };
      document.getElementById("ctDrawHint").classList.remove("hidden");
    } else {
      ct.drawings[ct.symbol].push({ ...ct.pendingPt, i2: pt.absIdx, p2: pt.p });
      ct.pendingPt = null;
      document.getElementById("ctDrawHint").classList.add("hidden");
      saveDrawings();
      drawChart();
    }
  });

  canvas.addEventListener("mousemove", (ev) => {
    const pt = snapPt(ev);
    if (!pt) return;
    if (yAxisDrag && startSpan) {
      const dy = ev.clientY - dragStartY;
      const factor = Math.exp(dy * 0.005);
      const mid = (startSpan[0] + startSpan[1]) / 2;
      const half = Math.max(0.0001, ((startSpan[1] - startSpan[0]) / 2) * factor);
      ct.yManualSpan = ct.allowNegative ? [mid - half, mid + half] : [Math.max(0.0001, mid - half), mid + half];
      drawChart();
      return;
    }
    if (panDrag) {
      const dx = ev.clientX - dragStartX;
      const barDelta = Math.round(dx / Math.max(2, ct._geo.stepX));
      ct.viewOffset = dragStartOff + barDelta;
      drawChart();
      return;
    }
    if (brushDrag && ct.brushDraft) {
      ct.brushDraft.pts.push({ i: pt.absIdx, p: pt.p });
      drawChart();
      return;
    }
    if (ct.pendingPt) {
      ct.pendingPt.i2 = pt.absIdx;
      ct.pendingPt.p2 = pt.p;
    }
    ct.hover = { x: pt.x, y: pt.y, absIdx: pt.absIdx };
    drawChart();
  });

  window.addEventListener("mouseup", (ev) => {
    const wasPanDrag = panDrag;
    panDrag = false;
    yAxisDrag = false;
    if (wasPanDrag && ct.mode === "strategy" && ct.tool === "crosshair" && ct._geo) {
      const dist = Math.hypot(ev.clientX - dragStartX, ev.clientY - dragStartY);
      if (dist <= 4) {
        const pt = snapPt(ev);
        const g = ct._geo;
        if (pt && g.total > 0 && pt.x >= g.padL && pt.x <= g.W - g.padR && pt.y >= g.padT && pt.y <= g.padT + g.priceH) {
          const clickedIdx = Math.max(0, Math.min(g.total - 1, pt.absIdx));
          if (
            ct.pinnedCrosshair &&
            ct.pinnedCrosshair.absIdx === clickedIdx &&
            Math.abs(pt.y - g.yPrice(ct.pinnedCrosshair.p)) <= 10
          ) {
            ct.pinnedCrosshair = null;
          } else {
            ct.pinnedCrosshair = { absIdx: clickedIdx, p: pt.p };
          }
          drawChart();
        }
      }
    }
    if (brushDrag && ct.brushDraft) {
      if (!ct.drawings[ct.symbol]) ct.drawings[ct.symbol] = [];
      ct.drawings[ct.symbol].push(ct.brushDraft);
      ct.brushDraft = null;
      brushDrag = false;
      saveDrawings();
      drawChart();
    }
  });

  canvas.addEventListener("mouseleave", () => {
    ct.hover = null;
    drawChart();
  });

  canvas.addEventListener(
    "wheel",
    (ev) => {
      ev.preventDefault();
      const factor = ev.deltaY > 0 ? 1.14 : 0.88;
      const minBars = ct.orderFlow ? 5 : 10;
      const maxBars = Math.max(320, ct.candles.length || 2600);
      const next = Math.round(ct.barsLimit * factor);
      ct.barsLimit = Math.max(minBars, Math.min(maxBars, next === ct.barsLimit ? ct.barsLimit + (ev.deltaY > 0 ? 1 : -1) : next));
      drawChart();
    },
    { passive: false }
  );

  canvas.addEventListener("dblclick", () => {
    ct.barsLimit = ct.orderFlow ? 10 : 240;
    ct.viewOffset = ct.orderFlow ? -1 : -14;
    ct.autoScale = true;
    ct.yManualSpan = null;
    document.getElementById("ctAutoBtn")?.classList.add("active");
    drawChart();
  });
}

function setupWatchlistBreadthControls() {
  setWatchlistBreadth(ct.wlWidth);

  document.getElementById("ctWlDecBtn")?.addEventListener("click", () => {
    setWatchlistBreadth(ct.wlWidth - 40);
  });
  document.getElementById("ctWlIncBtn")?.addEventListener("click", () => {
    setWatchlistBreadth(ct.wlWidth + 40);
  });

  const resizer = document.getElementById("ctWlResizer");
  if (resizer) {
    let dragging = false;
    let startX = 0;
    let startW = ct.wlWidth;
    resizer.addEventListener("mousedown", (e) => {
      dragging = true;
      startX = e.clientX;
      startW = ct.wlWidth;
      resizer.classList.add("dragging");
      e.preventDefault();
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      const dx = startX - e.clientX; // Dragging left widens right Watchlist
      setWatchlistBreadth(startW + dx);
    });
    window.addEventListener("mouseup", () => {
      if (!dragging) return;
      dragging = false;
      resizer.classList.remove("dragging");
    });
  }
}

function renderSymbolSearch(q) {
  const listEl = document.getElementById("symModalList");
  const query = (q || "").trim().toUpperCase();
  const base = ct.catalog.length ? ct.catalog : [{ symbol: "NSE:RELIANCE-EQ", label: "RELIANCE", full_name: "Reliance Industries Limited" }];
  const matches = base
    .filter((x) => !query || x.label.toUpperCase().includes(query) || x.symbol.toUpperCase().includes(query) || String(x.full_name || "").toUpperCase().includes(query))
    .slice(0, 25);

  listEl.innerHTML = matches
    .map(
      (it) => `
      <button class="ct-sym-item" data-symbol="${it.symbol}" data-label="${it.label}" type="button">
        <span><strong>${it.label}</strong> <span class="ct-sym-code">${it.full_name || ""}</span></span>
        <span class="ct-sym-code mono">${it.symbol}</span>
      </button>
    `
    )
    .join("");
}

function switchSymbol(sym, lbl, opts = {}) {
  ct.mode = "symbol";
  ct.allowNegative = false;
  ct.strategyParams = null;
  ct.symbol = sym;
  ct.label = lbl || sym;
  ct.pendingPt = null;
  ct.replayCutIdx = null;
  if (ct.replayTimer) { clearInterval(ct.replayTimer); ct.replayTimer = null; }
  document.getElementById("ctReplayBar")?.classList.add("hidden");
  document.getElementById("ctReplayBtn")?.classList.remove("active");
  const nextUrl = new URL(window.location.href);
  nextUrl.searchParams.set("symbol", ct.symbol);
  nextUrl.searchParams.set("label", ct.label);
  window.history.replaceState({}, "", nextUrl.toString());
  loadChartData();
  if (ct.wlData) renderWatchlistSidebar(ct.wlData);
  if (opts.addToWatchlist !== false) {
    ensureSymbolInWatchlist(ct.symbol, ct.label);
  }
}

function init() {
  const savedTheme = localStorage.getItem("ql_chart_theme") || "light";
  document.documentElement.dataset.theme = savedTheme;
  updateIndBadge();
  setupWatchlistBreadthControls();

  document.querySelectorAll("#ctTfBar .ct-tf").forEach((b) => {
    b.classList.toggle("active", b.dataset.tf === ct.interval);
  });

  document.getElementById("ctTfBar").addEventListener("click", (e) => {
    const b = e.target.closest(".ct-tf");
    if (!b) return;
    ct.interval = b.dataset.tf;
    document.querySelectorAll("#ctTfBar .ct-tf").forEach((x) => x.classList.toggle("active", x === b));
    loadChartData();
  });

  document.getElementById("ctChartType").addEventListener("change", (e) => {
    ct.chartType = e.target.value;
    drawChart();
  });

  document.getElementById("ctRangeBar").addEventListener("click", async (e) => {
    const b = e.target.closest(".ct-range-btn");
    if (!b) return;
    const rangeTag = b.dataset.range || "";
    let bars = Number(b.dataset.bars || 252);
    // Switch to Daily timeframe automatically when selecting 1Y / 5Y / 10Y ranges from intraday intervals
    if ((rangeTag === "1Y" || rangeTag === "5Y" || rangeTag === "10Y") && !["1D", "1W", "1M"].includes(ct.interval)) {
      ct.interval = "1D";
      document.querySelectorAll("#ctTfBar .ct-tf").forEach((x) => x.classList.toggle("active", x.dataset.tf === "1D"));
      await loadChartData();
    }
    if (rangeTag === "ALL" || bars >= 9999) {
      bars = Math.max(240, ct.candles.length || 5000);
    }
    ct.barsLimit = Math.min(Math.max(30, bars), Math.max(320, ct.candles.length || 2600));
    ct.viewOffset = -14;
    ct.autoScale = true;
    ct.yManualSpan = null;
    document.getElementById("ctAutoBtn")?.classList.add("active");
    document.querySelectorAll("#ctRangeBar .ct-range-btn").forEach((x) => x.classList.toggle("active", x === b));
    drawChart();
  });

  document.getElementById("ctLogBtn").addEventListener("click", (e) => {
    ct.logScale = !ct.logScale;
    e.currentTarget.classList.toggle("active", ct.logScale);
    drawChart();
  });

  document.getElementById("ctAutoBtn").addEventListener("click", (e) => {
    ct.autoScale = true;
    ct.yManualSpan = null;
    e.currentTarget.classList.add("active");
    drawChart();
  });

  document.getElementById("ctResetBtn").addEventListener("click", () => {
    ct.barsLimit = 240;
    ct.viewOffset = -14;
    ct.autoScale = true;
    ct.yManualSpan = null;
    document.getElementById("ctAutoBtn")?.classList.add("active");
    drawChart();
  });

  document.getElementById("ctThemeBtn").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("ql_chart_theme", next);
    drawChart();
  });

  document.getElementById("ctFullBtn").addEventListener("click", () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
    else document.exitFullscreen?.().catch(() => {});
  });

  document.getElementById("ctSnapBtn").addEventListener("click", () => {
    const c = document.getElementById("ctCanvas");
    const a = document.createElement("a");
    a.download = `${ct.label}_${ct.interval}.png`;
    a.href = c.toDataURL("image/png");
    a.click();
  });

  // Alert & Replay controls
  document.getElementById("ctAlertBtn").addEventListener("click", () => {
    const cur = Number.isFinite(ct.last) ? ct.last.toFixed(2) : "";
    const raw = prompt(`Set Price Alert for ${ct.label}:`, cur);
    const val = Number(raw);
    if (!Number.isFinite(val) || (!ct.allowNegative && val <= 0)) return;
    if (!ct.alerts[ct.symbol]) ct.alerts[ct.symbol] = [];
    ct.alerts[ct.symbol].push(val);
    saveAlerts();
    drawChart();
  });

  const repBar = document.getElementById("ctReplayBar");
  document.getElementById("ctReplayBtn").addEventListener("click", (e) => {
    const on = repBar.classList.toggle("hidden");
    e.currentTarget.classList.toggle("active", !on);
    if (!on) {
      ct.replayCutIdx = Math.max(20, ct.candles.length - 35);
    } else {
      ct.replayCutIdx = null;
      if (ct.replayTimer) { clearInterval(ct.replayTimer); ct.replayTimer = null; }
    }
    drawChart();
  });
  document.getElementById("ctRepPickBtn").addEventListener("click", () => {
    ct.replayCutIdx = -1; // Next click on canvas picks cut point
  });
  document.getElementById("ctRepStepBtn").addEventListener("click", () => {
    if (ct.replayCutIdx !== null && ct.replayCutIdx < ct.candles.length - 1) {
      ct.replayCutIdx += 1;
      drawChart();
    }
  });
  document.getElementById("ctRepPlayBtn").addEventListener("click", (e) => {
    if (ct.replayTimer) {
      clearInterval(ct.replayTimer);
      ct.replayTimer = null;
      e.currentTarget.textContent = "▶ Play";
    } else {
      e.currentTarget.textContent = "⏸ Pause";
      ct.replayTimer = setInterval(() => {
        if (ct.replayCutIdx === null || ct.replayCutIdx >= ct.candles.length - 1) {
          clearInterval(ct.replayTimer);
          ct.replayTimer = null;
          e.currentTarget.textContent = "▶ Play";
          return;
        }
        ct.replayCutIdx += 1;
        drawChart();
      }, 450);
    }
  });
  document.getElementById("ctRepExitBtn").addEventListener("click", () => {
    ct.replayCutIdx = null;
    if (ct.replayTimer) { clearInterval(ct.replayTimer); ct.replayTimer = null; }
    repBar.classList.add("hidden");
    document.getElementById("ctReplayBtn").classList.remove("active");
    drawChart();
  });

  // Order Flow Footprint toggle & mode selector
  const ofBtn = document.getElementById("ctOrderFlowBtn");
  const ofTypeSel = document.getElementById("ctOrderFlowType");
  if (ofBtn) {
    ofBtn.addEventListener("click", () => {
      ct.orderFlow = !ct.orderFlow;
      ofBtn.classList.toggle("active", ct.orderFlow);
      ofTypeSel?.classList.toggle("hidden", !ct.orderFlow);
      if (ct.orderFlow) {
        ct.barsLimit = 10;
        ct.viewOffset = -1;
      } else {
        ct.barsLimit = 240;
        ct.viewOffset = -14;
      }
      ct.autoScale = true;
      ct.yManualSpan = null;
      document.getElementById("ctAutoBtn")?.classList.add("active");
      drawChart();
    });
  }
  if (ofTypeSel) {
    ofTypeSel.addEventListener("change", (e) => {
      ct.orderFlowMode = e.target.value;
      drawChart();
    });
  }

  // Floating TradingView Zoom / Pan / Reset Bar
  document.getElementById("ctZoomOutBtn")?.addEventListener("click", () => {
    const maxBars = Math.max(320, ct.candles.length || 2600);
    const step = Math.max(2, Math.round(ct.barsLimit * 0.28));
    ct.barsLimit = Math.min(maxBars, ct.barsLimit + step);
    drawChart();
  });
  document.getElementById("ctZoomInBtn")?.addEventListener("click", () => {
    const minBars = ct.orderFlow ? 5 : 10;
    const step = Math.max(1, Math.round(ct.barsLimit * 0.22));
    ct.barsLimit = Math.max(minBars, ct.barsLimit - step);
    drawChart();
  });
  document.getElementById("ctPanLeftBtn")?.addEventListener("click", () => {
    ct.viewOffset += Math.max(1, Math.round(ct.barsLimit * 0.22));
    drawChart();
  });
  document.getElementById("ctPanRightBtn")?.addEventListener("click", () => {
    ct.viewOffset -= Math.max(1, Math.round(ct.barsLimit * 0.22));
    drawChart();
  });
  document.getElementById("ctZoomResetBtn")?.addEventListener("click", () => {
    ct.barsLimit = ct.orderFlow ? 10 : 240;
    ct.viewOffset = ct.orderFlow ? -1 : -14;
    ct.autoScale = true;
    ct.yManualSpan = null;
    document.getElementById("ctAutoBtn")?.classList.add("active");
    drawChart();
  });

  // Undo / Redo helpers
  const doUndo = () => {
    const list = ct.drawings[ct.symbol] || [];
    if (list.length) {
      ct.redoStack.push(list.pop());
      saveDrawings();
      drawChart();
    }
  };
  const doRedo = () => {
    if (ct.redoStack.length) {
      if (!ct.drawings[ct.symbol]) ct.drawings[ct.symbol] = [];
      ct.drawings[ct.symbol].push(ct.redoStack.pop());
      saveDrawings();
      drawChart();
    }
  };

  document.getElementById("ctUndoTopBtn").addEventListener("click", doUndo);
  document.getElementById("ctRedoTopBtn").addEventListener("click", doRedo);
  document.getElementById("ctUndoBtn").addEventListener("click", doUndo);

  // Watchlist sidebar toggle, add & row clicks
  const syncWlVis = (persist = true) => {
    document.getElementById("ctWorkspace").classList.toggle("wl-hidden", !ct.wlVisible);
    document.getElementById("ctWlToggleBtn").classList.toggle("active", ct.wlVisible);
    if (persist) localStorage.setItem("ql_chart_wl", ct.wlVisible ? "1" : "0");
    requestAnimationFrame(() => drawChart());
  };
  syncWlVis(!(ct.embedded || ct.mode === "strategy"));

  document.getElementById("ctWlToggleBtn").addEventListener("click", () => {
    ct.wlVisible = !ct.wlVisible;
    syncWlVis(true);
  });
  document.getElementById("ctWlHideBtn").addEventListener("click", () => {
    ct.wlVisible = false;
    syncWlVis(true);
  });

  const requestOverlayClose = () => {
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "qm-close-chart" }, "*");
    } else {
      window.location.href = "/";
    }
  };
  const closeChartBtn = document.getElementById("ctCloseBtn");
  if (closeChartBtn && (ct.embedded || ct.mode === "strategy")) {
    closeChartBtn.classList.remove("hidden");
    closeChartBtn.addEventListener("click", requestOverlayClose);
  }
  const brandLink = document.getElementById("ctBrandLink");
  if (brandLink && ct.embedded) {
    brandLink.addEventListener("click", (e) => {
      e.preventDefault();
      requestOverlayClose();
    });
  }

  document.getElementById("ctWlAddToggle").addEventListener("click", () => {
    const box = document.getElementById("ctWlAddBox");
    box.classList.toggle("hidden");
    if (!box.classList.contains("hidden")) document.getElementById("ctWlAddInput").focus();
  });
  const submitQuickAdd = async () => {
    const inp = document.getElementById("ctWlAddInput");
    const sym = inp.value.trim();
    if (!sym) return;
    const res = await fetch(`/api/watchlists/${ct.slot}/items`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: sym }),
    });
    if (res.ok) {
      inp.value = "";
      document.getElementById("ctWlAddBox").classList.add("hidden");
      renderWatchlistSidebar(await res.json());
    }
  };
  document.getElementById("ctWlAddGoBtn").addEventListener("click", submitQuickAdd);
  document.getElementById("ctWlAddInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") submitQuickAdd();
  });

  document.getElementById("ctWlSlotSelect")?.addEventListener("change", async (e) => {
    ct.slot = Number(e.target.value);
    ct._slotSynced = true;
    const nextUrl = new URL(window.location.href);
    nextUrl.searchParams.set("slot", String(ct.slot));
    window.history.replaceState({}, "", nextUrl.toString());
    await fetch(`/api/watchlists/${ct.slot}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ activate: true }),
    });
    loadWatchlistSidebar();
  });

  const wlListEl = document.getElementById("ctWlList");
  wlListEl.addEventListener("click", async (e) => {
    const delBtn = e.target.closest(".ct-wl-del");
    if (delBtn) {
      e.stopPropagation();
      const sym = encodeURIComponent(delBtn.dataset.symbol);
      const res = await fetch(`/api/watchlists/${ct.slot}/items?symbol=${sym}`, { method: "DELETE" });
      if (res.ok) renderWatchlistSidebar(await res.json());
      return;
    }
    const row = e.target.closest(".ct-wl-row");
    if (!row) return;
    switchSymbol(row.dataset.symbol, row.dataset.label, { addToWatchlist: false });
  });

  // Drag & Drop Up/Down Reordering inside Chart Watchlist
  let dragSym = null;
  const clearDropClasses = () => {
    wlListEl.querySelectorAll(".ct-wl-row").forEach((r) => {
      r.classList.remove("drag-over-top", "drag-over-bottom", "is-dragging");
    });
  };
  wlListEl.addEventListener("dragstart", (e) => {
    const row = e.target.closest(".ct-wl-row");
    if (!row) return;
    dragSym = row.dataset.symbol;
    row.classList.add("is-dragging");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", dragSym);
  });
  wlListEl.addEventListener("dragover", (e) => {
    const row = e.target.closest(".ct-wl-row");
    if (!row || !dragSym || row.dataset.symbol === dragSym) return;
    e.preventDefault();
    clearDropClasses();
    const r = row.getBoundingClientRect();
    const after = e.clientY > r.top + r.height / 2;
    row.classList.add(after ? "drag-over-bottom" : "drag-over-top");
  });
  wlListEl.addEventListener("drop", async (e) => {
    const targetRow = e.target.closest(".ct-wl-row");
    if (!targetRow || !dragSym || targetRow.dataset.symbol === dragSym) {
      clearDropClasses();
      return;
    }
    e.preventDefault();
    const items = (ct.wlData?.items || []).map((x) => x.symbol);
    const fromIdx = items.indexOf(dragSym);
    let toIdx = items.indexOf(targetRow.dataset.symbol);
    if (fromIdx < 0 || toIdx < 0) {
      clearDropClasses();
      return;
    }
    const r = targetRow.getBoundingClientRect();
    const after = e.clientY > r.top + r.height / 2;
    const [moved] = items.splice(fromIdx, 1);
    toIdx = items.indexOf(targetRow.dataset.symbol) + (after ? 1 : 0);
    items.splice(toIdx, 0, moved);
    clearDropClasses();
    dragSym = null;
    const res = await fetch(`/api/watchlists/${ct.slot}/reorder`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbols: items }),
    });
    if (res.ok) renderWatchlistSidebar(await res.json());
  });
  wlListEl.addEventListener("dragend", () => {
    dragSym = null;
    clearDropClasses();
  });

  // Drawing bar
  document.getElementById("ctDrawRail").addEventListener("click", (e) => {
    const b = e.target.closest(".ct-draw-btn[data-tool]");
    if (!b) return;
    ct.tool = b.dataset.tool;
    ct.pendingPt = null;
    document.getElementById("ctDrawHint").classList.add("hidden");
    document.querySelectorAll("#ctDrawRail .ct-draw-btn[data-tool]").forEach((x) => x.classList.toggle("active", x === b));
  });

  document.getElementById("ctMagnetBtn").addEventListener("click", (e) => {
    ct.magnet = !ct.magnet;
    e.currentTarget.classList.toggle("active", ct.magnet);
  });
  document.getElementById("ctLockBtn").addEventListener("click", (e) => {
    ct.locked = !ct.locked;
    e.currentTarget.classList.toggle("active", ct.locked);
  });
  document.getElementById("ctEyeBtn").addEventListener("click", (e) => {
    ct.hideDrawings = !ct.hideDrawings;
    e.currentTarget.classList.toggle("active", ct.hideDrawings);
    drawChart();
  });

  document.getElementById("ctClearBtn").addEventListener("click", () => {
    ct.drawings[ct.symbol] = [];
    ct.alerts[ct.symbol] = [];
    ct.pendingPt = null;
    saveDrawings();
    saveAlerts();
    drawChart();
  });

  // Indicators Modal
  const indModal = document.getElementById("indModal");
  document.getElementById("indOpenBtn").addEventListener("click", () => indModal.classList.remove("hidden"));
  document.getElementById("indCloseBtn").addEventListener("click", () => indModal.classList.add("hidden"));
  indModal.addEventListener("change", (e) => {
    const cb = e.target.closest('input[type="checkbox"][data-ind]');
    if (!cb) return;
    ct.indicators[cb.dataset.ind] = cb.checked;
    saveInds();
    drawChart();
  });

  // Symbol Search Modal
  const symModal = document.getElementById("symModal");
  const symInput = document.getElementById("symModalInput");
  document.getElementById("symSearchBtn").addEventListener("click", () => {
    symModal.classList.remove("hidden");
    renderSymbolSearch("");
    symInput.value = "";
    symInput.focus();
  });
  document.getElementById("symCloseBtn").addEventListener("click", () => symModal.classList.add("hidden"));
  symInput.addEventListener("input", () => renderSymbolSearch(symInput.value));
  symInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && symInput.value.trim()) {
      const val = symInput.value.trim().toUpperCase();
      const norm = val.includes(":") || val.startsWith("^") ? val : `NSE:${val}-EQ`;
      symModal.classList.add("hidden");
      switchSymbol(norm, val);
    }
  });
  document.getElementById("symModalList").addEventListener("click", (e) => {
    const btn = e.target.closest(".ct-sym-item");
    if (!btn) return;
    symModal.classList.add("hidden");
    switchSymbol(btn.dataset.symbol, btn.dataset.label);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!indModal.classList.contains("hidden") || !symModal.classList.contains("hidden")) {
        indModal.classList.add("hidden");
        symModal.classList.add("hidden");
        return;
      }
      if (ct.pinnedCrosshair) {
        ct.pinnedCrosshair = null;
        drawChart();
        return;
      }
      if (ct.tool !== "crosshair" || ct.pendingPt) {
        ct.tool = "crosshair";
        ct.pendingPt = null;
        document.getElementById("ctDrawHint").classList.add("hidden");
        document.querySelectorAll("#ctDrawRail .ct-draw-btn[data-tool]").forEach((x) => x.classList.toggle("active", x.dataset.tool === "crosshair"));
        return;
      }
      if (ct.embedded && window.parent && window.parent !== window) {
        window.parent.postMessage({ type: "qm-close-chart" }, "*");
      }
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      document.getElementById("symSearchBtn").click();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      doUndo();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
      e.preventDefault();
      doRedo();
    }
  });

  setupCanvasEvents();
  window.addEventListener("resize", () => drawChart());

  const tickClock = () => {
    document.getElementById("ctClock").textContent =
      new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false }) + " IST";
    drawChart();
  };
  tickClock();
  setInterval(tickClock, 1000);

  loadChartData();
  loadWatchlistSidebar().then(() => {
    if (hasExplicitSymbol && ct.mode !== "strategy") ensureSymbolInWatchlist(ct.symbol, ct.label);
  });
  setInterval(loadWatchlistSidebar, 2500);
  if (ct.mode === "strategy") {
    setInterval(() => {
      if (ct.replayCutIdx === null) loadChartData(true);
    }, 3000);
  }
}

init();

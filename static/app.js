/* StratDesk Pro — Real-time NSE/BSE Strategy Matrices Client */

const state = {
  activeIndex: "NIFTY",
  selectedExpiry: null,
  params: {
    ratio_min_w: 50,
    ratio_max_w: 250,
    ratio_ratio: "1:4",
    ratio_call_offset: 0,
    ratio_put_offset: 0,
    ce_min: 0.0,
    pe_min: 0.0,
    c_bfly_min_w: 50,
    c_bfly_max_w: 250,
    c_bfly_ratio: "1:2:1",
    cb_call_offset: 0,
    cb_put_offset: 0,
    bwb_min_w: 50,
    bwb_max_w: 250,
    bwb_ratio: "1:2:1",
    bwb_3rd_offset: 0,
    bwb_call_offset: 0,
    bwb_put_offset: 0,
    cal_mode: "diagonal",
    cal_min_w: 50,
    cal_max_w: 250,
    cal_near_expiry: null,
    cal_far_expiry: null,
    cal_call_offset: 0,
    cal_put_offset: 0,
    ifly_min_w: 200,
    ifly_max_w: 400,
    ifly_mode: "risk",
    ifly_offset: 0,
    strangle_min_w: 50,
    strangle_max_w: 250,
    straddle_offset: 0,
    strangle_offset: 0,
  },
  iflyView: "both",
  fullscreenCard: null,
  collapsedCards: {},
  step: 50,
  lastPayload: null,
  ws: null,
  activeView: "sheets",
  positionsMode: "paper",
  expensesFilter: "all",
  positionsData: null,
  activeHighlights: [],
  expandedPaperIds: {},
  expandedLiveIds: {},
  activeWeek: 0,
  ocSymbol: "NIFTY",
  ocExpiry: null,
  ocRange: "all",
  ocData: null,
  leftCollapsed: false,
  wlOpen: false,
  fiiOpen: false,
  fiiData: null,
  fiiPage: 1,
  fiiPageSize: 10,
  sectorsData: null,
  selectedSector: null,
  journalData: null,
  jYear: new Date().getFullYear(),
  jMonth: new Date().getMonth() + 1,
  jFrom: "",
  jTo: "",
  wlSlot: 1,
  wlSortAsc: null,
  wlData: null,
  tvSymbol: "NSE:RELIANCE-EQ",
  tvLabel: "RELIANCE",
  tvInterval: "1D",
  tvChartType: "candles",
  tvBarsLimit: 180,
  tvIndicators: { ema9: true, ema21: true, sma50: false, bb: false, vol: true },
  tvTool: "crosshair",
  tvPendingPt: null,
  tvCandles: [],
  tvSource: "simulated",
  tvViewOffset: 0,
  tvHover: null,
  tvChartOpen: false,
  tvDrawings: {},
  toolsSymbol: "NIFTY",
  toolsExpiry: "",
  toolsSubTab: "oc",
  toolsOcMode: "greeks1",
  toolsCenterStrike: null,
  toolsDate: "",
  toolsData: null,
  vsYaw: -0.68,
  vsPitch: 0.44,
  vsHoverSlice: null,
  vsHoverStrikeIdx: null,
  moversIndex: "NIFTY50",
  moversData: null,
  obSearch: "",
  obFilter: "ALL",
  obHoverSym: null,
  obAnimPhase: 0,
  obAnimRaf: null,
  obConnGeo: null,
  obData: null,
  authSession: null,
};

const EXCHANGE_MAP = {
  SENSEX: "BSE",
  BANKNIFTY: "NSE",
  FINNIFTY: "NSE",
  MIDCPNIFTY: "NSE",
  BANKEX: "BSE",
  NIFTY: "NSE",
};

function getAdminKey() {
  const qsKey = new URLSearchParams(window.location.search).get("admin_key");
  if (qsKey) {
    sessionStorage.setItem("ql_admin_key", qsKey.trim());
  }
  return sessionStorage.getItem("ql_admin_key") || "";
}

function adminHeaders(extra = {}) {
  const k = getAdminKey();
  return k ? { ...extra, "X-Admin-Key": k } : { ...extra };
}

function fmtNum(v, decimals = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "-";
  return Number(v).toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function fmtInt(v) {
  if (v === null || v === undefined) return "-";
  return Math.round(Number(v)).toLocaleString("en-IN");
}

function resetParamsForStep(step) {
  state.params = {
    ratio_min_w: step,
    ratio_max_w: step * 5,
    ratio_ratio: state.params.ratio_ratio || "1:4",
    ratio_call_offset: 0,
    ratio_put_offset: 0,
    ce_min: 0.0,
    pe_min: 0.0,
    c_bfly_min_w: step,
    c_bfly_max_w: step * 5,
    c_bfly_ratio: state.params.c_bfly_ratio || "1:2:1",
    cb_call_offset: 0,
    cb_put_offset: 0,
    bwb_min_w: step,
    bwb_max_w: step * 5,
    bwb_ratio: state.params.bwb_ratio || "1:2:1",
    bwb_3rd_offset: 0,
    bwb_call_offset: 0,
    bwb_put_offset: 0,
    cal_mode: state.params.cal_mode || "diagonal",
    cal_min_w: step,
    cal_max_w: step * 5,
    cal_near_expiry: null,
    cal_far_expiry: null,
    cal_call_offset: 0,
    cal_put_offset: 0,
    ifly_min_w: step * 4,
    ifly_max_w: step * 8,
    ifly_mode: state.params.ifly_mode || "risk",
    ifly_offset: 0,
    strangle_min_w: step,
    strangle_max_w: step * 5,
    straddle_offset: 0,
    strangle_offset: 0,
  };
  syncControlsUI();
}

function syncControlsUI() {
  const keys = [
    "ratio_min_w",
    "ratio_max_w",
    "c_bfly_min_w",
    "c_bfly_max_w",
    "bwb_min_w",
    "bwb_max_w",
    "cal_min_w",
    "cal_max_w",
    "ifly_min_w",
    "ifly_max_w",
    "strangle_min_w",
    "strangle_max_w",
  ];
  for (const k of keys) {
    const el = document.getElementById(`val-${k}`);
    if (el) el.textContent = state.params[k];
  }
  const bwb3El = document.getElementById("val-bwb_3rd_offset");
  if (bwb3El) {
    const off = Number(state.params.bwb_3rd_offset || 0);
    bwb3El.textContent = off === 0 ? "0" : `${off > 0 ? "+" : ""}${off}`;
  }

  document.querySelectorAll("#ratioModePills .ratio-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.ratio === state.params.ratio_ratio);
  });
  const ratioTitle = document.getElementById("ratioCardTitle");
  if (ratioTitle) ratioTitle.textContent = `RATIO (${state.params.ratio_ratio})`;
  document.getElementById("head-ratio-call").textContent = `CALL RATIO (${state.params.ratio_ratio})`;
  document.getElementById("head-ratio-put").textContent = `PUT RATIO (${state.params.ratio_ratio})`;

  document.querySelectorAll("#customRatioPills .ratio-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.ratio === state.params.c_bfly_ratio);
  });
  const cbTitle = document.getElementById("cbCardTitle");
  if (cbTitle) cbTitle.textContent = `CUSTOM BF (${state.params.c_bfly_ratio})`;
  document.getElementById("head-cb-call").textContent = `CALL BUTTERFLY (${state.params.c_bfly_ratio})`;
  document.getElementById("head-cb-put").textContent = `PUT BUTTERFLY (${state.params.c_bfly_ratio})`;

  document.querySelectorAll("#bwbRatioPills .ratio-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.ratio === state.params.bwb_ratio);
  });
  const bwbTitle = document.getElementById("bwbCardTitle");
  if (bwbTitle) bwbTitle.textContent = `BROKENWING BF (${state.params.bwb_ratio})`;
  document.getElementById("head-bwb-call").textContent = `CALL BROKENWING BF (${state.params.bwb_ratio})`;
  document.getElementById("head-bwb-put").textContent = `PUT BROKENWING BF (${state.params.bwb_ratio})`;

  const calMode = state.params.cal_mode || "diagonal";
  document.querySelectorAll("#calModePills .ratio-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === calMode);
  });
  const calTitle = document.getElementById("calCardTitle");
  if (calTitle) {
    calTitle.textContent =
      calMode === "calendar" ? "CALENDAR" : calMode === "double_diagonal" ? "DOUBLE DIAGONAL" : "DIAGONAL";
  }
  document.getElementById("calRangeWrap").classList.toggle("hidden", calMode === "calendar");
  if (calMode === "calendar") {
    document.getElementById("head-cal-call").textContent = "CALL CALENDAR";
    document.getElementById("head-cal-put").textContent = "PUT CALENDAR";
  } else if (calMode === "double_diagonal") {
    document.getElementById("head-cal-call").textContent = "DOUBLE DIAGONAL";
    document.getElementById("head-cal-put").textContent = "STRANGLE DIAGONAL";
  } else {
    document.getElementById("head-cal-call").textContent = "CALL DIAGONAL";
    document.getElementById("head-cal-put").textContent = "PUT DIAGONAL";
  }

  const iflyMode = state.params.ifly_mode || "risk";
  const iflyTitle = document.getElementById("iflyCardTitle");
  if (iflyTitle) {
    iflyTitle.textContent = iflyMode === "credit" ? "IRON FLY · CREDIT" : "IRON FLY · RISK";
  }
  document.querySelectorAll("#iflyModePills .ratio-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === iflyMode);
  });
  document.querySelectorAll("#iflyViewPills .ratio-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === state.iflyView);
  });
  const w1Pane = document.getElementById("iflyPaneW1");
  const w2Pane = document.getElementById("iflyPaneW2");
  const wGrid = document.getElementById("iflyWeeksGrid");
  if (w1Pane && w2Pane && wGrid) {
    w1Pane.classList.toggle("hidden", state.iflyView === "w2");
    w2Pane.classList.toggle("hidden", state.iflyView === "w1");
    wGrid.classList.toggle("single-week", state.iflyView !== "both");
  }
}

function renderMatrixTable(containerId, matrix, strategyKey, ratioStr, ltpMode = null, nearExpiryToken = null) {
  const el = document.getElementById(containerId);
  if (!el || !matrix) return;

  const isCalendar = strategyKey === "calendar";
  const widths = matrix.widths || [];
  let html = `<table class="matrix-table"><thead><tr><th class="strike-hdr">STRIKE</th>`;
  if (ltpMode === "ltp") {
    html += `<th>LTP</th>`;
  } else if (ltpMode === "both_ltp") {
    html += `<th>CE LTP</th><th>PE LTP</th>`;
  } else if (ltpMode === "near_ltp") {
    html += `<th>${matrix.side === "CE" ? "NEAR CE" : "NEAR PE"}</th>`;
    if (isCalendar) {
      html += `<th>${matrix.side === "CE" ? "FAR CE" : "FAR PE"}</th>`;
    }
  }
  for (const w of widths) {
    html += `<th>${isCalendar ? "DEBIT/CR" : w}</th>`;
  }
  html += `</tr></thead><tbody>`;

  for (const row of matrix.rows || []) {
    const atmTag = row.is_atm ? `<span class="atm-badge">ATM</span>` : "";
    html += `<tr class="${row.is_atm ? "atm-row" : ""}">`;
    html += `<td class="strike-cell">${row.strike}${atmTag}</td>`;
    if (ltpMode === "both_ltp") {
      html += `<td class="ltp-cell ce">${Math.round(row.call_ltp || 0)}</td>`;
      html += `<td class="ltp-cell pe">${Math.round(row.put_ltp || 0)}</td>`;
    } else if (ltpMode === "ltp" || ltpMode === "near_ltp") {
      const sideCls = matrix.side === "CE" ? "ce" : "pe";
      html += `<td class="ltp-cell ${sideCls}">${Math.round(row.ltp || 0)}</td>`;
      if (isCalendar) {
        html += `<td class="ltp-cell ${sideCls}">${Math.round(row.far_ltp || 0)}</td>`;
      }
    }
    for (const c of row.cells) {
      if (c.value === null || c.display === "-") {
        html += `<td class="val-cell empty">-</td>`;
      } else {
        const hl = c.highlight ? "hl" : "";
        const expAttr = nearExpiryToken ? ` data-near-expiry="${nearExpiryToken}"` : "";
        html += `<td class="val-cell ${hl}" data-strategy="${strategyKey}" data-side="${matrix.side}" data-strike="${row.strike}" data-width="${c.width}" data-ratio="${ratioStr}" data-raw-val="${c.value}"${expAttr}>${c.display}</td>`;
      }
    }
    html += `</tr>`;
  }
  html += `</tbody></table>`;
  el.innerHTML = html;
}

function renderStraddleTable(containerId, matrix) {
  const el = document.getElementById(containerId);
  if (!el || !matrix) return;
  let html = `<table class="matrix-table stg-table"><thead>
    <tr>
      <th class="strike-hdr" rowspan="2">STRIKE</th>
      <th colspan="2">STRADDLE</th>
      <th class="stg-hdr-call" colspan="2">CALL</th>
      <th class="stg-hdr-put" colspan="2">PUT</th>
    </tr>
    <tr>
      <th class="stg-sub-buy">BUY</th>
      <th class="stg-sub-sell">SELL</th>
      <th>BID</th>
      <th>ASK</th>
      <th>BID</th>
      <th>ASK</th>
    </tr>
  </thead><tbody>`;
  for (const row of matrix.rows || []) {
    const atmTag = row.is_atm ? `<span class="atm-badge">ATM</span>` : "";
    html += `<tr class="${row.is_atm ? "atm-row" : ""}">`;
    html += `<td class="strike-cell">${row.strike}${atmTag}</td>`;
    const buyHl = Number(row.buy) <= 0 ? " hl" : "";
    const sellHl = Number(row.sell) <= 0 ? " hl" : "";
    html += `<td class="val-cell${buyHl}" data-strategy="straddle" data-side="BUY" data-strike="${row.strike}" data-width="0" data-ratio="1:1" data-raw-val="${row.buy}">${row.buy}</td>`;
    html += `<td class="val-cell${sellHl}" data-strategy="straddle" data-side="SELL" data-strike="${row.strike}" data-width="0" data-ratio="1:1" data-raw-val="${row.sell}">${row.sell}</td>`;
    html += `<td class="ltp-cell ce">${row.call_bid}</td>`;
    html += `<td class="ltp-cell ce">${row.call_ask}</td>`;
    html += `<td class="ltp-cell pe">${row.put_bid}</td>`;
    html += `<td class="ltp-cell pe">${row.put_ask}</td>`;
    html += `</tr>`;
  }
  html += `</tbody></table>`;
  el.innerHTML = html;
}

function renderStrangleTable(containerId, matrix) {
  const el = document.getElementById(containerId);
  if (!el || !matrix) return;
  const widths = matrix.widths || [];
  let hdr1 = `<th class="strike-hdr" rowspan="2">STRIKE</th>`;
  let hdr2 = "";
  for (const w of widths) {
    hdr1 += `<th colspan="2">${w}</th>`;
    hdr2 += `<th class="stg-sub-buy">BUY</th><th class="stg-sub-sell">SELL</th>`;
  }
  let html = `<table class="matrix-table stg-table"><thead><tr>${hdr1}</tr><tr>${hdr2}</tr></thead><tbody>`;
  for (const row of matrix.rows || []) {
    const atmTag = row.is_atm ? `<span class="atm-badge">ATM</span>` : "";
    html += `<tr class="${row.is_atm ? "atm-row" : ""}">`;
    html += `<td class="strike-cell">${row.strike}${atmTag}</td>`;
    for (const c of row.cells || []) {
      if (c.buy === null || c.buy === undefined) {
        html += `<td class="val-cell empty">-</td><td class="val-cell empty">-</td>`;
      } else {
        const bHl = Number(c.buy) <= 0 ? " hl" : "";
        const sHl = Number(c.sell) <= 0 ? " hl" : "";
        html += `<td class="val-cell${bHl}" data-strategy="strangle" data-side="BUY" data-strike="${row.strike}" data-width="${c.width}" data-ratio="1:1" data-raw-val="${c.buy}">${c.buy}</td>`;
        html += `<td class="val-cell${sHl}" data-strategy="strangle" data-side="SELL" data-strike="${row.strike}" data-width="${c.width}" data-ratio="1:1" data-raw-val="${c.sell}">${c.sell}</td>`;
      }
    }
    html += `</tr>`;
  }
  html += `</tbody></table>`;
  el.innerHTML = html;
}

function renderWatchlist(watchlist) {
  const container = document.getElementById("watchlistContainer");
  container.innerHTML = watchlist
    .map((item) => {
      const active = item.index_key === state.activeIndex ? "active" : "";
      const exch = EXCHANGE_MAP[item.index_key] || item.exchange;
      return `
        <div class="watchlist-row ${active}" data-index="${item.index_key}">
          <span class="wl-name">${item.index_key} <span class="wl-exch">${exch}</span></span>
          <span><span class="dte-pill">${item.dte}</span></span>
          <span>${fmtInt(item.spot)}</span>
          <span>${fmtInt(item.straddle)}</span>
        </div>
      `;
    })
    .join("");
}

function renderExpiries(expiries, selectedLabel) {
  const sel = document.getElementById("topExpirySelect");
  if (!sel || !expiries.length) return;
  const sig = expiries.map((e) => e.token).join(",");
  if (sel.dataset.sig !== sig) {
    sel.dataset.sig = sig;
    sel.innerHTML = expiries
      .map((exp) => `<option value="${exp.token}">${exp.label}</option>`)
      .join("");
  }
  const activeExp = expiries.find((e) => e.label === selectedLabel);
  if (activeExp && document.activeElement !== sel) {
    sel.value = activeExp.token;
  }
  const cwBtn = document.getElementById("tabCurrentWeek");
  const nwBtn = document.getElementById("tabNextWeek");
  if (cwBtn && expiries[0]) cwBtn.title = `Current Week (${expiries[0].label})`;
  if (nwBtn && expiries[1]) nwBtn.title = `Next Week (${expiries[1].label})`;
}

function renderMiniChain() {
  // Removed from sidebar
}

function renderFullChain(chain, atmStrike) {
  const tbody = document.getElementById("fullChainBody");
  if (!tbody) return;
  const tt = document.getElementById("toolsTitle");
  if (tt) tt.textContent = `${state.activeIndex} Full Option Chain & OI Profile`;
  tbody.innerHTML = chain
    .map((r) => {
      const cls = r.strike === atmStrike ? "atm-row" : "";
      return `
        <tr class="${cls}">
          <td>${fmtInt(r.call_oi)}</td>
          <td>${r.call_iv ? r.call_iv.toFixed(1) + "%" : "-"}</td>
          <td class="pos-txt">${r.call_ltp.toFixed(2)}</td>
          <td style="text-align:center;font-weight:700">${r.strike}</td>
          <td class="neg-txt">${r.put_ltp.toFixed(2)}</td>
          <td>${r.put_iv ? r.put_iv.toFixed(1) + "%" : "-"}</td>
          <td>${fmtInt(r.put_oi)}</td>
          <td><strong>${r.straddle.toFixed(2)}</strong></td>
        </tr>
      `;
    })
    .join("");
}

function formatDeltaPill(el, chg, chgPct) {
  if (!el) return;
  const val = Number(chg || 0);
  const pct = Number(chgPct || 0);
  const sign = val >= 0 ? "+" : "";
  el.textContent = `${sign}${fmtNum(val, 2)} (${sign}${fmtNum(pct, 2)}%)`;
  el.className = `delta-pill ${val >= 0 ? "pos" : "neg"}`;
}

function renderPayload(data) {
  if (!data) return;
  state.lastPayload = data;
  state.step = data.step || 50;

  // 1. Live Spot Rate
  document.getElementById("activeIndexLabel").textContent = data.active_index;
  document.getElementById("activeSpot").textContent = fmtNum(data.spot, 2);
  formatDeltaPill(document.getElementById("activeChange"), data.change, data.change_pct);

  // 2. Current Straddle
  const curS = data.current_straddle ?? data.atm_straddle ?? 0;
  document.getElementById("curStraddleVal").textContent = fmtNum(curS, 2);
  formatDeltaPill(
    document.getElementById("curStraddleChg"),
    data.current_straddle_chg,
    data.current_straddle_chg_pct
  );

  // 3. Next Straddle
  const nxtS = data.next_straddle ?? 0;
  document.getElementById("nxtStraddleVal").textContent = nxtS ? fmtNum(nxtS, 2) : "—";
  formatDeltaPill(
    document.getElementById("nxtStraddleChg"),
    data.next_straddle_chg,
    data.next_straddle_chg_pct
  );

  // 4. Diff (Next - Cur)
  const diffS = data.straddle_diff ?? 0;
  const diffSign = diffS >= 0 ? "+" : "";
  document.getElementById("diffStraddleVal").textContent = nxtS ? `${diffSign}${fmtNum(diffS, 2)}` : "—";
  formatDeltaPill(
    document.getElementById("diffStraddleChg"),
    data.straddle_diff_chg,
    data.straddle_diff_chg_pct
  );

  // 5. India VIX
  document.getElementById("vixLabel").textContent = data.vix ? fmtNum(data.vix, 2) : "—";
  formatDeltaPill(document.getElementById("vixChg"), data.vix_chg, data.vix_chg_pct);

  // 6. PCR Value
  const pcrVal = Number(data.pcr || 0);
  document.getElementById("pcrLabel").textContent = pcrVal ? pcrVal.toFixed(2) : "—";
  const pcrBadge = document.getElementById("pcrBadge");
  if (pcrVal >= 1.15) {
    pcrBadge.textContent = "Bullish";
    pcrBadge.className = "delta-pill pos";
  } else if (pcrVal > 0 && pcrVal <= 0.85) {
    pcrBadge.textContent = "Bearish";
    pcrBadge.className = "delta-pill neg";
  } else {
    pcrBadge.textContent = "Neutral";
    pcrBadge.className = "delta-pill neutral";
  }

  document.getElementById("clockDisplay").textContent = data.timestamp || "--:--:--";

  // Source badges (Sidebar + Topbar)
  const srcLabel = data.source === "fyers" ? "FYERS LIVE" : data.source === "nse" ? "NSE LIVE" : "SIM";
  const badge = document.getElementById("feedBadge");
  if (badge) {
    badge.className = `feed-badge ${data.source}`;
    badge.textContent = srcLabel;
  }

  const topPill = document.getElementById("topFeedPill");
  topPill.className = `top-feed-pill ${data.source}`;
  document.getElementById("topFeedText").textContent = srcLabel;

  const srcSelect = document.getElementById("sourceSelect");
  if (srcSelect.value !== data.configured_source) {
    srcSelect.value = data.configured_source;
  }
  const isAdmin = state.authSession ? Boolean(state.authSession.is_admin) : !(Boolean(data.public_view_mode) && !getAdminKey());
  const isPublicMode = !isAdmin;
  const fyersBtnEl = document.getElementById("fyersBtn");
  const usersBtnEl = document.getElementById("usersAccessBtn");
  const srcRowEl = document.getElementById("pmSourceRow");
  if (fyersBtnEl) fyersBtnEl.classList.toggle("hidden", isPublicMode);
  if (usersBtnEl) usersBtnEl.classList.toggle("hidden", isPublicMode);
  if (srcRowEl) srcRowEl.classList.toggle("hidden", isPublicMode);
  srcSelect.classList.toggle("hidden", isPublicMode);

  document.getElementById("fyersStatusDot").classList.toggle("ready", Boolean(data.fyers_ready));

  const alertBanner = document.getElementById("alertBanner");
  if (data.error) {
    alertBanner.textContent = "";
    const msgSpan = document.createElement("span");
    msgSpan.textContent = data.error;
    alertBanner.appendChild(msgSpan);
    const errLower = String(data.error).toLowerCase();
    if (errLower.includes("token") || errLower.includes("expired") || errLower.includes("fyers")) {
      if (isAdmin) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "alert-action-btn";
        btn.textContent = "Reconnect Fyers";
        btn.addEventListener("click", () => openFyersModal());
        alertBanner.appendChild(btn);
      } else if (state.authSession?.authenticated) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "alert-action-btn";
        btn.textContent = "Connect My Broker";
        btn.addEventListener("click", () => document.getElementById("userBrokerBtn")?.click());
        alertBanner.appendChild(btn);
      }
    }
    alertBanner.classList.remove("hidden");
  } else {
    alertBanner.classList.add("hidden");
  }

  renderWatchlist(data.watchlist || []);
  renderExpiries(data.expiries || [], data.selected_expiry);
  if (state.activeView === "optionchain") {
    loadFullOptionChain();
  }

  const m = data.matrices || {};

  renderMatrixTable("matrix-ratio-call", m.ratio?.call, "ratio", state.params.ratio_ratio, "ltp");
  renderMatrixTable("matrix-ratio-put", m.ratio?.put, "ratio", state.params.ratio_ratio, "ltp");
  renderMatrixTable("matrix-cb-call", m.custom_butterfly?.call, "custom_butterfly", state.params.c_bfly_ratio, "ltp");
  renderMatrixTable("matrix-cb-put", m.custom_butterfly?.put, "custom_butterfly", state.params.c_bfly_ratio, "ltp");
  renderMatrixTable("matrix-bwb-call", m.broken_wing_butterfly?.call, "broken_wing_butterfly", state.params.bwb_ratio, "ltp");
  renderMatrixTable("matrix-bwb-put", m.broken_wing_butterfly?.put, "broken_wing_butterfly", state.params.bwb_ratio, "ltp");

  const calStrat = state.params.cal_mode || "diagonal";
  renderMatrixTable("matrix-cal-call", m.calendar?.call, calStrat, "1:1", "near_ltp");
  renderMatrixTable("matrix-cal-put", m.calendar?.put, calStrat, "1:1", "near_ltp");

  const ifly = m.iron_fly || {};
  const expList = data.expiries || [];
  const w1ExpToken = expList[0]?.token || state.selectedExpiry || "";
  const w2ExpToken = expList[1]?.token || w1ExpToken;
  const w1Tab = document.getElementById("iflyW1Tab");
  const w2Tab = document.getElementById("iflyW2Tab");
  const shortExp = (lbl) => String(lbl || "").split(" - ")[0];
  if (w1Tab && ifly.week1_label) w1Tab.textContent = `W1: ${shortExp(ifly.week1_label)}`;
  if (w2Tab && ifly.week2_label) w2Tab.textContent = `W2: ${shortExp(ifly.week2_label)}`;
  const w1Meta = document.getElementById("iflyW1Meta");
  const w2Meta = document.getElementById("iflyW2Meta");
  if (w1Meta) w1Meta.textContent = `${ifly.week1_label || "-"} (${ifly.week1_dte || "-"})`;
  if (w2Meta) w2Meta.textContent = `${ifly.week2_label || "-"} (${ifly.week2_dte || "-"})`;
  const w1Str = document.getElementById("iflyW1Straddle");
  const w2Str = document.getElementById("iflyW2Straddle");
  if (w1Str) w1Str.textContent = `Straddle: ₹${fmtNum(ifly.week1_straddle, 2)}`;
  if (w2Str) w2Str.textContent = `Straddle: ₹${fmtNum(ifly.week2_straddle, 2)}`;

  const iflyMode = state.params.ifly_mode || "risk";
  renderMatrixTable("matrix-ifly-w1", ifly.week1, "iron_fly", iflyMode, "both_ltp", w1ExpToken);
  renderMatrixTable("matrix-ifly-w2", ifly.week2, "iron_fly", iflyMode, "both_ltp", w2ExpToken);

  const stg = m.straddle_strangle || {};
  renderStraddleTable("matrix-straddle", stg.straddle);
  renderStrangleTable("matrix-strangle", stg.strangle);
  applyOpenPositionHighlights();
  syncCellOrderPopoverLive(data);
  evaluateStrategyAlerts(data);

  populateCalendarExpiries(data.expiries || []);
  populateStrikeSelects(data.option_chain || [], data.atm_strike, m);

  if (data.journal_summary) {
    const js = data.journal_summary;
    const tCnt = js.total_trades || 0;
    const cntEl = document.getElementById("rjTradesCount");
    if (cntEl) cntEl.textContent = String(tCnt);
  }
}

function populateCalendarExpiries(expiries) {
  const pairSel = document.getElementById("calExpiryPair");
  if (!pairSel || !expiries.length) return;
  const sig = expiries.map((e) => e.token).join(",");
  if (pairSel.dataset.sig !== sig) {
    pairSel.dataset.sig = sig;
    const pairs = [];
    for (let i = 0; i < expiries.length; i += 1) {
      for (let j = i + 1; j < expiries.length; j += 1) {
        pairs.push({ near: expiries[i], far: expiries[j] });
      }
    }
    if (!pairs.length) {
      pairs.push({ near: expiries[0], far: expiries[0] });
    }
    const shortLbl = (lbl) => String(lbl || "").split(" - ")[0];
    pairSel.innerHTML = pairs
      .map((p) => `<option value="${p.near.token}|${p.far.token}">${shortLbl(p.near.label)} → ${shortLbl(p.far.label)}</option>`)
      .join("");
    state.params.cal_near_expiry = state.params.cal_near_expiry || pairs[0].near.token;
    state.params.cal_far_expiry = state.params.cal_far_expiry || pairs[0].far.token;
  }
  const combined = `${state.params.cal_near_expiry || ""}|${state.params.cal_far_expiry || ""}`;
  if (document.activeElement !== pairSel && combined !== "|") {
    pairSel.value = combined;
  }
}

function populateStrikeSelects(chain, atmStrike, matrices) {
  const centerByTarget = {
    ratio_call_offset: matrices?.ratio?.call?.center_strike ?? atmStrike,
    ratio_put_offset: matrices?.ratio?.put?.center_strike ?? atmStrike,
    cb_call_offset: matrices?.custom_butterfly?.call?.center_strike ?? atmStrike,
    cb_put_offset: matrices?.custom_butterfly?.put?.center_strike ?? atmStrike,
    bwb_call_offset: matrices?.broken_wing_butterfly?.call?.center_strike ?? atmStrike,
    bwb_put_offset: matrices?.broken_wing_butterfly?.put?.center_strike ?? atmStrike,
    cal_call_offset: matrices?.calendar?.call?.center_strike ?? atmStrike,
    cal_put_offset: matrices?.calendar?.put?.center_strike ?? atmStrike,
    ifly_offset: matrices?.iron_fly?.week1?.center_strike ?? atmStrike,
    straddle_offset: matrices?.straddle_strangle?.straddle?.center_strike ?? atmStrike,
    strangle_offset: matrices?.straddle_strangle?.strangle?.center_strike ?? atmStrike,
  };
  const strikes = chain.map((r) => r.strike);
  document.querySelectorAll(".strike-select").forEach((sel) => {
    const target = sel.dataset.target;
    const selectedCenter = String(centerByTarget[target] ?? atmStrike);
    const sig = `${strikes.join(",")}|${atmStrike}`;
    if (sel.dataset.sig !== sig) {
      sel.dataset.sig = sig;
      sel.innerHTML = strikes
        .map((k) => `<option value="${k}">${k}${k === atmStrike ? " ATM" : ""}</option>`)
        .join("");
    }
    if (document.activeElement !== sel && sel.value !== selectedCenter) {
      sel.value = selectedCenter;
    }
  });
}

function switchMainView(view) {
  state.activeView = view;
  document.querySelectorAll(".rail-tabs-week .rail-tab").forEach((b) => {
    b.classList.toggle("active", view === "sheets" && Number(b.dataset.week) === state.activeWeek);
  });
  const ocBtn = document.getElementById("railOptionChainBtn");
  if (ocBtn) ocBtn.classList.toggle("active", view === "optionchain");
  document.querySelectorAll(".rail-pos-subitem").forEach((b) => {
    b.classList.toggle("active", view === "positions" && b.dataset.posMode === state.positionsMode);
  });
  document.querySelectorAll(".rail-menu-item[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
  });
  document.querySelectorAll(".view-panel").forEach((p) => p.classList.toggle("active", p.id === `view-${view}`));
  if (view === "journal") loadJournal();
  if (view === "optionchain") loadFullOptionChain();
  if (view === "positions") loadPositions();
}

async function loadJournal() {
  const qs = new URLSearchParams({
    year: String(state.jYear),
    month: String(state.jMonth),
  });
  if (state.jFrom) qs.set("from_date", state.jFrom);
  if (state.jTo) qs.set("to_date", state.jTo);
  const res = await fetch(`/api/journal?${qs.toString()}`);
  if (!res.ok) return;
  state.journalData = await res.json();
  renderJournal();
}

function renderJournal() {
  const j = state.journalData;
  if (!j) return;

  // 1. Tradebook Heatmap (12 months)
  const tbEl = document.getElementById("tradebookMonths");
  tbEl.innerHTML = (j.tradebook_months || [])
    .map((m) => {
      const firstWd = m.days[0]?.weekday || 0;
      const blanks = Array(firstWd).fill(`<span class="tb-cell" style="opacity:0;pointer-events:none;"></span>`).join("");
      const cells = m.days
        .map((d) => {
          let cls = "";
          if (d.pnl !== null) {
            if (d.pnl > 5000) cls = "win2";
            else if (d.pnl > 0) cls = "win1";
            else if (d.pnl < -5000) cls = "loss2";
            else if (d.pnl < 0) cls = "loss1";
            else cls = "flat";
          }
          const tip = d.pnl !== null ? `${d.date}: ₹${fmtNum(d.pnl, 2)} (${d.count} trade${d.count > 1 ? "s" : ""})` : `${d.date}: No trades`;
          return `<span class="tb-cell ${cls}" title="${tip}"></span>`;
        })
        .join("");
      return `
        <div class="tb-month">
          <div class="tb-grid">${blanks}${cells}</div>
          <span class="tb-month-lbl">${m.label}</span>
        </div>
      `;
    })
    .join("");

  // 2. Monthly Calendar
  document.getElementById("jCalTitle").textContent = j.month_label;
  const calEl = document.getElementById("jCalGrid");
  const leadBlanks = Array(j.first_weekday || 0).fill(`<div></div>`).join("");
  const calDays = (j.calendar_days || [])
    .map((d) => {
      let cls = "";
      let pnlHtml = "";
      if (d.pnl !== null) {
        cls = d.pnl >= 0 ? "win" : "loss";
        const s = d.pnl >= 0 ? "+" : "";
        pnlHtml = `<span class="j-cal-day-pnl">${s}${fmtInt(d.pnl)}</span>`;
      }
      return `<div class="j-cal-day ${cls}"><span>${d.day}</span>${pnlHtml}</div>`;
    })
    .join("");
  calEl.innerHTML = leadBlanks + calDays;

  // 3. Statistics
  const st = j.statistics || {};
  const fmtStat = (v, isCurrency = true) => {
    if (v === null || v === undefined) return "—";
    const s = v > 0 ? "+" : "";
    return isCurrency ? `${s}₹${fmtNum(v, 2)}` : String(v);
  };
  const clsStat = (v) => (v === null || v === undefined ? "" : v >= 0 ? "pos-txt" : "neg-txt");
  const statItems = [
    { lbl: "Total P&L", val: fmtStat(st.total_pnl), cls: clsStat(st.total_pnl) },
    { lbl: "Total Trades", val: st.total_trades !== null ? `${st.total_trades}${st.win_rate !== null ? ` (${st.win_rate}% Win)` : ""}` : "—", cls: "" },
    { lbl: "Biggest Win", val: fmtStat(st.biggest_win), cls: st.biggest_win ? "pos-txt" : "" },
    { lbl: "Biggest Loss", val: fmtStat(st.biggest_loss), cls: st.biggest_loss ? "neg-txt" : "" },
    { lbl: "Avg. Winner", val: fmtStat(st.avg_winner), cls: st.avg_winner ? "pos-txt" : "" },
    { lbl: "Avg. Loser", val: fmtStat(st.avg_loser), cls: st.avg_loser ? "neg-txt" : "" },
    { lbl: "Risk to Reward", val: st.risk_to_reward !== null && st.risk_to_reward !== undefined ? `1 : ${st.risk_to_reward}` : "—", cls: "" },
    { lbl: "Avg. P&L", val: fmtStat(st.avg_pnl), cls: clsStat(st.avg_pnl) },
  ];
  document.getElementById("jStatsGrid").innerHTML = statItems
    .map(
      (it) => `
      <div class="j-stat-box">
        <div class="j-stat-lbl">${it.lbl}</div>
        <div class="j-stat-val ${it.cls}">${it.val}</div>
      </div>
    `
    )
    .join("");

  // 4. Trade Log table
  const trades = j.trades || [];
  document.getElementById("jLogCount").textContent = `${trades.length} entr${trades.length === 1 ? "y" : "ies"}`;
  document.getElementById("jTradesBody").innerHTML = trades.length
    ? trades
        .map((t) => {
          const cls = t.pnl >= 0 ? "pos-txt" : "neg-txt";
          const s = t.pnl >= 0 ? "+" : "";
          return `
            <tr>
              <td>${t.date}</td>
              <td class="mono" style="font-size:11px;white-space:nowrap;">${t.entry_time || "—"}</td>
              <td class="mono" style="font-size:11px;white-space:nowrap;">${t.exit_time || (String(t.notes || "").includes("[PAPER #") || String(t.notes || "").includes("[FYERS LIVE #") ? "OPEN" : "—")}</td>
              <td><strong>${t.symbol}</strong></td>
              <td>${t.strategy}</td>
              <td>${t.side}</td>
              <td>${t.qty}</td>
              <td>${fmtNum(t.entry_price, 2)}</td>
              <td>${fmtNum(t.exit_price, 2)}</td>
              <td class="${cls}">${s}₹${fmtNum(t.pnl, 2)}</td>
              <td style="text-align:left;max-width:200px;overflow:hidden;text-overflow:ellipsis;">${t.notes || "—"}</td>
              <td><button class="rwl-del j-del-trade" data-id="${t.id}" title="Delete trade">✕</button></td>
            </tr>
          `;
        })
        .join("")
    : `<tr><td colspan="12" style="text-align:center;color:var(--text-muted);padding:18px;">No trades logged yet. Click "+ New trade" above to add your first trade.</td></tr>`;
}

function setLeftSidebarCollapsed(collapsed) {
  state.leftCollapsed = Boolean(collapsed);
  localStorage.setItem("stratdesk_left_collapsed", state.leftCollapsed ? "1" : "0");
  document.getElementById("appShell").classList.toggle("left-collapsed", state.leftCollapsed);
  const openBtn = document.getElementById("leftRailOpenBtn");
  if (openBtn) openBtn.classList.toggle("hidden", !state.leftCollapsed);
}

function formatWlPrice(it) {
  const sym = (it.symbol || "").toUpperCase();
  const isUsd =
    it.kind === "GLOBAL_STOCK" ||
    it.kind === "CRYPTO" ||
    sym.endsWith("=F") ||
    sym === "EURUSD=X" ||
    sym === "GBPUSD=X";
  const isInr =
    it.kind === "INDIAN_STOCK" ||
    it.kind === "OPTION" ||
    sym.startsWith("MCX:") ||
    sym.endsWith("INR=X");
  const dec = it.ltp < 10 ? 4 : 2;
  const prefix = isUsd ? "$" : isInr ? "₹" : "";
  return `${prefix}${fmtNum(it.ltp, dec)}`;
}

const WL_BADGE_COLORS = ["#4f46e5", "#1d4ed8", "#0f766e", "#0284c7", "#059669", "#b45309", "#dc2626", "#7c3aed"];

function wlBadgeColor(label) {
  const s = String(label || "");
  let h = 0;
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return WL_BADGE_COLORS[h % WL_BADGE_COLORS.length];
}

function openSymbolChart(symbol, label = null, interval = "1D") {
  const sym = String(symbol || "").trim();
  if (!sym) return;
  const lbl = String(label || sym).trim();
  const qs = new URLSearchParams({ symbol: sym, label: lbl });
  if (interval && interval !== "1D") qs.set("interval", interval);
  window.open(`/chart?${qs.toString()}`, "_blank", "noopener");
}

function openStrategyChart(setup) {
  if (!setup) return;
  const overlay = document.getElementById("fullScreenChartOverlay");
  const frame = document.getElementById("fsChartFrame");
  const qs = new URLSearchParams({
    mode: "strategy",
    embedded: "1",
    interval: "5m",
    index: String(setup.index || state.activeIndex || "NIFTY"),
    strategy: String(setup.strategy || ""),
    side: String(setup.side || "CE"),
    strike: String(setup.strike ?? 0),
    width: String(setup.width ?? 0),
    ratio: String(setup.ratio || "1:2:1"),
    third_leg_offset: String(setup.third_leg_offset ?? 0),
    label: String(setup.title || "Strategy Chart"),
  });
  if (setup.near_expiry) qs.set("near_expiry", setup.near_expiry);
  if (setup.far_expiry) qs.set("far_expiry", setup.far_expiry);
  const url = `/chart?${qs.toString()}`;
  if (!overlay || !frame) {
    window.open(url, "_blank", "noopener");
    return;
  }
  frame.src = url;
  overlay.classList.remove("hidden");
  overlay.requestFullscreen?.().catch(() => {});
}

function closeStrategyChart() {
  const overlay = document.getElementById("fullScreenChartOverlay");
  const frame = document.getElementById("fsChartFrame");
  if (overlay) overlay.classList.add("hidden");
  if (frame && frame.src !== "about:blank") frame.src = "about:blank";
  if (document.fullscreenElement) {
    document.exitFullscreen?.().catch(() => {});
  }
}

function sendWsUpdate() {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.send(
      JSON.stringify({
        index: state.activeIndex,
        expiry: state.selectedExpiry,
        params: state.params,
      })
    );
  } else {
    fetchStateRest();
  }
}

async function fetchStateRest() {
  const qs = new URLSearchParams({
    index: state.activeIndex,
    params: JSON.stringify(state.params),
  });
  if (state.selectedExpiry) qs.set("expiry", state.selectedExpiry);
  const res = await fetch(`/api/state?${qs.toString()}`, { headers: adminHeaders() });
  if (res.ok) {
    renderPayload(await res.json());
  }
}

function connectWebSocket() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const k = getAdminKey();
  const wsUrl = k
    ? `${proto}://${location.host}/ws?admin_key=${encodeURIComponent(k)}`
    : `${proto}://${location.host}/ws`;
  const ws = new WebSocket(wsUrl);
  state.ws = ws;
  state.lastWsMessageAt = Date.now();

  ws.onopen = () => {
    state.lastWsMessageAt = Date.now();
    document.getElementById("wsDot").classList.add("connected");
    sendWsUpdate();
  };

  ws.onmessage = (evt) => {
    state.lastWsMessageAt = Date.now();
    try {
      const payload = JSON.parse(evt.data);
      renderPayload(payload);
    } catch (e) {
      console.error("WS parse error", e);
    }
  };

  ws.onclose = (evt) => {
    document.getElementById("wsDot").classList.remove("connected");
    if (evt && evt.code === 4401) {
      window.location.replace("/login");
      return;
    }
    setTimeout(connectWebSocket, 2000);
  };
}

// REST watchdog ensures live data never stalls even if proxy/browser sleeps WebSocket
setInterval(() => {
  const age = Date.now() - (state.lastWsMessageAt || 0);
  if (age > 6000) {
    fetchStateRest();
  }
  if (age > 18000 && (!state.ws || state.ws.readyState !== WebSocket.OPEN)) {
    connectWebSocket();
  }
}, 4000);

let _activeTradeSetup = null;
let _activeCellPopover = null;
const STRAT_ALERTS_KEY = "qm_strategy_alerts_v1";

function _loadStrategyAlerts() {
  try {
    const raw = JSON.parse(localStorage.getItem(STRAT_ALERTS_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch {
    return [];
  }
}

function _saveStrategyAlerts(list) {
  try {
    localStorage.setItem(STRAT_ALERTS_KEY, JSON.stringify(list));
  } catch {}
}

function _formatCellPopoverTitle(strategy, side, width, ratio) {
  const s = String(strategy || "").toLowerCase();
  const sd = String(side || "").toUpperCase();
  const sideWord = sd === "CE" ? "CALL" : sd === "PE" ? "PUT" : sd;
  if (s === "custom_butterfly" || s === "butterfly") return `${sideWord} BUTTERFLY (${ratio || "1:2:1"})`;
  if (s === "broken_wing_butterfly") return `${sideWord} BWB (${ratio || "1:2:1"})`;
  if (s === "ratio") return `${sideWord} RATIO (${ratio || "1:4"})`;
  if (s === "calendar") return `${sideWord} CALENDAR`;
  if (s === "diagonal") return `${sideWord} DIAGONAL`;
  if (s === "double_diagonal") return "DOUBLE DIAGONAL";
  if (s === "iron_fly") return "IRON FLY";
  if (s === "straddle") return `${sd} STRADDLE`;
  if (s === "strangle") return `${sd} STRANGLE (${width})`;
  return `${sideWord} ${s.replace(/_/g, " ").toUpperCase()}`;
}

function _cellSetupKey(setup) {
  if (!setup) return "";
  return [
    setup.index,
    setup.strategy,
    setup.side,
    setup.strike,
    setup.width,
    setup.ratio,
    setup.near_expiry || "",
  ].join("|");
}

function _computeSheetNetPrice(strategy, netUnit, width, ratio) {
  const s = String(strategy || "").toLowerCase();
  if (s === "calendar" || s === "diagonal" || s === "double_diagonal") {
    return -Number(netUnit || 0);
  }
  if (s === "iron_fly" && String(ratio || "").toLowerCase() === "risk") {
    return Number(netUnit || 0) - Number(width || 0);
  }
  if (s === "straddle" || s === "strangle") {
    return Math.abs(Number(netUnit || 0));
  }
  return Number(netUnit || 0);
}

function _positionCellPopover(pop, anchorRect) {
  const pad = 12;
  const popW = pop.offsetWidth || 282;
  const popH = pop.offsetHeight || 280;
  let left = anchorRect.right + 8;
  if (left + popW > window.innerWidth - pad) {
    left = anchorRect.left - popW - 8;
  }
  if (left < pad) {
    left = Math.max(pad, Math.min(anchorRect.left, window.innerWidth - popW - pad));
  }
  let top = anchorRect.top - 12;
  if (top + popH > window.innerHeight - pad) {
    top = window.innerHeight - popH - pad;
  }
  if (top < pad) top = pad;
  pop.style.left = `${Math.round(left)}px`;
  pop.style.top = `${Math.round(top)}px`;
}

function _highlightSelectedCell(setup) {
  document.querySelectorAll("#view-sheets td.val-cell.cop-cell-active").forEach((el) => {
    el.classList.remove("cop-cell-active");
  });
  if (!setup) return null;
  const cells = document.querySelectorAll("#view-sheets td.val-cell:not(.empty)");
  for (const c of cells) {
    if (
      c.dataset.strategy === setup.strategy &&
      c.dataset.side === setup.side &&
      Number(c.dataset.strike) === Number(setup.strike) &&
      Number(c.dataset.width) === Number(setup.width) &&
      String(c.dataset.ratio || "") === String(setup.ratio || "") &&
      String(c.dataset.nearExpiry || "") === String(setup.near_expiry || "")
    ) {
      c.classList.add("cop-cell-active");
      return c;
    }
  }
  return null;
}

function _renderPopoverAlertList() {
  const listEl = document.getElementById("copAlertActiveList");
  const btnEl = document.getElementById("copAlertBtn");
  if (!listEl || !_activeCellPopover) return;
  const key = _cellSetupKey(_activeCellPopover);
  const matching = _loadStrategyAlerts().filter((a) => a.key === key);
  if (btnEl) btnEl.classList.toggle("active", matching.length > 0);
  if (!matching.length) {
    listEl.innerHTML = "";
    return;
  }
  listEl.innerHTML = matching
    .map(
      (a) => `
      <div class="cop-alert-chip">
        <span>🔔 ${a.cond === "gte" ? ">=" : "<="} ${Number(a.target).toFixed(2)}</span>
        <button type="button" class="cop-alert-del" data-alert-id="${a.id}" title="Remove alert">✕</button>
      </div>`
    )
    .join("");
}

function _renderPopoverComparison(setup) {
  const lblEl = document.getElementById("copLeg1Lbl");
  const l1El = document.getElementById("copLeg1Val");
  const stEl = document.getElementById("copStratVal");
  const pctEl = document.getElementById("copPctVal");
  const ratioEl = document.getElementById("copRatioVal");
  if (!l1El || !stEl || !pctEl) return;

  const leg0 = Array.isArray(setup?.legs) && setup.legs.length ? setup.legs[0] : null;
  const leg1Price = leg0 ? Number(leg0.ltp || 0) : Number(setup?.leg1Ltp);
  const stratPrice = Number(setup?.netExact);

  if (lblEl) {
    lblEl.textContent = leg0 ? `1ST LEG (${leg0.strike}${leg0.option_type})` : "1ST LEG";
  }
  l1El.textContent = Number.isFinite(leg1Price) && leg0 ? `₹${leg1Price.toFixed(2)}` : "--";
  if (Number.isFinite(stratPrice)) {
    stEl.textContent = stratPrice.toFixed(2);
    stEl.classList.toggle("neg", stratPrice <= 0);
    stEl.classList.toggle("pos", stratPrice > 0);
  } else {
    stEl.textContent = "--";
    stEl.classList.remove("neg", "pos");
  }

  if (leg0 && Number.isFinite(leg1Price) && Math.abs(leg1Price) >= 0.01 && Number.isFinite(stratPrice)) {
    const pct = (stratPrice / leg1Price) * 100;
    pctEl.textContent = `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`;
    pctEl.classList.toggle("neg", pct <= 0);
    pctEl.classList.toggle("pos", pct > 0);
  } else {
    pctEl.textContent = "--";
    pctEl.classList.remove("neg", "pos");
  }

  if (ratioEl) {
    if (leg0 && Number.isFinite(leg1Price) && Number.isFinite(stratPrice) && Math.abs(stratPrice) >= 0.01) {
      const ratio = leg1Price / stratPrice;
      ratioEl.textContent = `${ratio.toFixed(2)}x`;
      ratioEl.classList.toggle("neg", ratio <= 0);
      ratioEl.classList.toggle("pos", ratio > 0);
    } else {
      ratioEl.textContent = "--";
      ratioEl.classList.remove("neg", "pos");
    }
  }
}

function closeCellOrderPopover() {
  const pop = document.getElementById("cellOrderPopover");
  if (pop) pop.classList.add("hidden");
  document.getElementById("copAlertPanel")?.classList.add("hidden");
  _activeCellPopover = null;
  _highlightSelectedCell(null);
}

function syncCellOrderPopoverLive(data) {
  const pop = document.getElementById("cellOrderPopover");
  if (!pop || pop.classList.contains("hidden") || !_activeCellPopover) return;
  if (String(data?.active_index || "").toUpperCase() !== String(_activeCellPopover.index || "").toUpperCase()) {
    closeCellOrderPopover();
    return;
  }
  if (Array.isArray(_activeCellPopover.legs) && _activeCellPopover.legs.length && !_activeCellPopover.near_expiry) {
    const chainRows = data?.option_chain || [];
    const priceEls = document.querySelectorAll("#copLegsList .cop-leg-price");
    _activeCellPopover.legs.forEach((leg, idx) => {
      if (!leg || leg.expiry_tag === "Far") return;
      const row = chainRows.find((r) => Number(r.strike) === Number(leg.strike));
      if (!row) return;
      const liveLtp = leg.option_type === "CE" ? Number(row.call_ltp) : Number(row.put_ltp);
      if (Number.isFinite(liveLtp) && liveLtp > 0) {
        leg.ltp = liveLtp;
        if (priceEls[idx]) priceEls[idx].textContent = `₹${liveLtp.toFixed(2)}`;
      }
    });
  }
  const activeCell = _highlightSelectedCell(_activeCellPopover);
  if (activeCell) {
    const rawVal = Number(activeCell.dataset.rawVal);
    if (Number.isFinite(rawVal)) {
      _activeCellPopover.netExact = rawVal;
      _activeCellPopover.netDisplay = activeCell.textContent.trim();
      const exactEl = document.getElementById("copNetExact");
      const roundEl = document.getElementById("copNetRounded");
      if (exactEl) exactEl.textContent = rawVal.toFixed(2);
      if (roundEl) roundEl.textContent = `(${activeCell.textContent.trim()})`;
    }
  }
  _renderPopoverComparison(_activeCellPopover);
}

function _playAlertChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(880, ctx.currentTime);
    osc.frequency.setValueAtTime(1174.66, ctx.currentTime + 0.11);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.36);
  } catch {}
}

function _showStrategyAlertToast(alertObj, liveVal) {
  const toast = document.getElementById("strategyAlertToast");
  if (!toast) return;
  const condTxt = alertObj.cond === "gte" ? ">=" : "<=";
  toast.innerHTML = `
    <div class="sat-row">
      <strong>🔔 ${alertObj.index} ${alertObj.title} @ ${alertObj.strike}</strong>
    </div>
    <div class="sat-row">
      <span>Live Price: <b>${Number(liveVal).toFixed(2)}</b> (Target ${condTxt} ${Number(alertObj.target).toFixed(2)})</span>
      <div class="sat-actions">
        <button type="button" class="sat-btn primary" id="satTradeBtn">Trade Basket</button>
        <button type="button" class="sat-btn" id="satDismissBtn">Dismiss</button>
      </div>
    </div>`;
  toast.classList.remove("hidden");
  _playAlertChime();
  document.getElementById("satDismissBtn")?.addEventListener("click", () => {
    toast.classList.add("hidden");
  });
  document.getElementById("satTradeBtn")?.addEventListener("click", () => {
    toast.classList.add("hidden");
    openPayoffInspector(
      alertObj.strategy,
      alertObj.side,
      alertObj.strike,
      alertObj.width,
      alertObj.ratio,
      alertObj.near_expiry || null
    );
  });
}

function evaluateStrategyAlerts(data) {
  const alerts = _loadStrategyAlerts();
  if (!alerts.length) return;
  const idx = String(data?.active_index || "").toUpperCase();
  const cells = document.querySelectorAll("#view-sheets td.val-cell:not(.empty)");
  const valMap = new Map();
  cells.forEach((c) => {
    const v = Number(c.dataset.rawVal);
    if (!Number.isFinite(v)) return;
    const k = [
      idx,
      c.dataset.strategy,
      c.dataset.side,
      Number(c.dataset.strike),
      Number(c.dataset.width),
      String(c.dataset.ratio || ""),
      String(c.dataset.nearExpiry || ""),
    ].join("|");
    valMap.set(k, v);
  });

  let changed = false;
  const remaining = [];
  for (const a of alerts) {
    if (!valMap.has(a.key)) {
      remaining.push(a);
      continue;
    }
    const liveVal = valMap.get(a.key);
    const hit = a.cond === "gte" ? liveVal >= Number(a.target) : liveVal <= Number(a.target);
    if (hit) {
      changed = true;
      _showStrategyAlertToast(a, liveVal);
    } else {
      remaining.push(a);
    }
  }
  if (changed) {
    _saveStrategyAlerts(remaining);
    _renderPopoverAlertList();
  }
}

async function openCellOrderPopover(cellEl) {
  const pop = document.getElementById("cellOrderPopover");
  if (!pop || !cellEl) return;

  const strategy = cellEl.dataset.strategy;
  const side = cellEl.dataset.side;
  const strike = Number(cellEl.dataset.strike);
  const width = Number(cellEl.dataset.width);
  const ratio = cellEl.dataset.ratio || "1:1";
  const nearExpiry = cellEl.dataset.nearExpiry || null;
  const rawCellAttr = cellEl.dataset.rawVal;
  const cellTextDisplay = cellEl.textContent.trim();
  const rect = cellEl.getBoundingClientRect();

  const setup = {
    index: state.activeIndex,
    strategy,
    side,
    strike,
    width,
    ratio,
    near_expiry: nearExpiry || state.params.cal_near_expiry || null,
    far_expiry: state.params.cal_far_expiry || null,
    third_leg_offset: Number(state.params.bwb_3rd_offset || 0),
    title: _formatCellPopoverTitle(strategy, side, width, ratio),
  };
  _activeCellPopover = setup;
  _highlightSelectedCell(setup);

  document.getElementById("copTitle").textContent = setup.title;
  document.getElementById("copSubtitle").textContent = `Symbol: ${setup.index} | Strike: ${strike}`;
  document.getElementById("copAlertPanel")?.classList.add("hidden");

  const initRaw = rawCellAttr !== undefined && rawCellAttr !== "" ? Number(rawCellAttr) : Number(cellTextDisplay);
  if (Number.isFinite(initRaw)) {
    setup.netExact = initRaw;
    setup.netDisplay = cellTextDisplay;
    document.getElementById("copNetExact").textContent = initRaw.toFixed(2);
    document.getElementById("copNetRounded").textContent = `(${cellTextDisplay})`;
  }
  document.getElementById("copLegsList").innerHTML =
    `<div class="cop-leg-row"><span class="muted-lbl">Loading legs...</span></div>`;
  _renderPopoverComparison(setup);
  _renderPopoverAlertList();

  pop.classList.remove("hidden");
  _positionCellPopover(pop, rect);

  const qs = new URLSearchParams({
    index: setup.index,
    strategy,
    side,
    strike: String(strike),
    width: String(width),
    ratio,
    third_leg_offset: String(setup.third_leg_offset),
    lots: "1",
    include_margin: "false",
  });
  if (setup.near_expiry) qs.set("near_expiry", setup.near_expiry);
  if (setup.far_expiry) qs.set("far_expiry", setup.far_expiry);

  try {
    const res = await fetch(`/api/payoff?${qs.toString()}`, { headers: adminHeaders() });
    if (!res.ok) return;
    const p = await res.json();
    if (!_activeCellPopover || _cellSetupKey(_activeCellPopover) !== _cellSetupKey(setup)) return;
    setup.legs = p.legs || [];

    const expTags = new Set(setup.legs.map((l) => l.expiry_tag).filter(Boolean));
    const hasMixedExp = expTags.size > 1;
    document.getElementById("copLegsList").innerHTML = setup.legs
      .map((l) => {
        const actCls = l.action === "BUY" ? "buy" : "sell";
        const expTagHtml = hasMixedExp && l.expiry_tag ? `<span class="cop-leg-exp">${l.expiry_tag}</span>` : "";
        return `
          <div class="cop-leg-row">
            <span class="cop-leg-label ${actCls}">${l.action} ${l.qty}x ${l.strike} ${l.option_type}${expTagHtml}</span>
            <span class="cop-leg-price">₹${Number(l.ltp || 0).toFixed(2)}</span>
          </div>`;
      })
      .join("");

    const netVal =
      Number.isFinite(initRaw)
        ? initRaw
        : _computeSheetNetPrice(strategy, p.net_credit_unit, width, ratio);
    const roundedStr = cellTextDisplay && cellTextDisplay !== "-" ? cellTextDisplay : String(Math.round(netVal));
    setup.netExact = netVal;
    setup.netDisplay = roundedStr;
    document.getElementById("copNetExact").textContent = netVal.toFixed(2);
    document.getElementById("copNetRounded").textContent = `(${roundedStr})`;
    _renderPopoverComparison(setup);
    _positionCellPopover(pop, rect);
  } catch (err) {
    console.warn("Compact popover fetch failed", err);
  }
}

async function openPayoffInspector(
  strategy,
  side,
  strike,
  width,
  ratio,
  nearExpiryOverride = null,
  keepControls = false
) {
  if (!keepControls) {
    const lotsEl = document.getElementById("ptLotsInput");
    if (lotsEl) lotsEl.value = "1";
    const otypeEl = document.getElementById("ptOrderType");
    if (otypeEl) otypeEl.value = "MARKET";
    document.getElementById("obPayoffDrawer")?.classList.add("hidden");
    document.getElementById("payoffConfirmBox")?.classList.add("hidden");
    const stEl = document.getElementById("payoffTradeStatus");
    if (stEl) {
      stEl.classList.add("hidden");
      stEl.classList.remove("error");
      stEl.textContent = "";
    }
  }

  const prevTargetEdited = Boolean(keepControls && _activeTradeSetup?.targetEdited);
  const lots = Math.max(1, Math.min(100, parseInt(document.getElementById("ptLotsInput")?.value || "1", 10) || 1));
  const productType = document.getElementById("ptProductType")?.value || "MARGIN";

  _activeTradeSetup = {
    index: state.activeIndex,
    strategy,
    side,
    strike,
    width,
    ratio,
    near_expiry: nearExpiryOverride || state.params.cal_near_expiry || null,
    far_expiry: state.params.cal_far_expiry || null,
    third_leg_offset: Number(state.params.bwb_3rd_offset || 0),
    targetEdited: prevTargetEdited,
  };

  const qs = new URLSearchParams({
    index: _activeTradeSetup.index,
    strategy,
    side,
    strike: String(strike),
    width: String(width),
    ratio,
    third_leg_offset: String(_activeTradeSetup.third_leg_offset),
    lots: String(lots),
    product_type: productType,
  });
  if (_activeTradeSetup.near_expiry) qs.set("near_expiry", _activeTradeSetup.near_expiry);
  if (_activeTradeSetup.far_expiry) qs.set("far_expiry", _activeTradeSetup.far_expiry);

  const res = await fetch(`/api/payoff?${qs.toString()}`, { headers: adminHeaders() });
  if (!res.ok) return;
  const p = await res.json();
  _activeTradeSetup.lastPayoff = p;

  const sideWord = side === "CE" ? "CALL" : side === "PE" ? "PUT" : side;
  const stratClean = strategy.replace(/_/g, " ").toUpperCase();
  const titleBadge = strategy === "custom_butterfly" ? "BUY" : side;
  document.getElementById("payoffTitle").textContent =
    `${sideWord === "CALL" || sideWord === "PUT" ? sideWord : p.index_key} ${stratClean} (${p.ratio}) [${titleBadge}]`;
  document.getElementById("payoffSubtitle").textContent =
    `Hedge-First Execution (BUY legs execute before SELL legs) · ${p.index_key} Spot ${fmtNum(p.spot)} | ${lots} Lot(s) = ${p.lot_size * lots} Qty`;

  const marginLive = p.margin_source === "fyers_live";
  const marginTag = `<span class="kpi-tag ${marginLive ? "" : "est"}">${marginLive ? "FYERS LIVE" : "EST. HEDGE"}</span>`;
  const savedTxt = p.margin_benefit > 0 ? `🛡️ Saved ₹${fmtInt(p.margin_benefit)}` : "Direct / Unhedged";

  const riskVal =
    p.max_loss_lot === "Unlimited"
      ? "Unlimited"
      : p.max_loss_lot >= 0
      ? "₹0 (Credit)"
      : "₹" + fmtInt(Math.abs(p.max_loss_lot));
  const rewardVal = p.max_profit_lot === "Unlimited" ? "Unlimited" : "₹" + fmtInt(p.max_profit_lot);
  const availTxt =
    p.available_margin !== null && p.available_margin !== undefined
      ? "₹" + fmtInt(p.available_margin)
      : "Connect FYERS";
  const availCls =
    p.available_margin !== null && p.available_margin !== undefined
      ? p.available_margin >= p.required_margin
        ? "green"
        : "debit"
      : "";

  // Display BUY legs first so user sees exact hedge execution order
  const orderedLegs = [...(p.legs || [])].sort((a, b) => (a.action === "BUY" ? 0 : 1) - (b.action === "BUY" ? 0 : 1));
  let estSellVal = 0;
  let estTotalVal = 0;
  document.getElementById("payoffLegsBody").innerHTML = orderedLegs
    .map((l, idxLeg) => {
      const isBuy = l.action === "BUY";
      const totalQ = l.total_qty || l.qty * p.lot_size * lots;
      const ltp = Number(l.ltp || 0);
      const estVal = Math.round(totalQ * ltp);
      estTotalVal += estVal;
      if (!isBuy) estSellVal += estVal;
      const ordTag = isBuy
        ? `<span class="obx-ord-tag hedge">#${idxLeg + 1} 🛡️ Hedge</span>`
        : `<span class="obx-ord-tag short">#${idxLeg + 1} ⚡ Short</span>`;
      const sidePill = `<span class="obx-side-pill ${isBuy ? "buy" : "sell"}">${l.action}</span>`;
      return `
        <tr>
          <td>${ordTag}</td>
          <td>${sidePill}</td>
          <td><span class="obx-contract-name" title="${l.symbol}">${p.index_key} ${l.strike} ${l.option_type}</span></td>
          <td class="num"><strong>${fmtInt(totalQ)}</strong></td>
          <td class="num">₹${ltp.toFixed(2)}</td>
          <td class="num">₹${fmtInt(estVal)}</td>
        </tr>
      `;
    })
    .join("");

  // Estimated statutory NSE/BSE option charges (₹20/leg brokerage + STT + exchange + SEBI + 18% GST)
  const brokerage = orderedLegs.length * 20;
  const exchTxn = estTotalVal * 0.0003503;
  const stt = estSellVal * 0.001;
  const sebi = estTotalVal * 0.000001;
  const gst = (brokerage + exchTxn) * 0.18;
  const estCharges = Math.max(0, brokerage + exchTxn + stt + sebi + gst);
  const reqMargin = Number(p.required_margin || 0);

  const livePts = Number(p.net_credit_unit || 0);
  const tgtInp = document.getElementById("ptTargetPts");
  const liveLbl = document.getElementById("ptLivePtsLbl");
  const resetBtn = document.getElementById("ptResetTarget");
  if (liveLbl) liveLbl.textContent = livePts.toFixed(2);
  if (tgtInp && (!keepControls || !_activeTradeSetup.targetEdited)) {
    tgtInp.value = livePts.toFixed(2);
    _activeTradeSetup.targetEdited = false;
  }
  if (resetBtn) {
    resetBtn.classList.toggle("is-target", Boolean(_activeTradeSetup.targetEdited));
  }

  const netSign = p.net_credit_lot >= 0 ? "+" : "-";
  const netCls = p.net_credit_lot >= 0 ? "credit" : "debit";
  const netWord = p.net_credit_lot >= 0 ? "Credit" : "Debit";

  document.getElementById("payoffKpis").innerHTML = `
    <div class="obx-sum-cell">
      <div class="obx-sum-lbl">COMBINED STRATEGY PRICE</div>
      <div class="obx-sum-val ${netCls}">${netSign}₹${fmtInt(Math.abs(p.net_credit_lot))} <span style="font-size:11px;font-weight:600;color:#cbd5e1;">(${netWord} ₹${Math.abs(livePts).toFixed(2)}/unit)</span></div>
    </div>
    <div class="obx-sum-cell">
      <div class="obx-sum-lbl">MARGIN BLOCKED (AFTER EXEC) ${marginTag}</div>
      <div class="obx-sum-val amber">₹${fmtNum(reqMargin, 2)}</div>
      <div class="obx-sum-sub">Risk : Reward ${p.risk_reward_text || "—"}</div>
    </div>
    <div class="obx-sum-cell">
      <div class="obx-sum-lbl">MARGIN REQUIRED (+ CHARGES)</div>
      <div class="obx-sum-val">₹${fmtNum(reqMargin + estCharges, 2)} <span class="cyan" style="font-size:11.5px;">+ ₹${estCharges.toFixed(2)}</span></div>
    </div>
    <div class="obx-sum-cell">
      <div class="obx-sum-lbl">HEDGE MARGIN BENEFIT</div>
      <div class="obx-sum-val cyan">${savedTxt}</div>
    </div>
    <div class="obx-sum-cell">
      <div class="obx-sum-lbl">AVAILABLE FYERS MARGIN</div>
      <div class="obx-sum-val ${availCls}">${availTxt}</div>
      <div class="obx-sum-sub">${p.can_trade_live ? "Ready for 1-click FYERS basket" : "Connect FYERS API to execute live"}</div>
    </div>
    <div class="obx-sum-cell">
      <div class="obx-sum-lbl">MAX REWARD / MAX RISK (${lots} LOT)</div>
      <div class="obx-sum-val green">${rewardVal} <span style="color:#94a3b8;">/</span> <span style="color:#f87171;">${riskVal}</span></div>
      <div class="obx-sum-sub">BE: ${(p.breakevens || []).join(", ") || "—"}</div>
    </div>
  `;

  const routeSel = document.getElementById("ptBrokerRoute");
  if (routeSel) {
    routeSel.innerHTML = p.can_trade_live
      ? `<option value="fyers">FYERS Live (Direct / Auto Relay)</option>`
      : `<option value="paper">Paper Simulator (FYERS Disconnected)</option>`;
  }

  const curBanner = document.getElementById("ptModeBanner");
  const isLiveModeUi = !document.getElementById("ptModePaper")?.classList.contains("active");
  if (curBanner && isLiveModeUi && typeof window._renderObxLiveBanner === "function") {
    window._renderObxLiveBanner(Boolean(p.can_trade_live));
  }

  drawPayoffSvg(p.curve, p.spot, p.breakevens);

  document.getElementById("payoffModal").classList.remove("hidden");
}

function buildPayoffSvgInner(curve, spot, breakevens, opts = {}) {
  if (!Array.isArray(curve) || !curve.length) return "";
  const W = opts.w || 720;
  const H = opts.h || 260;
  const compact = Boolean(opts.compact);
  const pad = opts.pad || (compact ? { l: 4, r: 4, t: 3, b: 3 } : { l: 58, r: 16, t: 18, b: 24 });
  const innerW = Math.max(10, W - pad.l - pad.r);
  const innerH = Math.max(10, H - pad.t - pad.b);

  const xs = curve.map((c) => Number(c.spot || 0));
  const ys = curve.map((c) => Number(c.pnl_lot || 0));
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys, -100);
  const maxY = Math.max(...ys, 100);
  const spanY = maxY - minY || 1;

  const sx = (x) => pad.l + ((x - minX) / (maxX - minX || 1)) * innerW;
  const sy = (y) => pad.t + ((maxY - y) / spanY) * innerH;
  const yZero = sy(0);
  const pts = curve.map((c) => `${sx(c.spot).toFixed(1)},${sy(c.pnl_lot).toFixed(1)}`).join(" ");
  const clipId = opts.clipId || `po_${Math.random().toString(36).slice(2, 9)}`;
  const areaPts = `${sx(xs[0]).toFixed(1)},${yZero.toFixed(1)} ${pts} ${sx(xs[xs.length - 1]).toFixed(1)},${yZero.toFixed(1)}`;

  if (compact) {
    return `
      <defs>
        <clipPath id="${clipId}_up"><rect x="${pad.l}" y="0" width="${innerW}" height="${Math.max(0, yZero).toFixed(1)}" /></clipPath>
        <clipPath id="${clipId}_dn"><rect x="${pad.l}" y="${yZero.toFixed(1)}" width="${innerW}" height="${Math.max(0, H - yZero).toFixed(1)}" /></clipPath>
      </defs>
      <polygon points="${areaPts}" fill="rgba(16,185,129,0.28)" clip-path="url(#${clipId}_up)" />
      <polygon points="${areaPts}" fill="rgba(239,68,68,0.28)" clip-path="url(#${clipId}_dn)" />
      <line x1="${pad.l}" y1="${yZero.toFixed(1)}" x2="${W - pad.r}" y2="${yZero.toFixed(1)}" stroke="#64748b" stroke-width="0.9" stroke-dasharray="2,2" />
      <polyline fill="none" stroke="#10b981" stroke-width="1.6" points="${pts}" clip-path="url(#${clipId}_up)" />
      <polyline fill="none" stroke="#ef4444" stroke-width="1.6" points="${pts}" clip-path="url(#${clipId}_dn)" />
    `;
  }

  let spotHtml = "";
  if (spot && spot >= minX && spot <= maxX) {
    const xSpot = sx(spot);
    spotHtml = `
      <line x1="${xSpot.toFixed(1)}" y1="${pad.t}" x2="${xSpot.toFixed(1)}" y2="${H - pad.b}" stroke="#3b82f6" stroke-width="1.2" stroke-dasharray="3,3"/>
      <text x="${xSpot.toFixed(1)}" y="${pad.t - 4}" fill="#3b82f6" font-size="9.5" font-weight="600" text-anchor="middle">Spot ${fmtInt(spot)}</text>
    `;
  }

  let beLines = "";
  for (const be of breakevens || []) {
    if (be < minX || be > maxX) continue;
    const xBe = sx(be);
    beLines += `<line x1="${xBe.toFixed(1)}" y1="${pad.t}" x2="${xBe.toFixed(1)}" y2="${H - pad.b}" stroke="#f59e0b" stroke-dasharray="3,3" stroke-width="1"/>`;
    beLines += `<text x="${xBe.toFixed(1)}" y="${H - 6}" fill="#f59e0b" font-size="9.5" font-weight="600" text-anchor="middle">BE ${fmtInt(be)}</text>`;
  }

  return `
    <defs>
      <clipPath id="${clipId}_up"><rect x="${pad.l}" y="0" width="${innerW}" height="${Math.max(0, yZero).toFixed(1)}" /></clipPath>
      <clipPath id="${clipId}_dn"><rect x="${pad.l}" y="${yZero.toFixed(1)}" width="${innerW}" height="${Math.max(0, H - yZero).toFixed(1)}" /></clipPath>
    </defs>
    <polygon points="${areaPts}" fill="rgba(16,185,129,0.18)" clip-path="url(#${clipId}_up)" />
    <polygon points="${areaPts}" fill="rgba(239,68,68,0.18)" clip-path="url(#${clipId}_dn)" />
    <line x1="${pad.l}" y1="${yZero.toFixed(1)}" x2="${W - pad.r}" y2="${yZero.toFixed(1)}" stroke="#64748b" stroke-width="1.1" stroke-dasharray="4,4"/>
    ${spotHtml}
    ${beLines}
    <polyline fill="none" stroke="#10b981" stroke-width="2.2" points="${pts}" clip-path="url(#${clipId}_up)" />
    <polyline fill="none" stroke="#ef4444" stroke-width="2.2" points="${pts}" clip-path="url(#${clipId}_dn)" />
    <text x="${pad.l - 6}" y="${pad.t + 8}" fill="#10b981" font-size="9.5" font-weight="700" text-anchor="end">₹${fmtInt(maxY)}</text>
    <text x="${pad.l - 6}" y="${yZero + 3}" fill="#64748b" font-size="9.5" text-anchor="end">0</text>
    <text x="${pad.l - 6}" y="${H - pad.b}" fill="#ef4444" font-size="9.5" font-weight="700" text-anchor="end">₹${fmtInt(minY)}</text>
  `;
}

function drawPayoffSvg(curve, spot, breakevens) {
  const svg = document.getElementById("payoffSvg");
  if (!svg) return;
  svg.innerHTML = buildPayoffSvgInner(curve, spot, breakevens, { w: 720, h: 260, clipId: "modal_po" });
}

async function loadFullOptionChain() {
  const qs = new URLSearchParams({ symbol: state.ocSymbol });
  if (state.ocExpiry) qs.set("expiry", state.ocExpiry);
  const res = await fetch(`/api/optionchain?${qs.toString()}`);
  if (!res.ok) return;
  state.ocData = await res.json();
  renderFullOptionChain();
}

function renderFullOptionChain() {
  const d = state.ocData;
  if (!d) return;

  // Populate symbol catalog dropdown
  const symSel = document.getElementById("ocSymbolSelect");
  const cat = d.symbols_catalog || [];
  const catSig = cat.map((c) => c.value).join(",");
  if (symSel.dataset.sig !== catSig) {
    symSel.dataset.sig = catSig;
    symSel.innerHTML = cat
      .map((c) => `<option value="${c.value}">${c.label}</option>`)
      .join("");
  }
  if (cat.some((c) => c.value === state.ocSymbol)) {
    symSel.value = state.ocSymbol;
  }

  // Populate all expiries dropdown
  const expSel = document.getElementById("ocExpirySelect");
  const exps = d.expiries || [];
  const expSig = `${d.symbol}|${exps.map((e) => e.token).join(",")}`;
  if (expSel.dataset.sig !== expSig) {
    expSel.dataset.sig = expSig;
    expSel.innerHTML = exps
      .map((e) => `<option value="${e.token}">${e.label}</option>`)
      .join("");
  }
  const activeE = exps.find((e) => e.label === d.selected_expiry);
  if (activeE && document.activeElement !== expSel) {
    expSel.value = activeE.token;
    state.ocExpiry = activeE.token;
  }

  const allStrikes = d.strikes || [];
  document.getElementById("ocTitleLabel").textContent = `${d.symbol} Live Option Chain (${d.source.toUpperCase()})`;
  document.getElementById("ocStrikeCountBadge").textContent = `${allStrikes.length} Strikes`;
  document.getElementById("ocAllCnt").textContent = String(allStrikes.length);
  document.getElementById("ocActiveTag").textContent = String(allStrikes.length);

  document.getElementById("ocSpotVal").textContent = `₹${fmtNum(d.spot, 2)}`;
  document.getElementById("ocAtmVal").textContent = String(d.atm_strike);
  document.getElementById("ocStraddleVal").textContent = `₹${fmtNum(d.atm_straddle, 2)}`;
  document.getElementById("ocExpiryVal").textContent = d.selected_expiry;
  document.getElementById("ocSourceChip").textContent = `FEED: ${d.source.toUpperCase()}`;

  let rows = allStrikes;
  if (state.ocRange === "atm12") {
    const idx = allStrikes.findIndex((r) => r.strike === d.atm_strike);
    const mid = idx >= 0 ? idx : Math.floor(allStrikes.length / 2);
    rows = allStrikes.slice(Math.max(0, mid - 6), mid + 7);
  }

  document.getElementById("ocTableBody").innerHTML = rows
    .map((r) => {
      const isAtm = r.strike === d.atm_strike;
      const ceChgCls = r.call_chg >= 0 ? "pos-txt" : "neg-txt";
      const peChgCls = r.put_chg >= 0 ? "pos-txt" : "neg-txt";
      const ceS = r.call_chg >= 0 ? "+" : "";
      const peS = r.put_chg >= 0 ? "+" : "";
      return `
        <tr class="${isAtm ? "oc-atm-row" : ""}" data-strike="${r.strike}">
          <td>${fmtInt(r.call_oi)}</td>
          <td>${r.call_oich >= 0 ? "+" : ""}${fmtInt(r.call_oich)}</td>
          <td>${fmtInt(r.call_volume)}</td>
          <td>${r.call_iv ? r.call_iv.toFixed(1) + "%" : "-"}</td>
          <td>${r.call_delta.toFixed(2)}</td>
          <td class="${ceChgCls}">${ceS}${r.call_chg.toFixed(2)}</td>
          <td class="oc-bid">₹${r.call_bid.toFixed(2)}</td>
          <td class="oc-ask">₹${r.call_ask.toFixed(2)}</td>
          <td class="oc-ltp-ce">₹${r.call_ltp.toFixed(2)}</td>
          <td class="oc-strike-cell">${r.strike}</td>
          <td class="oc-ltp-pe">₹${r.put_ltp.toFixed(2)}</td>
          <td class="oc-bid">₹${r.put_bid.toFixed(2)}</td>
          <td class="oc-ask">₹${r.put_ask.toFixed(2)}</td>
          <td class="${peChgCls}">${peS}${r.put_chg.toFixed(2)}</td>
          <td>${r.put_delta.toFixed(2)}</td>
          <td>${r.put_iv ? r.put_iv.toFixed(1) + "%" : "-"}</td>
          <td>${fmtInt(r.put_volume)}</td>
          <td>${r.put_oich >= 0 ? "+" : ""}${fmtInt(r.put_oich)}</td>
          <td>${fmtInt(r.put_oi)}</td>
        </tr>
      `;
    })
    .join("");
}

async function loadAuthSession() {
  try {
    const res = await fetch("/api/auth/session", { headers: adminHeaders() });
    if (!res.ok) return;
    const s = await res.json();
    state.authSession = s;
    const chip = document.getElementById("authUserChip");
    const emailEl = document.getElementById("authUserEmail");
    const dispNameEl = document.getElementById("profileDisplayName");
    const shortNameEl = document.getElementById("profileShortName");
    const avatarEl = document.getElementById("profileAvatar");
    const pwBtn = document.getElementById("changePwBtn");

    if (chip) chip.classList.toggle("hidden", !s.authenticated);
    if (s.authenticated && s.user) {
      const displayName = s.user.name || s.user.email.split("@")[0] || "Trader";
      const parts = displayName.trim().split(/\s+/);
      const initials =
        parts.length >= 2
          ? `${parts[0][0]}${parts[1][0]}`.toUpperCase()
          : displayName.slice(0, 2).toUpperCase();
      if (dispNameEl) dispNameEl.textContent = displayName;
      if (shortNameEl) shortNameEl.textContent = s.user.email.split("@")[0] || displayName;
      if (emailEl) emailEl.textContent = s.user.email;
      if (avatarEl) avatarEl.textContent = initials || "QM";
    } else {
      if (dispNameEl) dispNameEl.textContent = "Quantminds Desk";
      if (shortNameEl) shortNameEl.textContent = "Local Host";
      if (emailEl) emailEl.textContent = `${location.host} (Host Server)`;
      if (avatarEl) avatarEl.textContent = "QM";
    }

    if (pwBtn) {
      pwBtn.classList.toggle("hidden", !s.authenticated);
      const pwTxt = pwBtn.querySelector(".pm-txt");
      if (s.user && pwTxt) {
        pwTxt.textContent = s.user.has_password ? "Change Password" : "Set Password";
      }
    }
    if (
      s.authenticated &&
      s.user &&
      !s.user.has_password &&
      !sessionStorage.getItem("qm_skip_pw_prompt")
    ) {
      sessionStorage.setItem("qm_skip_pw_prompt", "1");
      const sub = document.getElementById("cpwEmailSub");
      if (sub) sub.textContent = `Account: ${s.user.email} — Create a password so you don't need a 6-digit code next time.`;
      document.getElementById("changePasswordModal")?.classList.remove("hidden");
    }
    const isAdmin = Boolean(s.is_admin);
    document.getElementById("fyersBtn")?.classList.toggle("hidden", !isAdmin);
    document.getElementById("usersAccessBtn")?.classList.toggle("hidden", !isAdmin);
    document.getElementById("pmSourceRow")?.classList.toggle("hidden", !isAdmin);
    document.getElementById("sourceSelect")?.classList.toggle("hidden", !isAdmin);
    const ubBtn = document.getElementById("userBrokerBtn");
    const ubDot = document.getElementById("userBrokerDot");
    if (ubBtn) ubBtn.classList.toggle("hidden", !s.authenticated);
    if (ubDot) ubDot.classList.toggle("ready", Boolean(s.user?.broker?.live_feed_active));
  } catch (err) {
    console.warn("Auth session check failed", err);
  }
}

function renderUsersTable(payload) {
  const gateChk = document.getElementById("authRequireToggle");
  const adminInp = document.getElementById("authAdminEmailInput");
  const siteInp = document.getElementById("authSiteUrlInput");
  const smtpBadge = document.getElementById("authSmtpBadge");
  if (gateChk) gateChk.checked = Boolean(payload.require_auth);
  if (adminInp && payload.admin_email) adminInp.value = payload.admin_email;
  if (siteInp && payload.site_url) siteInp.value = payload.site_url;
  if (smtpBadge) {
    smtpBadge.textContent = payload.smtp_configured ? "SMTP Email Active" : "Manual Invite Links";
    smtpBadge.className = `delta-pill ${payload.smtp_configured ? "pos" : "neutral"}`;
  }

  const tbody = document.getElementById("usersTableBody");
  if (!tbody) return;
  const list = payload.users || [];
  if (!list.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted-lbl" style="text-align:center;padding:16px;">No authorized emails added yet. Enter a user's email above to grant access.</td></tr>`;
    return;
  }
  tbody.innerHTML = list
    .map((u) => {
      const statusCls = u.active ? "pos" : "neg";
      const statusTxt = u.active ? "ACTIVE" : "REVOKED";
      const toggleTxt = u.active ? "Revoke" : "Restore";
      return `
        <tr>
          <td>
            <strong>${u.email}</strong>
            <div class="muted-lbl" style="font-size:10px;">${u.name || ""}${u.last_login_at ? ` · Last login: ${u.last_login_at.slice(0, 10)}` : ""}</div>
          </td>
          <td><span class="delta-pill ${u.role === "admin" ? "pos" : "neutral"}">${u.role.toUpperCase()}</span></td>
          <td><span class="delta-pill ${statusCls}">${statusTxt}</span></td>
          <td class="mono"><strong>${u.passcode}</strong> <button type="button" class="u-mini-btn u-copy-code" data-code="${u.passcode}" title="Copy 6-digit code">Copy</button></td>
          <td><button type="button" class="u-mini-btn u-copy-invite" data-url="${u.invite_url}">Copy Invite Link</button></td>
          <td style="white-space:nowrap;">
            <button type="button" class="u-mini-btn u-toggle-active" data-email="${u.email}" data-next="${u.active ? "0" : "1"}">${toggleTxt}</button>
            <button type="button" class="u-mini-btn danger u-del-user" data-email="${u.email}" title="Remove User">🗑</button>
          </td>
        </tr>
      `;
    })
    .join("");
}

async function openUsersModal() {
  const fb = document.getElementById("usersFeedback");
  if (fb) fb.classList.add("hidden");
  document.getElementById("usersModal")?.classList.remove("hidden");
  const res = await fetch("/api/admin/users", { headers: adminHeaders() });
  if (res.ok) {
    renderUsersTable(await res.json());
  } else if (fb) {
    fb.classList.remove("hidden");
    fb.classList.add("error");
    fb.textContent = "Admin authorization required to manage users.";
  }
}

async function openFyersModal() {
  const res = await fetch("/api/config", { headers: adminHeaders() });
  if (res.ok) {
    const cfg = await res.json();
    document.getElementById("fyersAppId").value = cfg.fyers_app_id || "";
    document.getElementById("fyersRedirectUri").value =
      cfg.fyers_redirect_uri || `${location.origin}/api/fyers/callback`;
    document.getElementById("pollInterval").value = cfg.poll_interval_seconds || 1.5;
    const pinEl = document.getElementById("fyersPin");
    if (pinEl) {
      pinEl.value = "";
      pinEl.placeholder = cfg.fyers_pin_set
        ? "PIN saved (auto daily renewal active)"
        : "4-digit PIN (enables auto daily renewal)";
    }
    const pxEl = document.getElementById("fyersOrderProxyUrl");
    if (pxEl) {
      pxEl.value = "";
      pxEl.placeholder = cfg.fyers_order_proxy_set
        ? "Static order proxy saved (leave blank to keep)"
        : "Leave blank unless routing orders via a static proxy";
    }
  }
  const ipInfo = document.getElementById("fyersOutboundInfo");
  if (ipInfo) {
    ipInfo.textContent = "Checking server outbound IP & Order Relay...";
    try {
      const rIp = await fetch("/api/fyers/outbound-ip", { headers: adminHeaders() });
      if (rIp.ok) {
        const d = await rIp.json();
        const relayTxt = d.relay_connected
          ? `🟢 Local Order Relay Active (${d.relay_ip || "PC"})`
          : "⚪ Local Relay Offline (run local server to auto-relay orders)";
        ipInfo.innerHTML = `Server Outbound IP: <strong class="mono">${d.outbound_ip || "—"}</strong> (whitelist at <a href="https://myapi.fyers.in/dashboard" target="_blank" rel="noopener">myapi.fyers.in</a>) · ${relayTxt}`;
      }
    } catch {}
  }
  document.getElementById("fyersFeedback").classList.add("hidden");
  document.getElementById("fyersModal").classList.remove("hidden");
}

function setupEventHandlers() {
  // Current Week / Next Week Sheet Tabs + Option Chain button + Bottom Options Menu
  document.querySelectorAll(".rail-tabs-week .rail-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const wkIdx = Number(btn.dataset.week || 0);
      state.activeWeek = wkIdx;
      const exps = state.lastPayload?.expiries || [];
      if (exps[wkIdx]) {
        state.selectedExpiry = exps[wkIdx].token;
      }
      switchMainView("sheets");
      sendWsUpdate();
    });
  });
  document.getElementById("railOptionChainBtn").addEventListener("click", () => {
    switchMainView("optionchain");
  });

  const optGroup = document.getElementById("railOptAnalyticsGroup");
  const optBtn = document.getElementById("railOptAnalyticsBtn");
  const setOptAnalyticsOpen = (isOpen) => {
    if (!optGroup || !optBtn) return;
    optGroup.classList.toggle("collapsed", !isOpen);
    optBtn.setAttribute("aria-expanded", String(Boolean(isOpen)));
    localStorage.setItem("stratdesk_opt_analytics_open", isOpen ? "1" : "0");
  };
  const savedOptOpen = localStorage.getItem("stratdesk_opt_analytics_open");
  if (savedOptOpen === "0") setOptAnalyticsOpen(false);
  optBtn?.addEventListener("click", () => {
    const isCollapsed = optGroup?.classList.contains("collapsed");
    setOptAnalyticsOpen(Boolean(isCollapsed));
  });

  const posGroup = document.getElementById("railPositionsGroup");
  const posGroupBtn = document.getElementById("railPositionsBtn");
  const setPosGroupOpen = (isOpen) => {
    if (!posGroup || !posGroupBtn) return;
    posGroup.classList.toggle("collapsed", !isOpen);
    posGroupBtn.setAttribute("aria-expanded", String(Boolean(isOpen)));
    localStorage.setItem("stratdesk_pos_group_open", isOpen ? "1" : "0");
  };
  const savedPosOpen = localStorage.getItem("stratdesk_pos_group_open");
  if (savedPosOpen === "0") setPosGroupOpen(false);
  posGroupBtn?.addEventListener("click", () => {
    const isCollapsed = posGroup?.classList.contains("collapsed");
    setPosGroupOpen(Boolean(isCollapsed));
  });

  document.querySelectorAll(".rail-pos-subitem").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.posMode === "live" ? "live" : "paper";
      state.positionsMode = mode;
      switchMainView("positions");
    });
  });
  document.querySelectorAll(".rail-menu-item[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.view;
      switchMainView(state.activeView === target ? "sheets" : target);
    });
  });

  // Option Chain view handlers & CSV downloads
  document.getElementById("ocSymbolSelect").addEventListener("change", (e) => {
    state.ocSymbol = e.target.value;
    state.ocExpiry = null;
    loadFullOptionChain();
  });
  document.getElementById("ocCustomGoBtn").addEventListener("click", () => {
    const val = document.getElementById("ocCustomSymInput").value.trim().toUpperCase();
    if (!val) return;
    state.ocSymbol = val;
    state.ocExpiry = null;
    loadFullOptionChain();
  });
  document.getElementById("ocExpirySelect").addEventListener("change", (e) => {
    state.ocExpiry = e.target.value;
    loadFullOptionChain();
  });
  document.getElementById("ocRangePills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.ocRange = btn.dataset.range;
    document.querySelectorAll("#ocRangePills .ratio-pill").forEach((b) => b.classList.toggle("active", b === btn));
    renderFullOptionChain();
  });
  document.getElementById("ocJumpAtmBtn").addEventListener("click", () => {
    const atmRow = document.querySelector("#ocTableBody tr.oc-atm-row");
    if (atmRow) atmRow.scrollIntoView({ behavior: "smooth", block: "center" });
  });
  document.getElementById("ocDownloadCsvBtn").addEventListener("click", () => {
    const qs = new URLSearchParams({ symbol: state.ocSymbol, scope: "single" });
    if (state.ocExpiry) qs.set("expiry", state.ocExpiry);
    window.location.href = `/api/optionchain/download?${qs.toString()}`;
  });
  document.getElementById("ocDownloadAllExpBtn").addEventListener("click", () => {
    const qs = new URLSearchParams({ symbol: state.ocSymbol, scope: "all_expiries" });
    window.location.href = `/api/optionchain/download?${qs.toString()}`;
  });
  document.getElementById("ocDownloadAllSymBtn").addEventListener("click", () => {
    window.location.href = `/api/optionchain/download?symbol=${encodeURIComponent(state.ocSymbol)}&scope=all_symbols`;
  });

  // Watchlist index click
  document.getElementById("watchlistContainer").addEventListener("click", (e) => {
    const row = e.target.closest(".watchlist-row");
    if (!row) return;
    const nextIdx = row.dataset.index;
    if (nextIdx === state.activeIndex) return;
    state.activeIndex = nextIdx;
    state.selectedExpiry = null;

    // Fetch step defaults for that index
    const stepMap = { SENSEX: 100, BANKNIFTY: 100, FINNIFTY: 50, MIDCPNIFTY: 25, BANKEX: 100, NIFTY: 50 };
    state.step = stepMap[nextIdx] || 50;
    resetParamsForStep(state.step);
    sendWsUpdate();
  });

  // Top Bar Expiry Select
  document.getElementById("topExpirySelect").addEventListener("change", (e) => {
    state.selectedExpiry = e.target.value;
    sendWsUpdate();
  });

  // Range & 3rd Leg Steppers
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".step-btn");
    if (!btn) return;
    const key = btn.dataset.key;
    if (!key) return;
    const dir = Number(btn.dataset.dir);
    if (key === "bwb_3rd_offset") {
      state.params[key] = Number(state.params[key] || 0) + dir * state.step;
    } else {
      const delta = dir * state.step;
      state.params[key] = Math.max(state.step, state.params[key] + delta);
      if (key.endsWith("_min_w")) {
        const maxKey = key.replace("_min_w", "_max_w");
        if (state.params[key] > state.params[maxKey]) state.params[maxKey] = state.params[key];
      }
      if (key.endsWith("_max_w")) {
        const minKey = key.replace("_max_w", "_min_w");
        if (state.params[key] < state.params[minKey]) state.params[minKey] = state.params[key];
      }
    }
    syncControlsUI();
    sendWsUpdate();
  });

  // Broken Wing Butterfly Ratio Pills (1:2:1, 1:1:1, 1:3:2)
  document.getElementById("bwbRatioPills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.params.bwb_ratio = btn.dataset.ratio;
    syncControlsUI();
    sendWsUpdate();
  });

  // Calendar / Diagonal / Double Diagonal Mode Pills & Single Expiry Pair Dropdown
  document.getElementById("calModePills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.params.cal_mode = btn.dataset.mode;
    syncControlsUI();
    sendWsUpdate();
  });
  document.getElementById("calExpiryPair").addEventListener("change", (e) => {
    const [nearTok, farTok] = String(e.target.value || "").split("|");
    if (nearTok) state.params.cal_near_expiry = nearTok;
    if (farTok) state.params.cal_far_expiry = farTok;
    sendWsUpdate();
  });

  // Ratio Mode Pills (1:1.5, 1:2, 1:3, 1:4, 2:3)
  document.getElementById("ratioModePills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.params.ratio_ratio = btn.dataset.ratio;
    syncControlsUI();
    sendWsUpdate();
  });

  // Strike Up / Down Shift Buttons
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".shift-btn");
    if (!btn) return;
    const key = btn.dataset.target;
    const dir = Number(btn.dataset.dir);
    state.params[key] = Math.max(-18, Math.min(18, Number(state.params[key] || 0) + dir));
    sendWsUpdate();
  });

  // Strike Dropdown Change (all 4 strategy cards, Call & Put)
  document.addEventListener("change", (e) => {
    const sel = e.target.closest(".strike-select");
    if (!sel) return;
    const key = sel.dataset.target;
    const chosenStrike = Number(sel.value);
    const chain = state.lastPayload?.option_chain || [];
    const atmStrike = state.lastPayload?.atm_strike;
    const chosenIdx = chain.findIndex((r) => r.strike === chosenStrike);
    const atmIdx = chain.findIndex((r) => r.strike === atmStrike);
    if (chosenIdx >= 0 && atmIdx >= 0) {
      state.params[key] = chosenIdx - atmIdx;
      sendWsUpdate();
    }
  });

  // Custom Butterfly Ratio Pills
  document.getElementById("customRatioPills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.params.c_bfly_ratio = btn.dataset.ratio;
    syncControlsUI();
    sendWsUpdate();
  });

  // Iron Fly 2-Week View & Mode Pills
  document.getElementById("iflyViewPills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.iflyView = btn.dataset.view;
    syncControlsUI();
  });
  document.getElementById("iflyModePills").addEventListener("click", (e) => {
    const btn = e.target.closest(".ratio-pill");
    if (!btn) return;
    state.params.ifly_mode = btn.dataset.mode;
    syncControlsUI();
    sendWsUpdate();
  });

  // Single Strategy Hide / Collapse & Full Screen controls
  function syncCardPanelsUI() {
    const grid = document.querySelector(".sheets-grid");
    if (grid) grid.classList.toggle("has-fullscreen", Boolean(state.fullscreenCard));
    document.querySelectorAll(".strategy-card[data-card]").forEach((card) => {
      const key = card.dataset.card;
      const isFs = state.fullscreenCard === key;
      const isCol = !isFs && Boolean(state.collapsedCards[key]);
      card.classList.toggle("card-fullscreen", isFs);
      card.classList.toggle("card-collapsed", isCol);
      const fsBtn = card.querySelector('.card-action-btn[data-card-action="fullscreen"]');
      if (fsBtn) {
        fsBtn.classList.toggle("active", isFs);
        fsBtn.textContent = isFs ? "✕" : "⛶";
        fsBtn.title = isFs ? "Exit Full Screen" : "Full Screen Strategy";
      }
      const colBtn = card.querySelector('.card-action-btn[data-card-action="collapse"]');
      if (colBtn) {
        colBtn.classList.toggle("active", isCol);
        colBtn.textContent = isCol ? "⌄" : "⌃";
        colBtn.title = isCol ? "Show Strategy" : "Hide Strategy";
      }
    });
  }

  document.getElementById("view-sheets").addEventListener("click", (e) => {
    const actionBtn = e.target.closest(".card-action-btn");
    if (actionBtn) {
      const cardKey = actionBtn.dataset.card;
      const act = actionBtn.dataset.cardAction;
      if (act === "fullscreen") {
        state.fullscreenCard = state.fullscreenCard === cardKey ? null : cardKey;
        if (state.fullscreenCard) delete state.collapsedCards[cardKey];
      } else if (act === "collapse") {
        if (state.fullscreenCard === cardKey) state.fullscreenCard = null;
        state.collapsedCards[cardKey] = !state.collapsedCards[cardKey];
      }
      syncCardPanelsUI();
      return;
    }

    const cell = e.target.closest(".val-cell:not(.empty)");
    if (!cell) return;
    openCellOrderPopover(cell);
  });

  // Compact Cell Order Popover controls
  document.getElementById("copCloseBtn")?.addEventListener("click", closeCellOrderPopover);

  document.getElementById("copTradeBasketBtn")?.addEventListener("click", () => {
    const setup = _activeCellPopover;
    if (!setup) return;
    closeCellOrderPopover();
    openPayoffInspector(
      setup.strategy,
      setup.side,
      setup.strike,
      setup.width,
      setup.ratio,
      setup.near_expiry || null
    );
  });

  document.getElementById("copChartBtn")?.addEventListener("click", () => {
    const setup = _activeCellPopover;
    if (!setup) return;
    closeCellOrderPopover();
    openStrategyChart(setup);
  });

  document.getElementById("copAlertBtn")?.addEventListener("click", () => {
    const panel = document.getElementById("copAlertPanel");
    if (!panel || !_activeCellPopover) return;
    const willOpen = panel.classList.contains("hidden");
    panel.classList.toggle("hidden", !willOpen);
    if (willOpen) {
      const inp = document.getElementById("copAlertPrice");
      if (inp && Number.isFinite(_activeCellPopover.netExact)) {
        inp.value = _activeCellPopover.netExact.toFixed(2);
      }
      _renderPopoverAlertList();
      inp?.focus();
    }
    const pop = document.getElementById("cellOrderPopover");
    const activeCell = _highlightSelectedCell(_activeCellPopover);
    if (pop && activeCell) {
      _positionCellPopover(pop, activeCell.getBoundingClientRect());
    }
  });

  document.getElementById("copAlertSaveBtn")?.addEventListener("click", () => {
    if (!_activeCellPopover) return;
    const cond = document.getElementById("copAlertCond")?.value || "lte";
    const targetVal = Number(document.getElementById("copAlertPrice")?.value);
    if (!Number.isFinite(targetVal)) return;
    const alerts = _loadStrategyAlerts();
    alerts.push({
      id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      key: _cellSetupKey(_activeCellPopover),
      index: _activeCellPopover.index,
      title: _activeCellPopover.title,
      strategy: _activeCellPopover.strategy,
      side: _activeCellPopover.side,
      strike: _activeCellPopover.strike,
      width: _activeCellPopover.width,
      ratio: _activeCellPopover.ratio,
      near_expiry: _activeCellPopover.near_expiry || null,
      cond,
      target: targetVal,
    });
    _saveStrategyAlerts(alerts);
    _renderPopoverAlertList();
  });

  document.getElementById("copAlertActiveList")?.addEventListener("click", (e) => {
    const delBtn = e.target.closest(".cop-alert-del");
    if (!delBtn) return;
    const id = delBtn.dataset.alertId;
    _saveStrategyAlerts(_loadStrategyAlerts().filter((a) => a.id !== id));
    _renderPopoverAlertList();
  });

  document.addEventListener("click", (e) => {
    const pop = document.getElementById("cellOrderPopover");
    if (!pop || pop.classList.contains("hidden")) return;
    if (pop.contains(e.target)) return;
    if (e.target.closest("#view-sheets .val-cell:not(.empty)")) return;
    closeCellOrderPopover();
  });

  window.addEventListener("message", (e) => {
    if (e.data && e.data.type === "qm-close-chart") {
      closeStrategyChart();
    }
  });

  document.addEventListener("keydown", (e) => {
    const fsChart = document.getElementById("fullScreenChartOverlay");
    if (e.key === "Escape" && fsChart && !fsChart.classList.contains("hidden")) {
      closeStrategyChart();
    } else if (e.key === "Escape" && _activeCellPopover) {
      closeCellOrderPopover();
    } else if (e.key === "Escape" && state.fullscreenCard) {
      state.fullscreenCard = null;
      syncCardPanelsUI();
    } else if (e.key === "Escape" && state.sheetFullscreen) {
      document.getElementById("fullSheetBtn")?.click();
    }
  });

  // Reset button
  document.getElementById("resetBtn").addEventListener("click", () => {
    resetParamsForStep(state.step);
    sendWsUpdate();
  });

  // Theme toggle
  document.getElementById("themeBtn").addEventListener("click", () => {
    const html = document.documentElement;
    const next = html.dataset.theme === "dark" ? "light" : "dark";
    html.dataset.theme = next;
    localStorage.setItem("stratdesk_theme", next);
  });

  // Full Screen Complete Sheet toggle (adjacent to Dark/Light theme button)
  const fullSheetBtn = document.getElementById("fullSheetBtn");
  function syncFullSheetUI(active) {
    state.sheetFullscreen = Boolean(active);
    document.getElementById("appShell").classList.toggle("sheet-fullscreen", state.sheetFullscreen);
    if (fullSheetBtn) {
      fullSheetBtn.classList.toggle("active", state.sheetFullscreen);
      fullSheetBtn.textContent = state.sheetFullscreen ? "✕" : "⛶";
      fullSheetBtn.title = state.sheetFullscreen ? "Exit Full Screen Sheet" : "Full Screen Complete Sheet";
    }
  }
  if (fullSheetBtn) {
    fullSheetBtn.addEventListener("click", () => {
      const next = !state.sheetFullscreen;
      syncFullSheetUI(next);
      if (next) {
        document.documentElement.requestFullscreen?.().catch(() => {});
      } else if (document.fullscreenElement) {
        document.exitFullscreen?.().catch(() => {});
      }
    });
    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && state.sheetFullscreen) {
        syncFullSheetUI(false);
      }
    });
  }

  // Data source dropdown
  document.getElementById("sourceSelect").addEventListener("change", async (e) => {
    const nextSource = e.target.value;
    const res = await fetch("/api/source", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ data_source: nextSource }),
    });
    if (!res.ok) {
      const err = await res.json();
      alert(err.detail || "Unable to switch data source");
      if (nextSource === "fyers") openFyersModal();
      e.target.value = state.lastPayload?.configured_source || "simulator";
      return;
    }
    sendWsUpdate();
  });

  // Modal close buttons
  document.querySelectorAll(".modal-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.dataset.close).classList.add("hidden");
    });
  });

  // Fyers Modal & User Email Access Modal & Profile Dropdown
  const profBtn = document.getElementById("profileMenuBtn");
  const profMenu = document.getElementById("profileDropdown");
  const setProfOpen = (open) => {
    if (!profMenu || !profBtn) return;
    profMenu.classList.toggle("hidden", !open);
    profBtn.setAttribute("aria-expanded", String(Boolean(open)));
  };
  profBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    const isHidden = profMenu?.classList.contains("hidden");
    setProfOpen(Boolean(isHidden));
  });
  document.addEventListener("click", (e) => {
    if (!e.target.closest("#profileMenuWrap")) {
      setProfOpen(false);
    }
  });
  profMenu?.addEventListener("click", (e) => {
    if (e.target.closest("button.pm-item")) setProfOpen(false);
  });

  document.getElementById("topFundsBtn")?.addEventListener("click", () => {
    state.positionsMode = "live";
    switchMainView("positions");
  });
  document.getElementById("pmFundsBtn")?.addEventListener("click", () => {
    state.positionsMode = "live";
    switchMainView("positions");
  });
  document.getElementById("pmReportsBtn")?.addEventListener("click", () => {
    switchMainView("journal");
  });

  document.getElementById("fyersBtn").addEventListener("click", openFyersModal);
  document.getElementById("usersAccessBtn")?.addEventListener("click", openUsersModal);

  document.getElementById("authLogoutBtn")?.addEventListener("click", async () => {
    try { localStorage.removeItem("qm_remember_token"); } catch (_e) {}
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.replace("/login");
  });

  document.getElementById("authSaveSettingsBtn")?.addEventListener("click", async () => {
    const fb = document.getElementById("usersFeedback");
    fb.classList.remove("hidden", "error");
    fb.textContent = "Saving www.Quantminds.in access gate settings...";
    const res = await fetch("/api/admin/auth-settings", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        require_auth: Boolean(document.getElementById("authRequireToggle").checked),
        admin_email: document.getElementById("authAdminEmailInput").value.trim(),
        site_url: document.getElementById("authSiteUrlInput").value.trim(),
      }),
    });
    const out = await res.json();
    if (!res.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Unable to save settings.";
      return;
    }
    renderUsersTable(out);
    loadAuthSession();
    fb.textContent = out.require_auth
      ? "Email Login Gate ENABLED for www.Quantminds.in."
      : "Email Login Gate disabled (open access).";
  });

  document.getElementById("addUserForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("usersFeedback");
    fb.classList.remove("hidden", "error");
    fb.textContent = "Adding authorized user email...";
    const res = await fetch("/api/admin/users", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        email: document.getElementById("newUserEmail").value.trim(),
        name: document.getElementById("newUserName").value.trim(),
        password: document.getElementById("newUserPassword")?.value.trim() || "",
        role: document.getElementById("newUserRole").value,
        send_email: Boolean(document.getElementById("newUserSendEmail").checked),
      }),
    });
    const out = await res.json();
    if (!res.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Failed to grant access.";
      return;
    }
    document.getElementById("newUserEmail").value = "";
    document.getElementById("newUserName").value = "";
    if (document.getElementById("newUserPassword")) document.getElementById("newUserPassword").value = "";
    renderUsersTable(out);
    fb.textContent = out.email_sent
      ? `Access granted & email sent to ${out.user.email}!`
      : `Access granted for ${out.user.email}! Share their Invite Link or 6-digit code (${out.user.passcode}).`;
  });

  // Personal User Broker API Modal
  let activeUserBroker = "fyers";
  const syncUserBrokerTabs = (br) => {
    activeUserBroker = br || "fyers";
    document.querySelectorAll("#ubBrokerGrid .broker-opt-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.broker === activeUserBroker);
    });
    const oauthBtn = document.getElementById("ubFyersOauthBtn");
    if (oauthBtn) oauthBtn.classList.toggle("hidden", activeUserBroker !== "fyers");
  };

  document.getElementById("userBrokerBtn")?.addEventListener("click", async () => {
    document.getElementById("ubFeedback")?.classList.add("hidden");
    document.getElementById("ubRedirectUri").value = `${location.origin}/api/user/broker/fyers/callback`;
    const res = await fetch("/api/user/broker");
    if (res.ok) {
      const d = await res.json();
      syncUserBrokerTabs(d.broker?.broker || "fyers");
    }
    document.getElementById("userBrokerModal")?.classList.remove("hidden");
  });

  document.getElementById("ubBrokerGrid")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".broker-opt-btn");
    if (btn) syncUserBrokerTabs(btn.dataset.broker);
  });

  document.getElementById("userBrokerForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("ubFeedback");
    fb.classList.remove("hidden", "error");
    fb.textContent = "Connecting your broker API...";
    const res = await fetch("/api/user/broker", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        broker: activeUserBroker,
        app_id: document.getElementById("ubAppId").value.trim(),
        secret_id: document.getElementById("ubSecretId").value.trim(),
        access_token: document.getElementById("ubAccessToken").value.trim(),
        redirect_uri: `${location.origin}/api/user/broker/fyers/callback`,
      }),
    });
    const out = await res.json();
    if (!res.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Unable to save broker credentials.";
      return;
    }
    if (out.profile_error) {
      fb.classList.add("error");
      fb.textContent = `Saved, but Fyers profile verify failed: ${out.profile_error}`;
    } else if (out.live_feed_active) {
      fb.textContent = `Connected! Live feed is now running from your ${activeUserBroker.toUpperCase()} API.`;
      loadAuthSession();
      sendWsUpdate();
    } else {
      fb.textContent = `${activeUserBroker.toUpperCase()} credentials saved. Click 1-Click Fyers OAuth if connecting FYERS.`;
    }
  });

  document.getElementById("ubFyersOauthBtn")?.addEventListener("click", async () => {
    const fb = document.getElementById("ubFeedback");
    fb.classList.remove("hidden", "error");
    await fetch("/api/user/broker", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        broker: "fyers",
        app_id: document.getElementById("ubAppId").value.trim(),
        secret_id: document.getElementById("ubSecretId").value.trim(),
        redirect_uri: `${location.origin}/api/user/broker/fyers/callback`,
      }),
    });
    const r = await fetch("/api/user/broker/fyers/auth-url");
    const out = await r.json();
    if (!r.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Enter App ID and Secret Key first.";
      return;
    }
    window.open(out.auth_url, "_blank", "noopener");
    fb.textContent = "Fyers OAuth opened — approve login to start live streaming from your own API.";
  });

  document.getElementById("ubDisconnectBtn")?.addEventListener("click", async () => {
    const res = await fetch("/api/user/broker", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clear: true }),
    });
    if (res.ok) {
      loadAuthSession();
      sendWsUpdate();
      const fb = document.getElementById("ubFeedback");
      fb.classList.remove("hidden", "error");
      fb.textContent = "Switched back to default Quantminds server feed.";
    }
  });

  // Set / Change Password Modal
  document.getElementById("changePwBtn")?.addEventListener("click", () => {
    const sub = document.getElementById("cpwEmailSub");
    if (sub && state.authSession?.user?.email) {
      sub.textContent = `Account: ${state.authSession.user.email}`;
    }
    document.getElementById("cpwNewInput").value = "";
    document.getElementById("cpwConfirmInput").value = "";
    document.getElementById("cpwFeedback")?.classList.add("hidden");
    document.getElementById("changePasswordModal")?.classList.remove("hidden");
    document.getElementById("cpwNewInput")?.focus();
  });

  document.getElementById("changePasswordForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const pw = document.getElementById("cpwNewInput").value.trim();
    const confirmPw = document.getElementById("cpwConfirmInput").value.trim();
    const fb = document.getElementById("cpwFeedback");
    fb.classList.remove("hidden", "error");
    if (pw.length < 4) {
      fb.classList.add("error");
      fb.textContent = "Password must be at least 4 characters.";
      return;
    }
    if (pw !== confirmPw) {
      fb.classList.add("error");
      fb.textContent = "Passwords do not match.";
      return;
    }
    const res = await fetch("/api/auth/set-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: pw }),
    });
    const out = await res.json();
    if (!res.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Unable to update password.";
      return;
    }
    fb.textContent = "Password saved! You can now sign in with Email + this Password.";
    loadAuthSession();
    setTimeout(() => {
      document.getElementById("changePasswordModal")?.classList.add("hidden");
    }, 900);
  });

  document.getElementById("usersTableBody")?.addEventListener("click", async (e) => {
    const fb = document.getElementById("usersFeedback");
    const copyInv = e.target.closest(".u-copy-invite");
    if (copyInv) {
      await navigator.clipboard?.writeText(copyInv.dataset.url || "");
      fb.classList.remove("hidden", "error");
      fb.textContent = `Copied invite link: ${copyInv.dataset.url}`;
      return;
    }
    const copyCode = e.target.closest(".u-copy-code");
    if (copyCode) {
      await navigator.clipboard?.writeText(copyCode.dataset.code || "");
      fb.classList.remove("hidden", "error");
      fb.textContent = `Copied 6-digit access code: ${copyCode.dataset.code}`;
      return;
    }
    const tog = e.target.closest(".u-toggle-active");
    if (tog) {
      const res = await fetch("/api/admin/users", {
        method: "PATCH",
        headers: adminHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ email: tog.dataset.email, active: tog.dataset.next === "1" }),
      });
      if (res.ok) renderUsersTable(await res.json());
      return;
    }
    const del = e.target.closest(".u-del-user");
    if (del) {
      const res = await fetch(`/api/admin/users?email=${encodeURIComponent(del.dataset.email)}`, {
        method: "DELETE",
        headers: adminHeaders(),
      });
      if (res.ok) renderUsersTable(await res.json());
    }
  });

  document.getElementById("fyersForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("fyersFeedback");
    fb.classList.remove("hidden", "error");
    fb.textContent = "Saving & verifying Fyers credentials...";

    const body = {
      fyers_app_id: document.getElementById("fyersAppId").value.trim(),
      fyers_secret_id: document.getElementById("fyersSecretId").value.trim(),
      fyers_redirect_uri: document.getElementById("fyersRedirectUri").value.trim(),
      fyers_access_token: document.getElementById("fyersAccessToken").value.trim(),
      fyers_pin: document.getElementById("fyersPin")?.value.trim() || "",
      fyers_order_proxy_url: document.getElementById("fyersOrderProxyUrl")?.value.trim() || "",
      poll_interval_seconds: Number(document.getElementById("pollInterval").value || 1.5),
      data_source: document.getElementById("fyersAccessToken").value.trim() ? "fyers" : undefined,
    };

    const res = await fetch("/api/config/fyers", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(body),
    });
    const out = await res.json();
    if (!res.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Admin authorization required.";
      return;
    }
    if (out.profile_error) {
      fb.classList.add("error");
      fb.textContent = `Saved, but profile check failed: ${out.profile_error}`;
    } else if (out.profile) {
      fb.textContent = `Connected to Fyers as ${out.profile.name || out.profile.fy_id || "Trader"}!`;
      sendWsUpdate();
    } else {
      fb.textContent = "Credentials saved. Click '1-Click Fyers OAuth Login' to authorize.";
    }
  });

  document.getElementById("fyersOauthBtn").addEventListener("click", async () => {
    // Save App ID & Secret first before generating URL
    const body = {
      fyers_app_id: document.getElementById("fyersAppId").value.trim(),
      fyers_secret_id: document.getElementById("fyersSecretId").value.trim(),
      fyers_redirect_uri: document.getElementById("fyersRedirectUri").value.trim(),
    };
    await fetch("/api/config/fyers", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(body),
    });

    const res = await fetch("/api/fyers/auth-url", { headers: adminHeaders() });
    if (!res.ok) {
      const err = await res.json();
      const fb = document.getElementById("fyersFeedback");
      fb.classList.remove("hidden");
      fb.classList.add("error");
      fb.textContent = err.detail || "Enter App ID and Secret Key first.";
      return;
    }
    const { auth_url } = await res.json();
    window.location.href = auth_url;
  });

  document.getElementById("exchangeCodeBtn").addEventListener("click", async () => {
    const fb = document.getElementById("fyersFeedback");
    fb.classList.remove("hidden", "error");
    fb.textContent = "Exchanging auth_code for Fyers access token...";
    const raw = document.getElementById("fyersAuthCodeInput").value.trim();
    const res = await fetch("/api/fyers/exchange-code", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ auth_code_or_url: raw }),
    });
    const out = await res.json();
    if (!res.ok) {
      fb.classList.add("error");
      fb.textContent = out.detail || "Auth code exchange failed.";
      return;
    }
    const syncNote = out.remote_synced ? " (Synced to www.Quantminds.in)" : "";
    fb.textContent = `Connected to Fyers as ${out.profile?.name || out.profile?.fy_id || "Trader"}! Live feed active${syncNote}.`;
    sendWsUpdate();
  });

  document.getElementById("leftRailToggleBtn").addEventListener("click", () => {
    setLeftSidebarCollapsed(true);
  });
  document.getElementById("leftRailOpenBtn").addEventListener("click", () => {
    setLeftSidebarCollapsed(false);
  });

  // Trading Journal handlers
  document.getElementById("newTradeBtn").addEventListener("click", () => {
    document.getElementById("tDate").value = new Date().toISOString().slice(0, 10);
    document.getElementById("tPnl").value = "";
    const et = document.getElementById("tEntryTime");
    if (et) et.value = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: true });
    const xt = document.getElementById("tExitTime");
    if (xt) xt.value = "";
    document.getElementById("tradeModal").classList.remove("hidden");
  });

  document.getElementById("tradeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pnlRaw = document.getElementById("tPnl").value.trim();
    const body = {
      date: document.getElementById("tDate").value,
      symbol: document.getElementById("tSymbol").value.trim(),
      strategy: document.getElementById("tStrategy").value,
      side: document.getElementById("tSide").value,
      qty: Number(document.getElementById("tQty").value || 1),
      entry_price: Number(document.getElementById("tEntry").value || 0),
      exit_price: Number(document.getElementById("tExit").value || 0),
      pnl: pnlRaw === "" ? null : Number(pnlRaw),
      notes: document.getElementById("tNotes").value.trim(),
      entry_time: document.getElementById("tEntryTime")?.value.trim() || "",
      exit_time: document.getElementById("tExitTime")?.value.trim() || "",
    };
    const res = await fetch("/api/journal/trades", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (res.ok) {
      document.getElementById("tradeModal").classList.add("hidden");
      await loadJournal();
      sendWsUpdate();
    }
  });

  // Live Combination Trade controls inside Payoff Window
  function _refreshActivePayoff() {
    if (!_activeTradeSetup) return;
    openPayoffInspector(
      _activeTradeSetup.strategy,
      _activeTradeSetup.side,
      _activeTradeSetup.strike,
      _activeTradeSetup.width,
      _activeTradeSetup.ratio,
      _activeTradeSetup.near_expiry,
      true
    );
  }
  document.getElementById("ptLotsMinus")?.addEventListener("click", () => {
    const inp = document.getElementById("ptLotsInput");
    if (!inp) return;
    inp.value = String(Math.max(1, (parseInt(inp.value || "1", 10) || 1) - 1));
    _refreshActivePayoff();
  });
  document.getElementById("ptLotsPlus")?.addEventListener("click", () => {
    const inp = document.getElementById("ptLotsInput");
    if (!inp) return;
    inp.value = String(Math.min(100, (parseInt(inp.value || "1", 10) || 1) + 1));
    _refreshActivePayoff();
  });
  document.getElementById("ptLotsInput")?.addEventListener("change", _refreshActivePayoff);
  document.getElementById("ptProductType")?.addEventListener("change", _refreshActivePayoff);

  async function _dispatchCombinationTrade(mode) {
    if (!_activeTradeSetup) return;
    const stEl = document.getElementById("payoffTradeStatus");
    const confirmBox = document.getElementById("payoffConfirmBox");
    confirmBox?.classList.add("hidden");
    if (stEl) {
      stEl.classList.remove("hidden", "error");
      stEl.textContent = mode === "live" ? "Sending multi-leg basket order to FYERS (BUY legs first)..." : "Saving combination paper trade...";
    }
    const lots = Math.max(1, Math.min(100, parseInt(document.getElementById("ptLotsInput")?.value || "1", 10) || 1));
    const product_type = document.getElementById("ptProductType")?.value || "MARGIN";
    const order_type = document.getElementById("ptOrderType")?.value || "MARKET";
    const tgtRaw = document.getElementById("ptTargetPts")?.value;
    const target_price = order_type === "LIMIT" && tgtRaw !== "" && Number.isFinite(Number(tgtRaw)) ? Number(tgtRaw) : null;
    try {
      const res = await fetch("/api/trade/execute", {
        method: "POST",
        headers: adminHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          index: _activeTradeSetup.index,
          strategy: _activeTradeSetup.strategy,
          side: _activeTradeSetup.side,
          strike: _activeTradeSetup.strike,
          width: _activeTradeSetup.width,
          ratio: _activeTradeSetup.ratio,
          third_leg_offset: _activeTradeSetup.third_leg_offset,
          near_expiry: _activeTradeSetup.near_expiry,
          far_expiry: _activeTradeSetup.far_expiry,
          lots,
          product_type,
          order_type,
          target_price,
          mode,
        }),
      });
      const out = await res.json();
      if (!res.ok) {
        if (stEl) {
          _renderTradeErrorStatus(stEl, out.detail || "Trade execution failed.");
        }
        return;
      }
      if (mode === "paper") {
        if (stEl) {
          stEl.innerHTML = `${out.message || "Paper trade saved to Journal."} <button type="button" class="sat-btn primary" id="ptGoPosBtn" style="margin-left:8px;">Open Position → Paper Trade</button>`;
        }
      } else {
        const legSummary = (out.results || [])
          .map((r) => `${r.action} ${r.symbol} (${r.qty}) -> ${r.status}${r.order_id ? " #" + r.order_id : ""}${r.message ? ": " + r.message : ""}`)
          .join(" | ");
        if (stEl) {
          if (!out.ok) stEl.classList.add("error");
          const jumpBtn = out.combo_id
            ? ` <button type="button" class="sat-btn primary" id="ptGoPosBtn" style="margin-left:8px;">Open Position → Live Trade</button>`
            : "";
          stEl.innerHTML = `FYERS Executed ${out.placed}/${out.total} legs: ${legSummary}${jumpBtn}`;
        }
      }
      document.getElementById("ptGoPosBtn")?.addEventListener("click", () => {
        document.getElementById("payoffModal")?.classList.add("hidden");
        switchView("positions");
        switchPositionsMode(mode === "live" ? "live" : "paper");
      });
      if (out.journal_id) await loadJournal();
      loadPositions();
    } catch (err) {
      if (stEl) {
        stEl.classList.add("error");
        stEl.textContent = `Network error: ${err}`;
      }
    }
  }

  function _openBrokerConnect() {
    if (state.authSession?.is_admin) {
      openFyersModal();
    } else {
      document.getElementById("userBrokerBtn")?.click();
    }
  }

  function _renderTradeErrorStatus(stEl, detail) {
    stEl.classList.remove("hidden");
    stEl.classList.add("error");
    const msg = String(detail || "Trade execution failed.");
    const low = msg.toLowerCase();
    stEl.textContent = "";
    const msgNode = document.createElement("span");
    msgNode.textContent = msg;
    stEl.appendChild(msgNode);
    if (low.includes("whitelisted")) {
      const ipMatch = msg.match(/\b(\d{1,3}(?:\.\d{1,3}){3})\b/);
      const detectedIp = ipMatch ? ipMatch[1] : "";
      const actions = document.createElement("div");
      actions.style.cssText = "margin-top:6px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;";
      const darkPillCss = "background:#0f172a;color:#ffffff;border:1px solid #334155;padding:4px 10px;border-radius:6px;cursor:pointer;font-size:11.5px;font-weight:600;";
      if (detectedIp) {
        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.style.cssText = darkPillCss;
        copyBtn.textContent = `Copy IP (${detectedIp})`;
        copyBtn.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(detectedIp);
            copyBtn.textContent = `Copied ${detectedIp}`;
          } catch (_e) {}
        });
        actions.appendChild(copyBtn);
      }
      const dashLink = document.createElement("a");
      dashLink.href = "https://myapi.fyers.in/dashboard";
      dashLink.target = "_blank";
      dashLink.rel = "noopener";
      dashLink.className = "sat-btn primary";
      dashLink.style.cssText = "padding:4px 10px;border-radius:6px;font-size:11.5px;text-decoration:none;";
      dashLink.textContent = "Whitelist IP on FYERS Dashboard →";
      actions.appendChild(dashLink);
      if (state.authSession?.is_admin) {
        const pxBtn = document.createElement("button");
        pxBtn.type = "button";
        pxBtn.style.cssText = darkPillCss;
        pxBtn.textContent = "Static Proxy Settings";
        pxBtn.addEventListener("click", () => {
          document.getElementById("payoffModal")?.classList.add("hidden");
          openFyersModal();
        });
        actions.appendChild(pxBtn);
      }
      stEl.appendChild(actions);
    } else if (low.includes("expired") || low.includes("not connected")) {
      const recBtn = document.createElement("button");
      recBtn.type = "button";
      recBtn.className = "sat-btn primary";
      recBtn.style.marginLeft = "8px";
      recBtn.textContent = "🔑 Reconnect FYERS";
      recBtn.addEventListener("click", _openBrokerConnect);
      stEl.appendChild(recBtn);
    }
  }

  function _renderObxLiveBanner(canLive) {
    const ban = document.getElementById("ptModeBanner");
    if (!ban) return;
    ban.className = "obx-mode-banner live";
    ban.innerHTML = canLive
      ? `⚡ <strong>LIVE MODE ACTIVE:</strong> Real orders will be sent to your connected FYERS broker (IPv4 / Order Relay ready).`
      : `⚠️ <strong>FYERS DISCONNECTED:</strong> Reconnect FYERS to execute real orders. <button type="button" class="sat-btn primary" id="ptQuickConnectFyers" style="margin-left:8px;padding:3px 9px;font-size:11px;">🔑 Reconnect FYERS</button>`;
    document.getElementById("ptQuickConnectFyers")?.addEventListener("click", _openBrokerConnect);
  }
  window._renderObxLiveBanner = _renderObxLiveBanner;

  let _obxMode = "live";
  function _setObxMode(mode) {
    _obxMode = mode === "paper" ? "paper" : "live";
    document.getElementById("ptModePaper")?.classList.toggle("active", _obxMode === "paper");
    document.getElementById("ptModeLive")?.classList.toggle("active", _obxMode === "live");
    const canLive = Boolean(_activeTradeSetup?.lastPayoff?.can_trade_live);
    if (_obxMode === "live") {
      _renderObxLiveBanner(canLive);
    } else {
      const ban = document.getElementById("ptModeBanner");
      if (ban) {
        ban.className = "obx-mode-banner paper";
        ban.innerHTML = `🧪 <strong>PAPER MODE ACTIVE:</strong> Simulated execution will log under Position → Paper Trade &amp; Trading Journal (no broker order placed).`;
      }
    }
    const execBtn = document.getElementById("ptExecuteBasketBtn");
    if (execBtn) {
      execBtn.textContent = _obxMode === "live" ? "⚡ Execute Basket" : "🧪 Execute Paper Basket";
    }
    document.getElementById("payoffConfirmBox")?.classList.add("hidden");
  }
  document.getElementById("ptModePaper")?.addEventListener("click", () => _setObxMode("paper"));
  document.getElementById("ptModeLive")?.addEventListener("click", () => _setObxMode("live"));

  function _syncTargetOrderType() {
    if (!_activeTradeSetup?.lastPayoff) return;
    const live = Number(_activeTradeSetup.lastPayoff.net_credit_unit || 0);
    const tgt = Number(document.getElementById("ptTargetPts")?.value || live);
    const edited = Math.abs(tgt - live) >= 0.04;
    _activeTradeSetup.targetEdited = edited;
    const otypeSel = document.getElementById("ptOrderType");
    if (otypeSel) otypeSel.value = edited ? "LIMIT" : "MARKET";
    document.getElementById("ptResetTarget")?.classList.toggle("is-target", edited);
  }
  document.getElementById("ptTargetMinus")?.addEventListener("click", () => {
    const inp = document.getElementById("ptTargetPts");
    if (!inp) return;
    inp.value = (Number(inp.value || 0) - 0.5).toFixed(2);
    _syncTargetOrderType();
  });
  document.getElementById("ptTargetPlus")?.addEventListener("click", () => {
    const inp = document.getElementById("ptTargetPts");
    if (!inp) return;
    inp.value = (Number(inp.value || 0) + 0.5).toFixed(2);
    _syncTargetOrderType();
  });
  document.getElementById("ptTargetPts")?.addEventListener("input", _syncTargetOrderType);
  document.getElementById("ptResetTarget")?.addEventListener("click", () => {
    const live = Number(_activeTradeSetup?.lastPayoff?.net_credit_unit || 0);
    const inp = document.getElementById("ptTargetPts");
    if (inp) inp.value = live.toFixed(2);
    _syncTargetOrderType();
  });

  document.getElementById("ptTogglePayoffBtn")?.addEventListener("click", () => {
    document.getElementById("obPayoffDrawer")?.classList.toggle("hidden");
  });
  document.getElementById("ptOrdersPosBtn")?.addEventListener("click", () => {
    document.getElementById("payoffModal")?.classList.add("hidden");
    switchView("positions");
    switchPositionsMode(_obxMode);
  });

  document.getElementById("ptExecuteBasketBtn")?.addEventListener("click", () => {
    if (_obxMode === "paper") {
      _dispatchCombinationTrade("paper");
      return;
    }
    const p = _activeTradeSetup?.lastPayoff;
    if (!p) return;
    if (!p.can_trade_live) {
      const stEl = document.getElementById("payoffTradeStatus");
      if (stEl) {
        _renderTradeErrorStatus(
          stEl,
          state.authSession?.is_admin
            ? "FYERS token expired or not connected. Click Reconnect FYERS to execute real orders."
            : "Connect your own FYERS account in 🔗 My Broker to execute live trades."
        );
      }
      return;
    }
    const lots = Math.max(1, parseInt(document.getElementById("ptLotsInput")?.value || "1", 10) || 1);
    const prod = document.getElementById("ptProductType")?.value || "MARGIN";
    const otype = document.getElementById("ptOrderType")?.value || "MARKET";
    const cMsg = document.getElementById("payoffConfirmMsg");
    if (cMsg) {
      cMsg.textContent = `Confirm ${(p.legs || []).length}-leg ${prod} ${otype} basket (${lots} Lot(s)) • Margin ₹${fmtInt(p.required_margin || 0)} • R:R ${p.risk_reward_text || "—"}?`;
    }
    document.getElementById("payoffConfirmBox")?.classList.remove("hidden");
  });
  document.getElementById("ptConfirmCancel")?.addEventListener("click", () => {
    document.getElementById("payoffConfirmBox")?.classList.add("hidden");
  });
  document.getElementById("ptConfirmSend")?.addEventListener("click", () => _dispatchCombinationTrade("live"));

  document.getElementById("jApplyBtn").addEventListener("click", () => {
    state.jFrom = document.getElementById("jFromDate").value;
    state.jTo = document.getElementById("jToDate").value;
    loadJournal();
  });

  document.getElementById("jAllBtn").addEventListener("click", () => {
    state.jFrom = "";
    state.jTo = "";
    document.getElementById("jFromDate").value = "";
    document.getElementById("jToDate").value = "";
    loadJournal();
  });

  document.getElementById("jCalPrev").addEventListener("click", () => {
    state.jMonth -= 1;
    if (state.jMonth < 1) {
      state.jMonth = 12;
      state.jYear -= 1;
    }
    loadJournal();
  });

  document.getElementById("jCalNext").addEventListener("click", () => {
    state.jMonth += 1;
    if (state.jMonth > 12) {
      state.jMonth = 1;
      state.jYear += 1;
    }
    loadJournal();
  });

  document.getElementById("jTradesBody").addEventListener("click", async (e) => {
    const btn = e.target.closest(".j-del-trade");
    if (!btn) return;
    const res = await fetch(`/api/journal/trades/${btn.dataset.id}`, { method: "DELETE" });
    if (res.ok) {
      await loadJournal();
      sendWsUpdate();
    }
  });

}

/* =====================================================================
   POSITION — PAPER TRADE & LIVE TRADE MANAGER
   ===================================================================== */
function switchPositionsMode(mode) {
  state.positionsMode = mode === "live" ? "live" : mode === "expenses" ? "expenses" : "paper";
  document.querySelectorAll(".rail-pos-subitem").forEach((b) => {
    b.classList.toggle("active", state.activeView === "positions" && b.dataset.posMode === state.positionsMode);
  });
  document.querySelectorAll(".pos-mode-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.posMode === state.positionsMode);
  });
  document.getElementById("posPaperPane")?.classList.toggle("active", state.positionsMode === "paper");
  document.getElementById("posLivePane")?.classList.toggle("active", state.positionsMode === "live");
  document.getElementById("posExpensesPane")?.classList.toggle("active", state.positionsMode === "expenses");
  const head = document.getElementById("posViewHeading");
  if (head) {
    head.textContent =
      state.positionsMode === "live"
        ? "Positions — Live Trade (FYERS)"
        : state.positionsMode === "expenses"
          ? "Positions — Trading Expense"
          : "Positions — Paper Trade";
  }
  renderPositionsView();
}

function applyOpenPositionHighlights() {
  const normStrat = (s) => {
    const v = String(s || "").toLowerCase();
    return v === "butterfly" ? "custom_butterfly" : v;
  };
  const active = (state.activeHighlights || []).filter(
    (h) => String(h.index_key || "").toUpperCase() === String(state.activeIndex || "").toUpperCase()
  );
  document.querySelectorAll("#view-sheets .val-cell:not(.empty)").forEach((cell) => {
    const cStrat = normStrat(cell.dataset.strategy);
    const cSide = String(cell.dataset.side || "").toUpperCase();
    const cStrike = Number(cell.dataset.strike);
    const cWidth = Number(cell.dataset.width);
    const cRatio = String(cell.dataset.ratio || "");

    const match = active.find((h) => {
      const hStrat = normStrat(h.strategy);
      if (hStrat !== cStrat) return false;
      if (Number(h.strike) !== cStrike) return false;
      if (hStrat !== "calendar" && Number(h.width) !== cWidth) return false;
      if (hStrat !== "iron_fly" && String(h.side || "").toUpperCase() !== cSide) return false;
      if (["ratio", "custom_butterfly", "broken_wing_butterfly"].includes(hStrat)) {
        return String(h.ratio || "") === cRatio;
      }
      return true;
    });

    if (match) {
      cell.classList.add("pos-open-cell");
      cell.classList.toggle("pos-open-live", match.mode === "live");
      const tag = match.mode === "live" ? "OPEN LIVE POSITION" : "OPEN PAPER POSITION";
      const mtmStr =
        typeof match.pnl === "number"
          ? ` | MTM ${match.pnl >= 0 ? "+" : "-"}₹${fmtInt(Math.abs(match.pnl))}`
          : "";
      cell.title = `${tag} (${match.lots || 1} Lot)${mtmStr}`;
    } else {
      cell.classList.remove("pos-open-cell", "pos-open-live");
      if (cell.title && cell.title.startsWith("OPEN ")) cell.removeAttribute("title");
    }
  });
}

let _positionsLoading = false;
async function loadPositions() {
  if (_positionsLoading) return;
  _positionsLoading = true;
  try {
    const res = await fetch("/api/positions", { headers: adminHeaders() });
    if (!res.ok) return;
    state.positionsData = await res.json();
    state.activeHighlights = state.positionsData?.active_highlights || [];
    const paperOpen = state.positionsData?.paper?.open_count ?? 0;
    const liveOpen = Math.max(
      state.positionsData?.live?.overall?.open_count ?? 0,
      state.positionsData?.live?.combos_summary?.open_count ?? 0
    );
    const pb = document.getElementById("rposPaperBadge");
    const lb = document.getElementById("rposLiveBadge");
    const tb = document.getElementById("rposTotalBadge");
    if (pb) pb.textContent = String(paperOpen);
    if (lb) lb.textContent = String(liveOpen);
    if (tb) tb.textContent = `${paperOpen + liveOpen} OPEN`;
    applyOpenPositionHighlights();
    if (state.activeView === "positions") {
      renderPositionsView();
    }
  } catch (err) {
    console.warn("Positions load error", err);
  } finally {
    _positionsLoading = false;
  }
}

function renderPositionsView() {
  const data = state.positionsData;
  if (!data) return;
  const mode = state.positionsMode || "paper";
  const paper = data.paper || {};
  const live = data.live || {};

  document.getElementById("posPaperPane")?.classList.toggle("active", mode === "paper");
  document.getElementById("posLivePane")?.classList.toggle("active", mode === "live");
  document.getElementById("posExpensesPane")?.classList.toggle("active", mode === "expenses");
  document.querySelectorAll(".pos-mode-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.posMode === mode);
  });

  const exitAllBtn = document.getElementById("posExitAllBtn");
  if (exitAllBtn) {
    exitAllBtn.classList.toggle("hidden", !(mode === "live" && (live.overall?.open_count || 0) > 0));
  }

  const fmtPnl = (v) => {
    const n = Number(v || 0);
    return `${n >= 0 ? "+" : "-"}₹${fmtInt(Math.abs(n))}`;
  };
  const pnlCls = (v) => (Number(v || 0) > 0 ? "pos-txt" : Number(v || 0) < 0 ? "neg-txt" : "");

  const _expenseChargeRowsHtml = (exp, ordersCnt, exchNote, totalExpVal) => {
    const exchSuffix = exchNote ? ` (${exchNote})` : "";
    return `
      <div class="pos-exp-subhead">Charges</div>
      <div class="pos-exp-row"><span>Brokerage (₹20 × ${ordersCnt} Single Orders)</span><span class="mono">₹${fmtNum(exp.brokerage || 0, 2)}</span></div>
      <div class="pos-exp-subhead">Statutory charges (Levied by the government and exchanges)</div>
      <div class="pos-exp-row"><span>Exchange Transaction Charges${exchSuffix}</span><span class="mono">₹${fmtNum(exp.exchange_txn_charges || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>Clearing Charges</span><span class="mono">₹${fmtNum(exp.clearing_charges || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>Central GST</span><span class="mono">₹${fmtNum(exp.central_gst || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>State GST</span><span class="mono">₹${fmtNum(exp.state_gst || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>Integrated GST (18%)</span><span class="mono">₹${fmtNum(exp.integrated_gst || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>Securities Transaction Tax (STT 0.15% Sell)</span><span class="mono">₹${fmtNum(exp.stt || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>SEBI Turnover Fees (₹10/Cr)</span><span class="mono">₹${fmtNum(exp.sebi_charges || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>Stamp Duty (0.003% Buy)</span><span class="mono">₹${fmtNum(exp.stamp_duty || 0, 2)}</span></div>
      <div class="pos-exp-row"><span>${exp.exchange || "NSE"} Investor Protection Trust Fund</span><span class="mono">₹${fmtNum(exp.ipft_charges || 0, 2)}</span></div>
      <div class="pos-exp-total">
        <span>Total Complete Expenses <span class="muted-lbl">(Buy ₹${fmtInt(exp.buy_turnover || 0)} · Sell ₹${fmtInt(exp.sell_turnover || 0)})</span></span>
        <strong class="mono neg-txt">₹${fmtNum(totalExpVal, 2)}</strong>
      </div>
    `;
  };

  // Build consolidated trade list for Trading Expense tab
  const expFilter = state.expensesFilter || "all";
  const allTaggedRows = [
    ...(paper.positions || []).map((r) => ({ ...r, _tradeMode: "PAPER" })),
    ...(live.combos || []).map((r) => ({ ...r, _tradeMode: "LIVE" })),
  ];
  const expFilteredRows =
    expFilter === "paper"
      ? allTaggedRows.filter((r) => r._tradeMode === "PAPER")
      : expFilter === "live"
        ? allTaggedRows.filter((r) => r._tradeMode === "LIVE")
        : allTaggedRows;

  const consFromApi = data.consolidated_expenses?.[expFilter];
  const consExp = consFromApi || {
    trades_count: expFilteredRows.length,
    orders_count: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.orders_count || (r.legs || []).length * 2), 0),
    buy_turnover: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.buy_turnover || 0), 0),
    sell_turnover: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.sell_turnover || 0), 0),
    total_turnover: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.total_turnover || 0), 0),
    brokerage: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.brokerage || 0), 0),
    exchange_txn_charges: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.exchange_txn_charges || 0), 0),
    clearing_charges: 0,
    central_gst: 0,
    state_gst: 0,
    integrated_gst: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.integrated_gst || 0), 0),
    stt: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.stt || 0), 0),
    sebi_charges: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.sebi_charges || 0), 0),
    stamp_duty: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.stamp_duty || 0), 0),
    ipft_charges: expFilteredRows.reduce((s, r) => s + Number(r.expenses?.ipft_charges || 0), 0),
    total_expenses: expFilteredRows.reduce((s, r) => s + Number(r.total_expenses || r.expenses?.total_expenses || 0), 0),
    gross_pnl: expFilteredRows.reduce((s, r) => s + Number(r.pnl || 0), 0),
  };
  const consTotalExp = Number(consExp.total_expenses || 0);
  const consStatutory = Number(consExp.statutory_total ?? Math.max(0, consTotalExp - Number(consExp.brokerage || 0)));
  const consNetPnl = Number(consExp.net_pnl ?? Number(consExp.gross_pnl || 0) - consTotalExp);

  // Top KPIs tailored to Paper (7) / Live (7) / Consolidated Trading Expense (5) mode
  const kpiRow = document.getElementById("posKpisRow");
  if (kpiRow) {
    kpiRow.classList.toggle("pos-kpis-7", mode !== "expenses");
    if (mode === "paper") {
      const paperExp = Number(paper.total_expenses ?? data.consolidated_expenses?.paper?.total_expenses ?? 0);
      const paperNet = Number(paper.total_pnl || 0) - paperExp;
      const kpis = [
        { lbl: "Total Paper P&L", val: fmtPnl(paper.total_pnl), cls: pnlCls(paper.total_pnl) },
        { lbl: "Unrealized MTM", val: fmtPnl(paper.unrealized_pnl), cls: pnlCls(paper.unrealized_pnl) },
        { lbl: "Realized P&L", val: fmtPnl(paper.realized_pnl), cls: pnlCls(paper.realized_pnl) },
        { lbl: "Trading Expense", val: `₹${fmtNum(paperExp, 2)}`, cls: "neg-txt", action: "open-paper-exp" },
        { lbl: "Net P&L", val: fmtPnl(paperNet), cls: pnlCls(paperNet) },
        { lbl: "Margin Deployed", val: `₹${fmtInt(paper.margin_deployed || 0)}`, cls: "" },
        { lbl: "Open Combinations", val: `${paper.open_count || 0} / ${paper.total_count || 0}`, cls: "" },
      ];
      kpiRow.innerHTML = kpis
        .map((k) => `<div class="kpi-box${k.action ? " kpi-clickable" : ""}"${k.action ? ` data-kpi-action="${k.action}" title="Click to inspect Trading Expense breakup"` : ""}><div class="kpi-lbl">${k.lbl}</div><div class="kpi-val ${k.cls}">${k.val}</div></div>`)
        .join("");
    } else if (mode === "expenses") {
      const kpis = [
        { lbl: "Trades & Orders", val: `${consExp.trades_count || 0} Trades · ${consExp.orders_count || 0} Ord`, cls: "" },
        { lbl: "Brokerage (₹20/Ord)", val: `₹${fmtNum(consExp.brokerage || 0, 2)}`, cls: "" },
        { lbl: "Statutory Taxes", val: `₹${fmtNum(consStatutory, 2)}`, cls: "" },
        { lbl: "Consolidated Expense", val: `₹${fmtNum(consTotalExp, 2)}`, cls: "neg-txt" },
        { lbl: "Net P&L (After Exp)", val: fmtPnl(consNetPnl), cls: pnlCls(consNetPnl) },
      ];
      kpiRow.innerHTML = kpis
        .map((k) => `<div class="kpi-box"><div class="kpi-lbl">${k.lbl}</div><div class="kpi-val ${k.cls}">${k.val}</div></div>`)
        .join("");
    } else {
      const ov = live.overall || {};
      const liveExp = Number(live.combos_summary?.total_expenses ?? data.consolidated_expenses?.live?.total_expenses ?? 0);
      const liveNet = Number(ov.total_pnl || 0) - liveExp;
      const kpis = [
        { lbl: "Live Total P&L", val: fmtPnl(ov.total_pnl), cls: pnlCls(ov.total_pnl) },
        { lbl: "Unrealized MTM", val: fmtPnl(ov.unrealized_pnl), cls: pnlCls(ov.unrealized_pnl) },
        { lbl: "Realized P&L", val: fmtPnl(ov.realized_pnl), cls: pnlCls(ov.realized_pnl) },
        { lbl: "Trading Expense", val: `₹${fmtNum(liveExp, 2)}`, cls: "neg-txt", action: "open-live-exp" },
        { lbl: "Net P&L", val: fmtPnl(liveNet), cls: pnlCls(liveNet) },
        {
          lbl: "Available Margin",
          val: data.available_margin !== null && data.available_margin !== undefined ? `₹${fmtInt(data.available_margin)}` : "Not Connected",
          cls: "",
        },
        { lbl: "Open Fyers Legs", val: String(ov.open_count || 0), cls: "" },
      ];
      kpiRow.innerHTML = kpis
        .map((k) => `<div class="kpi-box${k.action ? " kpi-clickable" : ""}"${k.action ? ` data-kpi-action="${k.action}" title="Click to inspect Trading Expense breakup"` : ""}><div class="kpi-lbl">${k.lbl}</div><div class="kpi-val ${k.cls}">${k.val}</div></div>`)
        .join("");
    }
  }

  const fmtPts = (v) => {
    const n = Number(v || 0);
    return `${n >= 0 ? "+" : ""}${n.toFixed(2)}`;
  };
  const renderComboCardsHtml = (rows, kind, expandedMap) => {
    const toggleAttr = kind === "live" ? "data-toggle-live-combo" : "data-toggle-pos";
    const closeAttr = kind === "live" ? "data-live-combo-close" : "data-paper-close";
    const delAttr = kind === "live" ? "data-live-combo-del" : "data-paper-del";
    const cardAttr = kind === "live" ? "data-live-combo-card" : "data-pos-card";
    const liveBadge = kind === "live" ? `<span class="pos-pill" style="background:rgba(16,185,129,0.16);color:#059669;border:1px solid rgba(16,185,129,0.35);">FYERS LIVE</span>` : "";
    return rows
      .map((p) => {
        const isOpen = p.status === "OPEN";
        const isExp = Boolean(expandedMap[p.id]);
        const tradedQty = Number(p.traded_qty || (p.lots || 1) * (p.lot_size || 1));
        const execP = Number(p.executed_price ?? 0);
        const currP = Number(p.current_price ?? execP);
        const ptsPnl = Number(p.points_pnl ?? (currP - execP));
        const maxProfitVal = p.max_profit_lot;
        const maxLossVal = p.max_loss_lot;
        const maxRewardTxt =
          typeof maxProfitVal === "number"
            ? `${maxProfitVal >= 0 ? "+" : "-"}₹${fmtInt(Math.abs(maxProfitVal))}`
            : String(maxProfitVal || "—");
        const maxRiskTxt =
          typeof maxLossVal === "number"
            ? maxLossVal >= 0
              ? `₹0 (Credit)`
              : `-₹${fmtInt(Math.abs(maxLossVal))}`
            : String(maxLossVal || "—");
        const entryStr = p.entry_time || "—";
        const exitStr = p.exit_time || (isOpen ? "OPEN" : "—");
        const beListTxt = (p.breakevens || []).length ? p.breakevens.map((b) => fmtInt(b)).join(" / ") : "—";
        const curveArr = Array.isArray(p.curve) ? p.curve : [];
        const miniSvgHtml = curveArr.length
          ? `<svg viewBox="0 0 64 22" width="64" height="22" aria-hidden="true">${buildPayoffSvgInner(curveArr, p.spot, p.breakevens, { w: 64, h: 22, compact: true, clipId: `m_${kind}_${p.id}` })}</svg>`
          : "";
        const fullPayoffSvgHtml = curveArr.length
          ? `<svg class="pos-payoff-svg" viewBox="0 0 420 155" preserveAspectRatio="xMidYMid meet">${buildPayoffSvgInner(curveArr, p.spot, p.breakevens, { w: 420, h: 155, clipId: `f_${kind}_${p.id}` })}</svg>`
          : `<div class="muted-lbl" style="padding:20px;text-align:center;">Payoff curve unavailable</div>`;
        const exp = p.expenses || {};
        const totalExp = Number(p.total_expenses ?? exp.total_expenses ?? 0);
        const netPnl = Number(p.net_pnl ?? (Number(p.pnl || 0) - totalExp));
        const exchLbl = exp.exchange || "NSE";
        const exchRateTxt = exchLbl === "BSE" ? "0.0325%" : "0.03503%";
        const ordersCnt = Number(exp.orders_count || (p.legs || []).length * 2);
        const legsRows = (p.legs || [])
          .map(
            (l) => `
            <tr>
              <td class="${l.action === "BUY" ? "pos-txt" : "neg-txt"}"><strong>${l.action}</strong></td>
              <td class="mono">${l.symbol}${l.order_id ? ` <span class="muted-lbl" style="font-size:10px;">#${l.order_id}</span>` : ""}</td>
              <td>${l.qty}x</td>
              <td>${l.total_qty}</td>
              <td>${Number(l.entry_ltp || 0).toFixed(2)}</td>
              <td>${Number(l.current_ltp || 0).toFixed(2)}</td>
              <td class="${pnlCls(l.pnl)}"><strong>${fmtPnl(l.pnl)}</strong></td>
            </tr>
          `
          )
          .join("");
        return `
          <div class="pos-combo-card ${isExp ? "expanded" : ""}" ${cardAttr}="${p.id}">
            <div class="pos-combo-head" ${toggleAttr}="${p.id}" title="Click to expand / collapse individual option legs &amp; payoff diagram">
              <div class="pos-combo-top">
                <div class="pos-combo-title">
                  <span class="pos-drop-chev">▶</span>
                  <span>${p.index_key} ${p.side} ${String(p.strategy || "").replace(/_/g, " ").toUpperCase()} (${p.ratio}) @ ${p.strike}</span>
                  ${liveBadge}
                  <span class="pos-pill ${isOpen ? "open" : "closed"}">${p.status}</span>
                  <span class="muted-lbl">${p.lots} Lot(s) · ${p.product_type}</span>
                </div>
                <div class="pos-combo-actions">
                  <span>Margin: <strong>₹${fmtInt(p.required_margin)}</strong></span>
                  <span class="pos-mini-payoff" title="Strategy Payoff Diagram &amp; Risk/Reward">${miniSvgHtml}<span>Payoff</span></span>
                  <span>Max R:R <strong>${p.risk_reward_text || "—"}</strong> <span class="muted-lbl">(${maxRiskTxt} / ${maxRewardTxt})</span></span>
                  ${isOpen ? `<button type="button" class="u-mini-btn" ${closeAttr}="${p.id}">Square Off</button>` : ""}
                  <button type="button" class="u-mini-btn danger" ${delAttr}="${p.id}">Delete</button>
                </div>
              </div>
              <div class="pos-combo-metrics">
                <div class="pcm-cell">
                  <span class="pcm-lbl">Traded Qty</span>
                  <span class="pcm-val">${fmtInt(tradedQty)}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Executed Price</span>
                  <span class="pcm-val">${execP.toFixed(2)}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Current Price</span>
                  <span class="pcm-val">${currP.toFixed(2)}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Gain / Loss (Pts)</span>
                  <span class="pcm-val ${pnlCls(ptsPnl)}">${fmtPts(ptsPnl)} pts</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Total MTM</span>
                  <span class="pcm-val ${pnlCls(p.pnl)}">${fmtPnl(p.pnl)}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Entry Time</span>
                  <span class="pcm-val" style="font-size:11px;">${entryStr}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Exit Time</span>
                  <span class="pcm-val" style="font-size:11px;">${exitStr}</span>
                </div>
                <div class="pcm-cell pcm-exp-cell" title="Complete Trade Expenses (India Taxes) — Click for Breakup">
                  <span class="pcm-lbl">Complete Expenses</span>
                  <span class="pcm-val neg-txt">₹${fmtNum(totalExp, 2)} <span class="muted-lbl" style="font-size:10px;font-weight:600;">${isExp ? "Hide ▴" : "Breakup ▾"}</span></span>
                </div>
              </div>
            </div>
            <div class="pos-legs-drawer">
              <div class="pos-drawer-grid">
                <div class="pos-drawer-legs">
                  <table class="data-table compact">
                    <thead>
                      <tr><th>Side</th><th>Contract</th><th>Ratio</th><th>Qty</th><th>Entry LTP</th><th>Live LTP</th><th>Leg P&amp;L</th></tr>
                    </thead>
                    <tbody>${legsRows}</tbody>
                  </table>
                  <div class="pos-timing-bar">
                    <span>Entry Time: <strong class="mono">${entryStr}</strong></span>
                    <span>Exit Time: <strong class="mono">${exitStr}</strong></span>
                    <span>Max Risk: <strong class="neg-txt mono">${maxRiskTxt}</strong></span>
                    <span>Max Reward: <strong class="pos-txt mono">${maxRewardTxt}</strong></span>
                    <span>Max R:R: <strong class="mono">${p.risk_reward_text || "—"}</strong></span>
                  </div>
                  <details class="pos-expense-details" open>
                    <summary class="pos-exp-summary">
                      <span>🧾 Expense Breakup (${ordersCnt} Orders · India Taxes &amp; ₹20/Order)</span>
                      <span class="mono"><strong>₹${fmtNum(totalExp, 2)}</strong> · Net P&amp;L <strong class="${pnlCls(netPnl)}">${fmtPnl(netPnl)}</strong></span>
                    </summary>
                    <div class="pos-exp-body">
                      ${_expenseChargeRowsHtml(exp, ordersCnt, `${exchLbl} ${exchRateTxt}`, totalExp)}
                    </div>
                  </details>
                </div>
                <div class="pos-drawer-payoff">
                  <div class="pos-payoff-head">
                    <span class="pos-payoff-title">Strategy Payoff &amp; Max Risk : Reward</span>
                    <span class="pos-payoff-time mono">⏱ ${entryStr} → ${exitStr}</span>
                  </div>
                  <div class="pos-payoff-kpis">
                    <div class="ppk-cell">
                      <span class="ppk-lbl">Max Risk</span>
                      <span class="ppk-val neg-txt">${maxRiskTxt}</span>
                    </div>
                    <div class="ppk-cell">
                      <span class="ppk-lbl">Max Reward</span>
                      <span class="ppk-val pos-txt">${maxRewardTxt}</span>
                    </div>
                    <div class="ppk-cell">
                      <span class="ppk-lbl">Max R : R</span>
                      <span class="ppk-val">${p.risk_reward_text || "—"}</span>
                    </div>
                    <div class="ppk-cell">
                      <span class="ppk-lbl">Breakevens</span>
                      <span class="ppk-val" style="font-size:11px;">${beListTxt}</span>
                    </div>
                  </div>
                  ${fullPayoffSvgHtml}
                </div>
              </div>
            </div>
          </div>
        `;
      })
      .join("");
  };

  // Render Paper Trade Cards (Click-and-Drop Total Strategy Summary -> Leg Details)
  const pEmpty = document.getElementById("posPaperEmpty");
  const pList = document.getElementById("posPaperList");
  const pRows = paper.positions || [];
  if (pEmpty && pList) {
    pEmpty.classList.toggle("hidden", pRows.length > 0);
    pList.innerHTML = renderComboCardsHtml(pRows, "paper", state.expandedPaperIds);
  }

  // Render Live FYERS Combination Cards + Raw Open Legs & Orderbook
  const lcEmpty = document.getElementById("posLiveCombosEmpty");
  const lcList = document.getElementById("posLiveCombosList");
  const lcRows = live.combos || [];
  if (lcEmpty && lcList) {
    lcEmpty.classList.toggle("hidden", lcRows.length > 0);
    lcList.innerHTML = renderComboCardsHtml(lcRows, "live", state.expandedLiveIds);
  }

  // Render Live FYERS Positions & Orderbook
  const liveNotice = document.getElementById("posLiveNotice");
  const liveBody = document.getElementById("posLiveBody");
  const ordersBody = document.getElementById("posLiveOrdersBody");
  if (liveNotice) {
    if (!live.connected && live.error) {
      liveNotice.textContent = live.error;
      liveNotice.classList.remove("hidden");
    } else {
      liveNotice.classList.add("hidden");
    }
  }
  if (liveBody) {
    const lp = live.positions || [];
    liveBody.innerHTML = lp.length
      ? lp
          .map(
            (r) => `
          <tr>
            <td class="mono">${r.symbol}</td>
            <td>${r.product_type}</td>
            <td class="${r.side === "BUY" ? "pos-txt" : r.side === "SELL" ? "neg-txt" : ""}"><strong>${r.side}</strong></td>
            <td>${r.net_qty}</td>
            <td>${Number(r.avg_price || 0).toFixed(2)}</td>
            <td>${Number(r.ltp || 0).toFixed(2)}</td>
            <td class="${pnlCls(r.pl)}"><strong>${fmtPnl(r.pl)}</strong></td>
            <td>${r.net_qty !== 0 ? `<button type="button" class="u-mini-btn danger" data-live-exit="${r.id}">Exit</button>` : "Closed"}</td>
          </tr>
        `
          )
          .join("")
      : `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:16px;">No live positions found on FYERS today.</td></tr>`;
  }
  if (ordersBody) {
    const lo = live.orders || [];
    ordersBody.innerHTML = lo.length
      ? lo
          .map(
            (o) => `
          <tr>
            <td>${o.time || "—"}</td>
            <td class="mono">${o.symbol}</td>
            <td class="${o.side === "BUY" ? "pos-txt" : "neg-txt"}">${o.side}</td>
            <td>${o.filled_qty}/${o.qty}</td>
            <td>${o.product_type}</td>
            <td>${Number(o.traded_price || o.limit_price || 0).toFixed(2)}</td>
            <td>${o.status}</td>
            <td>${o.message || "—"}</td>
          </tr>
        `
          )
          .join("")
      : `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:12px;">No FYERS orders placed today.</td></tr>`;
  }

  // Render Consolidated Trading Expense Tab
  document.querySelectorAll(".pos-exp-filter-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.expFilter === expFilter);
  });
  const expEmpty = document.getElementById("posExpensesEmpty");
  const expContent = document.getElementById("posExpensesContent");
  const expCard = document.getElementById("posExpensesSummaryCard");
  const expTbody = document.getElementById("posExpensesTableBody");
  if (expEmpty && expContent) {
    expEmpty.classList.toggle("hidden", expFilteredRows.length > 0);
    expContent.classList.toggle("hidden", expFilteredRows.length === 0);
  }
  if (expCard && expFilteredRows.length) {
    expCard.innerHTML = `
      <div class="pos-exp-ledger-head">
        <span>Consolidated Trading Charges (${consExp.trades_count || 0} Trades · ${consExp.orders_count || 0} Single Orders @ ₹20)</span>
        <span class="mono">Gross MTM <strong class="${pnlCls(consExp.gross_pnl)}">${fmtPnl(consExp.gross_pnl)}</strong> → Net P&amp;L <strong class="${pnlCls(consNetPnl)}">${fmtPnl(consNetPnl)}</strong></span>
      </div>
      <div class="pos-exp-body">
        ${_expenseChargeRowsHtml({ ...consExp, exchange: "NSE/BSE" }, consExp.orders_count || 0, "NSE 0.03503% / BSE 0.0325%", consTotalExp)}
      </div>
    `;
  }
  if (expTbody) {
    expTbody.innerHTML = expFilteredRows.length
      ? expFilteredRows
          .map((r) => {
            const e = r.expenses || {};
            const totE = Number(r.total_expenses ?? e.total_expenses ?? 0);
            const netP = Number(r.net_pnl ?? Number(r.pnl || 0) - totE);
            const otherStat = Number(e.stamp_duty || 0) + Number(e.sebi_charges || 0) + Number(e.ipft_charges || 0);
            return `
              <tr>
                <td><span class="pos-pill ${r._tradeMode === "LIVE" ? "open" : "closed"}">${r._tradeMode}</span></td>
                <td><strong>${r.index_key} ${r.side} ${String(r.strategy || "").replace(/_/g, " ").toUpperCase()} (${r.ratio}) @ ${r.strike}</strong></td>
                <td><span class="pos-pill ${r.status === "OPEN" ? "open" : "closed"}">${r.status}</span></td>
                <td class="mono">${e.orders_count || (r.legs || []).length * 2}</td>
                <td class="mono">₹${fmtInt(e.total_turnover || 0)}</td>
                <td class="mono">₹${fmtNum(e.brokerage || 0, 2)}</td>
                <td class="mono">₹${fmtNum(e.stt || 0, 2)}</td>
                <td class="mono">₹${fmtNum(e.exchange_txn_charges || 0, 2)}</td>
                <td class="mono">₹${fmtNum(e.integrated_gst || 0, 2)}</td>
                <td class="mono">₹${fmtNum(otherStat, 2)}</td>
                <td class="mono neg-txt"><strong>₹${fmtNum(totE, 2)}</strong></td>
                <td class="mono ${pnlCls(r.pnl)}">${fmtPnl(r.pnl)}</td>
                <td class="mono ${pnlCls(netP)}"><strong>${fmtPnl(netP)}</strong></td>
              </tr>
            `;
          })
          .join("")
      : "";
  }
}

function setupPositionsEventHandlers() {
  document.querySelectorAll(".pos-mode-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchPositionsMode(btn.dataset.posMode || "paper");
    });
  });
  document.querySelectorAll(".pos-exp-filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.expensesFilter = btn.dataset.expFilter || "all";
      renderPositionsView();
    });
  });
  document.getElementById("posKpisRow")?.addEventListener("click", (e) => {
    const act = e.target.closest("[data-kpi-action]")?.dataset.kpiAction;
    if (act === "open-paper-exp") {
      state.expensesFilter = "paper";
      switchPositionsMode("expenses");
    } else if (act === "open-live-exp") {
      state.expensesFilter = "live";
      switchPositionsMode("expenses");
    }
  });
  document.getElementById("posRefreshBtn")?.addEventListener("click", () => loadPositions());

  document.getElementById("posPaperList")?.addEventListener("click", async (e) => {
    const closeId = e.target.closest("[data-paper-close]")?.dataset.paperClose;
    if (closeId) {
      await fetch(`/api/positions/paper/${encodeURIComponent(closeId)}/close`, {
        method: "POST",
        headers: adminHeaders(),
      });
      await loadPositions();
      await loadJournal();
      return;
    }
    const delId = e.target.closest("[data-paper-del]")?.dataset.paperDel;
    if (delId) {
      await fetch(`/api/positions/paper/${encodeURIComponent(delId)}`, {
        method: "DELETE",
        headers: adminHeaders(),
      });
      delete state.expandedPaperIds[delId];
      await loadPositions();
      return;
    }
    const toggleId = e.target.closest("[data-toggle-pos]")?.dataset.togglePos;
    if (toggleId) {
      state.expandedPaperIds[toggleId] = !state.expandedPaperIds[toggleId];
      const card = document.querySelector(`.pos-combo-card[data-pos-card="${toggleId}"]`);
      if (card) card.classList.toggle("expanded", Boolean(state.expandedPaperIds[toggleId]));
      renderPositionsView();
    }
  });

  document.getElementById("posLiveCombosList")?.addEventListener("click", async (e) => {
    const closeId = e.target.closest("[data-live-combo-close]")?.dataset.liveComboClose;
    if (closeId) {
      if (!confirm("Square off ALL legs of this Live FYERS combination right now? (Short legs covered first)")) return;
      const res = await fetch(`/api/positions/live/combo/${encodeURIComponent(closeId)}/close`, {
        method: "POST",
        headers: adminHeaders(),
      });
      const out = await res.json();
      if (!res.ok) {
        alert(out.detail || "Failed to square off live combination");
      }
      await loadPositions();
      await loadJournal();
      return;
    }
    const delId = e.target.closest("[data-live-combo-del]")?.dataset.liveComboDel;
    if (delId) {
      await fetch(`/api/positions/live/combo/${encodeURIComponent(delId)}`, {
        method: "DELETE",
        headers: adminHeaders(),
      });
      delete state.expandedLiveIds[delId];
      await loadPositions();
      return;
    }
    const toggleId = e.target.closest("[data-toggle-live-combo]")?.dataset.toggleLiveCombo;
    if (toggleId) {
      state.expandedLiveIds[toggleId] = !state.expandedLiveIds[toggleId];
      const card = document.querySelector(`.pos-combo-card[data-live-combo-card="${toggleId}"]`);
      if (card) card.classList.toggle("expanded", Boolean(state.expandedLiveIds[toggleId]));
      renderPositionsView();
    }
  });

  document.getElementById("posLiveBody")?.addEventListener("click", async (e) => {
    const exitId = e.target.closest("[data-live-exit]")?.dataset.liveExit;
    if (!exitId) return;
    if (!confirm(`Square off live FYERS position ${exitId}?`)) return;
    const res = await fetch("/api/positions/live/exit", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ position_id: exitId }),
    });
    const out = await res.json();
    if (!res.ok) {
      alert(out.detail || "Failed to exit position");
    }
    await loadPositions();
  });

  document.getElementById("posExitAllBtn")?.addEventListener("click", async () => {
    if (!confirm("Exit ALL open live positions on FYERS?")) return;
    const res = await fetch("/api/positions/live/exit", {
      method: "POST",
      headers: adminHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({}),
    });
    const out = await res.json();
    if (!res.ok) alert(out.detail || "Exit all failed");
    await loadPositions();
  });

  setInterval(() => {
    if (state.activeView === "positions") loadPositions();
  }, 2000);
  setInterval(() => {
    if (state.activeView === "sheets" && (state.activeHighlights || []).length > 0) loadPositions();
  }, 12000);
}

// Init
(function init() {
  const savedTheme = localStorage.getItem("stratdesk_theme");
  if (savedTheme) document.documentElement.dataset.theme = savedTheme;
  const savedLeft = localStorage.getItem("stratdesk_left_collapsed");
  if (savedLeft === "1") setLeftSidebarCollapsed(true);
  syncControlsUI();
  setupEventHandlers();
  setupPositionsEventHandlers();
  loadAuthSession();
  loadPositions();
  connectWebSocket();

  const urlParams = new URLSearchParams(location.search);
  if (urlParams.get("fyers_connected") === "1") {
    history.replaceState({}, "", "/");
  } else if (urlParams.get("fyers_error")) {
    const ab = document.getElementById("alertBanner");
    if (ab) {
      ab.textContent = `Fyers login error: ${urlParams.get("fyers_error")}`;
      ab.classList.remove("hidden");
    }
    history.replaceState({}, "", "/");
  }
})();

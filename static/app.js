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
  document.getElementById("toolsTitle").textContent = `${state.activeIndex} Full Option Chain & OI Profile`;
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

  if (data.custom_watchlist) {
    renderCustomWatchlist(data.custom_watchlist);
    const wlCountEl = document.getElementById("rwlRailCount");
    if (wlCountEl) wlCountEl.textContent = `WL ${data.custom_watchlist.active_slot || 1}`;
  }
  if (data.fii_dii_latest && data.fii_dii_latest.fii_net !== undefined) {
    const l = data.fii_dii_latest;
    const fiiEl = document.getElementById("rfiiFiiNet");
    if (fiiEl) {
      const n = Number(l.fii_net || 0);
      const s = n >= 0 ? "+" : "";
      fiiEl.textContent = `${s}${fmtInt(n)}`;
      fiiEl.className = `rm-badge ${n >= 0 ? "pos" : "neg"}`;
    }
  }
  if (data.sectors_summary) {
    const ss = data.sectors_summary;
    const secEl = document.getElementById("rsecBreadth");
    if (secEl) secEl.textContent = `${ss.total_up}▲ ${ss.total_down}▼`;
  }
  if (state.activeView === "sectors") {
    if (!state._secTick || state._secTick % 2 === 0) {
      loadSectors();
    }
    state._secTick = (state._secTick || 0) + 1;
  }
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
  document.querySelectorAll(".rail-tool-subitem:not(.rail-pos-subitem)").forEach((b) => {
    b.classList.toggle("active", view === "tools" && b.dataset.subtool === state.toolsSubTab);
  });
  document.querySelectorAll(".rail-pos-subitem").forEach((b) => {
    b.classList.toggle("active", view === "positions" && b.dataset.posMode === state.positionsMode);
  });
  document.querySelectorAll(".rail-menu-item[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
  });
  document.querySelectorAll(".view-panel").forEach((p) => p.classList.toggle("active", p.id === `view-${view}`));
  if (view === "fiidii") loadFiiDii(false);
  if (view === "sectors") loadSectors();
  if (view === "journal") loadJournal();
  if (view === "optionchain") loadFullOptionChain();
  if (view === "tools") loadToolsAnalytics();
  if (view === "movers") loadIndexMovers();
  if (view === "orderblock") loadOrderBlockData();
  if (view === "positions") loadPositions();
  if (view === "watchlist") {
    if (state.tvChartOpen) requestAnimationFrame(() => loadTvChart());
  }
}

async function loadFiiDii(forceRefresh = false) {
  const res = await fetch(`/api/fii-dii?refresh=${forceRefresh ? "true" : "false"}`);
  if (!res.ok) return;
  state.fiiData = await res.json();
  renderFiiDii();
}

function renderFiiDii() {
  const data = state.fiiData;
  if (!data) return;
  const rows = data.rows || [];
  const total = rows.length;
  const totalPages = Math.max(1, Math.ceil(total / state.fiiPageSize));
  state.fiiPage = Math.min(Math.max(1, state.fiiPage), totalPages);
  const start = (state.fiiPage - 1) * state.fiiPageSize;
  const pageRows = rows.slice(start, start + state.fiiPageSize);

  document.getElementById("fiiSourceSub").textContent =
    data.source === "nse_live" ? "Live NSE Capital Market Activity" : "Capital Market Activity (Latest Cached / NSE)";

  const latest = data.latest || rows[0];
  if (latest) {
    const mk = (lbl, val) => {
      const sign = val >= 0 ? "+" : "";
      const cls = val >= 0 ? "pos-txt" : "neg-txt";
      return `<div class="fii-kpi"><div class="fii-kpi-lbl">${lbl} (${latest.date})</div><div class="fii-kpi-val ${cls}">${sign}${fmtNum(val, 2)} Cr</div></div>`;
    };
    document.getElementById("fiiSummaryStrip").innerHTML =
      mk("FII NET", latest.fii_net) +
      mk("IN MARKET", latest.in_market) +
      mk("DII NET", latest.dii_net);
  }

  document.getElementById("fiiDiiBody").innerHTML = pageRows
    .map((r) => {
      const fiiCls = r.fii_net >= 0 ? "pos-txt" : "neg-txt";
      const diiCls = r.dii_net >= 0 ? "pos-txt" : "neg-txt";
      const mktCls = r.in_market >= 0 ? "pos" : "neg";
      return `
        <tr>
          <td>${r.date}</td>
          <td>${fmtNum(r.fii_buy, 2)}</td>
          <td>${fmtNum(r.fii_sell, 2)}</td>
          <td class="${fiiCls}">${fmtNum(r.fii_net, 2)}</td>
          <td><span class="in-mkt-pill ${mktCls}">${fmtNum(r.in_market, 2)}</span></td>
          <td class="${diiCls}">${fmtNum(r.dii_net, 2)}</td>
          <td>${fmtNum(r.dii_buy, 2)}</td>
          <td>${fmtNum(r.dii_sell, 2)}</td>
        </tr>
      `;
    })
    .join("");

  document.getElementById("fiiTotalCount").textContent = `Total Count: ${data.total_count || total}`;
  const endIdx = Math.min(total, start + pageRows.length);
  document.getElementById("fiiRangeLbl").textContent = total ? `${start + 1}–${endIdx} of ${total}` : "0";
  document.getElementById("fiiPageNumLbl").textContent = `${state.fiiPage}/${totalPages}`;
}

async function loadSectors() {
  const res = await fetch("/api/sectors");
  if (!res.ok) return;
  state.sectorsData = await res.json();
  renderSectorsView();
}

function computeTreemapRects(items, x, y, w, h) {
  // Slice-and-dice balanced treemap layout for clean crisp boxes
  if (!items.length) return [];
  const total = items.reduce((acc, it) => acc + Math.max(0.01, it.val), 0);
  const rects = [];
  let cx = x;
  let cy = y;
  let cw = w;
  let ch = h;

  const recurse = (sub, rx, ry, rw, rh) => {
    if (sub.length === 1) {
      rects.push({ item: sub[0].ref, x: rx, y: ry, w: rw, h: rh });
      return;
    }
    const subSum = sub.reduce((a, b) => a + b.val, 0) || 1;
    let half = 0;
    let splitIdx = 1;
    for (let i = 0; i < sub.length - 1; i++) {
      half += sub[i].val;
      splitIdx = i + 1;
      if (half >= subSum * 0.45) break;
    }
    const left = sub.slice(0, splitIdx);
    const right = sub.slice(splitIdx);
    const ratio = left.reduce((a, b) => a + b.val, 0) / subSum;
    if (rw >= rh) {
      const lw = rw * ratio;
      recurse(left, rx, ry, lw, rh);
      recurse(right, rx + lw, ry, rw - lw, rh);
    } else {
      const lh = rh * ratio;
      recurse(left, rx, ry, rw, lh);
      recurse(right, rx, ry + lh, rw, rh - lh);
    }
  };
  recurse(
    items.map((it) => ({ val: Math.max(0.01, it.val), ref: it })),
    cx,
    cy,
    cw,
    ch
  );
  return rects;
}

function tileBgColor(pct) {
  if (pct >= 3) return "#0d7a3e";
  if (pct >= 1.5) return "#15803d";
  if (pct > 0) return "#229954";
  if (pct <= -3) return "#b91c1c";
  if (pct <= -1.5) return "#c0392b";
  if (pct < 0) return "#d9534f";
  return "#64748b";
}

function renderSectorsView() {
  const data = state.sectorsData;
  if (!data) return;
  const sectors = data.sectors || [];

  const breadthEl = document.getElementById("sectorsTotalBreadth");
  breadthEl.textContent = `${data.total_up} Up / ${data.total_down} Down`;
  breadthEl.className = `delta-pill ${data.total_up >= data.total_down ? "pos" : "neg"}`;

  // 1. Treemap Heatmap
  const grid = document.getElementById("sectorHeatmapGrid");
  const W = grid.clientWidth || 1040;
  const H = grid.clientHeight || 410;
  const secNodes = computeTreemapRects(
    sectors.map((s) => ({ ...s, val: s.stocks.length + Math.abs(s.score) * 1.4 })),
    0,
    0,
    W,
    H
  );

  let tmHtml = "";
  for (const sn of secNodes) {
    const s = sn.item;
    const innerW = Math.max(20, sn.w - 4);
    const innerH = Math.max(20, sn.h - 20);
    const stockNodes = computeTreemapRects(
      s.stocks.map((st) => ({ ...st, val: st.weight })),
      0,
      0,
      innerW,
      innerH
    );
    const tilesHtml = stockNodes
      .map((tn) => {
        const st = tn.item;
        const showPct = tn.w > 46 && tn.h > 28;
        const showLbl = tn.w > 28 && tn.h > 16;
        const sign = st.change_pct >= 0 ? "+" : "";
        return `
          <div class="tm-tile"
               data-sector="${s.sector}"
               data-label="${st.label}"
               data-symbol="${st.symbol}"
               data-ltp="${st.ltp}"
               data-pct="${st.change_pct}"
               style="left:${tn.x.toFixed(1)}px;top:${tn.y.toFixed(1)}px;width:${tn.w.toFixed(1)}px;height:${tn.h.toFixed(1)}px;background:${tileBgColor(st.change_pct)}">
            ${showLbl ? `<span class="tm-tile-lbl">${st.label}</span>` : ""}
            ${showPct ? `<span class="tm-tile-pct">${sign}${st.change_pct.toFixed(2)}%</span>` : ""}
          </div>
        `;
      })
      .join("");

    tmHtml += `
      <div class="tm-sector-box" style="left:${sn.x.toFixed(1)}px;top:${sn.y.toFixed(1)}px;width:${sn.w.toFixed(1)}px;height:${sn.h.toFixed(1)}px;">
        <div class="tm-sector-hdr">
          <span>${s.sector}</span>
          <span style="color:${s.avg_chg_pct >= 0 ? "var(--pos)" : "var(--neg)"}">${s.up}▲ ${s.down}▼</span>
        </div>
        <div class="tm-sector-tiles">${tilesHtml}</div>
      </div>
    `;
  }
  grid.innerHTML = tmHtml;

  // 2. Single Sector Up / Down Table
  document.getElementById("sectorBreadthBody").innerHTML = sectors
    .map((s) => {
      const upPct = s.total ? (s.up / s.total) * 100 : 50;
      const scCls = s.score >= 0 ? "pos-txt" : "neg-txt";
      const avgCls = s.avg_chg_pct >= 0 ? "pos-txt" : "neg-txt";
      const scSign = s.score >= 0 ? "+" : "";
      const avgSign = s.avg_chg_pct >= 0 ? "+" : "";
      return `
        <tr class="sector-row-click" data-sector="${s.sector}">
          <td><strong>${s.sector}</strong></td>
          <td>${s.total}</td>
          <td class="pos-txt">${s.up}</td>
          <td class="neg-txt">${s.down}</td>
          <td>
            <span class="ad-bar-wrap" title="${s.up} Up / ${s.down} Down">
              <span class="ad-bar-up" style="display:block;width:${upPct.toFixed(1)}%"></span>
            </span>
          </td>
          <td class="${scCls}">${scSign}${s.score.toFixed(2)}</td>
          <td class="${avgCls}">${avgSign}${s.avg_chg_pct.toFixed(2)}%</td>
          <td class="pos-txt">${s.top_gainer.label} (${s.top_gainer.change_pct >= 0 ? "+" : ""}${s.top_gainer.change_pct.toFixed(2)}%)</td>
          <td class="neg-txt">${s.top_loser.label} (${s.top_loser.change_pct >= 0 ? "+" : ""}${s.top_loser.change_pct.toFixed(2)}%)</td>
        </tr>
      `;
    })
    .join("");

  if (state.selectedSector) {
    renderSectorDrilldown(state.selectedSector);
  }
}

function renderSectorDrilldown(sectorName) {
  const sec = (state.sectorsData?.sectors || []).find((s) => s.sector === sectorName);
  const card = document.getElementById("sectorDrilldownCard");
  if (!sec) {
    card.classList.add("hidden");
    return;
  }
  state.selectedSector = sectorName;
  document.getElementById("sectorDrillTitle").textContent =
    `${sec.sector} — ${sec.up} Stocks Up / ${sec.down} Stocks Down (${sec.total} Total)`;
  document.getElementById("sectorDrillBody").innerHTML = sec.stocks
    .map((st) => {
      const cls = st.change_pct >= 0 ? "pos-txt" : "neg-txt";
      const sign = st.change_pct >= 0 ? "+" : "";
      const status = st.change_pct > 0 ? "UP ▲" : st.change_pct < 0 ? "DOWN ▼" : "FLAT";
      return `
        <tr class="sec-drill-row" data-symbol="${st.symbol}" data-label="${st.label}" style="cursor:pointer;" title="Click to view TradingView chart &amp; add to active Watchlist">
          <td><strong>${st.label}</strong></td>
          <td class="mono">${st.symbol}</td>
          <td>₹${fmtNum(st.ltp, 2)}</td>
          <td class="${cls}">${sign}${fmtNum(st.change, 2)}</td>
          <td class="${cls}">${sign}${st.change_pct.toFixed(2)}%</td>
          <td class="${cls}">${status}</td>
        </tr>
      `;
    })
    .join("");
  card.classList.remove("hidden");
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
              <td class="mono" style="font-size:11px;white-space:nowrap;">${t.exit_time || (String(t.notes || "").includes("[PAPER #") ? "OPEN" : "—")}</td>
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

function renderCustomWatchlist(wl) {
  state.wlData = wl;
  state.wlSlot = wl.active_slot || 1;
  const railCnt = document.getElementById("rwlRailCount");
  if (railCnt) railCnt.textContent = `W${state.wlSlot}`;

  const nameInput = document.getElementById("rwlNameInput");
  if (nameInput && document.activeElement !== nameInput) {
    nameInput.value = wl.slot_name || `Watchlist ${state.wlSlot}`;
  }

  document.querySelectorAll("#rwlSlotsBar .wl-circle-pill").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.slot) === state.wlSlot);
  });

  const itemsBody = document.getElementById("rwlItemsBody");
  const emptyEl = document.getElementById("wlEmptyState");
  const tableWrap = document.getElementById("wlFullTableWrap");
  const countLbl = document.getElementById("wlFullCountLbl");
  const items = (wl.items || []).slice();

  const total = items.length;
  const upCount = items.filter((it) => Number(it.change || 0) >= 0).length;
  const downCount = Math.max(0, total - upCount);
  const upPct = total > 0 ? (upCount / total) * 100 : 0;
  const downPct = total > 0 ? (downCount / total) * 100 : 0;

  const advFill = document.getElementById("wlAdvFill");
  const decFill = document.getElementById("wlDecFill");
  const upLbl = document.getElementById("wlUpLbl");
  const downLbl = document.getElementById("wlDownLbl");
  if (advFill) advFill.style.width = `${total > 0 ? upPct : 50}%`;
  if (decFill) decFill.style.width = `${total > 0 ? downPct : 50}%`;
  if (upLbl) upLbl.textContent = `${upCount} Instruments (${upPct.toFixed(2)}% Up)`;
  if (downLbl) downLbl.textContent = `${downCount} Instruments (${downPct.toFixed(2)}% Down)`;
  if (countLbl) {
    countLbl.textContent = `${total} Instrument${total === 1 ? "" : "s"}`;
  }

  const arrowEl = document.getElementById("wlSortArrow");
  if (arrowEl) {
    arrowEl.textContent = state.wlSortAsc === true ? "▲" : state.wlSortAsc === false ? "▼" : "⇅";
  }

  if (!total) {
    if (emptyEl) emptyEl.classList.remove("hidden");
    if (tableWrap) tableWrap.classList.add("hidden");
    if (itemsBody) itemsBody.innerHTML = "";
    return;
  }

  if (emptyEl) emptyEl.classList.add("hidden");
  if (tableWrap) tableWrap.classList.remove("hidden");

  if (state.wlSortAsc !== null) {
    items.sort((a, b) => {
      const la = String(a.label || a.symbol || "").toUpperCase();
      const lb = String(b.label || b.symbol || "").toUpperCase();
      return state.wlSortAsc ? la.localeCompare(lb) : lb.localeCompare(la);
    });
  }

  let html = "";
  for (const it of items) {
    const ltp = Number(it.ltp || 0);
    const chg = Number(it.change || 0);
    const chgPct = Number(it.change_pct || 0);
    const low = Number(it.low ?? ltp);
    const high = Number(it.high ?? ltp);
    const dec = ltp > 0 && ltp < 10 ? 4 : 2;
    const isPos = chg >= 0;
    const chgCls = isPos ? "pos-txt" : "neg-txt";
    const pctCls = isPos ? "pos" : "neg";
    const isIndian = it.symbol.startsWith("NSE:") || it.symbol.startsWith("BSE:") || it.symbol.startsWith("MCX:");
    const ccy = isIndian && !it.symbol.endsWith("-INDEX") ? "₹" : it.symbol.endsWith("-INDEX") || it.symbol.startsWith("^") ? "" : "$";
    const span = high - low;
    const pctPos = span > 0 ? Math.max(0, Math.min(100, ((ltp - low) / span) * 100)) : 50;
    const initials = String(it.label || it.symbol || "ST").replace(/[^A-Z0-9]/gi, "").slice(0, 2).toUpperCase() || "ST";
    const bgCol = wlBadgeColor(it.label || it.symbol);
    const isAct = it.symbol.toUpperCase() === state.tvSymbol.toUpperCase() && state.tvChartOpen ? "active" : "";

    html += `
      <tr class="wl-row ${isAct}" draggable="true" data-symbol="${it.symbol}" data-label="${it.label}" title="Click to open TradingView chart in new tab · Drag up/down to reorder">
        <td class="wl-td-inst">
          <div class="wl-inst-cell">
            <span class="wl-drag-grip" title="Drag up or down">⋮⋮</span>
            <span class="wl-inst-avatar" style="background:${bgCol}">${initials}</span>
            <div class="wl-inst-text">
              <div class="wl-inst-sym">${it.label}</div>
              <div class="wl-inst-name">${it.full_name || it.label}</div>
            </div>
          </div>
        </td>
        <td class="wl-td-num mono wl-ltp-cell">${ccy}${fmtNum(ltp, dec)}</td>
        <td class="wl-td-range">
          <div class="wl-range-wrap">
            <span class="wl-rng-val mono">${ccy}${fmtNum(low, dec)}</span>
            <div class="wl-rng-track">
              <div class="wl-rng-fill"></div>
              <span class="wl-rng-ptr" style="left:${pctPos.toFixed(1)}%">▼</span>
            </div>
            <span class="wl-rng-val mono">${ccy}${fmtNum(high, dec)}</span>
          </div>
        </td>
        <td class="wl-td-num mono ${chgCls}">${fmtNum(chg, dec)}</td>
        <td class="wl-td-center"><span class="wl-pct-pill ${pctCls} mono">${fmtNum(chgPct, 2)}</span></td>
        <td class="wl-td-center">
          <button class="wl-trash-btn rwl-del" data-symbol="${it.symbol}" type="button" title="Remove from watchlist">🗑</button>
        </td>
      </tr>
    `;
  }
  itemsBody.innerHTML = html;

  // Keep live last candle synchronized if active symbol is in watchlist
  const match = items.find((it) => it.symbol.toUpperCase() === state.tvSymbol.toUpperCase());
  if (match && state.tvCandles.length) {
    const lastC = state.tvCandles[state.tvCandles.length - 1];
    lastC.close = match.ltp;
    lastC.high = Math.max(lastC.high, match.ltp);
    lastC.low = Math.min(lastC.low, match.ltp);
    if (state.activeView === "watchlist" && state.tvChartOpen) drawTvChart();
  }
}

function buildSuggestionsList(query) {
  const q = (query || "").trim().toUpperCase();
  const baseCatalog = (state.wlData?.catalog || []).slice();

  // Also include live active option chain contracts so users can pick CE/PE strikes easily
  const chainRows = state.lastPayload?.option_chain || [];
  for (const row of chainRows) {
    if (row.call_symbol) {
      baseCatalog.push({
        symbol: row.call_symbol,
        label: `${state.activeIndex} ${row.strike} CE`,
        kind: "OPTION",
      });
    }
    if (row.put_symbol) {
      baseCatalog.push({
        symbol: row.put_symbol,
        label: `${state.activeIndex} ${row.strike} PE`,
        kind: "OPTION",
      });
    }
  }

  return baseCatalog
    .filter((item) => {
      if (!q) return true;
      return (
        item.label.toUpperCase().includes(q) ||
        item.symbol.toUpperCase().includes(q) ||
        String(item.full_name || "").toUpperCase().includes(q)
      );
    })
    .slice(0, 18);
}

function renderSuggestions(query) {
  const box = document.getElementById("rwlSuggestBox");
  const list = buildSuggestionsList(query);
  if (!list.length) {
    box.classList.add("hidden");
    return;
  }
  box.innerHTML = list
    .map(
      (it) => `
      <button type="button" class="rwl-suggest-item" data-symbol="${it.symbol}" data-label="${it.label}" data-kind="${it.kind}">
        <span><strong>${it.label}</strong> <span style="color:var(--text-muted);font-size:10px">${it.symbol}</span></span>
      </button>
    `
    )
    .join("");
  box.classList.remove("hidden");
}

async function selectWatchlistSlot(slotNum, openFull = true) {
  state.wlSlot = Number(slotNum);
  if (openFull) switchMainView("watchlist");
  await fetch(`/api/watchlists/${state.wlSlot}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ activate: true }),
  });
  sendWsUpdate();
}

async function addSymbolToWatchlist(symbol, label = null, kind = null, clearSearch = true) {
  if (!symbol || !symbol.trim()) return;
  const res = await fetch(`/api/watchlists/${state.wlSlot}/items`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol: symbol.trim(), label, kind }),
  });
  if (res.ok) {
    renderCustomWatchlist(await res.json());
    if (clearSearch) {
      const inp = document.getElementById("rwlSearchInput");
      if (inp) inp.value = "";
      document.getElementById("rwlSuggestBox")?.classList.add("hidden");
    }
  }
}

function openSymbolChart(symbol, label = null, interval = "1D") {
  const sym = String(symbol || "").trim();
  if (!sym) return;
  const lbl = String(label || sym).trim();
  const qs = new URLSearchParams({
    symbol: sym,
    label: lbl,
    slot: String(state.wlSlot || 1),
  });
  if (interval && interval !== "1D") qs.set("interval", interval);
  window.open(`/chart?${qs.toString()}`, "_blank", "noopener");

  const alreadyLoaded = (state.wlData?.items || []).some(
    (it) => String(it.symbol || "").toUpperCase() === sym.toUpperCase()
  );
  if (!alreadyLoaded) {
    addSymbolToWatchlist(sym, lbl, null, false);
  }
}

function sendWsUpdate() {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.send(
      JSON.stringify({
        index: state.activeIndex,
        expiry: state.selectedExpiry,
        params: state.params,
        wl_slot: state.wlSlot,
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
  if (s === "calendar" || s === "diagonal" || s === "double_diagonal" || s === "broken_wing_butterfly") {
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

function drawPayoffSvg(curve, spot, breakevens) {
  const svg = document.getElementById("payoffSvg");
  const W = 720;
  const H = 260;
  const pad = { l: 55, r: 20, t: 18, b: 28 };
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;

  const xs = curve.map((c) => c.spot);
  const ys = curve.map((c) => c.pnl_lot);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys, -100);
  const maxY = Math.max(...ys, 100);
  const spanY = maxY - minY || 1;

  const sx = (x) => pad.l + ((x - minX) / (maxX - minX || 1)) * innerW;
  const sy = (y) => pad.t + ((maxY - y) / spanY) * innerH;
  const yZero = sy(0);
  const xSpot = sx(spot);

  const pts = curve.map((c) => `${sx(c.spot).toFixed(1)},${sy(c.pnl_lot).toFixed(1)}`).join(" ");

  let beLines = "";
  for (const be of breakevens || []) {
    const xBe = sx(be);
    beLines += `<line x1="${xBe}" y1="${pad.t}" x2="${xBe}" y2="${H - pad.b}" stroke="#f59e0b" stroke-dasharray="3,3" stroke-width="1"/>`;
    beLines += `<text x="${xBe}" y="${H - 8}" fill="#f59e0b" font-size="10" text-anchor="middle">BE ${be}</text>`;
  }

  svg.innerHTML = `
    <line x1="${pad.l}" y1="${yZero}" x2="${W - pad.r}" y2="${yZero}" stroke="#64748b" stroke-width="1.2" stroke-dasharray="4,4"/>
    <line x1="${xSpot}" y1="${pad.t}" x2="${xSpot}" y2="${H - pad.b}" stroke="#3b82f6" stroke-width="1.2" stroke-dasharray="3,3"/>
    <text x="${xSpot}" y="${pad.t - 4}" fill="#3b82f6" font-size="10" text-anchor="middle">Spot ${fmtInt(spot)}</text>
    ${beLines}
    <polyline fill="none" stroke="#10b981" stroke-width="2.5" points="${pts}" />
    <text x="${pad.l - 6}" y="${pad.t + 8}" fill="#22c55e" font-size="10" text-anchor="end">₹${fmtInt(maxY)}</text>
    <text x="${pad.l - 6}" y="${yZero + 3}" fill="#64748b" font-size="10" text-anchor="end">0</text>
    <text x="${pad.l - 6}" y="${H - pad.b}" fill="#ef4444" font-size="10" text-anchor="end">₹${fmtInt(minY)}</text>
  `;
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

  const toolsGroup = document.getElementById("railToolsGroup");
  const toolsGroupBtn = document.getElementById("railToolsGroupBtn");
  const setToolsGroupOpen = (isOpen) => {
    if (!toolsGroup || !toolsGroupBtn) return;
    toolsGroup.classList.toggle("collapsed", !isOpen);
    toolsGroupBtn.setAttribute("aria-expanded", String(Boolean(isOpen)));
    localStorage.setItem("stratdesk_tools_group_open", isOpen ? "1" : "0");
  };
  const savedToolsOpen = localStorage.getItem("stratdesk_tools_group_open");
  if (savedToolsOpen === "0") setToolsGroupOpen(false);
  toolsGroupBtn?.addEventListener("click", () => {
    const isCollapsed = toolsGroup?.classList.contains("collapsed");
    setToolsGroupOpen(Boolean(isCollapsed));
  });

  document.querySelectorAll(".rail-tool-subitem:not(.rail-pos-subitem)").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sub = btn.dataset.subtool || "oc";
      switchMainView("tools");
      switchToolsSubTab(sub);
    });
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

  // Broken Wing Butterfly Ratio Pills (1:2:1, 1:1:1)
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

  document.getElementById("copCopyBtn")?.addEventListener("click", async () => {
    const setup = _activeCellPopover;
    if (!setup) return;
    const legLines = (setup.legs || []).map(
      (l) => `${l.action} ${l.qty}x ${l.strike} ${l.option_type}  ₹${Number(l.ltp || 0).toFixed(2)}`
    );
    const exact = Number.isFinite(setup.netExact) ? setup.netExact.toFixed(2) : "—";
    const rnd = setup.netDisplay || "—";
    const text = [
      `${setup.title} (${setup.index} | Strike: ${setup.strike})`,
      ...legLines,
      `NET STRATEGY PRICE: ${exact} (${rnd})`,
    ].join("\n");
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      const lbl = document.getElementById("copCopyLbl");
      if (lbl) {
        lbl.textContent = "Copied!";
        setTimeout(() => {
          lbl.textContent = "Copy";
        }, 1500);
      }
    } catch {}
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

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && _activeCellPopover) {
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
    if (state.activeView === "watchlist") drawTvChart();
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

  document.addEventListener("click", (e) => {
    if (!e.target.closest("#wlAddBar") && !e.target.closest("#wlOpenAddBtn")) {
      document.getElementById("rwlSuggestBox")?.classList.add("hidden");
    }
  });

  document.getElementById("leftRailToggleBtn").addEventListener("click", () => {
    setLeftSidebarCollapsed(true);
  });
  document.getElementById("leftRailOpenBtn").addEventListener("click", () => {
    setLeftSidebarCollapsed(false);
  });
  document.getElementById("wlOpenAddBtn").addEventListener("click", () => {
    const bar = document.getElementById("wlAddBar");
    bar.classList.toggle("hidden");
    if (!bar.classList.contains("hidden")) {
      document.getElementById("rwlSearchInput").focus();
    }
  });

  // FII / DII table controls
  document.getElementById("fiiRefreshBtn").addEventListener("click", () => loadFiiDii(true));
  document.getElementById("fiiPageSize").addEventListener("change", (e) => {
    state.fiiPageSize = Number(e.target.value || 10);
    state.fiiPage = 1;
    renderFiiDii();
  });
  document.getElementById("fiiPrevBtn").addEventListener("click", () => {
    if (state.fiiPage > 1) {
      state.fiiPage -= 1;
      renderFiiDii();
    }
  });
  document.getElementById("fiiNextBtn").addEventListener("click", () => {
    const total = (state.fiiData?.rows || []).length;
    const totalPages = Math.max(1, Math.ceil(total / state.fiiPageSize));
    if (state.fiiPage < totalPages) {
      state.fiiPage += 1;
      renderFiiDii();
    }
  });

  // Sector Scope handlers (Treemap tooltip + single sector table drilldown)
  document.getElementById("sectorsRefreshBtn").addEventListener("click", loadSectors);
  document.getElementById("sectorDrillClose").addEventListener("click", () => {
    state.selectedSector = null;
    document.getElementById("sectorDrilldownCard").classList.add("hidden");
  });
  document.getElementById("sectorBreadthBody").addEventListener("click", (e) => {
    const row = e.target.closest(".sector-row-click");
    if (!row) return;
    renderSectorDrilldown(row.dataset.sector);
  });
  document.getElementById("sectorDrillBody").addEventListener("click", (e) => {
    const row = e.target.closest(".sec-drill-row");
    if (!row || !row.dataset.symbol) return;
    openSymbolChart(row.dataset.symbol, row.dataset.label);
  });
  const hmGrid = document.getElementById("sectorHeatmapGrid");
  const tmTip = document.getElementById("treemapTooltip");
  hmGrid.addEventListener("mousemove", (e) => {
    const tile = e.target.closest(".tm-tile");
    if (!tile) {
      tmTip.classList.add("hidden");
      return;
    }
    const pct = Number(tile.dataset.pct || 0);
    const sign = pct >= 0 ? "+" : "";
    tmTip.innerHTML = `<strong>${tile.dataset.label}</strong> (${tile.dataset.sector})<br/>% chg: <span style="color:${pct >= 0 ? "#4ade80" : "#f87171"}">${sign}${pct.toFixed(2)}%</span> · ₹${fmtNum(tile.dataset.ltp, 2)}`;
    tmTip.style.left = `${e.clientX + 12}px`;
    tmTip.style.top = `${e.clientY + 12}px`;
    tmTip.classList.remove("hidden");
  });
  hmGrid.addEventListener("mouseleave", () => tmTip.classList.add("hidden"));
  hmGrid.addEventListener("click", (e) => {
    const tile = e.target.closest(".tm-tile");
    if (tile) renderSectorDrilldown(tile.dataset.sector);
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
      if (detectedIp) {
        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "sat-btn";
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
      dashLink.textContent = "Whitelist IP on FYERS Dashboard →";
      actions.appendChild(dashLink);
      if (state.authSession?.is_admin) {
        const pxBtn = document.createElement("button");
        pxBtn.type = "button";
        pxBtn.className = "sat-btn";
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

  document.getElementById("rwlSlotsBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".wl-circle-pill");
    if (!btn) return;
    selectWatchlistSlot(Number(btn.dataset.slot), true);
  });

  document.getElementById("rwlNameInput").addEventListener("change", async (e) => {
    const res = await fetch(`/api/watchlists/${state.wlSlot}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: e.target.value.trim(), activate: true }),
    });
    if (res.ok) renderCustomWatchlist(await res.json());
  });

  const searchInput = document.getElementById("rwlSearchInput");
  searchInput.addEventListener("focus", () => renderSuggestions(searchInput.value));
  searchInput.addEventListener("input", () => renderSuggestions(searchInput.value));
  searchInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addSymbolToWatchlist(searchInput.value);
    }
  });

  document.getElementById("rwlAddBtn").addEventListener("click", () => {
    addSymbolToWatchlist(searchInput.value);
  });

  document.getElementById("wlSortInst").addEventListener("click", () => {
    state.wlSortAsc = state.wlSortAsc === null ? true : state.wlSortAsc === true ? false : null;
    if (state.wlData) renderCustomWatchlist(state.wlData);
  });

  document.getElementById("rwlSuggestBox").addEventListener("click", (e) => {
    const item = e.target.closest(".rwl-suggest-item");
    if (!item) return;
    addSymbolToWatchlist(item.dataset.symbol, item.dataset.label, item.dataset.kind);
  });

  const wlBodyEl = document.getElementById("rwlItemsBody");
  wlBodyEl.addEventListener("click", async (e) => {
    const del = e.target.closest(".rwl-del");
    if (del) {
      e.stopPropagation();
      const sym = encodeURIComponent(del.dataset.symbol);
      const res = await fetch(`/api/watchlists/${state.wlSlot}/items?symbol=${sym}`, { method: "DELETE" });
      if (res.ok) renderCustomWatchlist(await res.json());
      return;
    }
    const row = e.target.closest(".wl-row");
    if (row) {
      const sym = row.dataset.symbol;
      const lbl = row.dataset.label || sym;
      state.tvSymbol = sym;
      state.tvLabel = lbl;
      openSymbolChart(sym, lbl);
    }
  });

  // Click & Drag Up/Down Reordering in Watchlist Table
  let wlDragSym = null;
  const clearWlDrop = () => {
    wlBodyEl.querySelectorAll(".wl-row").forEach((r) => {
      r.classList.remove("drag-over-top", "drag-over-bottom", "is-dragging");
    });
  };
  wlBodyEl.addEventListener("dragstart", (e) => {
    const row = e.target.closest(".wl-row");
    if (!row) return;
    wlDragSym = row.dataset.symbol;
    row.classList.add("is-dragging");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", wlDragSym);
  });
  wlBodyEl.addEventListener("dragover", (e) => {
    const row = e.target.closest(".wl-row");
    if (!row || !wlDragSym || row.dataset.symbol === wlDragSym) return;
    e.preventDefault();
    clearWlDrop();
    const r = row.getBoundingClientRect();
    const after = e.clientY > r.top + r.height / 2;
    row.classList.add(after ? "drag-over-bottom" : "drag-over-top");
  });
  wlBodyEl.addEventListener("drop", async (e) => {
    const target = e.target.closest(".wl-row");
    if (!target || !wlDragSym || target.dataset.symbol === wlDragSym) {
      clearWlDrop();
      return;
    }
    e.preventDefault();
    const syms = (state.wlData?.items || []).map((x) => x.symbol);
    const fromIdx = syms.indexOf(wlDragSym);
    let toIdx = syms.indexOf(target.dataset.symbol);
    if (fromIdx < 0 || toIdx < 0) {
      clearWlDrop();
      return;
    }
    const r = target.getBoundingClientRect();
    const after = e.clientY > r.top + r.height / 2;
    const [moved] = syms.splice(fromIdx, 1);
    toIdx = syms.indexOf(target.dataset.symbol) + (after ? 1 : 0);
    syms.splice(toIdx, 0, moved);
    clearWlDrop();
    wlDragSym = null;
    state.wlSortAsc = null;
    const res = await fetch(`/api/watchlists/${state.wlSlot}/reorder`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbols: syms }),
    });
    if (res.ok) renderCustomWatchlist(await res.json());
  });
  wlBodyEl.addEventListener("dragend", () => {
    wlDragSym = null;
    clearWlDrop();
  });

  // Open standalone Full-Screen TradingView Chart in a new browser tab
  function openStandaloneChart(sym, lbl) {
    const s = sym || state.wlData?.items?.[0]?.symbol || state.tvSymbol || "NSE:RELIANCE-EQ";
    const l = lbl || state.wlData?.items?.[0]?.label || state.tvLabel || s;
    openSymbolChart(s, l);
  }

  function setTvChartOpen(open) {
    state.tvChartOpen = Boolean(open);
    const term = document.getElementById("tvTerminal");
    if (term) term.classList.toggle("hidden", !state.tvChartOpen);
  }

  document.getElementById("tvWlToggleBtn").addEventListener("click", () => {
    openStandaloneChart();
  });
  document.getElementById("tvWlHideBtn")?.addEventListener("click", () => {
    setTvChartOpen(false);
  });

  document.getElementById("tvTfGroup").addEventListener("click", (e) => {
    const btn = e.target.closest(".tv-tf-btn");
    if (!btn) return;
    state.tvInterval = btn.dataset.tf;
    document.querySelectorAll("#tvTfGroup .tv-tf-btn").forEach((b) => b.classList.toggle("active", b === btn));
    loadTvChart();
  });

  document.getElementById("tvChartType").addEventListener("change", (e) => {
    state.tvChartType = e.target.value;
    drawTvChart();
  });

  document.getElementById("tvIndPills").addEventListener("click", (e) => {
    const btn = e.target.closest(".tv-ind-btn");
    if (!btn) return;
    const ind = btn.dataset.ind;
    state.tvIndicators[ind] = !state.tvIndicators[ind];
    btn.classList.toggle("active", state.tvIndicators[ind]);
    drawTvChart();
  });

  document.getElementById("tvRangeGroup").addEventListener("click", (e) => {
    const btn = e.target.closest(".tv-range-btn");
    if (!btn) return;
    state.tvBarsLimit = Number(btn.dataset.bars || 180);
    state.tvViewOffset = 0;
    document.querySelectorAll("#tvRangeGroup .tv-range-btn").forEach((b) => b.classList.toggle("active", b === btn));
    drawTvChart();
  });

  document.getElementById("tvResetZoomBtn").addEventListener("click", () => {
    state.tvBarsLimit = 180;
    state.tvViewOffset = 0;
    drawTvChart();
  });

  document.getElementById("tvDrawBar").addEventListener("click", (e) => {
    const btn = e.target.closest(".tv-tool-btn[data-tool]");
    if (!btn) return;
    state.tvTool = btn.dataset.tool;
    state.tvPendingPt = null;
    document.querySelectorAll("#tvDrawBar .tv-tool-btn[data-tool]").forEach((b) => b.classList.toggle("active", b === btn));
    updateDrawHint();
  });

  document.getElementById("tvUndoDrawBtn").addEventListener("click", () => {
    const list = state.tvDrawings[state.tvSymbol] || [];
    list.pop();
    saveTvDrawings();
    drawTvChart();
  });

  document.getElementById("tvClearDrawBtn").addEventListener("click", () => {
    state.tvDrawings[state.tvSymbol] = [];
    state.tvPendingPt = null;
    saveTvDrawings();
    updateDrawHint();
    drawTvChart();
  });

  setupTvCanvasInteraction();
}

function loadTvDrawings() {
  try {
    state.tvDrawings = JSON.parse(localStorage.getItem("stratdesk_tv_drawings") || "{}");
  } catch {
    state.tvDrawings = {};
  }
}

function saveTvDrawings() {
  localStorage.setItem("stratdesk_tv_drawings", JSON.stringify(state.tvDrawings));
}

function updateDrawHint() {
  const el = document.getElementById("tvDrawHint");
  if (!el) return;
  if (state.tvTool === "crosshair") {
    el.classList.add("hidden");
    return;
  }
  el.classList.remove("hidden");
  if (state.tvTool === "hline") {
    el.textContent = "Click chart to place Horizontal Line";
  } else if (state.tvPendingPt) {
    el.textContent = "Click end point";
  } else {
    el.textContent = `Click start point (${state.tvTool})`;
  }
}

async function loadTvChart() {
  const qs = new URLSearchParams({ symbol: state.tvSymbol, interval: state.tvInterval });
  const res = await fetch(`/api/chart/ohlcv?${qs.toString()}`);
  if (!res.ok) return;
  const d = await res.json();
  state.tvCandles = d.candles || [];
  state.tvSource = d.source || "simulated";
  state.tvLabel = d.label || state.tvSymbol;
  state.tvViewOffset = 0;

  document.getElementById("tvActiveLabel").textContent = state.tvLabel;
  document.getElementById("tvActiveSym").textContent = d.symbol;
  document.getElementById("tvChartSource").textContent = String(state.tvSource).toUpperCase();
  document.getElementById("tvClock").textContent = new Date().toLocaleTimeString("en-IN", { hour12: false }) + " IST";
  drawTvChart();
}

function calcSma(values, period) {
  return values.map((_, i) => {
    if (i + 1 < period) return null;
    let s = 0;
    for (let j = i - period + 1; j <= i; j++) s += values[j];
    return s / period;
  });
}

function calcEma(values, period) {
  const k = 2 / (period + 1);
  const out = [];
  let prev = values[0] ?? 0;
  for (let i = 0; i < values.length; i++) {
    prev = i === 0 ? values[0] : values[i] * k + prev * (1 - k);
    out.push(prev);
  }
  return out;
}

function calcBollinger(values, period = 20, mult = 2) {
  return values.map((_, i) => {
    if (i + 1 < period) return null;
    const slice = values.slice(i - period + 1, i + 1);
    const mean = slice.reduce((a, b) => a + b, 0) / period;
    const variance = slice.reduce((a, b) => a + (b - mean) ** 2, 0) / period;
    const std = Math.sqrt(variance);
    return { mid: mean, upper: mean + mult * std, lower: mean - mult * std };
  });
}

function getTvWindow() {
  const all = state.tvCandles || [];
  const total = all.length;
  if (!total) return { start: 0, end: 0, slice: [] };
  const visCount = Math.min(total, Math.max(15, state.tvBarsLimit));
  const maxOff = Math.max(0, total - visCount);
  const off = Math.max(0, Math.min(maxOff, state.tvViewOffset));
  state.tvViewOffset = off;
  const end = total - off;
  const start = Math.max(0, end - visCount);
  return { start, end, slice: all.slice(start, end) };
}

function getTvGeometry(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 800;
  const h = canvas.clientHeight || 420;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const pad = { l: 10, r: 72, t: 36, b: 26 };
  return { dpr, w, h, pad, plotW: Math.max(50, w - pad.l - pad.r), plotH: Math.max(50, h - pad.t - pad.b) };
}

function drawTvChart() {
  const canvas = document.getElementById("tvCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const { dpr, w, h, pad, plotW, plotH } = getTvGeometry(canvas);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const isDark = document.documentElement.dataset.theme === "dark";
  const bg = isDark ? "#0f172a" : "#ffffff";
  const gridCol = isDark ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.06)";
  const textCol = isDark ? "#94a3b8" : "#475569";

  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  const all = state.tvCandles || [];
  if (!all.length) return;
  const { start, end, slice } = getTvWindow();

  let minP = Infinity;
  let maxP = -Infinity;
  let maxV = 1;
  for (const c of slice) {
    if (c.low < minP) minP = c.low;
    if (c.high > maxP) maxP = c.high;
    if (c.volume > maxV) maxV = c.volume;
  }
  const pPad = (maxP - minP || 1) * 0.08;
  minP -= pPad;
  maxP += pPad;
  const spanP = maxP - minP || 1;

  const slot = plotW / Math.max(1, slice.length);
  const idxToX = (globalIdx) => pad.l + (globalIdx - start + 0.5) * slot;
  const priceToY = (p) => pad.t + ((maxP - p) / spanP) * plotH;
  const yToPrice = (y) => maxP - ((y - pad.t) / plotH) * spanP;
  const xToGlobalIdx = (x) => Math.max(0, Math.min(all.length - 1, Math.round(start + (x - pad.l) / slot - 0.5)));

  state._tvGeo = { pad, plotW, plotH, start, end, minP, maxP, idxToX, priceToY, yToPrice, xToGlobalIdx };

  // Grid & Y-axis ticks
  ctx.strokeStyle = gridCol;
  ctx.lineWidth = 1;
  ctx.font = "11px JetBrains Mono, monospace";
  ctx.fillStyle = textCol;
  ctx.textAlign = "left";
  const yTicks = 7;
  for (let i = 0; i <= yTicks; i++) {
    const val = minP + (spanP * i) / yTicks;
    const y = priceToY(val);
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(pad.l + plotW, y);
    ctx.stroke();
    ctx.fillText(val < 10 ? val.toFixed(4) : val.toFixed(2), pad.l + plotW + 6, y + 4);
  }

  // X-axis vertical grid & dates
  const xStep = Math.max(1, Math.floor(slice.length / 7));
  ctx.textAlign = "center";
  for (let i = 0; i < slice.length; i += xStep) {
    const x = pad.l + (i + 0.5) * slot;
    ctx.beginPath();
    ctx.moveTo(x, pad.t);
    ctx.lineTo(x, pad.t + plotH);
    ctx.stroke();
    ctx.fillText(slice[i].time, x, pad.t + plotH + 17);
  }

  // Volume Histogram (bottom 18% of plot)
  if (state.tvIndicators.vol) {
    const volH = plotH * 0.18;
    const barW = Math.max(2, slot * 0.6);
    for (let i = 0; i < slice.length; i++) {
      const c = slice[i];
      const x = pad.l + (i + 0.5) * slot;
      const vh = (c.volume / maxV) * volH;
      ctx.fillStyle = c.close >= c.open ? "rgba(16, 185, 129, 0.25)" : "rgba(239, 68, 68, 0.25)";
      ctx.fillRect(x - barW / 2, pad.t + plotH - vh, barW, vh);
    }
  }

  // Price series: Line / Area / Candles / Hollow
  const closesAll = all.map((c) => c.close);
  if (state.tvChartType === "line" || state.tvChartType === "area") {
    ctx.beginPath();
    for (let i = start; i < end; i++) {
      const x = idxToX(i);
      const y = priceToY(all[i].close);
      if (i === start) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = "#2563eb";
    ctx.lineWidth = 2;
    ctx.stroke();
    if (state.tvChartType === "area") {
      ctx.lineTo(idxToX(end - 1), pad.t + plotH);
      ctx.lineTo(idxToX(start), pad.t + plotH);
      ctx.closePath();
      ctx.fillStyle = "rgba(37, 99, 235, 0.14)";
      ctx.fill();
    }
  } else {
    const bodyW = Math.max(2.5, Math.min(14, slot * 0.66));
    for (let i = start; i < end; i++) {
      const c = all[i];
      const x = idxToX(i);
      const up = c.close >= c.open;
      const col = up ? "#089981" : "#f23645";
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(x, priceToY(c.high));
      ctx.lineTo(x, priceToY(c.low));
      ctx.stroke();

      const y1 = priceToY(Math.max(c.open, c.close));
      const y2 = priceToY(Math.min(c.open, c.close));
      const bh = Math.max(1.5, y2 - y1);
      if (state.tvChartType === "hollow" && up) {
        ctx.strokeRect(x - bodyW / 2, y1, bodyW, bh);
      } else {
        ctx.fillRect(x - bodyW / 2, y1, bodyW, bh);
      }
    }
  }

  // Technical Overlays: EMA 9, EMA 21, SMA 50, Bollinger Bands
  const drawSeriesLine = (arr, color, dash = []) => {
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.4;
    ctx.setLineDash(dash);
    ctx.beginPath();
    let started = false;
    for (let i = start; i < end; i++) {
      if (arr[i] === null || arr[i] === undefined) continue;
      const x = idxToX(i);
      const y = priceToY(arr[i]);
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  };

  if (state.tvIndicators.ema9) drawSeriesLine(calcEma(closesAll, 9), "#2563eb");
  if (state.tvIndicators.ema21) drawSeriesLine(calcEma(closesAll, 21), "#f59e0b");
  if (state.tvIndicators.sma50) drawSeriesLine(calcSma(closesAll, 50), "#8b5cf6");
  if (state.tvIndicators.bb) {
    const bb = calcBollinger(closesAll, 20, 2);
    drawSeriesLine(bb.map((b) => (b ? b.upper : null)), "#06b6d4", [4, 3]);
    drawSeriesLine(bb.map((b) => (b ? b.lower : null)), "#06b6d4", [4, 3]);
  }

  // Last Price Dotted Line & Y-axis Pill
  const lastC = all[all.length - 1];
  const prevC = all[all.length - 2] || lastC;
  const lastY = priceToY(lastC.close);
  const lastUp = lastC.close >= prevC.close;
  const lastCol = lastUp ? "#089981" : "#f23645";
  ctx.save();
  ctx.setLineDash([4, 4]);
  ctx.strokeStyle = lastCol;
  ctx.beginPath();
  ctx.moveTo(pad.l, lastY);
  ctx.lineTo(pad.l + plotW, lastY);
  ctx.stroke();
  ctx.restore();

  ctx.fillStyle = lastCol;
  ctx.fillRect(pad.l + plotW + 2, lastY - 10, 68, 20);
  ctx.fillStyle = "#ffffff";
  ctx.textAlign = "center";
  ctx.fillText(lastC.close < 10 ? lastC.close.toFixed(4) : lastC.close.toFixed(2), pad.l + plotW + 36, lastY + 4);

  // User Drawings (Trendlines, H-Lines, Fibs, Boxes, Measure)
  const drawings = [...(state.tvDrawings[state.tvSymbol] || [])];
  if (state.tvPendingPt && state.tvHover) {
    drawings.push({ type: state.tvTool, p1: state.tvPendingPt, p2: state.tvHover, preview: true });
  }
  for (const d of drawings) {
    ctx.save();
    if (d.type === "hline") {
      const y = priceToY(d.price);
      ctx.strokeStyle = "#2563eb";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(pad.l + plotW, y);
      ctx.stroke();
      ctx.fillStyle = "#2563eb";
      ctx.fillText(d.price.toFixed(2), pad.l + 32, y - 4);
    } else if (d.type === "trendline") {
      ctx.strokeStyle = "#2563eb";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(idxToX(d.p1.idx), priceToY(d.p1.price));
      ctx.lineTo(idxToX(d.p2.idx), priceToY(d.p2.price));
      ctx.stroke();
    } else if (d.type === "fib") {
      const x1 = Math.min(idxToX(d.p1.idx), idxToX(d.p2.idx));
      const x2 = Math.max(idxToX(d.p1.idx), idxToX(d.p2.idx), x1 + 60);
      const levels = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
      const dp = d.p2.price - d.p1.price;
      levels.forEach((lv) => {
        const pr = d.p1.price + dp * lv;
        const y = priceToY(pr);
        ctx.strokeStyle = lv === 0.5 || lv === 0.618 ? "#f59e0b" : "#64748b";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x1, y);
        ctx.lineTo(x2, y);
        ctx.stroke();
        ctx.fillStyle = textCol;
        ctx.textAlign = "left";
        ctx.fillText(`${lv} (${pr.toFixed(2)})`, x1 + 4, y - 3);
      });
    } else if (d.type === "box" || d.type === "measure") {
      const x1 = idxToX(d.p1.idx);
      const y1 = priceToY(d.p1.price);
      const x2 = idxToX(d.p2.idx);
      const y2 = priceToY(d.p2.price);
      const diff = d.p2.price - d.p1.price;
      const pct = d.p1.price ? (diff / d.p1.price) * 100 : 0;
      ctx.fillStyle = d.type === "measure" ? (diff >= 0 ? "rgba(16,185,129,0.18)" : "rgba(239,68,68,0.18)") : "rgba(37,99,235,0.14)";
      ctx.strokeStyle = d.type === "measure" ? (diff >= 0 ? "#10b981" : "#ef4444") : "#2563eb";
      ctx.lineWidth = 1.4;
      ctx.fillRect(x1, y1, x2 - x1, y2 - y1);
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      if (d.type === "measure") {
        ctx.fillStyle = isDark ? "#f8fafc" : "#0f172a";
        ctx.textAlign = "center";
        ctx.fillText(`${diff >= 0 ? "+" : ""}${diff.toFixed(2)} (${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%)`, (x1 + x2) / 2, (y1 + y2) / 2);
      }
    }
    ctx.restore();
  }

  // Crosshair + Top-left OHLC Readout
  let inspectC = lastC;
  if (state.tvHover) {
    const hx = idxToX(state.tvHover.idx);
    const hy = priceToY(state.tvHover.price);
    inspectC = all[state.tvHover.idx] || lastC;
    ctx.save();
    ctx.setLineDash([3, 3]);
    ctx.strokeStyle = textCol;
    ctx.beginPath();
    ctx.moveTo(hx, pad.t);
    ctx.lineTo(hx, pad.t + plotH);
    ctx.moveTo(pad.l, hy);
    ctx.lineTo(pad.l + plotW, hy);
    ctx.stroke();
    ctx.restore();
  }

  const chg = inspectC.close - inspectC.open;
  const chgPct = inspectC.open ? (chg / inspectC.open) * 100 : 0;
  const s = chg >= 0 ? "+" : "";
  document.getElementById("tvOhlcTitle").textContent = `${state.tvLabel} · ${state.tvInterval}`;
  document.getElementById("tvOhlcVals").textContent = `O ${inspectC.open}  H ${inspectC.high}  L ${inspectC.low}  C ${inspectC.close}`;
  const dEl = document.getElementById("tvOhlcDelta");
  dEl.textContent = `${s}${chg.toFixed(2)} (${s}${chgPct.toFixed(2)}%)`;
  dEl.className = `delta-pill ${chg >= 0 ? "pos" : "neg"}`;
}

function setupTvCanvasInteraction() {
  const canvas = document.getElementById("tvCanvas");
  if (!canvas) return;
  let dragging = false;
  let dragStartX = 0;
  let dragStartOff = 0;

  const eventToPt = (e) => {
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const g = state._tvGeo;
    if (!g) return null;
    return { idx: g.xToGlobalIdx(x), price: g.yToPrice(y), x, y };
  };

  canvas.addEventListener("mousedown", (e) => {
    const pt = eventToPt(e);
    if (!pt) return;
    if (state.tvTool === "crosshair") {
      dragging = true;
      dragStartX = e.clientX;
      dragStartOff = state.tvViewOffset;
      return;
    }
    const list = (state.tvDrawings[state.tvSymbol] = state.tvDrawings[state.tvSymbol] || []);
    if (state.tvTool === "hline") {
      list.push({ type: "hline", price: pt.price });
      saveTvDrawings();
      drawTvChart();
      return;
    }
    if (!state.tvPendingPt) {
      state.tvPendingPt = { idx: pt.idx, price: pt.price };
      updateDrawHint();
    } else {
      list.push({ type: state.tvTool, p1: state.tvPendingPt, p2: { idx: pt.idx, price: pt.price } });
      state.tvPendingPt = null;
      saveTvDrawings();
      updateDrawHint();
      drawTvChart();
    }
  });

  window.addEventListener("mousemove", (e) => {
    if (state.activeView !== "watchlist") return;
    if (dragging && state._tvGeo) {
      const dx = e.clientX - dragStartX;
      const barPx = state._tvGeo.plotW / Math.max(15, state.tvBarsLimit);
      state.tvViewOffset = Math.max(0, Math.round(dragStartOff + dx / Math.max(2, barPx)));
      drawTvChart();
      return;
    }
    const rect = canvas.getBoundingClientRect();
    if (e.clientX >= rect.left && e.clientX <= rect.right && e.clientY >= rect.top && e.clientY <= rect.bottom) {
      state.tvHover = eventToPt(e);
      drawTvChart();
    }
  });

  window.addEventListener("mouseup", () => {
    dragging = false;
  });

  canvas.addEventListener("mouseleave", () => {
    state.tvHover = null;
    drawTvChart();
  });

  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const delta = e.deltaY > 0 ? 10 : -10;
      state.tvBarsLimit = Math.max(15, Math.min(200, state.tvBarsLimit + delta));
      drawTvChart();
    },
    { passive: false }
  );

  window.addEventListener("resize", () => {
    if (state.activeView === "watchlist") drawTvChart();
    if (state.activeView === "orderblock" && state.obData) renderOrderBlockView(state.obData);
    if (state.activeView === "tools") {
      if (state.toolsSubTab === "gex") drawGexProfileCanvas();
      if (state.toolsSubTab === "volsurface") drawVolSurface3D();
    }
  });
}

/* =====================================================================
   TOOLS WORKSPACE: OPTION CHAIN (Prices/Greeks I/II), GEX, 3D VOL SURFACE
   ===================================================================== */
async function loadToolsAnalytics() {
  const qs = new URLSearchParams({ symbol: state.toolsSymbol || "NIFTY" });
  if (state.toolsExpiry) qs.set("expiry", state.toolsExpiry);
  if (state.toolsCenterStrike) qs.set("center_strike", String(state.toolsCenterStrike));
  if (state.toolsDate) qs.set("session_date", state.toolsDate);

  const res = await fetch(`/api/tools/analytics?${qs.toString()}`);
  if (!res.ok) return;
  const data = await res.json();
  state.toolsData = data;
  state.toolsSymbol = data.symbol || state.toolsSymbol;
  renderToolsHeader(data);
  if (state.toolsSubTab === "oc") renderToolsOptionChain(data);
  if (state.toolsSubTab === "gex") renderToolsGex(data);
  if (state.toolsSubTab === "volsurface") renderVolSurfaceSection(data);
}

function switchToolsSubTab(tab) {
  if (tab === "charts") {
    const lbl = state.toolsSymbol || "NIFTY";
    openSymbolChart(lbl, lbl);
    return;
  }
  state.toolsSubTab = tab;
  document.querySelectorAll("#toolsTabsBar .tools-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.subtool === tab);
  });
  document.querySelectorAll(".rail-tool-subitem").forEach((b) => {
    b.classList.toggle("active", state.activeView === "tools" && b.dataset.subtool === tab);
  });
  document.querySelectorAll(".tools-pane").forEach((p) => {
    p.classList.toggle("active", p.id === `toolPane-${tab}`);
  });
  if (state.toolsData) {
    if (tab === "oc") renderToolsOptionChain(state.toolsData);
    if (tab === "gex") requestAnimationFrame(() => renderToolsGex(state.toolsData));
    if (tab === "volsurface") requestAnimationFrame(() => renderVolSurfaceSection(state.toolsData));
  } else {
    loadToolsAnalytics();
  }
}

function renderToolsHeader(data) {
  const symSel = document.getElementById("toolsSymbolSelect");
  if (symSel && data.symbols_catalog) {
    const sig = data.symbols_catalog.map((s) => s.value).join(",");
    if (symSel.dataset.sig !== sig) {
      symSel.dataset.sig = sig;
      symSel.innerHTML = data.symbols_catalog
        .map((s) => `<option value="${s.value}">${s.value}</option>`)
        .join("");
    }
    symSel.value = state.toolsSymbol;
  }

  const expSel = document.getElementById("toolsExpirySelect");
  if (expSel && data.expiries) {
    const esig = data.expiries.map((e) => e.token).join(",");
    if (expSel.dataset.sig !== esig) {
      expSel.dataset.sig = esig;
      expSel.innerHTML = data.expiries.map((e) => `<option value="${e.token}">${e.label}</option>`).join("");
    }
    if (state.toolsExpiry && data.expiries.some((e) => e.token === state.toolsExpiry)) {
      expSel.value = state.toolsExpiry;
    } else if (data.expiries[0]) {
      expSel.value = data.expiries[0].token;
    }
  }

  const dec = (data.spot || 0) < 10 ? 4 : 2;
  document.getElementById("toolsSpotVal").textContent = data.spot > 0 ? fmtNum(data.spot, dec) : "--";
  const chgEl = document.getElementById("toolsSpotChg");
  const isPos = Number(data.change || 0) >= 0;
  const sign = isPos ? "+" : "";
  chgEl.textContent = data.spot > 0 ? `${sign}${fmtNum(data.change, 2)} (${sign}${fmtNum(data.change_pct, 2)}%)` : "--";
  chgEl.className = `tools-chg-txt mono ${isPos ? "pos" : "neg"}`;

  const ohlc = data.ohlc || {};
  document.getElementById("toolsOhlcO").textContent = ohlc.open > 0 ? fmtInt(ohlc.open) : "--";
  document.getElementById("toolsOhlcH").textContent = ohlc.high > 0 ? fmtInt(ohlc.high) : "--";
  document.getElementById("toolsOhlcL").textContent = ohlc.low > 0 ? fmtInt(ohlc.low) : "--";
  document.getElementById("toolsOhlcC").textContent = ohlc.close > 0 ? fmtInt(ohlc.close) : "--";
  document.getElementById("toolsStraddleVal").textContent = data.straddle > 0 ? fmtNum(data.straddle, 2) : "--";
  document.getElementById("toolsSynthVal").textContent = data.synthetic > 0 ? fmtNum(data.synthetic, 2) : "--";

  const clk = document.getElementById("toolsClockIst");
  if (clk) clk.textContent = new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false }) + " IST";
}

function renderToolsOptionChain(data) {
  const mode = state.toolsOcMode || "greeks1";
  const headEl = document.getElementById("toolsOcHead");
  const bodyEl = document.getElementById("toolsOcBody");
  if (!headEl || !bodyEl) return;

  if (mode === "prices") {
    headEl.innerHTML = `<tr>
      <th>OI</th><th>VOL</th><th>IV%</th><th>BID</th><th>ASK</th><th>LTP</th>
      <th class="oc-str-th">STRIKE</th>
      <th class="put-col">LTP</th><th class="put-col">BID</th><th class="put-col">ASK</th><th class="put-col">IV%</th><th class="put-col">VOL</th><th class="put-col">OI</th>
    </tr>`;
  } else if (mode === "greeks2") {
    headEl.innerHTML = `<tr>
      <th>IV%</th><th>VOLGA</th><th>CHARM</th><th>VANNA</th><th>GAMMA</th>
      <th class="oc-str-th">STRIKE</th>
      <th class="put-col">GAMMA</th><th class="put-col">VANNA</th><th class="put-col">CHARM</th><th class="put-col">VOLGA</th><th class="put-col">IV%</th>
    </tr>`;
  } else {
    headEl.innerHTML = `<tr>
      <th>RHO</th><th>VEGA</th><th>THETA</th><th>DELTA</th>
      <th class="oc-str-th">STRIKE</th>
      <th class="put-col">DELTA</th><th class="put-col">THETA</th><th class="put-col">VEGA</th><th class="put-col">RHO</th>
    </tr>`;
  }

  const rows = data.chain_rows || [];
  if (!rows.length) {
    bodyEl.innerHTML = `<tr><td colspan="13" style="text-align:center;padding:30px;color:#6b7280;">${data.error || "No Option Chain data available"}</td></tr>`;
    return;
  }

  bodyEl.innerHTML = rows
    .map((r) => {
      const atmCls = r.is_atm ? "atm-row-dark" : "";
      const cItm = r.call_itm ? "itm-bg" : "";
      const pItm = r.put_itm ? "itm-bg" : "";
      const cPct = Math.min(100, Math.max(0, r.call_oi_pct || 0));
      const pPct = Math.min(100, Math.max(0, r.put_oi_pct || 0));
      const cBar = `background-image:linear-gradient(to left, rgba(244,63,94,0.28) ${cPct}%, transparent ${cPct}%)`;
      const pBar = `background-image:linear-gradient(to right, rgba(34,197,94,0.28) ${pPct}%, transparent ${pPct}%)`;
      const strHtml = r.is_atm ? `<span class="atm-gold-pill">${r.strike}</span>` : `${r.strike}`;
      const cg = r.call_greeks || {};
      const pg = r.put_greeks || {};

      if (mode === "prices") {
        return `<tr class="${atmCls}">
          <td class="call-td ${cItm}">${fmtInt(r.call_oi)}</td>
          <td class="call-td ${cItm}">${fmtInt(r.call_volume)}</td>
          <td class="call-td ${cItm}">${fmtNum(r.call_iv, 2)}</td>
          <td class="call-td ${cItm}">${fmtNum(r.call_bid, 2)}</td>
          <td class="call-td ${cItm}">${fmtNum(r.call_ask, 2)}</td>
          <td class="call-td ${cItm}" style="${cBar}">${fmtNum(r.call_ltp, 2)}</td>
          <td class="strike-td">${strHtml}</td>
          <td class="put-td ${pItm}" style="${pBar}">${fmtNum(r.put_ltp, 2)}</td>
          <td class="put-td ${pItm}">${fmtNum(r.put_bid, 2)}</td>
          <td class="put-td ${pItm}">${fmtNum(r.put_ask, 2)}</td>
          <td class="put-td ${pItm}">${fmtNum(r.put_iv, 2)}</td>
          <td class="put-td ${pItm}">${fmtInt(r.put_volume)}</td>
          <td class="put-td ${pItm}">${fmtInt(r.put_oi)}</td>
        </tr>`;
      }

      if (mode === "greeks2") {
        return `<tr class="${atmCls}">
          <td class="call-td ${cItm}">${fmtNum(r.call_iv, 2)}</td>
          <td class="call-td ${cItm}">${fmtNum(cg.volga, 3)}</td>
          <td class="call-td ${cItm}">${fmtNum(cg.charm, 4)}</td>
          <td class="call-td ${cItm}">${fmtNum(cg.vanna, 3)}</td>
          <td class="call-td ${cItm}" style="${cBar}">${Number(cg.gamma || 0).toFixed(5)}</td>
          <td class="strike-td">${strHtml}</td>
          <td class="put-td ${pItm}" style="${pBar}">${Number(pg.gamma || 0).toFixed(5)}</td>
          <td class="put-td ${pItm}">${fmtNum(pg.vanna, 3)}</td>
          <td class="put-td ${pItm}">${fmtNum(pg.charm, 4)}</td>
          <td class="put-td ${pItm}">${fmtNum(pg.volga, 3)}</td>
          <td class="put-td ${pItm}">${fmtNum(r.put_iv, 2)}</td>
        </tr>`;
      }

      // Greeks I: RHO | VEGA | THETA | DELTA | STRIKE | DELTA | THETA | VEGA | RHO (with full-side OI depth shading)
      return `<tr class="${atmCls}">
        <td class="call-td ${cItm}">${fmtNum(cg.rho, 2)}</td>
        <td class="call-td ${cItm}">${fmtNum(cg.vega, 2)}</td>
        <td class="call-td ${cItm}">${fmtNum(cg.theta, 2)}</td>
        <td class="call-td ${cItm}" style="${cBar}">${Number(cg.delta || 0).toFixed(3)}</td>
        <td class="strike-td">${strHtml}</td>
        <td class="put-td ${pItm}" style="${pBar}">${Number(pg.delta || 0).toFixed(3)}</td>
        <td class="put-td ${pItm}">${fmtNum(pg.theta, 2)}</td>
        <td class="put-td ${pItm}">${fmtNum(pg.vega, 2)}</td>
        <td class="put-td ${pItm}">${fmtNum(pg.rho, 2)}</td>
      </tr>`;
    })
    .join("");
}

function fmtCompactCr(v) {
  const n = Number(v || 0);
  const abs = Math.abs(n);
  const sign = n > 0 ? "+" : n < 0 ? "-" : "";
  if (abs >= 1000) return `${sign}${(abs / 1000).toFixed(1)}k`;
  return `${sign}${abs.toFixed(1)}`;
}

function renderToolsGex(data) {
  const gex = data.gex || {};
  const netV = Number(gex.net_gex || 0);
  const netEl = document.getElementById("gexNetVal");
  netEl.textContent = fmtCompactCr(netV);
  netEl.className = `tools-kpi-val mono ${netV >= 0 ? "pos" : "neg"}`;

  const flipEl = document.getElementById("gexFlipVal");
  const flipSub = document.getElementById("gexFlipSub");
  if (gex.gamma_flip) {
    flipEl.textContent = String(Math.round(gex.gamma_flip));
    const d = Number(gex.flip_dist || 0);
    flipSub.textContent = `spot ${d >= 0 ? "+" : ""}${Math.round(d)} pts`;
  } else {
    flipEl.textContent = "—";
    flipSub.textContent = "spot -- pts";
  }

  const cw = gex.call_wall || {};
  const pw = gex.put_wall || {};
  document.getElementById("gexCallWallVal").textContent = cw.strike || "—";
  document.getElementById("gexCallWallSub").textContent = `${fmtNum(cw.value || 0, 1)} Cr`;
  document.getElementById("gexPutWallVal").textContent = pw.strike || "—";
  document.getElementById("gexPutWallSub").textContent = `${fmtNum(pw.value || 0, 1)} Cr`;

  const barsBody = document.getElementById("gexBarsBody");
  const rows = gex.by_strike || [];
  const maxAbs = Math.max(1, Number(gex.max_abs_bar || 1));

  barsBody.innerHTML = rows
    .map((r) => {
      const pct = Math.min(48, (Math.abs(r.net_gex) / maxAbs) * 48);
      const barHtml =
        r.net_gex >= 0
          ? `<div class="gex-bar-pos" style="width:${pct.toFixed(1)}%"></div>`
          : `<div class="gex-bar-neg" style="width:${pct.toFixed(1)}%"></div>`;
      const wallTag = r.is_call_wall
        ? `<span class="gex-wall-tag cw">CALL WALL</span>`
        : r.is_put_wall
        ? `<span class="gex-wall-tag pw">PUT WALL</span>`
        : "";
      const valCls = r.net_gex >= 0 ? "pos" : "neg";
      const valTxt = `${r.net_gex >= 0 ? "+" : ""}${fmtNum(r.net_gex, 1)}`;
      return `
        <div class="gex-row">
          <span class="gex-row-strike ${r.is_atm ? "atm" : ""}">${r.strike}</span>
          <div class="gex-bar-track">
            <span class="gex-zero-axis"></span>
            ${barHtml}
            ${wallTag}
          </div>
          <span class="gex-row-val ${valCls}">${valTxt}</span>
        </div>
      `;
    })
    .join("");

  drawGexProfileCanvas();
}

function drawGexProfileCanvas() {
  const canvas = document.getElementById("gexProfileCanvas");
  const wrap = document.getElementById("gexCanvasWrap");
  const data = state.toolsData;
  if (!canvas || !wrap || !data) return;

  const rect = wrap.getBoundingClientRect();
  if (rect.width < 20 || rect.height < 20) return;

  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(rect.width * dpr);
  canvas.height = Math.floor(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const W = rect.width;
  const H = rect.height;
  ctx.clearRect(0, 0, W, H);

  const pts = data.gex?.profile || [];
  if (pts.length < 2) return;

  const padL = 16;
  const padR = 54;
  const padT = 54;
  const padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const minS = pts[0].spot;
  const maxS = pts[pts.length - 1].spot;
  let minG = Math.min(0, ...pts.map((p) => p.gex));
  let maxG = Math.max(0, ...pts.map((p) => p.gex));
  const spanG = Math.max(1, maxG - minG);
  minG -= spanG * 0.08;
  maxG += spanG * 0.08;

  const xOf = (s) => padL + ((s - minS) / Math.max(1, maxS - minS)) * plotW;
  const yOf = (g) => padT + ((maxG - g) / Math.max(1e-6, maxG - minG)) * plotH;
  const yZero = yOf(0);

  // Horizontal grid lines + right Y labels
  ctx.strokeStyle = "rgba(255,255,255,0.06)";
  ctx.fillStyle = "#6b7280";
  ctx.font = '10px "JetBrains Mono", monospace';
  ctx.textAlign = "left";
  for (let i = 0; i <= 5; i += 1) {
    const val = minG + ((maxG - minG) * i) / 5;
    const y = yOf(val);
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(W - padR, y);
    ctx.stroke();
    ctx.fillText(fmtCompactCr(val), W - padR + 6, y + 3.5);
  }

  // Zero axis line
  ctx.strokeStyle = "rgba(255,255,255,0.18)";
  ctx.beginPath();
  ctx.moveTo(padL, yZero);
  ctx.lineTo(W - padR, yZero);
  ctx.stroke();

  // Bottom X labels
  ctx.textAlign = "center";
  for (let i = 0; i <= 5; i += 1) {
    const sv = minS + ((maxS - minS) * i) / 5;
    ctx.fillText(fmtInt(sv), xOf(sv), H - 14);
  }
  ctx.fillText("Strike", padL + plotW / 2, H - 2);

  // Shaded positive & negative area under GEX curve
  const drawArea = (isAbove) => {
    ctx.save();
    ctx.beginPath();
    if (isAbove) ctx.rect(padL, padT, plotW, Math.max(0, yZero - padT));
    else ctx.rect(padL, yZero, plotW, Math.max(0, padT + plotH - yZero));
    ctx.clip();

    ctx.beginPath();
    ctx.moveTo(xOf(pts[0].spot), yZero);
    for (const p of pts) ctx.lineTo(xOf(p.spot), yOf(p.gex));
    ctx.lineTo(xOf(pts[pts.length - 1].spot), yZero);
    ctx.closePath();
    ctx.fillStyle = isAbove ? "rgba(34, 197, 94, 0.16)" : "rgba(244, 63, 94, 0.16)";
    ctx.fill();

    ctx.beginPath();
    pts.forEach((p, i) => (i === 0 ? ctx.moveTo(xOf(p.spot), yOf(p.gex)) : ctx.lineTo(xOf(p.spot), yOf(p.gex))));
    ctx.strokeStyle = isAbove ? "#22c55e" : "#f43f5e";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.restore();
  };
  drawArea(true);
  drawArea(false);

  // Callout lines for Call Wall, Spot, Put Wall, Flip
  const markers = [
    { lbl: `Call wall ${fmtInt(data.gex?.call_wall?.strike)}`, s: data.gex?.call_wall?.strike, col: "#22c55e", dash: false, row: 0 },
    { lbl: `Spot ${fmtNum(data.spot, 1)}`, s: data.spot, col: "#ffffff", dash: true, row: 1 },
    { lbl: `Put wall ${fmtInt(data.gex?.put_wall?.strike)}`, s: data.gex?.put_wall?.strike, col: "#fb7185", dash: false, row: 2 },
    { lbl: `Flip ${fmtInt(data.gex?.gamma_flip)}`, s: data.gex?.gamma_flip, col: "#f59e0b", dash: true, row: 3 },
  ];
  ctx.font = '600 10px "Inter", sans-serif';
  ctx.textAlign = "center";
  for (const m of markers) {
    if (!m.s || m.s < minS || m.s > maxS) continue;
    const xm = xOf(m.s);
    ctx.save();
    ctx.strokeStyle = m.col;
    ctx.lineWidth = 1.2;
    if (m.dash) ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(xm, padT);
    ctx.lineTo(xm, padT + plotH);
    ctx.stroke();
    ctx.restore();
    ctx.fillStyle = m.col;
    ctx.fillText(m.lbl, xm, 12 + m.row * 12);
  }
}

function renderVolSurfaceSection(data) {
  const vs = data.vol_surface || {};
  document.getElementById("vsExpLbl").textContent = `First expiry: ${vs.expiry_label || data.selected_expiry || "—"}`;
  document.getElementById("vsSnapExp").textContent = (vs.expiry_label || "").split(" - ")[0];

  const dateInp = document.getElementById("vsDateInput");
  if (dateInp && vs.session_date && dateInp.value !== vs.session_date) {
    dateInp.value = vs.session_date;
  }

  const cSel = document.getElementById("vsCentreSelect");
  if (cSel && vs.all_strikes) {
    const sig = vs.all_strikes.join(",");
    if (cSel.dataset.sig !== sig) {
      cSel.dataset.sig = sig;
      cSel.innerHTML = vs.all_strikes.map((k) => `<option value="${k}">${k}</option>`).join("");
    }
    if (vs.center_strike) cSel.value = String(vs.center_strike);
  }

  const oEl = document.getElementById("vsOpenIvVal");
  const cEl = document.getElementById("vsSessChgVal");
  if (vs.has_data && vs.opening_atm_iv !== null) {
    oEl.textContent = `${fmtNum(vs.opening_atm_iv, 2)}%`;
    const sc = Number(vs.session_change || 0);
    cEl.textContent = `${sc >= 0 ? "+" : ""}${fmtNum(sc, 2)}`;
    cEl.className = `tools-kpi-val mono ${sc >= 0 ? "neg" : "pos"}`;
  } else {
    oEl.textContent = "—";
    cEl.textContent = "—";
    cEl.className = "tools-kpi-val mono";
  }

  const snapBody = document.getElementById("vsSnapBody");
  const snapEmpty = document.getElementById("vsSnapEmpty");
  const emptyMsg = document.getElementById("vsEmptyMsg");
  const slices = vs.slices || [];

  if (!vs.has_data || !slices.length) {
    snapBody.innerHTML = "";
    snapEmpty.classList.remove("hidden");
    emptyMsg.classList.remove("hidden");
  } else {
    snapEmpty.classList.add("hidden");
    emptyMsg.classList.add("hidden");
    snapBody.innerHTML = slices
      .slice()
      .reverse()
      .map((s, idxRev) => {
        const idx = slices.length - 1 - idxRev;
        return `<tr data-slice="${idx}">
          <td>${s.time}</td>
          <td>${fmtNum(s.spot, 2)}</td>
          <td>${fmtNum(s.atm_iv, 2)}</td>
          <td>${s.skew >= 0 ? "+" : ""}${fmtNum(s.skew, 2)}</td>
        </tr>`;
      })
      .join("");
  }

  drawVolSurface3D();
}

function ivToColor(val, minV, maxV) {
  const t = Math.max(0, Math.min(1, (val - minV) / Math.max(0.5, maxV - minV)));
  // Smooth blue -> teal -> yellow -> orange -> red gradient
  const stops = [
    [59, 130, 246],
    [16, 185, 129],
    [234, 179, 8],
    [249, 115, 22],
    [239, 68, 68],
  ];
  const seg = t * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(seg));
  const f = seg - i;
  const r = Math.round(stops[i][0] + (stops[i + 1][0] - stops[i][0]) * f);
  const g = Math.round(stops[i][1] + (stops[i + 1][1] - stops[i][1]) * f);
  const b = Math.round(stops[i][2] + (stops[i + 1][2] - stops[i][2]) * f);
  return `rgb(${r},${g},${b})`;
}

function drawVolSurface3D() {
  const canvas = document.getElementById("vs3dCanvas");
  const wrap = document.getElementById("vsCanvasWrap");
  const data = state.toolsData;
  if (!canvas || !wrap || !data) return;

  const rect = wrap.getBoundingClientRect();
  if (rect.width < 20 || rect.height < 20) return;

  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(rect.width * dpr);
  canvas.height = Math.floor(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const W = rect.width;
  const H = rect.height;
  ctx.clearRect(0, 0, W, H);

  const vs = data.vol_surface || {};
  if (!vs.has_data || !vs.z_smooth?.length || !vs.strikes?.length) return;

  const grid = vs.z_smooth; // [timeIdx][strikeIdx]
  const nT = grid.length;
  const nK = vs.strikes.length;
  const minIv = Math.max(0, (vs.min_iv || 10) - 0.5);
  const maxIv = Math.max(minIv + 1.0, (vs.max_iv || 25) + 0.5);

  const yaw = state.vsYaw;
  const pitch = state.vsPitch;
  const scale = Math.min(W, H) * 0.34;
  const cx = W * 0.52;
  const cy = H * 0.56;

  const project = (nx, ny, nz) => {
    // nx: strike (-1..1), ny: time (-1..1), nz: iv (-0.6..0.9)
    const x1 = nx * Math.cos(yaw) - ny * Math.sin(yaw);
    const y1 = nx * Math.sin(yaw) + ny * Math.cos(yaw);
    const y2 = y1 * Math.cos(pitch) - nz * Math.sin(pitch);
    const z2 = y1 * Math.sin(pitch) + nz * Math.cos(pitch);
    const persp = 3.6 / Math.max(1.2, 3.6 + y2 * 0.65);
    return { x: cx + x1 * scale * persp, y: cy - z2 * scale * persp, depth: y2 };
  };

  const ptAt = (tIdx, kIdx) => {
    const nx = nK > 1 ? (kIdx / (nK - 1)) * 2 - 1 : 0;
    const ny = nT > 1 ? (tIdx / (nT - 1)) * 2 - 1 : 0;
    const nz = ((grid[tIdx][kIdx] - minIv) / (maxIv - minIv)) * 1.15 - 0.45;
    return project(nx, ny, nz);
  };

  // Floor wire grid & axis ticks
  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  ctx.lineWidth = 1;
  ctx.fillStyle = "#6b7280";
  ctx.font = '10px "JetBrains Mono", monospace';
  for (let k = 0; k < nK; k += 2) {
    const pA = project((k / Math.max(1, nK - 1)) * 2 - 1, -1, -0.5);
    const pB = project((k / Math.max(1, nK - 1)) * 2 - 1, 1, -0.5);
    ctx.beginPath();
    ctx.moveTo(pA.x, pA.y);
    ctx.lineTo(pB.x, pB.y);
    ctx.stroke();
    ctx.textAlign = "center";
    ctx.fillText(String(vs.strikes[k]), pA.x, pA.y + 14);
  }

  // Painter's algorithm sorted quads
  const quads = [];
  for (let t = 0; t < nT - 1; t += 1) {
    for (let k = 0; k < nK - 1; k += 1) {
      const p00 = ptAt(t, k);
      const p10 = ptAt(t + 1, k);
      const p11 = ptAt(t + 1, k + 1);
      const p01 = ptAt(t, k + 1);
      const avgZ = (p00.depth + p10.depth + p11.depth + p01.depth) / 4;
      const avgIv = (grid[t][k] + grid[t + 1][k] + grid[t + 1][k + 1] + grid[t][k + 1]) / 4;
      quads.push({ t, k, p00, p10, p11, p01, avgZ, avgIv });
    }
  }
  quads.sort((a, b) => b.avgZ - a.avgZ);

  for (const q of quads) {
    ctx.beginPath();
    ctx.moveTo(q.p00.x, q.p00.y);
    ctx.lineTo(q.p10.x, q.p10.y);
    ctx.lineTo(q.p11.x, q.p11.y);
    ctx.lineTo(q.p01.x, q.p01.y);
    ctx.closePath();
    ctx.fillStyle = ivToColor(q.avgIv, minIv, maxIv);
    ctx.globalAlpha = 0.84;
    ctx.fill();
    ctx.globalAlpha = 1.0;
    ctx.strokeStyle = "rgba(10,12,16,0.45)";
    ctx.lineWidth = 0.65;
    ctx.stroke();
  }

  // Highlight Cut A (Teal smile curve at hovered/latest slice) and Cut B (White curve along center/hovered strike)
  const cutT = state.vsHoverSlice !== null ? Math.min(nT - 1, Math.max(0, state.vsHoverSlice)) : nT - 1;
  const cutK = state.vsHoverStrikeIdx !== null ? Math.min(nK - 1, Math.max(0, state.vsHoverStrikeIdx)) : Math.floor(nK / 2);

  ctx.strokeStyle = "#2dd4bf";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  for (let k = 0; k < nK; k += 1) {
    const p = ptAt(cutT, k);
    if (k === 0) ctx.moveTo(p.x, p.y);
    else ctx.lineTo(p.x, p.y);
  }
  ctx.stroke();

  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  for (let t = 0; t < nT; t += 1) {
    const p = ptAt(t, cutK);
    if (t === 0) ctx.moveTo(p.x, p.y);
    else ctx.lineTo(p.x, p.y);
  }
  ctx.stroke();

  const tagEl = document.getElementById("vsHoverTag");
  if (tagEl && vs.slices[cutT]) {
    tagEl.textContent = `${vs.slices[cutT].time} · K=${vs.strikes[cutK]} · Smoothed IV ${fmtNum(grid[cutT][cutK], 2)}%`;
    tagEl.classList.remove("hidden");
  }
}

function setupToolsEventHandlers() {
  document.getElementById("toolsTabsBar")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".tools-tab");
    if (!btn) return;
    switchToolsSubTab(btn.dataset.subtool);
  });

  document.getElementById("toolsSymbolSelect")?.addEventListener("change", (e) => {
    state.toolsSymbol = e.target.value;
    state.toolsExpiry = "";
    state.toolsCenterStrike = null;
    loadToolsAnalytics();
  });

  document.getElementById("toolsExpirySelect")?.addEventListener("change", (e) => {
    state.toolsExpiry = e.target.value;
    loadToolsAnalytics();
  });

  document.getElementById("toolsOcModePills")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".tools-seg-btn");
    if (!btn) return;
    state.toolsOcMode = btn.dataset.mode;
    document.querySelectorAll("#toolsOcModePills .tools-seg-btn").forEach((b) => {
      b.classList.toggle("active", b === btn);
    });
    if (state.toolsData) renderToolsOptionChain(state.toolsData);
  });

  document.getElementById("vsDateInput")?.addEventListener("change", (e) => {
    state.toolsDate = e.target.value;
    loadToolsAnalytics();
  });

  document.getElementById("vsCentreSelect")?.addEventListener("change", (e) => {
    state.toolsCenterStrike = Number(e.target.value);
    loadToolsAnalytics();
  });

  const shiftCentre = (dir) => {
    const allK = state.toolsData?.vol_surface?.all_strikes || [];
    if (!allK.length) return;
    const cur = state.toolsCenterStrike || state.toolsData?.vol_surface?.center_strike || allK[0];
    const idx = Math.max(0, allK.indexOf(cur));
    const nextIdx = Math.max(0, Math.min(allK.length - 1, idx + dir));
    state.toolsCenterStrike = allK[nextIdx];
    loadToolsAnalytics();
  };
  document.getElementById("vsCentrePrev")?.addEventListener("click", () => shiftCentre(-1));
  document.getElementById("vsCentreNext")?.addEventListener("click", () => shiftCentre(1));
  document.getElementById("vsRefreshBtn")?.addEventListener("click", () => loadToolsAnalytics());

  document.getElementById("vsResetBtn")?.addEventListener("click", () => {
    state.vsYaw = -0.68;
    state.vsPitch = 0.44;
    state.vsHoverSlice = null;
    state.vsHoverStrikeIdx = null;
    drawVolSurface3D();
  });

  document.getElementById("vsSnapBody")?.addEventListener("mouseover", (e) => {
    const row = e.target.closest("tr[data-slice]");
    if (!row) return;
    state.vsHoverSlice = Number(row.dataset.slice);
    drawVolSurface3D();
  });

  // 3D Surface drag-to-rotate & hover cuts
  const vsCanvas = document.getElementById("vs3dCanvas");
  if (vsCanvas) {
    let vsDrag = false;
    let lx = 0;
    let ly = 0;
    vsCanvas.addEventListener("mousedown", (e) => {
      vsDrag = true;
      lx = e.clientX;
      ly = e.clientY;
    });
    window.addEventListener("mousemove", (e) => {
      if (!vsDrag) return;
      state.vsYaw += (e.clientX - lx) * 0.008;
      state.vsPitch = Math.max(0.15, Math.min(1.25, state.vsPitch + (e.clientY - ly) * 0.006));
      lx = e.clientX;
      ly = e.clientY;
      drawVolSurface3D();
    });
    window.addEventListener("mouseup", () => {
      vsDrag = false;
    });
    vsCanvas.addEventListener("mousemove", (e) => {
      if (vsDrag) return;
      const vs = state.toolsData?.vol_surface;
      if (!vs?.has_data || !vs.slices?.length || !vs.strikes?.length) return;
      const r = vsCanvas.getBoundingClientRect();
      const fx = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      const fy = Math.max(0, Math.min(1, (e.clientY - r.top) / r.height));
      state.vsHoverStrikeIdx = Math.min(vs.strikes.length - 1, Math.floor(fx * vs.strikes.length));
      state.vsHoverSlice = Math.min(vs.slices.length - 1, Math.floor((1 - fy) * vs.slices.length));
      drawVolSurface3D();
    });
  }
}

/* =====================================================================
   INDEX MOVERS WORKSPACE (DONUT CONTRIBUTION + DRIVERS RANKED LIST)
   ===================================================================== */
async function loadIndexMovers() {
  const res = await fetch(`/api/movers?index=${encodeURIComponent(state.moversIndex || "NIFTY50")}`);
  if (!res.ok) return;
  const data = await res.json();
  state.moversData = data;
  renderIndexMovers(data);
}

function renderIndexMovers(data) {
  if (!data) return;
  const netPts = Number(data.net_pts || 0);
  const netPct = Number(data.net_pct || 0);
  const isPos = netPts >= 0;
  const dirWord = isPos ? "UP" : "DOWN";
  const sign = netPts > 0 ? "+" : "";

  const sumCard = document.getElementById("movSumCard");
  if (sumCard) sumCard.classList.toggle("is-pos", isPos);

  document.getElementById("movTitle").textContent = data.title || "NIFTY 50";
  document.getElementById("movSpot").textContent = data.spot > 0 ? fmtNum(data.spot, 2) : "--";
  const dLbl = document.getElementById("movDeltaLbl");
  dLbl.textContent = `${dirWord} ${fmtNum(Math.abs(netPts), 2)} PTS`;
  dLbl.className = `mov-delta-pts ${isPos ? "pos" : "neg"}`;
  document.getElementById("movDeltaPct").textContent = `${sign}${fmtNum(netPct, 2)}%`;

  const railBadge = document.getElementById("rmovPtsBadge");
  if (railBadge) {
    railBadge.textContent = `${sign}${fmtNum(netPts, 1)}`;
    railBadge.className = `rm-badge ${isPos ? "pos" : "neg"}`;
  }

  // Subtle decorative gradient sparkline curve in header card
  const spSvg = document.getElementById("movSparkSvg");
  if (spSvg) {
    const strokeCol = isPos ? "#16a34a" : "#e15249";
    const fillCol = isPos ? "rgba(22,163,74,0.14)" : "rgba(225,82,73,0.14)";
    const dLine = isPos
      ? "M 5 36 Q 55 34, 95 22 T 175 10"
      : "M 5 10 Q 55 14, 95 26 T 175 38";
    const dArea = `${dLine} L 175 46 L 5 46 Z`;
    spSvg.innerHTML = `<path d="${dArea}" fill="${fillCol}"/><path d="${dLine}" fill="none" stroke="${strokeCol}" stroke-width="1.8" stroke-linecap="round"/>`;
  }

  // Gainers / Losers bar
  const gainers = Number(data.gainers || 0);
  const losers = Number(data.losers || 0);
  const totalGL = Math.max(1, gainers + losers);
  document.getElementById("movGainFill").style.width = `${(gainers / totalGL) * 100}%`;
  document.getElementById("movLoseFill").style.width = `${(losers / totalGL) * 100}%`;
  document.getElementById("movGainersCnt").textContent = String(gainers);
  document.getElementById("movLosersCnt").textContent = String(losers);

  document.querySelectorAll("#movIndexPills .mov-pill").forEach((b) => {
    b.classList.toggle("active", b.dataset.index === data.index_key);
  });

  // Drivers panel
  const drvPts = document.getElementById("movDriversPts");
  const dSum = Number(data.drivers_pts_sum ?? netPts);
  drvPts.textContent = `${dSum > 0 ? "+" : ""}${fmtNum(dSum, 2)} pts`;
  drvPts.className = `mono ${dSum >= 0 ? "pos" : "neg"}`;

  const listEl = document.getElementById("movDriversList");
  const drivers = data.drivers || [];
  listEl.innerHTML = drivers
    .map((d) => {
      const p = Number(d.pts || 0);
      const posCls = p >= 0 ? "pos" : "neg";
      const pSign = p > 0 ? "+" : "";
      const cSign = d.change > 0 ? "+" : "";
      const pctSign = d.change_pct > 0 ? "+" : "";
      const initials = String(d.label || "ST").replace(/[^A-Z0-9]/gi, "").slice(0, 2).toUpperCase();
      const bg = wlBadgeColor(d.label);
      return `
        <div class="mov-drv-row" data-symbol="${d.symbol}" data-label="${d.label}" title="Click to open ${d.label} TradingView chart">
          <span class="mov-drv-rank mono">${String(d.rank).padStart(2, "0")}</span>
          <div class="mov-drv-stock">
            <span class="mov-drv-avatar" style="background:${bg}">${initials}</span>
            <div style="min-width:0;">
              <div class="mov-drv-sym">${d.label}</div>
              <div class="mov-drv-sub mono">${cSign}${fmtNum(d.change, 2)} ${pctSign}${fmtNum(d.change_pct, 2)}%</div>
            </div>
          </div>
          <span class="mov-drv-wt mono">${fmtNum(d.weight, 1)}%</span>
          <div class="mov-drv-bar-track">
            <div class="mov-drv-bar-fill ${posCls}" style="width:${Math.max(2, d.bar_pct || 0)}%"></div>
          </div>
          <span class="mov-drv-pts ${posCls} mono">${pSign}${fmtNum(p, 2)}</span>
        </div>
      `;
    })
    .join("");

  drawMoversDonutSvg(data);
}

function drawMoversDonutSvg(data) {
  const svg = document.getElementById("movDonutSvg");
  if (!svg) return;

  const cx = 320;
  const cy = 210;
  const rOuter = 112;
  const rInner = 64;
  const netPts = Number(data.drivers_pts_sum ?? data.net_pts ?? 0);
  const netSign = netPts > 0 ? "+" : "";
  const centerColor = netPts >= 0 ? "#16a34a" : "#dc2626";

  const slices = (data.donut || []).filter((s) => Number(s.abs_pts || 0) > 0);
  const totalAbs = slices.reduce((acc, s) => acc + Number(s.abs_pts || 0), 0);

  let html = "";
  if (!slices.length || totalAbs <= 0) {
    html += `<circle cx="${cx}" cy="${cy}" r="${(rOuter + rInner) / 2}" fill="none" stroke="#e2e8f0" stroke-width="${rOuter - rInner}"/>`;
  } else {
    let angle = -Math.PI / 2;
    const gap = slices.length > 1 ? 0.025 : 0;

    slices.forEach((sl) => {
      const span = (Number(sl.abs_pts) / totalAbs) * (2 * Math.PI);
      const a0 = angle + gap / 2;
      const a1 = angle + span - gap / 2;
      const mid = (a0 + a1) / 2;
      angle += span;

      const isPos = Number(sl.pts) >= 0;
      const col = isPos ? "#16a34a" : "#e15249";

      if (a1 > a0) {
        const largeArc = a1 - a0 > Math.PI ? 1 : 0;
        const x0o = cx + rOuter * Math.cos(a0);
        const y0o = cy + rOuter * Math.sin(a0);
        const x1o = cx + rOuter * Math.cos(a1);
        const y1o = cy + rOuter * Math.sin(a1);
        const x1i = cx + rInner * Math.cos(a1);
        const y1i = cy + rInner * Math.sin(a1);
        const x0i = cx + rInner * Math.cos(a0);
        const y0i = cy + rInner * Math.sin(a0);
        const dPath = `M ${x0o.toFixed(2)} ${y0o.toFixed(2)} A ${rOuter} ${rOuter} 0 ${largeArc} 1 ${x1o.toFixed(2)} ${y1o.toFixed(2)} L ${x1i.toFixed(2)} ${y1i.toFixed(2)} A ${rInner} ${rInner} 0 ${largeArc} 0 ${x0i.toFixed(2)} ${y0i.toFixed(2)} Z`;
        html += `<path d="${dPath}" fill="${col}" stroke="#ffffff" stroke-width="1.5" class="mov-slice" data-symbol="${sl.symbol || ""}" data-label="${sl.label}" style="cursor:${sl.symbol ? "pointer" : "default"}"/>`;
      }

      // Leader elbow line & label outside ring
      const lx0 = cx + (rOuter + 2) * Math.cos(mid);
      const ly0 = cy + (rOuter + 2) * Math.sin(mid);
      const lx1 = cx + (rOuter + 26) * Math.cos(mid);
      const ly1 = cy + (rOuter + 26) * Math.sin(mid);
      const onRight = Math.cos(mid) >= 0;
      const lx2 = lx1 + (onRight ? 26 : -26);
      const tx = lx2 + (onRight ? 6 : -6);
      const anchor = onRight ? "start" : "end";
      const valStr = `${sl.pts > 0 ? "+" : ""}${fmtNum(sl.pts, 2)}`;
      html += `<polyline points="${lx0.toFixed(1)},${ly0.toFixed(1)} ${lx1.toFixed(1)},${ly1.toFixed(1)} ${lx2.toFixed(1)},${ly1.toFixed(1)}" fill="none" stroke="${col}" stroke-width="1.2" opacity="0.85"/>`;
      html += `<text x="${tx.toFixed(1)}" y="${(ly1 + 4).toFixed(1)}" text-anchor="${anchor}" font-size="11.5" font-weight="700" font-family="Inter, sans-serif" fill="${col}">${sl.label}: ${valStr}</text>`;
    });
  }

  html += `<text x="${cx}" y="${cy - 6}" text-anchor="middle" font-size="13.5" font-weight="800" font-family="Inter, sans-serif" fill="currentColor">${data.tab_label || data.index_key}</text>`;
  html += `<text x="${cx}" y="${cy + 16}" text-anchor="middle" font-size="16" font-weight="800" font-family="JetBrains Mono, monospace" fill="${centerColor}">${netSign}${fmtNum(netPts, 2)} pts</text>`;
  svg.innerHTML = html;
}

function setupMoversEventHandlers() {
  document.getElementById("movIndexPills")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".mov-pill");
    if (!btn) return;
    state.moversIndex = btn.dataset.index;
    loadIndexMovers();
  });

  document.getElementById("movDriversList")?.addEventListener("click", (e) => {
    const row = e.target.closest(".mov-drv-row");
    if (!row || !row.dataset.symbol) return;
    openSymbolChart(row.dataset.symbol, row.dataset.label);
  });

  document.getElementById("movDonutSvg")?.addEventListener("click", (e) => {
    const p = e.target.closest(".mov-slice");
    if (!p || !p.dataset.symbol) return;
    openSymbolChart(p.dataset.symbol, p.dataset.label);
  });
}

/* =====================================================================
   ORDER-BLOCK MARKET FLOW TERMINAL (218 F&O Stocks · Sector Flow · Breadth Spine)
   ===================================================================== */
async function loadOrderBlockData() {
  const res = await fetch("/api/order-block");
  if (!res.ok) return;
  const data = await res.json();
  state.obData = data;
  renderOrderBlockView(data);
}

function getFilteredObLists(data) {
  const q = (state.obSearch || "").trim().toUpperCase();
  const f = state.obFilter || "ALL";
  const matches = (s) => {
    if (q && !s.label.includes(q) && !s.sector.includes(q)) return false;
    if (f === "BULL") return s.change_pct >= 0;
    if (f === "BEAR") return s.change_pct < 0;
    if (f === "LBU") return s.buildup === "LONG BUILD-UP";
    if (f === "SBU") return s.buildup === "SHORT BUILD-UP";
    return true;
  };
  const bullList = (data.bullish_top || []).filter(matches);
  const bearList = (data.bearish_top || []).filter(matches);
  if (q) {
    const extraBull = (data.stocks || []).filter((s) => s.change_pct >= 0 && matches(s) && !bullList.some((x) => x.symbol === s.symbol));
    const extraBear = (data.stocks || []).filter((s) => s.change_pct < 0 && matches(s) && !bearList.some((x) => x.symbol === s.symbol));
    bullList.push(...extraBull);
    bearList.push(...extraBear);
  }
  return { bullList: bullList.slice(0, 24), bearList: bearList.slice(0, 24) };
}

function fmtCr(v) {
  const n = Number(v || 0);
  const sign = n > 0 ? "+" : n < 0 ? "-" : "";
  const a = Math.abs(n);
  if (a >= 1000) return `${sign}₹${(a / 1000).toFixed(2)}K Cr`;
  return `${sign}₹${a.toFixed(1)} Cr`;
}

function cardSparkSvg(curve, isBull) {
  if (!curve || curve.length < 2) return "";
  let mn = Math.min(...curve, 0);
  let mx = Math.max(...curve, 0);
  if (mx - mn < 0.05) { mn -= 0.05; mx += 0.05; }
  const pts = curve.map((v, idx) => {
    const x = (idx / (curve.length - 1)) * 100;
    const y = 34 - ((v - mn) / (mx - mn)) * 28;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const line = `M ${pts.join(" L ")}`;
  const area = `${line} L 100,36 L 0,36 Z`;
  const stroke = isBull ? "#22c55e" : "#f43f5e";
  const fill = isBull ? "rgba(34,197,94,0.22)" : "rgba(244,63,94,0.22)";
  return `<svg class="ob-sc-spark" viewBox="0 0 100 36" preserveAspectRatio="none"><path d="${area}" fill="${fill}"/><path d="${line}" fill="none" stroke="${stroke}" stroke-width="1.4"/></svg>`;
}

function renderOrderBlockView(data) {
  if (!data) return;
  document.getElementById("obBullCnt").textContent = String(data.bullish_count ?? 0);
  document.getElementById("obBearCnt").textContent = String(data.bearish_count ?? 0);

  const idxs = data.indices || [];
  const nf = idxs.find((x) => x.label === "NIFTY");
  const bn = idxs.find((x) => x.label === "BANKNIFTY");
  const nfEl = document.getElementById("obNiftyPct");
  const bnEl = document.getElementById("obBnfPct");
  if (nfEl && nf) {
    nfEl.textContent = `${nf.change_pct >= 0 ? "+" : ""}${fmtNum(nf.change_pct, 2)}%`;
    nfEl.className = nf.change_pct >= 0 ? "pos" : "neg";
  }
  if (bnEl && bn) {
    bnEl.textContent = `${bn.change_pct >= 0 ? "+" : ""}${fmtNum(bn.change_pct, 2)}%`;
    bnEl.className = bn.change_pct >= 0 ? "pos" : "neg";
  }

  const railBadge = document.getElementById("robRailBadge");
  if (railBadge) {
    railBadge.textContent = `${data.bullish_count ?? 0}▲ ${data.bearish_count ?? 0}▼`;
    railBadge.className = `rm-badge ${(data.bullish_count || 0) >= (data.bearish_count || 0) ? "pos" : "neg"}`;
  }

  const { bullList, bearList } = getFilteredObLists(data);
  const renderCard = (s, isBull) => {
    const act = state.obHoverSym === s.symbol ? "active" : "";
    const sign = s.change_pct >= 0 ? "+" : "";
    return `
      <div class="ob-stock-card ${isBull ? "bull" : "bear"} ${act}" data-symbol="${s.symbol}" data-label="${s.label}">
        ${cardSparkSvg(s.curve, isBull)}
        <div class="ob-sc-head">
          <span class="ob-sc-sym">${s.label}</span>
          <span class="ob-sc-rank">#${s.rank}</span>
        </div>
        <div class="ob-sc-mid">
          <span class="ob-sc-pct mono">${sign}${fmtNum(s.change_pct, 2)}%</span>
          <span class="ob-sc-ltp mono">₹${fmtNum(s.ltp, 1)}</span>
        </div>
        <div class="ob-sc-foot">${s.buildup || s.sector}</div>
      </div>`;
  };

  const bGrid = document.getElementById("obBullGrid");
  const rGrid = document.getElementById("obBearGrid");
  if (bGrid) bGrid.innerHTML = bullList.map((s) => renderCard(s, true)).join("") || `<div class="muted-lbl" style="padding:12px;">No bullish matches</div>`;
  if (rGrid) rGrid.innerHTML = bearList.map((s) => renderCard(s, false)).join("") || `<div class="muted-lbl" style="padding:12px;">No bearish matches</div>`;

  requestAnimationFrame(() => {
    drawOrderBlockFlowCanvas(data);
    drawOrderBlockConnectors(data, bullList, bearList);
  });
}

function drawOrderBlockFlowCanvas(data) {
  const canvas = document.getElementById("obFlowCanvas");
  if (!canvas || !data) return;
  const rect = canvas.parentElement.getBoundingClientRect();
  if (rect.width < 60 || rect.height < 120) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(rect.width * dpr);
  canvas.height = Math.floor(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const W = rect.width;
  const H = rect.height;
  ctx.clearRect(0, 0, W, H);

  const stocks = data.stocks || [];
  const sectors = data.sectors || [];
  if (!stocks.length) return;

  const spineW = 50;
  const spineX = W - spineW - 2;
  const spineT = 8;
  const spineH = H - 24;
  const pillW = Math.min(126, Math.max(102, Math.floor(W * 0.21)));
  const axisX = pillW + 8;
  const originX = axisX + 10;

  const bullCount = data.bullish_count || 0;
  const zeroRatio = Math.max(0.12, Math.min(0.88, bullCount / stocks.length));
  const zeroY = spineT + zeroRatio * spineH;

  // Vertical % axis on left
  ctx.strokeStyle = "rgba(148,163,184,0.22)";
  ctx.beginPath();
  ctx.moveTo(originX, spineT);
  ctx.lineTo(originX, spineT + spineH);
  ctx.moveTo(originX, zeroY);
  ctx.lineTo(spineX, zeroY);
  ctx.stroke();

  // Sector Pills stacked cleanly on far-left column (clean reel style: SECTOR + %)
  const bullSecs = sectors.filter((s) => s.avg_pct >= 0);
  const bearSecs = sectors.filter((s) => s.avg_pct < 0);
  const drawSecPills = (list, yTop, yBot, isBull) => {
    const span = Math.max(24, yBot - yTop);
    const n = Math.max(1, list.length);
    list.forEach((sec, idx) => {
      const y = yTop + ((idx + 0.5) / n) * span;
      ctx.fillStyle = isBull ? "rgba(16, 185, 129, 0.16)" : "rgba(244, 63, 94, 0.14)";
      ctx.strokeStyle = isBull ? "rgba(34, 197, 94, 0.5)" : "rgba(244, 63, 94, 0.45)";
      ctx.fillRect(4, y - 8, pillW, 15);
      ctx.strokeRect(4, y - 8, pillW, 15);
      ctx.font = 'bold 8.5px "Inter", sans-serif';
      ctx.fillStyle = isBull ? "#4ade80" : "#fb7185";
      ctx.textAlign = "left";
      ctx.fillText(sec.name.slice(0, 9), 7, y + 3);
      ctx.textAlign = "right";
      ctx.fillText(`${sec.avg_pct >= 0 ? "+" : ""}${fmtNum(sec.avg_pct, 2)}%`, pillW, y + 3);

      // Subtle guide curve to spine cluster
      ctx.strokeStyle = isBull ? "rgba(34, 197, 94, 0.22)" : "rgba(59, 130, 246, 0.18)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(originX, y);
      ctx.bezierCurveTo(originX + (spineX - originX) * 0.45, y, originX + (spineX - originX) * 0.65, y, spineX, y);
      ctx.stroke();
    });
  };
  drawSecPills(bullSecs, spineT + 4, zeroY - 6, true);
  drawSecPills(bearSecs, zeroY + 8, spineT + spineH - 4, false);

  // Draw all 222 diverging intraday trajectories + Live Moving Money Flow Light Pulses!
  const q = (state.obSearch || "").trim().toUpperCase();
  const slotH = spineH / stocks.length;
  const phase = state.obAnimPhase || 0;

  for (let i = 0; i < stocks.length; i += 1) {
    const s = stocks[i];
    const isBull = s.change_pct >= 0;
    const targetY = spineT + (i + 0.5) * slotH;
    const isMatch = q && (s.label.includes(q) || s.sector.includes(q));
    const isHover = state.obHoverSym === s.symbol;
    const dimmed = (q && !isMatch) || (state.obHoverSym && !isHover);

    const curve = s.curve || [0, s.change_pct];
    const col = isHover ? "#38bdf8" : isBull
      ? `rgba(34, 197, 94, ${dimmed ? 0.08 : 0.44})`
      : `rgba(244, 63, 94, ${dimmed ? 0.08 : 0.36})`;

    ctx.strokeStyle = col;
    ctx.lineWidth = isHover || isMatch ? 2.1 : 0.85;
    ctx.beginPath();
    ctx.moveTo(originX, zeroY);
    const maxS = Math.max(0.4, Math.abs(s.change_pct));
    const ptsXY = [{ x: originX, y: zeroY }];
    for (let k = 1; k < curve.length; k += 1) {
      const t = k / (curve.length - 1);
      const x = originX + t * (spineX - originX);
      const norm = curve[k] / (s.change_pct || (isBull ? 1 : -1));
      const y = k === curve.length - 1
        ? targetY
        : zeroY + (targetY - zeroY) * Math.max(-0.2, Math.min(1.15, t * 0.55 + norm * 0.45 * (Math.abs(s.change_pct) / maxS)));
      ctx.lineTo(x, y);
      ptsXY.push({ x, y });
    }
    ctx.stroke();

    // Animated flowing liquidity pulses on high-flow / leader stocks (and hovered stock)
    const highFlow = Math.abs(s.net_flow_cr || 0) >= 65 || i < 18 || i >= stocks.length - 18;
    if (!dimmed && (highFlow || isHover || isMatch)) {
      const spd = 0.28 + Math.min(0.45, Math.abs(s.net_flow_cr || 0) / 450);
      const prog = ((phase * spd + ((i * 0.137) % 1.0)) % 1.0);
      const segF = prog * (ptsXY.length - 1);
      const sIdx = Math.min(ptsXY.length - 2, Math.floor(segF));
      const frac = segF - sIdx;
      const px = ptsXY[sIdx].x + (ptsXY[sIdx + 1].x - ptsXY[sIdx].x) * frac;
      const py = ptsXY[sIdx].y + (ptsXY[sIdx + 1].y - ptsXY[sIdx].y) * frac;
      ctx.fillStyle = isHover ? "#ffffff" : isBull ? "#86efac" : "#fda4af";
      ctx.beginPath();
      ctx.arc(px, py, isHover ? 3.2 : 1.9, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Convergence dot at (originX, zeroY)
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.arc(originX, zeroY, 3.2, 0, Math.PI * 2);
  ctx.fill();

  // Central Vertical Breadth Stack Spine
  ctx.fillStyle = "#080d16";
  ctx.fillRect(spineX, spineT, spineW, spineH);
  for (let i = 0; i < stocks.length; i += 1) {
    const s = stocks[i];
    const y = spineT + i * slotH;
    const h = Math.max(1.2, slotH - 0.3);
    const isBull = s.change_pct >= 0;
    const intensity = Math.min(0.95, 0.22 + Math.abs(s.change_pct) / 4.0);
    const isHover = state.obHoverSym === s.symbol;
    ctx.fillStyle = isHover
      ? "#38bdf8"
      : isBull
      ? `rgba(34, 197, 94, ${intensity})`
      : `rgba(244, 63, 94, ${intensity})`;
    ctx.fillRect(spineX + 1, y, spineW - 2, h);
  }
  ctx.strokeStyle = "#cbd5e1";
  ctx.lineWidth = 1.1;
  ctx.strokeRect(spineX, spineT, spineW, spineH);

  // Horizontal breadth divider line across Spine
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(spineX - 4, zeroY);
  ctx.lineTo(spineX + spineW + 4, zeroY);
  ctx.stroke();

  ctx.font = 'bold 9px "JetBrains Mono", monospace';
  ctx.fillStyle = "#ffffff";
  ctx.textAlign = "right";
  ctx.fillText(String(stocks.length), spineX - 6, zeroY - 3);
  ctx.textAlign = "left";
  ctx.fillStyle = "#4ade80";
  ctx.fillText(String(bullCount), spineX + spineW + 4, zeroY - 3);

  // Store Spine geometry for interactive hover
  data._spineGeo = { spineX, spineW, spineT, spineH, slotH };
}

function drawOrderBlockConnectors(data, bullList, bearList) {
  const canvas = document.getElementById("obConnCanvas");
  const stage = document.getElementById("obMainStage");
  if (!canvas || !stage || !data || !data._spineGeo) return;
  const rect = canvas.parentElement.getBoundingClientRect();
  const stageRect = stage.getBoundingClientRect();
  if (rect.width < 12 || rect.height < 80) return;

  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(rect.width * dpr);
  canvas.height = Math.floor(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const W = rect.width;
  const H = rect.height;
  ctx.clearRect(0, 0, W, H);
  const { spineT, slotH } = data._spineGeo;
  const stocks = data.stocks || [];
  const rankBySym = new Map(stocks.map((s, idx) => [s.symbol, idx]));
  const phase = state.obAnimPhase || 0;

  const drawLinks = (cardsSelector, isBull) => {
    document.querySelectorAll(`${cardsSelector} .ob-stock-card`).forEach((el, cIdx) => {
      const sym = el.dataset.symbol;
      const rankIdx = rankBySym.get(sym);
      if (rankIdx === undefined) return;
      const cr = el.getBoundingClientRect();
      const targetY = Math.max(4, Math.min(H - 4, cr.top - stageRect.top + cr.height * 0.5));
      const srcY = spineT + (rankIdx + 0.5) * slotH;
      const isHover = state.obHoverSym === sym;
      ctx.strokeStyle = isHover
        ? "#ffffff"
        : isBull
        ? "rgba(34, 197, 94, 0.42)"
        : "rgba(244, 63, 94, 0.40)";
      ctx.lineWidth = isHover ? 2.2 : 1.05;
      ctx.beginPath();
      ctx.moveTo(0, srcY);
      ctx.bezierCurveTo(W * 0.5, srcY, W * 0.5, targetY, W, targetY);
      ctx.stroke();

      // Glowing live funds particle traveling from Central Spine -> Card along Bezier
      const t = ((phase * 0.6 + cIdx * 0.17) % 1.0);
      const u = 1 - t;
      const cx1 = W * 0.5;
      const cx2 = W * 0.5;
      const bx = 3 * u * u * t * cx1 + 3 * u * t * t * cx2 + t * t * t * W;
      const by = (u * u * u * srcY) + (3 * u * u * t * srcY) + (3 * u * t * t * targetY) + (t * t * t * targetY);
      ctx.fillStyle = isHover ? "#ffffff" : isBull ? "#86efac" : "#fda4af";
      ctx.beginPath();
      ctx.arc(bx, by, isHover ? 3 : 2.1, 0, Math.PI * 2);
      ctx.fill();
    });
  };
  drawLinks("#obBullGrid", true);
  drawLinks("#obBearGrid", false);
}

async function openOrderBlockDetailModal(symbol) {
  const modal = document.getElementById("obDetailModal");
  if (!modal) return;
  modal.classList.remove("hidden");
  const res = await fetch(`/api/order-block/detail?symbol=${encodeURIComponent(symbol)}`);
  if (!res.ok) return;
  const d = await res.json();

  const isBull = d.change_pct >= 0;
  const av = document.getElementById("obDetAvatar");
  if (av) {
    av.textContent = (d.label || "S").slice(0, 1);
    av.style.background = isBull ? "#10b981" : "#f43f5e";
  }
  document.getElementById("obDetSym").textContent = d.label;
  document.getElementById("obDetSec").textContent = d.sector;
  const bb = document.getElementById("obDetBiasBadge");
  if (bb) {
    bb.textContent = d.buildup;
    bb.className = `ob-det-bias ${isBull ? "bull" : "bear"}`;
  }
  document.getElementById("obDetPriceSub").textContent = `₹${fmtNum(d.ltp, 2)} (${d.change_pct >= 0 ? "+" : ""}${fmtNum(d.change_pct, 2)}% · ${d.change >= 0 ? "+" : ""}${fmtNum(d.change, 2)})`;
  document.getElementById("obDetConv").textContent = `${d.conviction}/99`;
  const flEl = document.getElementById("obDetFlow");
  if (flEl) {
    flEl.textContent = `${fmtCr(d.net_flow_cr)} (${d.net_flow_cr >= 0 ? "IN" : "OUT"})`;
    flEl.style.color = d.net_flow_cr >= 0 ? "#4ade80" : "#fb7185";
  }
  document.getElementById("obDetVwap").textContent = `₹${fmtNum(d.vwap, 2)} (${d.vwap_delta_pct >= 0 ? "+" : ""}${fmtNum(d.vwap_delta_pct, 2)}%)`;
  document.getElementById("obDetObZone").textContent = `${fmtNum(d.ob_low, 1)}–${fmtNum(d.ob_high, 1)}`;
  document.getElementById("obDetLevels").textContent = `${fmtNum(d.support_1, 0)} / ${fmtNum(d.resistance_1, 0)} / ${fmtNum(d.resistance_2, 0)}`;
  document.getElementById("obDetRR").textContent = `${d.risk_pct}% · ${d.rr_str}`;
  document.getElementById("obDetChartBtn").onclick = () => {
    openSymbolChart(d.symbol, d.label, "5m");
  };
  requestAnimationFrame(() => drawObDetailCanvas(d));
}

function drawObDetailCanvas(d) {
  const canvas = document.getElementById("obDetailCanvas");
  const candles = d?.candles || [];
  if (!canvas || !candles.length) return;
  const rect = canvas.parentElement.getBoundingClientRect();
  if (rect.width < 40 || rect.height < 40) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(rect.width * dpr);
  canvas.height = Math.floor(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const W = rect.width;
  const H = rect.height;
  const padL = 8, padR = 64, padT = 12, padB = 22;
  const plotW = Math.max(40, W - padL - padR);
  const plotH = Math.max(60, H - padT - padB);

  let lo = Math.min(d.support_1, d.ob_low, ...candles.map((c) => c.low));
  let hi = Math.max(d.resistance_2, d.ob_high, ...candles.map((c) => c.high));
  const pad = Math.max((hi - lo) * 0.08, lo * 0.001);
  lo -= pad; hi += pad;
  const yP = (p) => padT + plotH - ((p - lo) / Math.max(1e-6, hi - lo)) * plotH;
  const stepX = plotW / candles.length;
  const xAt = (i) => padL + (i + 0.5) * stepX;

  ctx.clearRect(0, 0, W, H);
  // Subtle grid
  ctx.strokeStyle = "rgba(255,255,255,0.05)";
  ctx.fillStyle = "#64748b";
  ctx.font = '10px "JetBrains Mono", monospace';
  for (let g = 0; g <= 5; g += 1) {
    const f = g / 5;
    const y = padT + plotH - f * plotH;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
    ctx.textAlign = "left";
    ctx.fillText(fmtNum(lo + f * (hi - lo), 1), W - padR + 5, y + 3.5);
  }

  // Highlighted Amber Order-Block Zone Band (like FORTIS popup in reel)
  const yObTop = Math.max(padT, Math.min(padT + plotH, yP(d.ob_high)));
  const yObBot = Math.max(padT, Math.min(padT + plotH, yP(d.ob_low)));
  ctx.fillStyle = "rgba(245, 158, 11, 0.22)";
  ctx.fillRect(padL, yObTop, plotW, Math.max(6, yObBot - yObTop));
  ctx.strokeStyle = "rgba(251, 191, 36, 0.85)";
  ctx.lineWidth = 1;
  ctx.strokeRect(padL, yObTop, plotW, Math.max(6, yObBot - yObTop));
  ctx.fillStyle = "#fbbf24";
  ctx.font = 'bold 9.5px "Inter", sans-serif';
  ctx.fillText(`OB ${fmtNum(d.ob_low, 1)}–${fmtNum(d.ob_high, 1)}`, padL + 6, Math.max(padT + 10, yObTop + 11));

  // Support / Resistance / VWAP dashed lines
  const lines = [
    { v: d.support_1, c: "#22c55e", t: "S1" },
    { v: d.vwap, c: "#38bdf8", t: "VWAP" },
    { v: d.resistance_1, c: "#f43f5e", t: "R1" },
    { v: d.resistance_2, c: "#ef4444", t: "R2" },
  ];
  ctx.save();
  ctx.setLineDash([4, 3]);
  for (const ln of lines) {
    const yl = yP(ln.v);
    if (yl < padT || yl > padT + plotH) continue;
    ctx.strokeStyle = ln.c;
    ctx.beginPath(); ctx.moveTo(padL, yl); ctx.lineTo(W - padR, yl); ctx.stroke();
    ctx.fillStyle = ln.c;
    ctx.font = 'bold 9px "JetBrains Mono", monospace';
    ctx.fillText(`${ln.t} ${fmtNum(ln.v, 1)}`, W - padR + 5, yl - 2);
  }
  ctx.restore();

  // Candles
  const cw = Math.max(2, Math.min(9, stepX * 0.65));
  for (let i = 0; i < candles.length; i += 1) {
    const c = candles[i];
    const x = xAt(i);
    const col = c.close >= c.open ? "#22c55e" : "#f43f5e";
    ctx.strokeStyle = col;
    ctx.lineWidth = 1.1;
    ctx.beginPath(); ctx.moveTo(x, yP(c.high)); ctx.lineTo(x, yP(c.low)); ctx.stroke();
    const yt = Math.min(yP(c.open), yP(c.close));
    const yh = Math.max(1.5, Math.abs(yP(c.close) - yP(c.open)));
    ctx.fillStyle = col;
    ctx.fillRect(x - cw / 2, yt, cw, yh);
  }

  // Time labels
  ctx.fillStyle = "#64748b";
  ctx.font = '9.5px "JetBrains Mono", monospace';
  ctx.textAlign = "center";
  const stepT = Math.max(1, Math.floor(candles.length / 6));
  for (let i = 0; i < candles.length; i += stepT) ctx.fillText(candles[i].time, xAt(i), H - 6);
}

function startObAnimationLoop() {
  if (state.obAnimRaf) return;
  let lastT = performance.now();
  const tick = (now) => {
    const dt = Math.min(0.05, (now - lastT) / 1000);
    lastT = now;
    if (state.activeView === "orderblock" && state.obData) {
      state.obAnimPhase = (state.obAnimPhase + dt) % 1000;
      const { bullList, bearList } = getFilteredObLists(state.obData);
      drawOrderBlockFlowCanvas(state.obData);
      drawOrderBlockConnectors(state.obData, bullList, bearList);
    }
    state.obAnimRaf = requestAnimationFrame(tick);
  };
  state.obAnimRaf = requestAnimationFrame(tick);
}

function setupOrderBlockEventHandlers() {
  document.getElementById("obSearchInput")?.addEventListener("input", (e) => {
    state.obSearch = e.target.value;
    if (state.obData) renderOrderBlockView(state.obData);
  });
  document.getElementById("obBuildupPills")?.addEventListener("click", (e) => {
    const b = e.target.closest(".ob-f-pill");
    if (!b) return;
    state.obFilter = b.dataset.filter;
    document.querySelectorAll("#obBuildupPills .ob-f-pill").forEach((x) => x.classList.toggle("active", x === b));
    if (state.obData) renderOrderBlockView(state.obData);
  });
  document.getElementById("obRefreshBtn")?.addEventListener("click", () => loadOrderBlockData());
  document.getElementById("obDetCloseBtn")?.addEventListener("click", () => {
    document.getElementById("obDetailModal")?.classList.add("hidden");
  });
  document.getElementById("obDetailModal")?.addEventListener("click", (e) => {
    if (e.target.id === "obDetailModal") e.currentTarget.classList.add("hidden");
  });

  const cardsPane = document.getElementById("obCardsPane");
  const tip = document.getElementById("obTooltip");
  cardsPane?.addEventListener("mouseover", (e) => {
    const card = e.target.closest(".ob-stock-card");
    if (!card) return;
    state.obHoverSym = card.dataset.symbol;
    const s = (state.obData?.stocks || []).find((x) => x.symbol === card.dataset.symbol);
    if (s && tip) {
      tip.classList.remove("hidden");
      tip.innerHTML = `<strong>${s.label}</strong> (${s.sector})<br/>LTP ₹${fmtNum(s.ltp, 2)} · <span class="${s.change_pct >= 0 ? "pos" : "neg"}">${s.change_pct >= 0 ? "+" : ""}${fmtNum(s.change_pct, 2)}%</span><br/>Funds Flow: <strong class="${s.net_flow_cr >= 0 ? "pos" : "neg"}">${fmtCr(s.net_flow_cr)}</strong> (Turnover ₹${fmtNum(s.turnover_cr, 0)} Cr)<br/>Click card to inspect Order-Block &amp; Candlestick`;
      tip.style.left = `${Math.min(window.innerWidth - 225, e.clientX + 12)}px`;
      tip.style.top = `${Math.min(window.innerHeight - 95, e.clientY + 12)}px`;
    }
  });
  cardsPane?.addEventListener("mouseleave", () => {
    state.obHoverSym = null;
    tip?.classList.add("hidden");
  });
  cardsPane?.addEventListener("click", (e) => {
    const card = e.target.closest(".ob-stock-card");
    if (!card || !card.dataset.symbol) return;
    openOrderBlockDetailModal(card.dataset.symbol);
  });

  // Hover / tap directly on Central Spine or Flow curves to inspect any of the 222 stocks
  const flowCanvas = document.getElementById("obFlowCanvas");
  flowCanvas?.addEventListener("mousemove", (e) => {
    const d = state.obData;
    if (!d || !d._spineGeo || !d.stocks?.length) return;
    const rect = flowCanvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const { spineX, spineW, spineT, spineH, slotH } = d._spineGeo;
    if (x >= spineX - 16 && x <= spineX + spineW + 6 && y >= spineT && y <= spineT + spineH) {
      const idx = Math.max(0, Math.min(d.stocks.length - 1, Math.floor((y - spineT) / slotH)));
      const s = d.stocks[idx];
      state.obHoverSym = s.symbol;
      if (tip) {
        tip.classList.remove("hidden");
        tip.innerHTML = `<strong>${s.label}</strong> (${s.sector})<br/>LTP ₹${fmtNum(s.ltp, 2)} · <span class="${s.change_pct >= 0 ? "pos" : "neg"}">${s.change_pct >= 0 ? "+" : ""}${fmtNum(s.change_pct, 2)}%</span><br/>Funds Flow: <strong class="${s.net_flow_cr >= 0 ? "pos" : "neg"}">${fmtCr(s.net_flow_cr)}</strong> · #${s.rank}`;
        tip.style.left = `${e.clientX + 14}px`;
        tip.style.top = `${Math.max(10, e.clientY - 24)}px`;
      }
    }
  });
  flowCanvas?.addEventListener("mouseleave", () => {
    state.obHoverSym = null;
    tip?.classList.add("hidden");
  });
  flowCanvas?.addEventListener("click", () => {
    if (state.obHoverSym) openOrderBlockDetailModal(state.obHoverSym);
  });

  startObAnimationLoop();
  setInterval(() => {
    if (state.activeView === "orderblock") loadOrderBlockData();
  }, 10000);
}

/* =====================================================================
   POSITION — PAPER TRADE & LIVE TRADE MANAGER
   ===================================================================== */
function switchPositionsMode(mode) {
  state.positionsMode = mode === "live" ? "live" : "paper";
  document.querySelectorAll(".rail-pos-subitem").forEach((b) => {
    b.classList.toggle("active", state.activeView === "positions" && b.dataset.posMode === state.positionsMode);
  });
  document.querySelectorAll(".pos-mode-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.posMode === state.positionsMode);
  });
  document.getElementById("posPaperPane")?.classList.toggle("active", state.positionsMode === "paper");
  document.getElementById("posLivePane")?.classList.toggle("active", state.positionsMode === "live");
  const head = document.getElementById("posViewHeading");
  if (head) head.textContent = state.positionsMode === "live" ? "Positions — Live Trade (FYERS)" : "Positions — Paper Trade";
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

async function loadPositions() {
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

  // Top 5 KPIs tailored to Paper vs Live mode
  const kpiRow = document.getElementById("posKpisRow");
  if (kpiRow) {
    if (mode === "paper") {
      const kpis = [
        { lbl: "Total Paper P&L", val: fmtPnl(paper.total_pnl), cls: pnlCls(paper.total_pnl) },
        { lbl: "Unrealized MTM", val: fmtPnl(paper.unrealized_pnl), cls: pnlCls(paper.unrealized_pnl) },
        { lbl: "Realized P&L", val: fmtPnl(paper.realized_pnl), cls: pnlCls(paper.realized_pnl) },
        { lbl: "Margin Deployed", val: `₹${fmtInt(paper.margin_deployed || 0)}`, cls: "" },
        { lbl: "Open Combinations", val: `${paper.open_count || 0} / ${paper.total_count || 0}`, cls: "" },
      ];
      kpiRow.innerHTML = kpis
        .map((k) => `<div class="kpi-box"><div class="kpi-lbl">${k.lbl}</div><div class="kpi-val ${k.cls}">${k.val}</div></div>`)
        .join("");
    } else {
      const ov = live.overall || {};
      const kpis = [
        { lbl: "Live Total P&L", val: fmtPnl(ov.total_pnl), cls: pnlCls(ov.total_pnl) },
        { lbl: "Unrealized MTM", val: fmtPnl(ov.unrealized_pnl), cls: pnlCls(ov.unrealized_pnl) },
        { lbl: "Realized P&L", val: fmtPnl(ov.realized_pnl), cls: pnlCls(ov.realized_pnl) },
        {
          lbl: "Available Margin",
          val: data.available_margin !== null && data.available_margin !== undefined ? `₹${fmtInt(data.available_margin)}` : "Not Connected",
          cls: "",
        },
        { lbl: "Open Fyers Legs", val: String(ov.open_count || 0), cls: "" },
      ];
      kpiRow.innerHTML = kpis
        .map((k) => `<div class="kpi-box"><div class="kpi-lbl">${k.lbl}</div><div class="kpi-val ${k.cls}">${k.val}</div></div>`)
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
            <div class="pos-combo-head" ${toggleAttr}="${p.id}" title="Click to expand / collapse individual option legs">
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
                  <span>R:R <strong>${p.risk_reward_text || "—"}</strong></span>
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
                  <span class="pcm-val" style="font-size:11px;">${p.entry_time || "—"}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Exit Time</span>
                  <span class="pcm-val" style="font-size:11px;">${p.exit_time || (isOpen ? "OPEN" : "—")}</span>
                </div>
                <div class="pcm-cell">
                  <span class="pcm-lbl">Strategy Details</span>
                  <span class="pcm-val muted-lbl" style="font-size:11px;">${(p.legs || []).length} Legs · ${isExp ? "Hide ▴" : "Click & Drop ▾"}</span>
                </div>
              </div>
            </div>
            <div class="pos-legs-drawer">
              <table class="data-table compact">
                <thead>
                  <tr><th>Side</th><th>Contract</th><th>Ratio</th><th>Qty</th><th>Entry LTP</th><th>Live LTP</th><th>Leg P&amp;L</th></tr>
                </thead>
                <tbody>${legsRows}</tbody>
              </table>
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
}

function setupPositionsEventHandlers() {
  document.querySelectorAll(".pos-mode-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchPositionsMode(btn.dataset.posMode || "paper");
    });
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
  }, 5000);
  setInterval(() => {
    if (state.activeView === "sheets" && (state.activeHighlights || []).length > 0) loadPositions();
  }, 12000);
}

// Init
(function init() {
  loadTvDrawings();
  const savedTheme = localStorage.getItem("stratdesk_theme");
  if (savedTheme) document.documentElement.dataset.theme = savedTheme;
  const savedLeft = localStorage.getItem("stratdesk_left_collapsed");
  if (savedLeft === "1") setLeftSidebarCollapsed(true);
  syncControlsUI();
  setupEventHandlers();
  setupToolsEventHandlers();
  setupMoversEventHandlers();
  setupOrderBlockEventHandlers();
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

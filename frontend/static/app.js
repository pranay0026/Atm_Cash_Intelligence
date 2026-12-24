(() => {
  "use strict";

  const STORAGE_KEY = "atm_cash_intel_fleet_v1";

  const VIEW_META = {
    overview: {
      title: "Fleet Overview",
      subtitle: "Monitor mounted ATMs, daily cash demand, and refill status",
    },
    predict: {
      title: "Daily Prediction & Refill",
      subtitle: "Get expected cash demand and exact refill recommendation",
    },
    history: {
      title: "Daily Withdrawal Log",
      subtitle: "Record everyday cash withdrawn — updates forecasts automatically",
    },
    register: {
      title: "Mount / Manage ATMs",
      subtitle: "Register ATM locations, cash vault limits, and safety buffers",
    },
    insights: {
      title: "Accuracy & Guide",
      subtitle: "Verified forecasting accuracy and refill policy cost savings",
    },
  };

  let state = {
    atms: [],
    activeAtmId: null,
    sampleData: null,
    insights: null,
    fleetPlans: {},
    lastPlan: null,
    currentView: "overview",
  };

  const inr = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  });

  const inrExact = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  });

  const $ = (id) => document.getElementById(id);

  function fmtMoney(val, exact = false) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return (exact ? inrExact : inr).format(Number(val));
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function addDays(dateStr, days) {
    const d = new Date(dateStr + "T00:00:00");
    d.setDate(d.getDate() + days);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function todayIso() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function formatDateDisplay(dateStr) {
    const d = new Date(dateStr + "T00:00:00");
    return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  }

  function weekdayName(dateStr) {
    const d = new Date(dateStr + "T00:00:00");
    return d.toLocaleDateString("en-IN", { weekday: "short" });
  }

  function nextForecastDate(atm) {
    if (!atm) return todayIso();
    if (atm.daily_history && atm.daily_history.length > 0) {
      const sorted = [...atm.daily_history].sort((a, b) => a.date.localeCompare(b.date));
      return addDays(sorted[sorted.length - 1].date, 1);
    }
    return todayIso();
  }

  function getActiveAtm() {
    return state.atms.find((a) => a.id === state.activeAtmId) || state.atms[0] || null;
  }

  function saveState() {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ atms: state.atms, activeAtmId: state.activeAtmId })
    );
  }

  function showToast(message, type = "default") {
    const container = $("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => el.remove(), 3600);
  }

  function openConfirm(title, body, confirmLabel = "Confirm") {
    return new Promise((resolve) => {
      const overlay = $("modal-overlay");
      $("modal-title").textContent = title;
      $("modal-body").textContent = body;
      $("modal-confirm").textContent = confirmLabel;
      overlay.hidden = false;

      const cleanup = (result) => {
        overlay.hidden = true;
        $("modal-confirm").onclick = null;
        $("modal-cancel").onclick = null;
        resolve(result);
      };
      $("modal-confirm").onclick = () => cleanup(true);
      $("modal-cancel").onclick = () => cleanup(false);
    });
  }

  async function apiGet(path) {
    const res = await fetch(path);
    if (res.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expired. Redirecting to sign in...");
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Request failed");
    return data;
  }

  async function apiPost(path, body) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (res.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expired. Redirecting to sign in...");
    }
    const data = await res.json();
    if (!res.ok) {
      const msg = Array.isArray(data.detail)
        ? data.detail.map((d) => d.msg).join("; ")
        : data.detail || "Request failed";
      throw new Error(msg);
    }
    return data;
  }

  function upsertHistoryEntry(atm, dateStr, amount) {
    const existing = atm.daily_history.findIndex((e) => e.date === dateStr);
    const entry = { date: dateStr, amount: amount === null ? null : Number(amount) };
    if (existing >= 0) {
      atm.daily_history[existing] = entry;
    } else {
      atm.daily_history.push(entry);
    }
    atm.daily_history.sort((a, b) => a.date.localeCompare(b.date));
  }

  function createSampleAtm(sample) {
    return {
      id: "atm-" + Date.now() + "-" + Math.random().toString(36).slice(2, 6),
      code: sample.atm_id,
      name: sample.name,
      location: sample.location,
      cash_capacity: sample.cash_capacity,
      current_cash: sample.current_cash,
      safety_reserve: sample.safety_reserve,
      coverage_days: sample.coverage_days,
      is_demo: true,
      history_label: sample.history_label,
      daily_history: (sample.daily_history || []).map((x) => ({
        date: x.date,
        amount: x.amount,
      })),
      last_refill: null,
    };
  }

  /* Navigation */
  function switchView(view) {
    state.currentView = view;
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === view);
    });
    document.querySelectorAll(".view").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${view}`);
    });
    const meta = VIEW_META[view];
    if (meta) {
      $("page-title").textContent = meta.title;
      $("page-subtitle").textContent = meta.subtitle;
    }
    $("sidebar").classList.remove("open");
    $("sidebar-backdrop").classList.remove("open");

    if (view === "overview") renderOverview();
    if (view === "predict") renderPredictView();
    if (view === "history") renderHistoryView();
    if (view === "register") renderRegisterView();
    if (view === "insights") renderInsightsView();
  }

  function renderGlobalAtmSelect() {
    const select = $("global-atm-select");
    select.innerHTML = "";
    if (state.atms.length === 0) {
      const opt = document.createElement("option");
      opt.textContent = "No ATM mounted";
      select.appendChild(opt);
      select.disabled = true;
      return;
    }
    select.disabled = false;
    state.atms.forEach((atm) => {
      const opt = document.createElement("option");
      opt.value = atm.id;
      opt.textContent = `${atm.name} (${atm.code})`;
      if (atm.id === state.activeAtmId) opt.selected = true;
      select.appendChild(opt);
    });
  }

  function renderGauge(current, refill, capacity, isLow) {
    const cap = Math.max(1, Number(capacity));
    const curPct = Math.min(100, Math.max(0, (current / cap) * 100));
    const refPct = Math.min(100 - curPct, Math.max(0, (refill / cap) * 100));
    return `
      <div class="gauge-wrap">
        <div class="gauge-track">
          <div class="gauge-fill-current ${isLow ? "low" : "healthy"}" style="width:${curPct.toFixed(1)}%"></div>
          ${refPct > 0 ? `<div class="gauge-fill-refill" style="width:${refPct.toFixed(1)}%"></div>` : ""}
        </div>
        <div class="gauge-labels">
          <span>Cash: ${fmtMoney(current)}</span>
          <span>Capacity: ${fmtMoney(capacity)}</span>
        </div>
      </div>
    `;
  }

  /* Fleet Plans Refresh */
  async function refreshFleetPlans() {
    const jobs = state.atms.map(async (atm) => {
      try {
        const plan = await apiPost("/api/daily-plan", {
          forecast_date: nextForecastDate(atm),
          current_cash: atm.current_cash,
          safety_reserve: atm.safety_reserve,
          cash_capacity: atm.cash_capacity,
          coverage_days: atm.coverage_days,
          daily_history: atm.daily_history,
        });
        state.fleetPlans[atm.id] = plan;
      } catch (err) {
        state.fleetPlans[atm.id] = { error: err.message };
      }
    });
    await Promise.all(jobs);
    if (state.currentView === "overview") renderOverview();
  }

  /* VIEW 1: OVERVIEW */
  function renderOverview() {
    const totalAtms = state.atms.length;
    const totalCash = state.atms.reduce((s, a) => s + Number(a.current_cash || 0), 0);
    let needRefillCount = 0;
    let totalRefill = 0;

    state.atms.forEach((a) => {
      const p = state.fleetPlans[a.id];
      if (p && !p.error && p.needs_refill) {
        needRefillCount += 1;
        totalRefill += Number(p.recommended_refill || 0);
      }
    });

    $("overview-kpis").innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Mounted ATMs</div>
        <div class="kpi-value">${totalAtms}</div>
        <div class="kpi-sub">Active in your console</div>
      </div>
      <div class="kpi-card ${needRefillCount > 0 ? "accent-danger" : "accent-success"}">
        <div class="kpi-label">ATMs Needing Refill</div>
        <div class="kpi-value">${needRefillCount}</div>
        <div class="kpi-sub">${needRefillCount === 0 ? "All cash vaults healthy" : "Plan cash van dispatch"}</div>
      </div>
      <div class="kpi-card accent-primary">
        <div class="kpi-label">Total Cash On Hand</div>
        <div class="kpi-value">${fmtMoney(totalCash)}</div>
        <div class="kpi-sub">Across all mounted ATMs</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Recommended Refill Total</div>
        <div class="kpi-value">${fmtMoney(totalRefill)}</div>
        <div class="kpi-sub">For next operating day</div>
      </div>
    `;

    const grid = $("fleet-cards");
    if (totalAtms === 0) {
      grid.innerHTML = `
        <div class="card empty-state" style="grid-column:1/-1">
          <div class="empty-icon">＋</div>
          <h3>No ATMs mounted yet</h3>
          <p>Mount your first ATM to start predicting daily cash demand and planning refills.</p>
          <button class="btn btn-primary mt-12" id="empty-mount-btn" type="button">Mount First ATM</button>
        </div>
      `;
      $("empty-mount-btn").onclick = () => {
        resetRegisterForm();
        switchView("register");
      };
      return;
    }

    grid.innerHTML = state.atms
      .map((atm) => {
        const plan = state.fleetPlans[atm.id];
        const hasPlan = plan && !plan.error;
        const badge = !hasPlan
          ? `<span class="badge badge-neutral">Checking…</span>`
          : plan.needs_refill
          ? `<span class="badge badge-danger">Refill Needed</span>`
          : `<span class="badge badge-success">Cash Healthy</span>`;

        const predText = hasPlan ? fmtMoney(plan.predicted_withdrawal) : "—";
        const refillText = hasPlan ? fmtMoney(plan.recommended_refill) : "—";
        const histDays = (atm.daily_history || []).filter((x) => x.amount !== null).length;

        return `
          <div class="atm-card ${atm.id === state.activeAtmId ? "selected" : ""}">
            <div class="atm-card-top">
              <div>
                <div class="atm-card-name">${escapeHtml(atm.name)}</div>
                <div class="atm-card-meta">${escapeHtml(atm.code)} · ${escapeHtml(atm.location)}</div>
              </div>
              ${badge}
            </div>

            ${renderGauge(
              atm.current_cash,
              hasPlan ? plan.recommended_refill : 0,
              atm.cash_capacity,
              hasPlan ? plan.needs_refill : false
            )}

            <div class="atm-stats-row">
              <div>
                <div class="mini-label">Next-Day Forecast</div>
                <div class="mini-value num">${predText}</div>
              </div>
              <div>
                <div class="mini-label">Recommended Refill</div>
                <div class="mini-value num">${refillText}</div>
              </div>
            </div>

            <div class="muted" style="font-size:12px;">
              ${histDays} day(s) of withdrawal history logged${atm.is_demo ? " · Demo sample" : ""}
            </div>

            <div class="atm-card-actions">
              <button class="btn btn-primary btn-sm" style="flex:1" data-action="predict" data-id="${atm.id}">
                Open Daily Forecast
              </button>
              <button class="btn btn-secondary btn-sm" data-action="history" data-id="${atm.id}">
                Log Cash
              </button>
            </div>
          </div>
        `;
      })
      .join("");

    grid.querySelectorAll("button[data-action]").forEach((btn) => {
      btn.onclick = () => {
        state.activeAtmId = btn.dataset.id;
        saveState();
        renderGlobalAtmSelect();
        switchView(btn.dataset.action);
      };
    });
  }

  /* VIEW 2: DAILY PREDICTION */
  function renderPredictView() {
    const atm = getActiveAtm();
    if (!atm) {
      $("predict-atm-banner").innerHTML = `
        <div><strong>No ATM mounted</strong><p class="muted">Please mount an ATM first.</p></div>
        <button class="btn btn-primary btn-sm" id="banner-mount-btn">Mount ATM</button>
      `;
      $("banner-mount-btn").onclick = () => switchView("register");
      return;
    }

    const histDays = atm.daily_history.filter((x) => x.amount !== null).length;
    $("predict-atm-banner").innerHTML = `
      <div class="atm-banner-left">
        <div class="atm-banner-icon">₹</div>
        <div>
          <strong style="font-size:16px">${escapeHtml(atm.name)}</strong>
          <div class="muted">${escapeHtml(atm.code)} · ${escapeHtml(atm.location)}</div>
        </div>
      </div>
      <div class="atm-banner-meta">
        <div class="banner-stat"><span>Cash Capacity</span><strong class="num">${fmtMoney(atm.cash_capacity)}</strong></div>
        <div class="banner-stat"><span>Current Cash</span><strong class="num">${fmtMoney(atm.current_cash)}</strong></div>
        <div class="banner-stat"><span>Recorded Days</span><strong>${histDays} days</strong></div>
      </div>
    `;

    const defaultDate = nextForecastDate(atm);
    $("forecast_date").value = defaultDate;
    $("predict_current_cash").value = atm.current_cash;
    $("predict_current_cash").max = atm.cash_capacity;
    $("predict_safety_reserve").value = atm.safety_reserve;
    $("predict_coverage_days").value = atm.coverage_days;
    $("capacity-hint").textContent = `Maximum capacity: ${fmtMoney(atm.cash_capacity)}`;

    updateYesterdayQuickBox(atm, defaultDate);
    updateHistoryReadinessBadge(histDays);

    if (state.fleetPlans[atm.id] && !state.fleetPlans[atm.id].error) {
      state.lastPlan = state.fleetPlans[atm.id];
      renderDecision(state.lastPlan, atm);
      renderTrendChart(atm, state.lastPlan);
    } else {
      $("decision-empty").hidden = false;
      $("decision-result").hidden = true;
      renderTrendChart(atm, null);
    }
  }

  function updateYesterdayQuickBox(atm, forecastDate) {
    const prevDate = addDays(forecastDate, -1);
    const existing = atm.daily_history.find((e) => e.date === prevDate);
    const input = $("yesterday_withdrawal");
    input.value = existing && existing.amount !== null ? existing.amount : "";
    $("yesterday-hint").textContent = existing
      ? `Logged for ${formatDateDisplay(prevDate)} — edit to update.`
      : `Not yet logged for ${formatDateDisplay(prevDate)}. Enter to save automatically.`;
  }

  function updateHistoryReadinessBadge(recordedCount) {
    const badge = $("predict-history-badge");
    if (recordedCount >= 20) {
      badge.className = "badge badge-success";
      badge.textContent = "Full history ready";
    } else if (recordedCount >= 5) {
      badge.className = "badge badge-info";
      badge.textContent = `${recordedCount} days logged`;
    } else {
      badge.className = "badge badge-warning";
      badge.textContent = "Starter mode";
    }
  }

  async function handlePredictSubmit(e) {
    e.preventDefault();
    const atm = getActiveAtm();
    if (!atm) return;

    const forecastDate = $("forecast_date").value;
    const currentCash = Number($("predict_current_cash").value);
    const safetyReserve = Number($("predict_safety_reserve").value);
    const coverageDays = Number($("predict_coverage_days").value);
    const yRaw = $("yesterday_withdrawal").value.trim();

    if (currentCash > atm.cash_capacity) {
      showToast("Current cash cannot exceed this ATM's vault capacity.", "error");
      return;
    }

    // Save optional yesterday quick entry into daily log
    if (yRaw !== "") {
      const yAmount = Number(yRaw);
      if (yAmount < 0 || Number.isNaN(yAmount)) {
        showToast("Previous day withdrawal must be zero or positive.", "error");
        return;
      }
      upsertHistoryEntry(atm, addDays(forecastDate, -1), yAmount);
    }

    atm.current_cash = currentCash;
    atm.safety_reserve = safetyReserve;
    atm.coverage_days = coverageDays;
    saveState();

    const btn = $("run-predict-btn");
    btn.disabled = true;
    btn.textContent = "Calculating Forecast...";

    try {
      const plan = await apiPost("/api/daily-plan", {
        forecast_date: forecastDate,
        current_cash: currentCash,
        safety_reserve: safetyReserve,
        cash_capacity: atm.cash_capacity,
        coverage_days: coverageDays,
        daily_history: atm.daily_history,
      });

      state.fleetPlans[atm.id] = plan;
      state.lastPlan = plan;
      renderDecision(plan, atm);
      renderTrendChart(atm, plan);
      renderPredictBannerCash(atm);
      showToast("Daily forecast and refill plan updated.", "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Predict Cash & Refill Plan";
    }
  }

  function renderPredictBannerCash(atm) {
    const histDays = atm.daily_history.filter((x) => x.amount !== null).length;
    updateHistoryReadinessBadge(histDays);
    updateYesterdayQuickBox(atm, $("forecast_date").value);
    const stats = $("predict-atm-banner").querySelectorAll(".banner-stat strong");
    if (stats.length >= 3) {
      stats[1].textContent = fmtMoney(atm.current_cash);
      stats[2].textContent = `${histDays} days`;
    }
  }

  function renderDecision(plan, atm) {
    $("decision-empty").hidden = true;
    const out = $("decision-result");
    out.hidden = false;

    const note = $("quality-note");
    note.className = `quality-note ${plan.data_quality}`;
    note.textContent = plan.data_quality_message;

    const bannerClass = plan.needs_refill ? "refill" : "ok";
    const bannerTitle = plan.needs_refill ? "Refill Needed" : "Cash Level Healthy";
    const bannerSub = plan.needs_refill
      ? `Current balance is below your ${fmtMoney(plan.required_cash)} safety target.`
      : `Current cash comfortably covers your target balance.`;

    const weekendTag = plan.is_weekend ? "Weekend" : "Weekday";
    const daysLeft =
      plan.days_of_cash_remaining !== null
        ? `~${plan.days_of_cash_remaining} days left at this demand`
        : "—";

    out.innerHTML = `
      <div class="decision-banner ${bannerClass}">
        <div>
          <strong>${bannerTitle}</strong>
          <span>${bannerSub}</span>
        </div>
        <span class="badge ${plan.needs_refill ? "badge-danger" : "badge-success"}">${weekendTag} · ${escapeHtml(plan.weekday_name)}</span>
      </div>

      <div class="decision-big-grid">
        <div class="big-metric">
          <div class="label">Predicted Cash Needed</div>
          <div class="value num">${fmtMoney(plan.predicted_withdrawal)}</div>
          <div class="sub">${formatDateDisplay(plan.forecast_date)}</div>
        </div>
        <div class="big-metric highlight">
          <div class="label">Recommended Refill</div>
          <div class="value num">${fmtMoney(plan.recommended_refill)}</div>
          <div class="sub">${plan.needs_refill ? "Top up vault to full capacity" : "No cash dispatch required"}</div>
        </div>
      </div>

      ${renderGauge(plan.current_cash, plan.recommended_refill, atm.cash_capacity, plan.needs_refill)}

      <div class="detail-list">
        <div class="detail-row">
          <span>Required Cash Target (${atm.coverage_days}d + buffer)</span>
          <strong>${fmtMoney(plan.required_cash)}</strong>
        </div>
        <div class="detail-row">
          <span>Cash After Refill</span>
          <strong>${fmtMoney(plan.projected_cash_after_refill)}</strong>
        </div>
        <div class="detail-row">
          <span>Expected Cash Left End of Day</span>
          <strong>${fmtMoney(plan.projected_closing_cash)}</strong>
        </div>
        <div class="detail-row">
          <span>Current Balance Coverage</span>
          <strong>${daysLeft}</strong>
        </div>
        <div class="detail-row">
          <span>Average Daily Withdrawal (Last 7 Days)</span>
          <strong>${fmtMoney(plan.recent_7_day_average)}</strong>
        </div>
        <div class="detail-row">
          <span>Average Daily Withdrawal (Last 30 Days)</span>
          <strong>${fmtMoney(plan.recent_30_day_average)}</strong>
        </div>
      </div>

      ${
        plan.needs_refill
          ? `<button type="button" class="btn btn-success btn-lg" style="width:100%" id="record-refill-btn">
              Confirm &amp; Record Refill (+${fmtMoney(plan.recommended_refill)})
            </button>`
          : `<div class="muted" style="text-align:center;font-size:12.5px">No refill needed today. Check again tomorrow after logging withdrawals.</div>`
      }
    `;

    const refillBtn = $("record-refill-btn");
    if (refillBtn) {
      refillBtn.onclick = async () => {
        const ok = await openConfirm(
          "Confirm Vault Refill",
          `Update ${atm.name}'s current cash from ${fmtMoney(atm.current_cash)} to ${fmtMoney(plan.projected_cash_after_refill)}?`,
          "Record Refill"
        );
        if (!ok) return;
        atm.current_cash = Math.min(atm.cash_capacity, plan.projected_cash_after_refill);
        atm.last_refill = { date: todayIso(), amount: plan.recommended_refill };
        saveState();
        $("predict_current_cash").value = atm.current_cash;
        const updatedPlan = await apiPost("/api/daily-plan", {
          forecast_date: plan.forecast_date,
          current_cash: atm.current_cash,
          safety_reserve: atm.safety_reserve,
          cash_capacity: atm.cash_capacity,
          coverage_days: atm.coverage_days,
          daily_history: atm.daily_history,
        });
        state.fleetPlans[atm.id] = updatedPlan;
        renderDecision(updatedPlan, atm);
        renderPredictBannerCash(atm);
        showToast("Refill recorded and vault balance updated.", "success");
      };
    }
  }

  /* 14-day SVG Bar Chart */
  function renderTrendChart(atm, plan) {
    const container = $("trend-chart");
    const forecastDate = $("forecast_date").value || nextForecastDate(atm);
    const map = {};
    (atm.daily_history || []).forEach((e) => {
      map[e.date] = e.amount;
    });

    const points = [];
    for (let i = 14; i >= 1; i--) {
      const d = addDays(forecastDate, -i);
      points.push({ date: d, value: map[d] ?? null, predicted: false });
    }
    if (plan && plan.forecast_date === forecastDate) {
      points.push({ date: plan.forecast_date, value: plan.predicted_withdrawal, predicted: true });
    }

    const nonNull = points.filter((p) => p.value !== null);
    if (nonNull.length === 0) {
      container.innerHTML = `<div class="empty-state" style="padding:26px">No recent withdrawal history recorded for this window yet.</div>`;
      return;
    }

    const maxVal = Math.max(...nonNull.map((p) => p.value), 100000) * 1.15;
    const width = 880;
    const height = 240;
    const padL = 66;
    const padR = 16;
    const padT = 18;
    const padB = 42;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const step = plotW / points.length;
    const barW = Math.max(12, Math.min(36, step * 0.62));

    const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => {
      const v = maxVal * t;
      const y = padT + plotH - t * plotH;
      const label = v >= 100000 ? `₹${(v / 100000).toFixed(1)}L` : `₹${Math.round(v / 1000)}k`;
      return `
        <line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="#e2e8f0" stroke-width="1" />
        <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#64748b">${label}</text>
      `;
    });

    const bars = points.map((p, idx) => {
      const cx = padL + idx * step + step / 2;
      const shortDate = p.date.slice(5);
      const labelEl = `<text x="${cx}" y="${height - 16}" text-anchor="middle" font-size="10.5" fill="${
        p.predicted ? "#065f46" : "#64748b"
      }" font-weight="${p.predicted ? "700" : "400"}">${p.predicted ? "Next" : shortDate}</text>`;

      if (p.value === null) {
        return `<text x="${cx}" y="${padT + plotH - 8}" text-anchor="middle" font-size="10" fill="#cbd5e1">—</text>${labelEl}`;
      }
      const h = Math.max(2, (p.value / maxVal) * plotH);
      const y = padT + plotH - h;
      const fill = p.predicted ? "#059669" : "#3b82f6";
      const dash = p.predicted ? 'stroke="#065f46" stroke-width="1.5" stroke-dasharray="4 2"' : "";
      const tip = `${formatDateDisplay(p.date)}: ${fmtMoney(p.value)}${p.predicted ? " (Predicted)" : ""}`;
      return `
        <g>
          <title>${escapeHtml(tip)}</title>
          <rect x="${cx - barW / 2}" y="${y}" width="${barW}" height="${h}" rx="5" fill="${fill}" opacity="${
        p.predicted ? "0.92" : "0.86"
      }" ${dash} />
          ${
            p.predicted
              ? `<text x="${cx}" y="${y - 6}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#065f46">₹${(
                  p.value / 100000
                ).toFixed(2)}L</text>`
              : ""
          }
          ${labelEl}
        </g>
      `;
    });

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" style="width:100%;max-width:${width}px;display:block;margin:0 auto">
        ${yTicks.join("")}
        ${bars.join("")}
      </svg>
    `;
  }

  /* VIEW 3: HISTORY LOG */
  function renderHistoryView() {
    const atm = getActiveAtm();
    if (!atm) return;

    $("log_date").value = nextForecastDate(atm);
    $("history-atm-label").textContent = `${atm.name} (${atm.code}) — newest dates shown first`;
    const entries = [...atm.daily_history].sort((a, b) => b.date.localeCompare(a.date));
    $("history-count-pill").textContent = `${entries.length} day(s)`;

    const body = $("history-table-body");
    if (entries.length === 0) {
      body.innerHTML = `<tr><td colspan="5" style="text-align:center;color:#64748b;padding:28px">No withdrawal entries yet. Use the form above or import a CSV file.</td></tr>`;
      return;
    }

    body.innerHTML = entries
      .map(
        (e) => `
      <tr>
        <td><strong>${formatDateDisplay(e.date)}</strong></td>
        <td>${weekdayName(e.date)}</td>
        <td class="num">${e.amount === null ? "—" : fmtMoney(e.amount)}</td>
        <td>${
          e.amount === null
            ? `<span class="badge badge-warning">No Record</span>`
            : `<span class="badge badge-success">Recorded</span>`
        }</td>
        <td class="actions-col">
          <button class="row-btn" data-edit="${e.date}">Edit</button>
          <button class="row-btn danger" data-del="${e.date}">Delete</button>
        </td>
      </tr>
    `
      )
      .join("");

    body.querySelectorAll("button[data-edit]").forEach((btn) => {
      btn.onclick = () => {
        const entry = atm.daily_history.find((x) => x.date === btn.dataset.edit);
        if (!entry) return;
        $("log_date").value = entry.date;
        $("log_no_record").checked = entry.amount === null;
        $("log_amount").disabled = entry.amount === null;
        $("log_amount").value = entry.amount === null ? "" : entry.amount;
        window.scrollTo({ top: 0, behavior: "smooth" });
      };
    });

    body.querySelectorAll("button[data-del]").forEach((btn) => {
      btn.onclick = () => {
        atm.daily_history = atm.daily_history.filter((x) => x.date !== btn.dataset.del);
        saveState();
        delete state.fleetPlans[atm.id];
        renderHistoryView();
        showToast("Entry removed.", "success");
      };
    });
  }

  function handleCsvImport(file) {
    const atm = getActiveAtm();
    if (!atm || !file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const lines = String(reader.result || "").split(/\r?\n/).filter((l) => l.trim());
      let added = 0;
      for (const line of lines) {
        const parts = line.split(",").map((p) => p.trim());
        if (parts.length < 2) continue;
        const datePart = parts[0];
        if (!/^\d{4}-\d{2}-\d{2}$/.test(datePart)) continue; // skip header
        const rawAmt = parts[1];
        const amt = rawAmt === "" || rawAmt.toLowerCase() === "na" ? null : Number(rawAmt);
        if (amt !== null && (Number.isNaN(amt) || amt < 0)) continue;
        upsertHistoryEntry(atm, datePart, amt);
        added += 1;
      }
      saveState();
      delete state.fleetPlans[atm.id];
      renderHistoryView();
      showToast(`Imported ${added} daily withdrawal record(s).`, "success");
    };
    reader.readAsText(file);
  }

  function handleCsvExport() {
    const atm = getActiveAtm();
    if (!atm) return;
    const rows = ["date,amount_withdrawn_inr"];
    [...atm.daily_history]
      .sort((a, b) => a.date.localeCompare(b.date))
      .forEach((e) => rows.push(`${e.date},${e.amount === null ? "" : e.amount}`));
    downloadBlob(rows.join("\n"), `${atm.code.toLowerCase()}_withdrawals.csv`, "text/csv");
  }

  function downloadBlob(content, filename, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  /* VIEW 4: REGISTER / MOUNT ATM */
  function resetRegisterForm() {
    $("reg_edit_id").value = "";
    $("register-form-title").textContent = "Mount a New ATM";
    $("reg-submit-btn").textContent = "Mount ATM";
    $("reg-delete-btn").hidden = true;
    $("new-atm-mode-btn").hidden = true;
    $("starter-history-wrap").hidden = false;
    $("register-form").reset();
    $("reg_capacity").value = 2000000;
    $("reg_current_cash").value = 500000;
    $("reg_safety_reserve").value = 200000;
    $("reg_coverage_days").value = 2;
  }

  function loadAtmIntoEditForm(atm) {
    $("reg_edit_id").value = atm.id;
    $("register-form-title").textContent = `Edit ${atm.name}`;
    $("reg-submit-btn").textContent = "Save Changes";
    $("reg-delete-btn").hidden = false;
    $("new-atm-mode-btn").hidden = false;
    $("starter-history-wrap").hidden = true;

    $("reg_name").value = atm.name;
    $("reg_code").value = atm.code;
    $("reg_location").value = atm.location;
    $("reg_capacity").value = atm.cash_capacity;
    $("reg_current_cash").value = atm.current_cash;
    $("reg_safety_reserve").value = atm.safety_reserve;
    $("reg_coverage_days").value = atm.coverage_days;
  }

  function renderRegisterView() {
    const list = $("registered-atm-list");
    if (state.atms.length === 0) {
      list.innerHTML = `<div class="muted">No ATMs mounted yet. Fill in the form on the left to add one.</div>`;
      return;
    }
    list.innerHTML = state.atms
      .map(
        (atm) => `
      <div class="atm-list-item">
        <div>
          <strong>${escapeHtml(atm.name)} (${escapeHtml(atm.code)})</strong>
          <span>${escapeHtml(atm.location)} · Capacity ${fmtMoney(atm.cash_capacity)} · Cash ${fmtMoney(atm.current_cash)}</span>
        </div>
        <button class="btn btn-secondary btn-sm" data-edit-atm="${atm.id}">Edit</button>
      </div>
    `
      )
      .join("");
    list.querySelectorAll("button[data-edit-atm]").forEach((btn) => {
      btn.onclick = () => {
        const atm = state.atms.find((a) => a.id === btn.dataset.editAtm);
        if (atm) loadAtmIntoEditForm(atm);
      };
    });
  }

  function handleRegisterSubmit(e) {
    e.preventDefault();
    const editId = $("reg_edit_id").value;
    const name = $("reg_name").value.trim();
    const code = $("reg_code").value.trim();
    const location = $("reg_location").value.trim();
    const capacity = Number($("reg_capacity").value);
    const currentCash = Number($("reg_current_cash").value);
    const safetyReserve = Number($("reg_safety_reserve").value);
    const coverageDays = Number($("reg_coverage_days").value);

    if (currentCash > capacity) {
      showToast("Current cash cannot exceed the ATM cash capacity.", "error");
      return;
    }

    if (editId) {
      const atm = state.atms.find((a) => a.id === editId);
      if (atm) {
        Object.assign(atm, {
          name,
          code,
          location,
          cash_capacity: capacity,
          current_cash: currentCash,
          safety_reserve: safetyReserve,
          coverage_days: coverageDays,
        });
        delete state.fleetPlans[atm.id];
        saveState();
        renderGlobalAtmSelect();
        renderRegisterView();
        showToast(`${name} updated.`, "success");
      }
      return;
    }

    const starterMode = document.querySelector('input[name="starter_history"]:checked').value;
    const history =
      starterMode === "sample" && state.sampleData
        ? state.sampleData.daily_history.map((x) => ({ date: x.date, amount: x.amount }))
        : [];

    const newAtm = {
      id: "atm-" + Date.now() + "-" + Math.random().toString(36).slice(2, 6),
      name,
      code,
      location,
      cash_capacity: capacity,
      current_cash: currentCash,
      safety_reserve: safetyReserve,
      coverage_days: coverageDays,
      is_demo: starterMode === "sample",
      daily_history: history,
      last_refill: null,
    };

    state.atms.push(newAtm);
    state.activeAtmId = newAtm.id;
    saveState();
    renderGlobalAtmSelect();
    resetRegisterForm();
    renderRegisterView();
    showToast(`${name} mounted successfully! Opening Daily Forecast...`, "success");
    refreshFleetPlans();
    switchView("predict");
  }

  /* VIEW 5: INSIGHTS */
  async function renderInsightsView() {
    if (!state.insights) {
      try {
        state.insights = await apiGet("/api/insights");
      } catch (err) {
        showToast("Could not load insights: " + err.message, "error");
        return;
      }
    }
    const d = state.insights;
    const fm = d.final_model;
    const smart = d.policy_comparison[0];
    const single = d.policy_comparison[2];
    const savingsPct = Math.round(((single.total_cost_inr - smart.total_cost_inr) / single.total_cost_inr) * 1000) / 10;

    $("insights-kpis").innerHTML = `
      <div class="kpi-card accent-primary">
        <div class="kpi-label">Average Daily Forecast Error</div>
        <div class="kpi-value">${fmtMoney(fm.average_error_inr)}</div>
        <div class="kpi-sub">${fm.improvement_over_baseline_percent}% better than 7-day average</div>
      </div>
      <div class="kpi-card accent-success">
        <div class="kpi-label">Stockout Days (Smart Plan)</div>
        <div class="kpi-value">${smart.stockout_days} / ${fm.test_days}</div>
        <div class="kpi-sub">Zero cash-out events in test</div>
      </div>
      <div class="kpi-card accent-success">
        <div class="kpi-label">Operational Cost Saved</div>
        <div class="kpi-value">${savingsPct}%</div>
        <div class="kpi-sub">vs. single-day refill rule</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Historical Training Span</div>
        <div class="kpi-value">${d.dataset.observed_days}</div>
        <div class="kpi-sub">Observed days (${d.dataset.primary_atm})</div>
      </div>
    `;

    const maxCost = Math.max(...d.policy_comparison.map((p) => p.total_cost_inr));
    $("policy-bars").innerHTML = d.policy_comparison
      .map((p, idx) => {
        const pct = (p.total_cost_inr / maxCost) * 100;
        const cls = idx === 0 ? "best" : idx === 1 ? "warn" : "bad";
        return `
          <div class="bar-group">
            <div class="bar-group-head">
              <strong>${escapeHtml(p.policy)}</strong>
              <span class="num">${fmtMoney(p.total_cost_inr)}</span>
            </div>
            <div class="bar-track"><div class="bar-fill ${cls}" style="width:${pct.toFixed(1)}%"></div></div>
            <div class="bar-meta">${p.refill_trips} refill trips · ${p.stockout_days} stockout day(s) · Unmet: ${fmtMoney(p.unmet_demand_inr)}</div>
          </div>
        `;
      })
      .join("");

    const maxMae = Math.max(...d.model_comparison_validation.map((m) => m.mae_inr));
    $("model-bars").innerHTML = d.model_comparison_validation
      .map((m, idx) => {
        const pct = (m.mae_inr / maxMae) * 100;
        return `
          <div class="bar-group">
            <div class="bar-group-head">
              <strong>${escapeHtml(m.model)}</strong>
              <span class="num">${fmtMoney(m.mae_inr)}</span>
            </div>
            <div class="bar-track"><div class="bar-fill ${idx === 0 ? "best" : ""}" style="width:${pct.toFixed(1)}%"></div></div>
            <div class="bar-meta">Error ratio: ${m.wape_percent}% of total cash withdrawn</div>
          </div>
        `;
      })
      .join("");

    const maxShare = Math.max(...d.top_drivers.map((x) => x.share_percent));
    $("drivers-list").innerHTML = d.top_drivers
      .map(
        (x) => `
      <div class="bar-group">
        <div class="bar-group-head">
          <span>${escapeHtml(x.label)}</span>
          <strong class="num">${x.share_percent}%</strong>
        </div>
        <div class="bar-track"><div class="bar-fill" style="width:${((x.share_percent / maxShare) * 100).toFixed(1)}%"></div></div>
      </div>
    `
      )
      .join("");

    $("dataset-summary").innerHTML = `
      <div class="detail-list" style="border-top:0;margin-top:0">
        <div class="detail-row"><span>Reference ATM</span><strong>${escapeHtml(d.dataset.primary_atm)}</strong></div>
        <div class="detail-row"><span>Full Date Range</span><strong>${escapeHtml(d.dataset.date_range)}</strong></div>
        <div class="detail-row"><span>Observed Withdrawal Days</span><strong>${d.dataset.observed_days}</strong></div>
        <div class="detail-row"><span>Stable Modeling Period</span><strong>${escapeHtml(d.dataset.modeling_period)}</strong></div>
        <div class="detail-row"><span>Later Shift Period (Separate)</span><strong>${escapeHtml(d.dataset.drift_period)}</strong></div>
      </div>
      <div class="mt-12">
        <p class="muted" style="font-size:12.5px">
          Note: The underlying forecasting model is evaluated chronologically without shuffling future data into past training periods.
          When you mount a new ATM, the system starts with baseline estimates and adapts automatically as you log each day's withdrawals.
        </p>
      </div>
    `;
  }

  /* Initialization */
  function bindEvents() {
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.onclick = () => switchView(btn.dataset.view);
    });

    $("menu-toggle").onclick = () => {
      $("sidebar").classList.toggle("open");
      $("sidebar-backdrop").classList.toggle("open");
    };
    $("sidebar-backdrop").onclick = () => {
      $("sidebar").classList.remove("open");
      $("sidebar-backdrop").classList.remove("open");
    };

    $("global-atm-select").onchange = (e) => {
      state.activeAtmId = e.target.value;
      saveState();
      if (state.currentView === "predict") renderPredictView();
      if (state.currentView === "history") renderHistoryView();
      if (state.currentView === "overview") renderOverview();
    };

    $("quick-mount-btn").onclick = () => {
      resetRegisterForm();
      switchView("register");
    };

    $("refresh-fleet-btn").onclick = async () => {
      await refreshFleetPlans();
      showToast("Fleet forecasts refreshed.", "success");
    };

    $("predict-form").onsubmit = handlePredictSubmit;
    $("forecast_date").onchange = () => {
      const atm = getActiveAtm();
      if (atm) {
        updateYesterdayQuickBox(atm, $("forecast_date").value);
        renderTrendChart(atm, state.lastPlan);
      }
    };

    $("log_no_record").onchange = (e) => {
      $("log_amount").disabled = e.target.checked;
      if (e.target.checked) $("log_amount").value = "";
    };

    $("log-entry-form").onsubmit = (e) => {
      e.preventDefault();
      const atm = getActiveAtm();
      if (!atm) return;
      const dateStr = $("log_date").value;
      const noRecord = $("log_no_record").checked;
      const amtRaw = $("log_amount").value.trim();

      if (!noRecord && amtRaw === "") {
        showToast("Enter the withdrawal amount or check 'ATM closed / no record'.", "error");
        return;
      }
      upsertHistoryEntry(atm, dateStr, noRecord ? null : Number(amtRaw));
      saveState();
      delete state.fleetPlans[atm.id];
      $("log_amount").value = "";
      $("log_no_record").checked = false;
      $("log_amount").disabled = false;
      renderHistoryView();
      showToast(`Saved withdrawal entry for ${formatDateDisplay(dateStr)}.`, "success");
    };

    $("import-csv-btn").onclick = () => $("import-csv-file").click();
    $("import-csv-file").onchange = (e) => {
      handleCsvImport(e.target.files[0]);
      e.target.value = "";
    };
    $("export-csv-btn").onclick = handleCsvExport;

    $("clear-history-btn").onclick = async () => {
      const atm = getActiveAtm();
      if (!atm) return;
      const ok = await openConfirm(
        "Clear Withdrawal History",
        `Remove all ${atm.daily_history.length} daily withdrawal entries for ${atm.name}?`,
        "Clear All"
      );
      if (!ok) return;
      atm.daily_history = [];
      saveState();
      delete state.fleetPlans[atm.id];
      renderHistoryView();
      showToast("Withdrawal history cleared.", "success");
    };

    $("register-form").onsubmit = handleRegisterSubmit;
    $("new-atm-mode-btn").onclick = resetRegisterForm;

    $("reg-delete-btn").onclick = async () => {
      const editId = $("reg_edit_id").value;
      const atm = state.atms.find((a) => a.id === editId);
      if (!atm) return;
      const ok = await openConfirm(
        "Remove ATM",
        `Remove ${atm.name} and its local withdrawal history from this browser?`,
        "Remove ATM"
      );
      if (!ok) return;
      state.atms = state.atms.filter((a) => a.id !== editId);
      delete state.fleetPlans[editId];
      state.activeAtmId = state.atms[0]?.id || null;
      saveState();
      renderGlobalAtmSelect();
      resetRegisterForm();
      renderRegisterView();
      showToast(`${atm.name} removed.`, "success");
    };

    $("export-all-btn").onclick = () => {
      downloadBlob(
        JSON.stringify({ atms: state.atms, activeAtmId: state.activeAtmId }, null, 2),
        `atm_cash_intelligence_backup_${todayIso()}.json`,
        "application/json"
      );
      showToast("Backup exported.", "success");
    };

    $("import-all-btn").onclick = () => $("import-all-file").click();
    $("import-all-file").onchange = (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const parsed = JSON.parse(String(reader.result));
          if (!Array.isArray(parsed.atms)) throw new Error("Invalid backup file format.");
          state.atms = parsed.atms;
          state.activeAtmId = parsed.activeAtmId || parsed.atms[0]?.id || null;
          state.fleetPlans = {};
          saveState();
          renderGlobalAtmSelect();
          refreshFleetPlans();
          switchView("overview");
          showToast(`Restored ${state.atms.length} ATM profile(s).`, "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      };
      reader.readAsText(file);
      e.target.value = "";
    };
  }

  async function init() {
    bindEvents();

    const logoutBtn = $("logout-btn");
    if (logoutBtn) {
      logoutBtn.onclick = async () => {
        try {
          await fetch("/api/logout", { method: "POST" });
        } finally {
          window.location.href = "/login";
        }
      };
    }

    try {
      const me = await apiGet("/api/me");
      if (me && me.auth_enabled && me.username) {
        $("user-name").textContent = me.username;
        $("user-row").hidden = false;
      }
    } catch {
      // Ignore if unreachable; health check below surfaces status
    }

    // Check API health
    try {
      const h = await apiGet("/health");
      const pill = $("health-pill");
      if (h.model_loaded) {
        pill.className = "health-pill online";
        $("health-text").textContent = "Forecast engine ready";
      } else {
        pill.className = "health-pill offline";
        $("health-text").textContent = "Model unavailable";
      }
    } catch {
      $("health-pill").className = "health-pill offline";
      $("health-text").textContent = "Backend unreachable";
    }

    // Load sample data for demo / Mount option
    try {
      state.sampleData = await apiGet("/api/sample-atm");
    } catch {
      state.sampleData = null;
    }

    // Restore from localStorage or pre-seed Mount Road ATM
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && Array.isArray(saved.atms) && saved.atms.length > 0) {
        state.atms = saved.atms;
        state.activeAtmId = saved.activeAtmId || saved.atms[0].id;
      } else if (state.sampleData) {
        const seeded = createSampleAtm(state.sampleData);
        state.atms = [seeded];
        state.activeAtmId = seeded.id;
        saveState();
      }
    } catch {
      if (state.sampleData) {
        const seeded = createSampleAtm(state.sampleData);
        state.atms = [seeded];
        state.activeAtmId = seeded.id;
        saveState();
      }
    }

    renderGlobalAtmSelect();
    renderOverview();
    await refreshFleetPlans();
  }

  init();
})();

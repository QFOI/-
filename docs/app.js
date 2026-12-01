/* ============================================================================
 * Semi-OSINT Interactive 4-View Analytics Engine (Zero-CDN Pure JS + SVG)
 * Works seamlessly over GitHub Pages (fetch snapshot.json) AND local file://
 * ============================================================================ */

(function () {
  "use strict";

  const COUNTRY_COLORS = {
    China: "#ef4444",
    Japan: "#3b82f6",
    Taiwan: "#10b981",
    USA: "#06b6d4",
    Korea: "#f59e0b",
    Netherlands: "#64748b",
  };

  const SIM_SLIDER_DEFS = [
    { key: "tsmc_cowos_wafers_k", label: "TSMC CoWoS 年晶圆供给", unit: "k 片", min: 900, max: 3200, step: 25, hint: "2026E 1,275k → 2027E 基准 2,510k (GS上限 2,730k)" },
    { key: "intel_emib_t_wafers_k", label: "Intel EMIB-T 替代年晶圆", unit: "k 片", min: 0, max: 400, step: 10, hint: "2027E 基准 200k (约 15-20k WPM 等效)" },
    { key: "non_accel_cowos_share", label: "非加速卡 CoWoS 占用率", unit: "%", scale: 100, min: 5, max: 35, step: 1, hint: "Venice/Vera CPU 与交换芯片占用 (2026: 12% → 2027: 21%)" },
    { key: "cowos_good_pkgs_per_wafer", label: "单片有效封装产出", unit: "颗/片", min: 9.0, max: 16.0, step: 0.1, hint: "CoWoS-L 双倍光罩良率折算后均值 (12.3–12.6)" },
    { key: "hbm_wafer_share_pct", label: "Big3 DRAM 晶圆 HBM 占比", unit: "%", min: 18, max: 40, step: 1, hint: "同比联动放大 HBM 比特总供给并挤压通用 DRAM" },
    { key: "avg_hbm_per_accel_gb", label: "单卡平均 HBM 配置容量", unit: "GB/颗", min: 160, max: 420, step: 5, hint: "2026 均 215GB → 2027 Rubin/MI450 升至 285GB+" },
    { key: "abf_tglass_fulfillment_pct", label: "ABF / T-Glass 载板满足率", unit: "%", min: 60, max: 110, step: 1, hint: "2027 Counterpoint 基准 80% · 高盛悲观 66%" },
    { key: "ate_test_capacity_mult", label: "ATE 终测机台吞吐倍率", unit: "x", min: 0.8, max: 2.5, step: 0.05, hint: "Rubin 测试时长增至 7x，对冲 KYEC/ASE 扩产" },
  ];

  const state = {
    snapshot: null,
    ledgerSort: { key: "y2026", dir: "desc" },
    simYear: "y2027",
    simParams: null,
    simBaselineShare: 30.0,
  };

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(val, digits = 1) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtPct(val, digits = 1) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const n = Number(val);
    return `${n > 0 ? "+" : ""}${n.toFixed(digits)}%`;
  }

  function pctClass(val) {
    if (val === null || val === undefined) return "muted";
    return Number(val) >= 0 ? "pos" : "neg";
  }

  async function loadSnapshot() {
    if (window.location.protocol !== "file:") {
      try {
        const res = await fetch("data/snapshot.json", { cache: "no-store" });
        if (res.ok) return await res.json();
      } catch (_err) {
        // Fallback cleanly to window.__SEMI_OSINT_SNAPSHOT__
      }
    }
    if (window.__SEMI_OSINT_SNAPSHOT__) return window.__SEMI_OSINT_SNAPSHOT__;
    throw new Error("未找到 snapshot.json 或 snapshot.js，请先运行 semi-osint build-dashboard。");
  }

  function setupTabs() {
    const btns = document.querySelectorAll(".tab-btn");
    const panels = document.querySelectorAll(".tab-panel");
    btns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        btns.forEach((b) => {
          const active = b.dataset.tab === target;
          b.classList.toggle("active", active);
          b.setAttribute("aria-selected", String(active));
        });
        panels.forEach((p) => p.classList.toggle("active", p.id === target));
      });
    });
  }

  function renderHeader(snap) {
    document.getElementById("meta-as-of").textContent = snap.metadata.as_of_date;
    const crit = snap.alerts.filter((a) => a.severity === "CRITICAL").length;
    document.getElementById("meta-alerts").textContent = `${snap.alerts.length} 条 (${crit} 红警)`;
    const cs = snap.metadata.connector_summary || { total: 0, live: 0, replay: 0 };
    document.getElementById("meta-connectors").textContent = `${cs.total} 维 (${cs.live} Live / ${cs.replay} Replay)`;
  }

  // ==================== TAB 1: FULL-STACK LEDGER ====================
  function renderOverview(snap) {
    const c = snap.conservation;
    const wsts = c.wsts_reconciliation;
    const si26 = c.silicon_conservation.y2026;
    const si27 = c.silicon_conservation.y2027;
    const u = c.unit_ledger.totals;
    const ai26 = c.ai_reconciliation.y2026;
    const ai27 = c.ai_reconciliation.y2027;

    const kpis = [
      {
        tone: "blue",
        label: "WSTS 全球半导体产值",
        tag: "Dec 1, 2026",
        value: `$${fmtNum(wsts.total_2026_b / 1000, 2)}T → $${fmtNum(wsts.total_2027_b / 1000, 2)}T`,
        sub: `2026E ${fmtPct(wsts.implied_yoy_2026_pct)} · 2027E ${fmtPct(wsts.implied_yoy_2027_pct)} (存储首破万亿美元)`,
      },
      {
        tone: "emerald",
        label: "SEMI 硅片面积与电子多晶硅",
        tag: `${fmtNum(si26.implied_prime_wafer_util_pct, 1)}% 稼动`,
        value: `${fmtNum(si26.msi, 0)} → ${fmtNum(si27.msi, 0)} MSI`,
        sub: `2026 折合 ${fmtNum(si26.w300_eq_yr_m, 1)}M 12寸片 · 耗 EG-Poly ${fmtNum(si26.eg_polysilicon_mt, 0)} MT`,
      },
      {
        tone: "cyan",
        label: "全球芯片物理总颗数与均价",
        tag: `ASP $${fmtNum(u.blended_asp_2026_usd, 2)}→$${fmtNum(u.blended_asp_2027_usd, 2)}`,
        value: `${fmtNum(u.y2026_b / 1000, 2)}T → ${fmtNum(u.y2027_b / 1000, 2)}T 颗`,
        sub: `2026E IC ${fmtNum(u.ic_2026_b, 1)}B + O-S-D ${fmtNum(u.osd_2026_b, 1)}B (${fmtPct(u.yoy_2026_pct)})`,
      },
      {
        tone: "crimson",
        label: "AI 算力四向物理封顶与瓶颈迁移",
        tag: "核心短板切换",
        value: `${fmtNum(ai26.global_effective_accel_m, 2)}M → ${fmtNum(ai27.global_effective_accel_m, 2)}M 颗`,
        sub: `2026: ${ai26.binding_constraint} → 2027: ${ai27.binding_constraint}`,
      },
    ];

    document.getElementById("overview-kpis").innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card tone-${k.tone}">
        <div class="kpi-label"><span>${esc(k.label)}</span><span class="mono muted">${esc(k.tag)}</span></div>
        <div class="kpi-value">${esc(k.value)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>`
      )
      .join("");

    renderGreatDivergenceSvg(snap);
    renderFoundryCapacitySvg(snap);
    initChokepoints(snap);
    initLedgerTable(snap);
  }

  function renderGreatDivergenceSvg(snap) {
    const wsts = snap.conservation.wsts_reconciliation;
    const si = snap.conservation.silicon_conservation;
    const u = snap.conservation.unit_ledger.totals;

    const years = [
      { label: "2025 实际", revIdx: 100, msiIdx: 100, unitIdx: 100, revTxt: `$${wsts.total_2025_b}B`, asp: `$${u.blended_asp_2025_usd}` },
      {
        label: "2026E 估算",
        revIdx: (wsts.total_2026_b / wsts.total_2025_b) * 100,
        msiIdx: (si.y2026.msi / si.y2025.msi) * 100,
        unitIdx: (u.y2026_b / u.y2025_b) * 100,
        revTxt: `$${fmtNum(wsts.total_2026_b / 1000, 2)}T`,
        asp: `$${u.blended_asp_2026_usd}`,
      },
      {
        label: "2027E 预测",
        revIdx: (wsts.total_2027_b / wsts.total_2025_b) * 100,
        msiIdx: (si.y2027.msi / si.y2025.msi) * 100,
        unitIdx: (u.y2027_b / u.y2025_b) * 100,
        revTxt: `$${fmtNum(wsts.total_2027_b / 1000, 2)}T`,
        asp: `$${u.blended_asp_2027_usd}`,
      },
    ];

    const W = 620;
    const H = 265;
    const padL = 52;
    const padR = 24;
    const padT = 34;
    const padB = 46;
    const chartW = W - padL - padR;
    const chartH = H - padT - padB;
    const maxY = 360;
    const yPos = (v) => padT + chartH - (v / maxY) * chartH;

    let grid = "";
    [0, 100, 200, 300, 350].forEach((tick) => {
      const y = yPos(tick);
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#243040" stroke-dasharray="${tick === 100 ? "4,3" : "0"}"/>`;
      grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="#6e8198" font-size="11" font-family="monospace">${tick}</text>`;
    });

    const groupW = chartW / years.length;
    const barW = 28;
    let bars = "";
    years.forEach((d, idx) => {
      const cx = padL + groupW * idx + groupW / 2;
      const series = [
        { val: d.revIdx, color: "#3b82f6", label: `${Math.round(d.revIdx)}` },
        { val: d.msiIdx, color: "#10b981", label: `${Math.round(d.msiIdx)}` },
        { val: d.unitIdx, color: "#f59e0b", label: `${Math.round(d.unitIdx)}` },
      ];
      series.forEach((s, sIdx) => {
        const x = cx - (barW * 1.5 + 6) + sIdx * (barW + 6);
        const y = yPos(s.val);
        const h = padT + chartH - y;
        bars += `<rect x="${x}" y="${y}" width="${barW}" height="${h}" rx="2" fill="${s.color}"/>`;
        bars += `<text x="${x + barW / 2}" y="${y - 5}" text-anchor="middle" fill="#e6edf3" font-size="10.5" font-family="monospace">${s.label}</text>`;
      });
      bars += `<text x="${cx}" y="${H - 22}" text-anchor="middle" fill="#e6edf3" font-size="12" font-weight="600">${d.label}</text>`;
      bars += `<text x="${cx}" y="${H - 7}" text-anchor="middle" fill="#8b9bb0" font-size="10.5" font-family="monospace">${d.revTxt} · ASP ${d.asp}</text>`;
    });

    const legend = `
      <g transform="translate(${padL}, 12)" font-size="11" fill="#9fb0c4">
        <rect x="0" y="-8" width="10" height="10" rx="2" fill="#3b82f6"/><text x="15" y="1">WSTS 产值指数 (2025=100)</text>
        <rect x="180" y="-8" width="10" height="10" rx="2" fill="#10b981"/><text x="195" y="1">SEMI 硅片面积指数</text>
        <rect x="330" y="-8" width="10" height="10" rx="2" fill="#f59e0b"/><text x="345" y="1">全球芯片颗数指数</text>
      </g>`;

    document.getElementById("chart-great-divergence").innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="大背离指数对照图">
        ${legend}${grid}${bars}
      </svg>`;
  }

  function renderFoundryCapacitySvg(snap) {
    const foundries = snap.company_capacities.foundries;
    const W = 620;
    const rowH = 29;
    const padL = 128;
    const padR = 72;
    const padT = 28;
    const H = padT + foundries.length * rowH + 14;
    const maxV = Math.max(...foundries.map((f) => f.wpm_2027_12eq_k)) * 1.05;
    const barMaxW = W - padL - padR;

    const legend = `
      <g transform="translate(${padL}, 14)" font-size="11" fill="#9fb0c4">
        <rect x="0" y="-8" width="10" height="8" rx="2" fill="#3b82f6"/><text x="15" y="0">2026E (12寸等效 k WPM)</text>
        <rect x="175" y="-8" width="10" height="8" rx="2" fill="#10b981"/><text x="190" y="0">2027E 规划产能</text>
      </g>`;

    let rows = "";
    foundries.forEach((f, i) => {
      const y = padT + i * rowH;
      const w26 = (f.wpm_2026_12eq_k / maxV) * barMaxW;
      const w27 = (f.wpm_2027_12eq_k / maxV) * barMaxW;
      rows += `<text x="${padL - 8}" y="${y + 14}" text-anchor="end" fill="#e6edf3" font-size="11.5">${esc(f.company)}</text>`;
      rows += `<rect x="${padL}" y="${y + 2}" width="${w26}" height="9" rx="2" fill="#3b82f6"/>`;
      rows += `<rect x="${padL}" y="${y + 13}" width="${w27}" height="9" rx="2" fill="#10b981"/>`;
      rows += `<text x="${padL + Math.max(w26, w27) + 6}" y="${y + 16}" fill="#9fb0c4" font-size="10.5" font-family="monospace">${f.wpm_2026_12eq_k}k→${f.wpm_2027_12eq_k}k</text>`;
    });

    document.getElementById("chart-foundry-capacity").innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="全球晶圆代工产能对比">
        ${legend}${rows}
      </svg>`;
  }

  function initChokepoints(snap) {
    const list = snap.global_chokepoints_18;
    const stageSel = document.getElementById("chokepoint-stage-filter");
    const countrySel = document.getElementById("chokepoint-country-filter");

    const stages = [...new Set(list.map((x) => x.stage))];
    const countries = [...new Set(list.map((x) => x.country))];
    stages.forEach((s) => stageSel.insertAdjacentHTML("beforeend", `<option value="${esc(s)}">${esc(s)}</option>`));
    countries.forEach((c) => countrySel.insertAdjacentHTML("beforeend", `<option value="${esc(c)}">${esc(c)}</option>`));

    const draw = () => {
      const st = stageSel.value;
      const co = countrySel.value;
      const filtered = list.filter((x) => (st === "ALL" || x.stage === st) && (co === "ALL" || x.country === co));
      document.getElementById("chokepoints-grid").innerHTML = filtered
        .map((x) => {
          const color = COUNTRY_COLORS[x.country] || "#3b82f6";
          return `
            <div class="choke-item">
              <div class="choke-top">
                <span class="choke-name">${esc(x.name)}</span>
                <span class="choke-pct" style="color:${color}">${x.share_pct}%</span>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:${x.share_pct}%;background:${color}"></div></div>
              <div class="choke-meta">
                <span>${esc(x.stage)} · ${esc(x.holder)}</span>
                <span class="mono">${esc(x.country)}</span>
              </div>
            </div>`;
        })
        .join("");
    };

    stageSel.addEventListener("change", draw);
    countrySel.addEventListener("change", draw);
    draw();
  }

  function initLedgerTable(snap) {
    const searchEl = document.getElementById("ledger-search");
    const groupEl = document.getElementById("ledger-group-filter");
    const rowsRaw = snap.conservation.unit_ledger.rows;
    const totals = snap.conservation.unit_ledger.totals;

    const getFiltered = () => {
      const q = searchEl.value.trim().toLowerCase();
      const grp = groupEl.value;
      const { key, dir } = state.ledgerSort;
      return rowsRaw
        .filter((r) => {
          if (grp !== "ALL" && r.group !== grp) return false;
          if (q && !`${r.name} ${r.bottleneck} ${r.group}`.toLowerCase().includes(q)) return false;
          return true;
        })
        .sort((a, b) => {
          const av = a[key];
          const bv = b[key];
          const cmp = typeof av === "number" ? av - bv : String(av).localeCompare(String(bv));
          return dir === "asc" ? cmp : -cmp;
        });
    };

    const draw = () => {
      const rows = getFiltered();
      document.getElementById("ledger-tbody").innerHTML = rows
        .map(
          (r) => `
        <tr>
          <td><strong>${esc(r.name)}</strong></td>
          <td><span class="tag ${r.group === "IC" ? "tag-blue" : "tag-emerald"}">${esc(r.group)}</span></td>
          <td class="num">${fmtNum(r.y2025, r.y2025 < 1 ? 4 : 2)}</td>
          <td class="num">${fmtNum(r.y2026, r.y2026 < 1 ? 4 : 2)}</td>
          <td class="num ${pctClass(r.yoy_2026_pct)}">${fmtPct(r.yoy_2026_pct)}</td>
          <td class="num">${fmtNum(r.y2027, r.y2027 < 1 ? 4 : 2)}</td>
          <td class="num ${pctClass(r.yoy_2027_pct)}">${fmtPct(r.yoy_2027_pct)}</td>
          <td class="muted">${esc(r.bottleneck)}</td>
        </tr>`
        )
        .join("");

      document.getElementById("ledger-tfoot").innerHTML = `
        <tr>
          <td>全球汇总 (${rows.length}/${rowsRaw.length} 品类)</td>
          <td>ALL</td>
          <td class="num">${fmtNum(totals.y2025_b, 2)}</td>
          <td class="num">${fmtNum(totals.y2026_b, 2)}</td>
          <td class="num pos">${fmtPct(totals.yoy_2026_pct)}</td>
          <td class="num">${fmtNum(totals.y2027_b, 2)}</td>
          <td class="num pos">${fmtPct(totals.yoy_2027_pct)}</td>
          <td class="muted">全口径均价 ASP: $${totals.blended_asp_2025_usd} → $${totals.blended_asp_2026_usd} → $${totals.blended_asp_2027_usd}</td>
        </tr>`;
    };

    document.querySelectorAll("#ledger-table th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.sort;
        if (state.ledgerSort.key === k) {
          state.ledgerSort.dir = state.ledgerSort.dir === "desc" ? "asc" : "desc";
        } else {
          state.ledgerSort = { key: k, dir: "desc" };
        }
        draw();
      });
    });

    searchEl.addEventListener("input", draw);
    groupEl.addEventListener("change", draw);

    document.getElementById("btn-export-csv").addEventListener("click", () => {
      const header = ["Category", "Group", "2025_Billion", "2026E_Billion", "2026_YoY_Pct", "2027E_Billion", "2027_YoY_Pct", "Bottleneck"];
      const lines = [header.join(",")];
      getFiltered().forEach((r) => {
        lines.push([`"${r.name}"`, r.group, r.y2025, r.y2026, r.yoy_2026_pct, r.y2027, r.yoy_2027_pct, `"${r.bottleneck}"`].join(","));
      });
      const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `semi_osint_chip_ledger_${snap.metadata.as_of_date}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });

    draw();
  }

  // ==================== TAB 2: AI COMPUTE PHYSICS SIMULATOR ====================
  function computeAiPhysics(p, baselineShare) {
    const totalWafersK = p.tsmc_cowos_wafers_k + p.intel_emib_t_wafers_k;
    const totalPkgsM = (totalWafersK * 1000 * p.cowos_good_pkgs_per_wafer) / 1e6;
    const nonAccelM = totalPkgsM * p.non_accel_cowos_share;
    const pkgCeiling = Math.max(0, totalPkgsM - nonAccelM);

    const effHbmGbB = p.hbm_total_supply_gb_b * (p.hbm_wafer_share_pct / baselineShare);
    const hbmWpmK = p.big3_dram_wpm_k * (p.hbm_wafer_share_pct / 100);
    const hbmStacksM = (effHbmGbB * 1e9) / 36 / 1e6;
    const hbmCeiling = (effHbmGbB * 1e9 * p.hbm_sell_through_eff) / p.avg_hbm_per_accel_gb / 1e6;

    const abfCeiling = pkgCeiling * (p.abf_tglass_fulfillment_pct / 100);
    const ateCeiling = 15.8 * p.ate_test_capacity_mult;

    const ceilings = [
      { key: "pkg", label: "CoWoS / EMIB-T 封装上限", value: Number(pkgCeiling.toFixed(2)) },
      { key: "hbm", label: "HBM 比特供给上限", value: Number(hbmCeiling.toFixed(2)) },
      { key: "abf", label: "ABF / T-Glass 载板上限", value: Number(abfCeiling.toFixed(2)) },
      { key: "ate", label: "ATE 终测机台吞吐上限", value: Number(ateCeiling.toFixed(2)) },
    ];
    let binding = ceilings[0];
    ceilings.forEach((c) => {
      if (c.value < binding.value) binding = c;
    });

    return {
      totalWafersK,
      effHbmGbB,
      hbmWpmK,
      hbmStacksM,
      convDramWpmK: p.big3_dram_wpm_k - hbmWpmK,
      ceilings,
      binding,
      overseasEffective: binding.value,
      chinaDomestic: p.china_domestic_accel_m,
      globalEffective: Number((binding.value + p.china_domestic_accel_m).toFixed(2)),
    };
  }

  function initAiSimulator(snap) {
    const loadYearParams = (yearKey) => {
      state.simYear = yearKey;
      const src = yearKey === "y2026" ? snap.conservation.ai_reconciliation.params_2026 : snap.conservation.ai_reconciliation.params_2027;
      state.simParams = { ...src };
      state.simBaselineShare = src.hbm_wafer_share_pct;

      document.getElementById("sim-year-2026").classList.toggle("active", yearKey === "y2026");
      document.getElementById("sim-year-2027").classList.toggle("active", yearKey === "y2027");
      renderSliders();
      updateSimOutputs();
    };

    const renderSliders = () => {
      const box = document.getElementById("sim-sliders");
      box.innerHTML = SIM_SLIDER_DEFS.map((def) => {
        const rawVal = state.simParams[def.key];
        const uiVal = def.scale ? Math.round(rawVal * def.scale) : rawVal;
        return `
          <div class="slider-item">
            <div class="slider-head">
              <span class="slider-name">${esc(def.label)}</span>
              <span class="slider-val" id="val-${def.key}">${uiVal} ${esc(def.unit)}</span>
            </div>
            <input type="range" id="inp-${def.key}" min="${def.min}" max="${def.max}" step="${def.step}" value="${uiVal}" />
            <div class="slider-hint">${esc(def.hint)}</div>
          </div>`;
      }).join("");

      SIM_SLIDER_DEFS.forEach((def) => {
        const inp = document.getElementById(`inp-${def.key}`);
        inp.addEventListener("input", () => {
          const v = Number(inp.value);
          state.simParams[def.key] = def.scale ? v / def.scale : v;
          document.getElementById(`val-${def.key}`).textContent = `${v} ${def.unit}`;
          updateSimOutputs();
        });
      });
    };

    const updateSimOutputs = () => {
      const res = computeAiPhysics(state.simParams, state.simBaselineShare);
      const yearLabel = state.simYear === "y2026" ? "2026E" : "2027E";

      document.getElementById("sim-binding-banner").innerHTML = `
        <div>
          <div class="binding-title">${yearLabel} 当前生效硬瓶颈：${esc(res.binding.label)}</div>
          <div class="binding-sub">
            海外 HBM 加速卡受限于 <strong>${fmtNum(res.overseasEffective, 2)}M 颗</strong>，叠加中国大陆本土算力
            <strong>${fmtNum(res.chinaDomestic, 2)}M 颗</strong>，全球物理有效供给封顶于 <strong>${fmtNum(res.globalEffective, 2)}M 颗</strong>。
          </div>
        </div>
        <div class="binding-big">${fmtNum(res.globalEffective, 2)}M <span style="font-size:12px;color:#8b9bb0">全球封顶</span></div>`;

      document.getElementById("sim-global-badge").textContent = `全球合计 ${fmtNum(res.globalEffective, 2)}M 颗`;

      // SVG 4-Way Bar Chart
      const W = 620;
      const H = 195;
      const padL = 172;
      const padR = 72;
      const padT = 18;
      const rowH = 40;
      const maxC = Math.max(...res.ceilings.map((c) => c.value), 1) * 1.12;
      const barWMax = W - padL - padR;
      const cutX = padL + (res.binding.value / maxC) * barWMax;

      let svgRows = "";
      res.ceilings.forEach((c, idx) => {
        const y = padT + idx * rowH;
        const w = (c.value / maxC) * barWMax;
        const isBind = c.key === res.binding.key;
        const fill = isBind ? "#ef4444" : "#3b82f6";
        svgRows += `<text x="${padL - 10}" y="${y + 18}" text-anchor="end" fill="${isBind ? "#fca5a5" : "#e6edf3"}" font-size="12" font-weight="${isBind ? "700" : "500"}">${esc(c.label)}</text>`;
        svgRows += `<rect x="${padL}" y="${y + 4}" width="${w}" height="22" rx="3" fill="${fill}" opacity="${isBind ? "1" : "0.8"}"/>`;
        svgRows += `<text x="${padL + w + 8}" y="${y + 19}" fill="${isBind ? "#fca5a5" : "#9fb0c4"}" font-size="12" font-family="monospace" font-weight="700">${fmtNum(c.value, 2)}M</text>`;
      });

      const cutLine = `
        <line x1="${cutX}" y1="${padT - 6}" x2="${cutX}" y2="${H - 12}" stroke="#f59e0b" stroke-width="1.5" stroke-dasharray="4,3"/>
        <text x="${cutX}" y="${H - 2}" text-anchor="middle" fill="#f59e0b" font-size="10.5" font-family="monospace">物理封顶 ${fmtNum(res.binding.value, 2)}M</text>`;

      document.getElementById("chart-ai-ceilings").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${svgRows}${cutLine}</svg>`;

      document.getElementById("sim-derived-metrics").innerHTML = `
        <div class="mini-kpi">
          <div class="mini-kpi-label">2.5D 先进封装总晶圆</div>
          <div class="mini-kpi-val">${fmtNum(res.totalWafersK, 0)}k 片/年</div>
        </div>
        <div class="mini-kpi">
          <div class="mini-kpi-label">等效 HBM 供给 (36GB 堆栈)</div>
          <div class="mini-kpi-val">${fmtNum(res.effHbmGbB, 2)}B GB (${fmtNum(res.hbmStacksM, 1)}M)</div>
        </div>
        <div class="mini-kpi">
          <div class="mini-kpi-label">Big3 非HBM通用 DRAM 剩余</div>
          <div class="mini-kpi-val">${fmtNum(res.convDramWpmK, 1)}k WPM</div>
        </div>`;

      // Dynamic Vendor Allocation Table
      const mix = snap.conservation.ai_reconciliation.vendor_mix;
      const baseKey = state.simYear === "y2026" ? "y2026_m" : "y2027_m";
      const overseasVendors = mix.filter((v) => !v.vendor.includes("Huawei") && !v.vendor.includes("China"));
      const baseOverseasSum = overseasVendors.reduce((acc, v) => acc + v[baseKey], 0);
      const scaleFactor = baseOverseasSum > 0 ? res.overseasEffective / baseOverseasSum : 1;

      document.getElementById("sim-vendor-tbody").innerHTML = mix
        .map((v) => {
          const base = v[baseKey];
          const isCn = v.vendor.includes("Huawei") || v.vendor.includes("China");
          const simVal = isCn ? base : base * scaleFactor;
          const deltaPct = base > 0 ? ((simVal / base) - 1) * 100 : 0;
          return `
            <tr>
              <td><strong>${esc(v.vendor)}</strong></td>
              <td class="muted">${esc(v.process)}</td>
              <td class="num">${fmtNum(base, 2)}</td>
              <td class="num"><strong>${fmtNum(simVal, 2)}</strong></td>
              <td class="num ${isCn ? "muted" : pctClass(deltaPct)}">${isCn ? "独立闭环" : fmtPct(deltaPct)}</td>
            </tr>`;
        })
        .join("");
    };

    document.getElementById("sim-year-2026").addEventListener("click", () => loadYearParams("y2026"));
    document.getElementById("sim-year-2027").addEventListener("click", () => loadYearParams("y2027"));

    document.querySelectorAll(".sim-preset").forEach((btn) => {
      btn.addEventListener("click", () => {
        const preset = btn.dataset.preset;
        loadYearParams("y2027");
        if (preset === "bear") {
          state.simParams.tsmc_cowos_wafers_k = 2350;
          state.simParams.intel_emib_t_wafers_k = 120;
          state.simParams.abf_tglass_fulfillment_pct = 66;
          state.simParams.ate_test_capacity_mult = 1.25;
          state.simParams.avg_hbm_per_accel_gb = 310;
        } else if (preset === "bull") {
          state.simParams.tsmc_cowos_wafers_k = 2730;
          state.simParams.intel_emib_t_wafers_k = 260;
          state.simParams.abf_tglass_fulfillment_pct = 92;
          state.simParams.hbm_wafer_share_pct = 34;
          state.simParams.ate_test_capacity_mult = 2.05;
        }
        renderSliders();
        updateSimOutputs();
      });
    });

    loadYearParams("y2027");
  }

  // ==================== TAB 3: MEMORY DIVERGENCE & ALERTS ====================
  function renderMemoryAndAlerts(snap) {
    const m = snap.memory_divergence;
    document.getElementById("mem-divergence-badge").textContent = `劈叉指数 ${m.divergence_score_0_100}/100`;

    const kpis = [
      {
        tone: "crimson",
        label: "存储周期劈叉指数",
        tag: "EXTREME SPLIT",
        value: `${m.divergence_score_0_100} / 100`,
        sub: "DRAM/HBM 全面锁仓售罄 vs 3D NAND 现货跌超 20%",
      },
      {
        tone: "blue",
        label: "DRAM 2027E 营收规模",
        tag: `合约 12M ~${m.dram_revenue.contract_12m_mult}x`,
        value: `$${fmtNum(m.dram_revenue.y2026_b, 0)}B → $${fmtNum(m.dram_revenue.y2027_b, 0)}B`,
        sub: `2027 YoY ${fmtPct(m.dram_revenue.yoy_2027_pct)} · HBM 晶圆耗损系数 ${m.dram_revenue.hbm_wafer_penalty_x}x`,
      },
      {
        tone: "amber",
        label: "3D NAND 2027E 过剩警报",
        tag: `现货 ${fmtPct(m.nand_revenue.spot_recent_drop_pct, 0)}`,
        value: `供给 +${m.nand_revenue.bit_supply_2027_pct}% · 1Q27 ${fmtPct(m.nand_revenue.q1_2027_contract_est_pct, 0)}`,
        sub: `YMTC 占 2027 全球新增 NAND 晶圆 ${m.nand_revenue.ymtc_share_of_2027_wafer_adds_pct}%`,
      },
      {
        tone: "emerald",
        label: "韩国 2026年11月 芯片出口",
        tag: "海关高频印证",
        value: `$${m.korea_export_signal.nov_2026_chip_exports_b}B`,
        sub: `同比 ${fmtPct(m.korea_export_signal.nov_2026_yoy_pct)} · 创历史单月极值`,
      },
    ];

    document.getElementById("memory-kpis").innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card tone-${k.tone}">
        <div class="kpi-label"><span>${esc(k.label)}</span><span class="mono muted">${esc(k.tag)}</span></div>
        <div class="kpi-value">${esc(k.value)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>`
      )
      .join("");

    // SVG Chart 3A: DRAM vs NAND Revenue Split
    const W = 600;
    const H = 225;
    const maxR = 1250;
    const padL = 55;
    const padB = 38;
    const padT = 28;
    const chH = H - padT - padB;
    const yFn = (v) => padT + chH - (v / maxR) * chH;

    const groups = [
      { label: "DRAM (含 HBM)", v26: m.dram_revenue.y2026_b, v27: m.dram_revenue.y2027_b, yoy: m.dram_revenue.yoy_2027_pct, c26: "#2563eb", c27: "#3b82f6" },
      { label: "3D NAND Flash", v26: m.nand_revenue.y2026_b, v27: m.nand_revenue.y2027_b, yoy: m.nand_revenue.yoy_2027_pct, c26: "#b45309", c27: "#f59e0b" },
    ];

    let splitGrid = "";
    [0, 300, 600, 900, 1200].forEach((t) => {
      const y = yFn(t);
      splitGrid += `<line x1="${padL}" y1="${y}" x2="${W - 20}" y2="${y}" stroke="#243040"/>`;
      splitGrid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="#6e8198" font-size="11" font-family="monospace">$${t}B</text>`;
    });

    let splitBars = "";
    groups.forEach((g, idx) => {
      const cx = padL + 135 + idx * 265;
      const bw = 54;
      const y26 = yFn(g.v26);
      const y27 = yFn(g.v27);
      splitBars += `<rect x="${cx - bw - 6}" y="${y26}" width="${bw}" height="${padT + chH - y26}" rx="3" fill="${g.c26}" opacity="0.72"/>`;
      splitBars += `<text x="${cx - bw / 2 - 6}" y="${y26 - 6}" text-anchor="middle" fill="#9fb0c4" font-size="11" font-family="monospace">26E $${g.v26}B</text>`;
      splitBars += `<rect x="${cx + 6}" y="${y27}" width="${bw}" height="${padT + chH - y27}" rx="3" fill="${g.c27}"/>`;
      splitBars += `<text x="${cx + bw / 2 + 6}" y="${y27 - 6}" text-anchor="middle" fill="#e6edf3" font-size="11.5" font-weight="700" font-family="monospace">27E $${g.v27}B</text>`;
      splitBars += `<text x="${cx}" y="${H - 16}" text-anchor="middle" fill="#e6edf3" font-size="12" font-weight="600">${g.label} (${fmtPct(g.yoy)})</text>`;
    });

    document.getElementById("chart-memory-split").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${splitGrid}${splitBars}</svg>`;

    // SVG Chart 3B: Big3 Wafer Cannibalization Stacked Bar
    const c = m.big3_wafer_cannibalization;
    const W2 = 600;
    const H2 = 152;
    const maxW = 1950;
    const xPad = 95;
    const barW = W2 - xPad - 90;
    const rowsStack = [
      { label: "2026E Big3", hbm: c.hbm_wpm_2026_k, conv: c.conventional_dram_wpm_2026_k, total: c.big3_total_2026_k, share: "23%" },
      { label: "2027E Big3", hbm: c.hbm_wpm_2027_k, conv: c.conventional_dram_wpm_2027_k, total: c.big3_total_2027_k, share: "30%" },
    ];
    let stackSvg = `
      <g transform="translate(${xPad}, 16)" font-size="11" fill="#9fb0c4">
        <rect x="0" y="-8" width="10" height="8" rx="2" fill="#ef4444"/><text x="15" y="0">HBM 占用晶圆 (高耗损)</text>
        <rect x="175" y="-8" width="10" height="8" rx="2" fill="#3b82f6"/><text x="190" y="0">非HBM通用 DRAM 晶圆 (${fmtPct(c.conventional_dram_wpm_yoy_pct)} YoY)</text>
      </g>`;
    rowsStack.forEach((r, idx) => {
      const y = 38 + idx * 54;
      const wHbm = (r.hbm / maxW) * barW;
      const wConv = (r.conv / maxW) * barW;
      stackSvg += `<text x="${xPad - 10}" y="${y + 20}" text-anchor="end" fill="#e6edf3" font-size="12" font-weight="600">${r.label}</text>`;
      stackSvg += `<rect x="${xPad}" y="${y}" width="${wHbm}" height="30" rx="2" fill="#ef4444"/>`;
      stackSvg += `<text x="${xPad + wHbm / 2}" y="${y + 19}" text-anchor="middle" fill="#fff" font-size="11" font-family="monospace">${r.hbm}k (${r.share})</text>`;
      stackSvg += `<rect x="${xPad + wHbm + 2}" y="${y}" width="${wConv}" height="30" rx="2" fill="#3b82f6"/>`;
      stackSvg += `<text x="${xPad + wHbm + 2 + wConv / 2}" y="${y + 19}" text-anchor="middle" fill="#fff" font-size="11" font-family="monospace">通用 ${r.conv}k WPM</text>`;
      stackSvg += `<text x="${xPad + wHbm + wConv + 10}" y="${y + 19}" fill="#9fb0c4" font-size="11" font-family="monospace">${r.total}k</text>`;
    });
    document.getElementById("chart-hbm-cannibalization").innerHTML = `<svg viewBox="0 0 ${W2} ${H2}">${stackSvg}</svg>`;

    const sq = m.consumer_crowding_out;
    document.getElementById("consumer-squeeze-strip").innerHTML = `
      <div class="mini-kpi"><div class="mini-kpi-label">2026 智能手机出货冲击</div><div class="mini-kpi-val neg">${fmtPct(sq.smartphone_2026_yoy_pct)}</div></div>
      <div class="mini-kpi"><div class="mini-kpi-label">2027 智能手机预期</div><div class="mini-kpi-val neg">${fmtPct(sq.smartphone_2027_yoy_pct)}</div></div>
      <div class="mini-kpi"><div class="mini-kpi-label">2026 全球 PC 出货冲击</div><div class="mini-kpi-val neg">${fmtPct(sq.pc_2026_yoy_pct)}</div></div>`;

    // DRAM & NAND Vendor Tables
    document.getElementById("dram-vendors-tbody").innerHTML = m.dram_vendors
      .map(
        (d) => `
      <tr>
        <td><strong>${esc(d.company)}</strong></td>
        <td class="num">${fmtNum(d.rev_share_2q26_pct, 1)}%</td>
        <td class="num">${fmtNum(d.hbm_share_2q26_pct, 1)}%</td>
        <td class="num">${d.wpm_2026_k}</td>
        <td class="num">${d.wpm_2027_k}</td>
        <td class="num">${fmtNum(d.hbm_gb_2027_b, 2)}</td>
      </tr>`
      )
      .join("");

    document.getElementById("nand-vendors-tbody").innerHTML = m.nand_vendors
      .map(
        (n) => `
      <tr>
        <td><strong>${esc(n.company)}</strong></td>
        <td class="num">${fmtNum(n.rev_share_2q26_pct, 1)}%</td>
        <td class="num">${n.wpm_2026_k}</td>
        <td class="num">${n.wpm_2027_k}</td>
        <td class="muted">${esc(n.layers)}</td>
      </tr>`
      )
      .join("");

    // Alerts Feed
    const sevSel = document.getElementById("alert-severity-filter");
    const drawAlerts = () => {
      const sev = sevSel.value;
      const list = snap.alerts.filter((a) => sev === "ALL" || a.severity === sev);
      document.getElementById("alerts-feed").innerHTML = list
        .map((a) => {
          const tagCls =
            a.severity === "CRITICAL" ? "tag-crimson" : a.severity === "WARNING" ? "tag-amber" : a.severity === "WATCH" ? "tag-cyan" : "tag-emerald";
          return `
            <div class="alert-card sev-${esc(a.severity)}">
              <div class="alert-top">
                <div class="controls-inline">
                  <span class="tag ${tagCls}">${esc(a.severity)}</span>
                  <span class="tag">${esc(a.domain)}</span>
                  <span class="alert-title">${esc(a.title)}</span>
                </div>
                <span class="mono" style="font-size:12px;color:#fcd34d">${esc(a.metric_value)}</span>
              </div>
              <p class="alert-summary">${esc(a.summary)}</p>
              <div class="alert-rule">ID: ${esc(a.alert_id)} · Rule: ${esc(a.threshold_rule)}</div>
            </div>`;
        })
        .join("");
    };
    sevSel.addEventListener("change", drawAlerts);
    drawAlerts();
  }

  // ==================== TAB 4: CHINA ECOSYSTEM & 10-DIM OSINT ====================
  function renderChinaAndOps(snap) {
    const cn = snap.china_ecosystem;
    const cap = cn.capacity_rollup_12eq_k_wpm;
    const nbs = cn.nbs_physical_ic_output;
    const gg = cn.gallium_germanium_window;
    const hbm = cn.ascend_hbm_constraint;

    const kpis = [
      {
        tone: "cyan",
        label: "中国五大头部晶圆厂产能汇总",
        tag: "SMIC/华虹/晶合+长鑫/长存",
        value: `${cap.combined_tier1_2026_k}k → ${cap.combined_tier1_2027_k}k WPM`,
        sub: `12寸等效月产能 2027 YoY ${fmtPct(((cap.combined_tier1_2027_k / cap.combined_tier1_2026_k) - 1) * 100)}`,
      },
      {
        tone: "emerald",
        label: "NBS 统计局物理集成电路产出",
        tag: `1H26 日均 ${nbs.daily_avg_h1_2026_b}B 颗`,
        value: `${nbs.y2025_billion_units}B → ${nbs.y2026e_billion_units}B 颗`,
        sub: "含前道晶圆制造与境内 OSAT 成品（并入全球总账已去重）",
      },
      {
        tone: "amber",
        label: "镓/锗出口管制暂停窗口倒计时",
        tag: `${gg.start_date} ~ ${gg.end_date}`,
        value: `剩余 ${gg.days_remaining} 天`,
        sub: "中国主导 99% 原生镓 · 需跟踪 2027-01-27 是否续期",
      },
      {
        tone: "crimson",
        label: "昇腾 HBM 存量缓冲与国产良率",
        tag: `CXMT HBM3 良率 ~${hbm.cxmt_hbm3_yield_pct}%`,
        value: `余 ${hbm.est_remaining_m_stacks}M 堆栈`,
        sub: `原库存 ${hbm.pre_dec24_stockpile_m_stacks}M → 26底耗 ${hbm.est_consumed_through_2026_m_stacks}M (约撑 ${hbm.est_remaining_packages_m}M 卡)`,
      },
    ];

    document.getElementById("china-kpis").innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card tone-${k.tone}">
        <div class="kpi-label"><span>${esc(k.label)}</span><span class="mono muted">${esc(k.tag)}</span></div>
        <div class="kpi-value">${esc(k.value)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>`
      )
      .join("");

    const loc = cn.wfe_localization;
    const locBars = [
      { name: "长江存储武汉三期国产设备导入率", pct: loc.ymtc_fab3_domestic_tools_pct, color: "#10b981" },
      { name: "刻蚀 / 薄膜沉积 / 清洗核心设备国产化率", pct: loc.etch_deposition_clean_pct, color: "#06b6d4" },
      { name: "中国大陆晶圆厂 WFE 综合设备国产化率", pct: loc.overall_pct, color: "#3b82f6" },
      { name: "光刻机国产化率（成熟 DUV 验证推进中）", pct: loc.lithography_pct, color: "#f59e0b" },
      { name: "高端量测与缺陷检测设备国产化率", pct: loc.metrology_inspection_pct, color: "#ef4444" },
    ];
    document.getElementById("china-localization-bars").innerHTML = locBars
      .map(
        (b) => `
      <div class="prog-row">
        <div class="prog-head"><span>${esc(b.name)}</span><span class="mono" style="color:${b.color};font-weight:700">${b.pct}%</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${b.pct}%;background:${b.color}"></div></div>
      </div>`
      )
      .join("");

    document.getElementById("china-runway-cards").innerHTML = `
      <div class="runway-box">
        <div class="runway-title">Top 3 本土晶圆代工 (12寸等效 WPM)</div>
        <div class="runway-big" style="color:#06b6d4">${cap.top3_foundries_2026_k}k → ${cap.top3_foundries_2027_k}k</div>
        <div class="runway-desc">中芯 496k→555k (97.3%满载) · 华虹 226k→300k · 晶合 140k→190k</div>
      </div>
      <div class="runway-box">
        <div class="runway-title">长鑫 DRAM + 长存 NAND (k WPM)</div>
        <div class="runway-big">${cap.cxmt_dram_2026_k + cap.ymtc_nand_2026_k}k → ${cap.cxmt_dram_2027_k + cap.ymtc_nand_2027_k}k</div>
        <div class="runway-desc">CXMT 350k→420k (全球份额 9.5%) · YMTC 185k→235k (全球第三)</div>
      </div>`;

    // Taiwan MOPS Table
    const mopsSel = document.getElementById("mops-role-filter");
    const roles = [...new Set(snap.mops.map((r) => r.sector_role))];
    roles.forEach((role) => mopsSel.insertAdjacentHTML("beforeend", `<option value="${esc(role)}">${esc(role)}</option>`));
    const drawMops = () => {
      const rf = mopsSel.value;
      const rows = snap.mops.filter((r) => rf === "ALL" || r.sector_role === rf);
      document.getElementById("mops-tbody").innerHTML = rows
        .map(
          (r) => `
        <tr>
          <td><strong class="mono">${esc(r.ticker)}</strong> ${esc(r.company_name)}</td>
          <td><span class="tag">${esc(r.sector_role)}</span></td>
          <td class="mono muted">${esc(r.period_ym)}</td>
          <td class="num">${fmtNum(r.revenue_ntd_k / 1e5, 1)}</td>
          <td class="num ${pctClass(r.mom_pct)}">${fmtPct(r.mom_pct)}</td>
          <td class="num ${pctClass(r.yoy_pct)}">${fmtPct(r.yoy_pct)}</td>
        </tr>`
        )
        .join("");
    };
    mopsSel.addEventListener("change", drawMops);
    drawMops();

    // Logistics Table
    document.getElementById("logistics-tbody").innerHTML = snap.logistics
      .map((l) => {
        const lvlCls = l.congestion_level === "CRITICAL" ? "tag-crimson" : l.congestion_level === "HIGH" ? "tag-amber" : "tag-emerald";
        return `
          <tr>
            <td><span class="tag ${String(l.mode).includes("air") ? "tag-cyan" : "tag-blue"}">${String(l.mode).includes("air") ? "AIR" : "SEA"}</span></td>
            <td><strong>${esc(l.hub_id)}</strong> <span class="muted">${esc(l.hub_name)}</span></td>
            <td class="num">${l.active_count ?? "—"}</td>
            <td class="num">${l.freight_index_value !== null ? `${l.freight_index_value} ${esc(l.freight_index_unit || "")}` : "—"}</td>
            <td><span class="tag ${lvlCls}">${esc(l.congestion_level)}</span></td>
            <td class="muted">${esc(l.notes)}</td>
          </tr>`;
      })
      .join("");

    // Satellite Table
    document.getElementById("satellite-tbody").innerHTML = snap.satellite
      .map(
        (s) => `
      <tr>
        <td><strong>${esc(s.fab_name)}</strong> <span class="muted">(${esc(s.operator)})</span></td>
        <td>${esc(s.region)}</td>
        <td class="mono">${esc(s.node)}</td>
        <td class="num">${s.scenes_last_30d}</td>
        <td class="num">${s.cloud_cover_pct !== null ? `${fmtNum(s.cloud_cover_pct, 1)}%` : "—"}</td>
        <td><span class="tag tag-emerald">${esc(s.construction_phase)}</span></td>
      </tr>`
      )
      .join("");

    // SEC EDGAR XBRL Pivoted Table
    const secByTicker = {};
    (snap.sec_facts || []).forEach((f) => {
      if (!secByTicker[f.ticker]) {
        secByTicker[f.ticker] = {
          ticker: f.ticker,
          company_name: f.company_name,
          role: f.role,
          period_end: f.period_end,
          source_mode: f.source_mode,
          revenue_usd_m: null,
          capex_usd_m: null,
          inventory_usd_m: null,
        };
      }
      secByTicker[f.ticker][f.metric] = f.value;
      if (String(f.period_end) > String(secByTicker[f.ticker].period_end)) {
        secByTicker[f.ticker].period_end = f.period_end;
      }
    });
    const secRows = Object.values(secByTicker).sort(
      (a, b) => (b.revenue_usd_m || 0) - (a.revenue_usd_m || 0)
    );
    document.getElementById("sec-tbody").innerHTML = secRows
      .map(
        (r) => `
      <tr>
        <td><strong class="mono">${esc(r.ticker)}</strong> ${esc(r.company_name)}</td>
        <td><span class="tag">${esc(r.role)}</span></td>
        <td class="mono muted">${esc(r.period_end)}</td>
        <td class="num">${r.revenue_usd_m !== null ? fmtNum(r.revenue_usd_m, 0) : "—"}</td>
        <td class="num">${r.capex_usd_m !== null ? fmtNum(r.capex_usd_m, 0) : "—"}</td>
        <td class="num">${r.inventory_usd_m !== null ? fmtNum(r.inventory_usd_m, 0) : "—"}</td>
        <td><span class="tag ${r.source_mode === "live" ? "tag-blue" : "tag-cyan"}">${esc(r.source_mode)}</span></td>
      </tr>`
      )
      .join("");

    // Connectors Table
    document.getElementById("connectors-tbody").innerHTML = snap.connector_runs
      .map((c) => {
        const stCls = c.status === "ok" ? "tag-emerald" : c.status === "degraded" ? "tag-amber" : "tag-crimson";
        const modeCls = c.source_mode === "live" ? "tag-blue" : "tag-cyan";
        return `
          <tr>
            <td class="mono">D${c.dimension}</td>
            <td><strong class="mono">${esc(c.connector_name)}</strong></td>
            <td><span class="tag">Tier ${esc(c.compliance_tier)}</span></td>
            <td><span class="tag ${modeCls}">${esc(c.source_mode)}</span></td>
            <td><span class="tag ${stCls}">${esc(c.status)}</span></td>
            <td class="num">${c.records_ingested}</td>
            <td class="muted">${esc(c.message)}</td>
          </tr>`;
      })
      .join("");
  }

  async function boot() {
    setupTabs();
    try {
      const snap = await loadSnapshot();
      state.snapshot = snap;
      renderHeader(snap);
      renderOverview(snap);
      initAiSimulator(snap);
      renderMemoryAndAlerts(snap);
      renderChinaAndOps(snap);
    } catch (err) {
      document.querySelector(".workspace").innerHTML = `
        <div class="panel">
          <h2>无法加载情报快照</h2>
          <p class="panel-desc">${esc(err.message)}</p>
        </div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();

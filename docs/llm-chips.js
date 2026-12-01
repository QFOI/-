/* ============================================================================
 * Semi-OSINT Dedicated LLM Training & Inference Chip Tracker (Pure JS + SVG)
 * Powers docs/llm-chips.html with zero external CDN dependencies
 * ============================================================================ */

(function () {
  "use strict";

  const FAMILY_META = {
    merchant_gpu: { label: "通用 GPU (NVIDIA / AMD)", color: "#3b82f6" },
    hyperscaler_asic: { label: "云厂自研 ASIC (TPU/Trn/Maia/MTIA/OpenAI)", color: "#10b981" },
    china_domestic: { label: "中国本土算力 (昇腾/寒武纪/昆仑芯)", color: "#f59e0b" },
    specialized_non_hbm: { label: "非 HBM 推理芯片 (SRAM / GDDR7)", color: "#06b6d4" },
  };

  const ROLE_LABELS = {
    training_dominant: { text: "训练专用", cls: "tag-crimson" },
    hybrid_train_infer: { text: "训推一体", cls: "tag-blue" },
    inference_only: { text: "纯推理 ASIC", cls: "tag-emerald" },
    inference_decode: { text: "推理 / Decode", cls: "tag-cyan" },
    inference_prefill: { text: "推理 / Prefill", cls: "tag-amber" },
  };

  const state = {
    llm: null,
    splitMetric: "units",
    familyMode: "units",
    frontierYear: "2027",
    selectedSkuId: "nvda_vr200_rubin",
    roleFilter: "ALL",
    sortKey: "shipments_2027_k",
    sortDir: "desc",
  };

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(val, digits = 1) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  async function loadSnapshot() {
    if (window.location.protocol !== "file:") {
      try {
        const res = await fetch("data/snapshot.json", { cache: "no-store" });
        if (res.ok) return await res.json();
      } catch (_err) {
        // Fallback to snapshot.js
      }
    }
    if (window.__SEMI_OSINT_SNAPSHOT__) return window.__SEMI_OSINT_SNAPSHOT__;
    throw new Error("未找到 snapshot.json 或 snapshot.js，请先运行 semi-osint build-dashboard。");
  }

  function renderTopMetaAndKpis(llm) {
    const r26 = llm.rollups.y2026;
    const r27 = llm.rollups.y2027;
    const rec = llm.reconciliation_with_conservation;

    document.getElementById("llm-as-of").textContent = llm.as_of_date;
    document.getElementById("llm-sku-count").textContent = `${llm.sku_count} 款核心 SKU`;
    const recEl = document.getElementById("llm-reconcile-status");
    recEl.textContent = rec.is_reconciled ? "1:1 对齐守恒总账" : "存在偏离";
    recEl.style.color = rec.is_reconciled ? "#10b981" : "#ef4444";

    const kpis = [
      {
        tone: "blue",
        label: "全球 LLM 加速芯片总出货 (HBM + 非HBM)",
        tag: `HBM: ${r26.hbm_units_m}M → ${r27.hbm_units_m}M`,
        value: `${r26.all_units_m}M → ${r27.all_units_m}M 颗`,
        sub: `2027E 含非 HBM 推理芯片 ${r27.non_hbm_units_m}M 颗 (绕开 HBM4/CoWoS 瓶颈)`,
      },
      {
        tone: "emerald",
        label: "推理算力占比持续抬升 (按颗数 / 按 FP4)",
        tag: `27E 推理占比 ${r27.inference_unit_share_pct}%`,
        value: `${r26.inference_unit_share_pct}% → ${r27.inference_unit_share_pct}% 推理`,
        sub: `2027E 新增 FP4 推理算力 ${fmt(r27.fp4_exaflops_inference / 1000, 1)}k EF (占 ${r27.inference_fp4_share_pct}%)`,
      },
      {
        tone: "cyan",
        label: "全年新增 HBM 装机与芯片总销售额",
        tag: `27E 芯片营收 $${fmt(r27.silicon_revenue_usd_b, 0)}B`,
        value: `${r26.hbm_consumed_gb_b}B → ${r27.hbm_consumed_gb_b}B GB`,
        sub: `2026E 芯片营收 $${fmt(r26.silicon_revenue_usd_b, 0)}B · 2027E HBM 需求逼近供给极限`,
      },
      {
        tone: "amber",
        label: "全年新增 AI 芯片硅片级满载功耗",
        tag: "电力硬约束映射",
        value: `${r26.silicon_power_gw_total} GW → ${r27.silicon_power_gw_total} GW`,
        sub: `仅芯片 TDP（含整机与 PUE 1.25x 约对应 ${fmt(r27.silicon_power_gw_total * 1.65, 1)} GW 机房新增电力）`,
      },
    ];

    document.getElementById("llm-kpis").innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card tone-${k.tone}">
        <div class="kpi-label"><span>${esc(k.label)}</span><span class="mono muted">${esc(k.tag)}</span></div>
        <div class="kpi-value">${esc(k.value)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>`
      )
      .join("");
  }

  function renderTrainInferSplit(llm) {
    const m = state.splitMetric;
    const years = [
      { label: "2025 实际", d: llm.rollups.y2025 },
      { label: "2026E 估算", d: llm.rollups.y2026 },
      { label: "2027E 预测", d: llm.rollups.y2027 },
    ];

    const extract = (d) => {
      if (m === "units") return { tr: d.training_units_m, inf: d.inference_units_m, unit: "M 颗", note: "按各 SKU 实际部署的训练 vs 推理工作负载权重加权汇总（含 HBM 与非 HBM）。" };
      if (m === "fp4") return { tr: d.fp4_exaflops_training / 1000, inf: d.fp4_exaflops_inference / 1000, unit: "k EF", note: "以 NVFP4 / FP4 等效算力计（单位：千 ExaFLOPS），Rubin VR200 与 MI450 推动 2027 算力暴增。" };
      if (m === "hbm") return { tr: d.hbm_training_gb_b, inf: d.hbm_inference_gb_b, unit: "B GB", note: "按全年装机 HBM 容量汇总（十亿 GB）：2027E 达到 6.0B+ GB，与全球 HBM4 产出完全吻合。" };
      return { tr: d.silicon_power_gw_training, inf: d.silicon_power_gw_inference, unit: "GW", note: "按各芯片标称 TDP 汇总的新增硅片级功耗（吉瓦），不含主机 CPU、交换机与制冷 PUE。" };
    };

    const rows = years.map((y) => {
      const v = extract(y.d);
      const tot = v.tr + v.inf;
      return {
        label: y.label,
        tr: v.tr,
        inf: v.inf,
        tot,
        infPct: tot > 0 ? (v.inf / tot) * 100 : 0,
        unit: v.unit,
        note: v.note,
      };
    });

    const W = 600;
    const H = 200;
    const padL = 86;
    const padR = 110;
    const barMaxW = W - padL - padR;
    const maxTot = Math.max(...rows.map((r) => r.tot), 1) * 1.06;

    let svg = `
      <g transform="translate(${padL}, 16)" font-size="11" fill="#9fb0c4">
        <rect x="0" y="-8" width="10" height="8" rx="2" fill="#f59e0b"/><text x="15" y="0">训练 / RL 后训练 (Training)</text>
        <rect x="195" y="-8" width="10" height="8" rx="2" fill="#3b82f6"/><text x="210" y="0">推理 Prefill + Decode (Inference)</text>
      </g>`;

    rows.forEach((r, idx) => {
      const y = 40 + idx * 50;
      const wTr = (r.tr / maxTot) * barMaxW;
      const wInf = (r.inf / maxTot) * barMaxW;
      svg += `<text x="${padL - 10}" y="${y + 20}" text-anchor="end" fill="#e6edf3" font-size="12" font-weight="600">${r.label}</text>`;
      svg += `<rect x="${padL}" y="${y}" width="${wTr}" height="28" rx="2" fill="#f59e0b"/>`;
      if (wTr > 52) {
        svg += `<text x="${padL + wTr / 2}" y="${y + 18}" text-anchor="middle" fill="#0d1117" font-size="10.5" font-weight="700" font-family="monospace">${fmt(r.tr, 1)}</text>`;
      }
      svg += `<rect x="${padL + wTr + 2}" y="${y}" width="${wInf}" height="28" rx="2" fill="#3b82f6"/>`;
      if (wInf > 64) {
        svg += `<text x="${padL + wTr + 2 + wInf / 2}" y="${y + 18}" text-anchor="middle" fill="#ffffff" font-size="10.5" font-weight="700" font-family="monospace">${fmt(r.inf, 1)} (${Math.round(r.infPct)}%)</text>`;
      }
      svg += `<text x="${padL + wTr + wInf + 10}" y="${y + 18}" fill="#9fb0c4" font-size="11" font-family="monospace">${fmt(r.tot, 1)} ${r.unit}</text>`;
    });

    document.getElementById("chart-train-infer-split").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${svg}</svg>`;
    document.getElementById("split-footnote").textContent = rows[0].note;
  }

  function renderFamilyMix(llm) {
    const mode = state.familyMode;
    const fams = ["merchant_gpu", "hyperscaler_asic", "china_domestic", "specialized_non_hbm"];
    const r26 = llm.rollups.y2026;
    const r27 = llm.rollups.y2027;
    const src26 = mode === "units" ? r26.by_family_units_m : r26.by_family_revenue_usd_b;
    const src27 = mode === "units" ? r27.by_family_units_m : r27.by_family_revenue_usd_b;
    const unit = mode === "units" ? "M 颗" : "$B";

    const W = 600;
    const rowH = 44;
    const padL = 215;
    const padR = 95;
    const padT = 28;
    const H = padT + fams.length * rowH + 6;
    const maxV = Math.max(...fams.map((f) => Math.max(src26[f] || 0, src27[f] || 0)), 1) * 1.08;
    const bMax = W - padL - padR;

    let svg = `
      <g transform="translate(${padL}, 14)" font-size="11" fill="#9fb0c4">
        <rect x="0" y="-8" width="10" height="8" rx="2" fill="#64748b"/><text x="15" y="0">2026E (${unit})</text>
        <rect x="135" y="-8" width="10" height="8" rx="2" fill="#3b82f6"/><text x="150" y="0">2027E 预测 (${unit})</text>
      </g>`;

    fams.forEach((f, i) => {
      const meta = FAMILY_META[f];
      const v26 = src26[f] || 0;
      const v27 = src27[f] || 0;
      const y = padT + i * rowH;
      const w26 = (v26 / maxV) * bMax;
      const w27 = (v27 / maxV) * bMax;
      svg += `<text x="${padL - 8}" y="${y + 18}" text-anchor="end" fill="#e6edf3" font-size="11">${esc(meta.label)}</text>`;
      svg += `<rect x="${padL}" y="${y + 3}" width="${w26}" height="11" rx="2" fill="${meta.color}" opacity="0.45"/>`;
      svg += `<rect x="${padL}" y="${y + 16}" width="${w27}" height="12" rx="2" fill="${meta.color}"/>`;
      const txt = mode === "units" ? `${fmt(v26, 2)}→${fmt(v27, 2)}M` : `$${fmt(v26, 0)}B→$${fmt(v27, 0)}B`;
      svg += `<text x="${padL + Math.max(w26, w27) + 8}" y="${y + 22}" fill="#9fb0c4" font-size="10.5" font-family="monospace">${txt}</text>`;
    });

    document.getElementById("chart-family-mix").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${svg}</svg>`;

    const nvShare27 = ((r27.by_family_revenue_usd_b.merchant_gpu / r27.silicon_revenue_usd_b) * 100);
    document.getElementById("family-mini-strip").innerHTML = `
      <div class="mini-kpi">
        <div class="mini-kpi-label">海外 HBM 颗数中自研 ASIC 占比</div>
        <div class="mini-kpi-val pos">${r26.custom_asic_share_of_overseas_hbm_pct}% → ${r27.custom_asic_share_of_overseas_hbm_pct}%</div>
      </div>
      <div class="mini-kpi">
        <div class="mini-kpi-label">2027E 通用 GPU 营收占比</div>
        <div class="mini-kpi-val">${fmt(nvShare27, 1)}% ($${fmt(r27.by_family_revenue_usd_b.merchant_gpu, 0)}B)</div>
      </div>
      <div class="mini-kpi">
        <div class="mini-kpi-label">2027E 非 HBM 推理芯片体量</div>
        <div class="mini-kpi-val">${r27.non_hbm_units_m}M 颗 ($${fmt(r27.by_family_revenue_usd_b.specialized_non_hbm, 1)}B)</div>
      </div>`;
  }

  function renderFrontier(llm) {
    const qtyKey = state.frontierYear === "2026" ? "shipments_2026_k" : "shipments_2027_k";
    // Plot HBM & GDDR7 chips on clean 0-24 TB/s X-axis; highlight extreme SRAM outliers separately
    const plotSkus = llm.skus.filter((s) => s.bandwidth_tb_s <= 25 && s[qtyKey] > 0);
    const sramSkus = llm.skus.filter((s) => s.bandwidth_tb_s > 25);

    const W = 720;
    const H = 310;
    const padL = 56;
    const padR = 26;
    const padT = 22;
    const padB = 42;
    const cW = W - padL - padR;
    const cH = H - padT - padB;
    const maxX = 24.0;
    const maxY = 54.0;

    const xFn = (bw) => padL + (bw / maxX) * cW;
    const yFn = (fp4) => padT + cH - (fp4 / maxY) * cH;

    let grid = "";
    [0, 5, 10, 15, 20].forEach((tx) => {
      const x = xFn(tx);
      grid += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${padT + cH}" stroke="#243040" stroke-dasharray="3,3"/>`;
      grid += `<text x="${x}" y="${H - 22}" text-anchor="middle" fill="#6e8198" font-size="10.5" font-family="monospace">${tx} TB/s</text>`;
    });
    [0, 10, 20, 30, 40, 50].forEach((ty) => {
      const y = yFn(ty);
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#243040"/>`;
      grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="#6e8198" font-size="10.5" font-family="monospace">${ty} PF</text>`;
    });
    grid += `<text x="${padL + cW / 2}" y="${H - 5}" text-anchor="middle" fill="#9fb0c4" font-size="11">单卡显存带宽 TB/s（决定 LLM Decode 生成速度）</text>`;

    let bubbles = "";
    plotSkus.forEach((s) => {
      const x = xFn(s.bandwidth_tb_s);
      const y = yFn(s.fp4_pflops);
      const r = Math.max(6, Math.min(26, Math.sqrt(s[qtyKey]) * 0.34));
      const col = FAMILY_META[s.family]?.color || "#3b82f6";
      const selected = s.sku_id === state.selectedSkuId;
      bubbles += `<g class="sku-dot" data-sku="${esc(s.sku_id)}" style="cursor:pointer">
        <circle cx="${x}" cy="${y}" r="${r}" fill="${col}" fill-opacity="${selected ? "0.92" : "0.55"}" stroke="${selected ? "#ffffff" : col}" stroke-width="${selected ? "2" : "1.2"}"/>
        <text x="${x}" y="${y - r - 4}" text-anchor="middle" fill="${selected ? "#ffffff" : "#9fb0c4"}" font-size="10" font-weight="${selected ? "700" : "500"}">${esc(s.model.split(" ")[0])} ${esc(s.model.split(" ")[1] || "")}</text>
      </g>`;
    });

    const chartEl = document.getElementById("chart-frontier");
    chartEl.innerHTML = `<svg viewBox="0 0 ${W} ${H}">${grid}${bubbles}</svg>`;

    chartEl.querySelectorAll(".sku-dot").forEach((g) => {
      g.addEventListener("click", () => {
        state.selectedSkuId = g.dataset.sku;
        renderFrontier(llm);
      });
    });

    document.getElementById("non-hbm-callouts").innerHTML = sramSkus
      .map(
        (s) => `
      <div class="mini-kpi" style="cursor:pointer;border-color:${s.sku_id === state.selectedSkuId ? "#3b82f6" : "#243040"}" data-sram-sku="${esc(s.sku_id)}">
        <div class="mini-kpi-label">片上 SRAM 超高速特例（绕开 HBM）</div>
        <div class="mini-kpi-val" style="color:#06b6d4">${esc(s.vendor)} · ${fmt(s.bandwidth_tb_s, 0)} TB/s</div>
        <div class="slider-hint">${esc(s.memory_type)} · 27E ${fmt(s.shipments_2027_k, 1)}k</div>
      </div>`
      )
      .join("") + `
      <div class="mini-kpi">
        <div class="mini-kpi-label">架构分野规律</div>
        <div class="mini-kpi-val" style="color:#f59e0b">右上 = 旗帜双优</div>
        <div class="slider-hint">VR200 (22 TB/s · 50 PF) &amp; MI450 (19.6 TB/s · 40 PF) 领跑 2027</div>
      </div>`;

    document.querySelectorAll("[data-sram-sku]").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedSkuId = el.dataset.sramSku;
        renderFrontier(llm);
      });
    });

    renderInspector(llm);
  }

  function renderInspector(llm) {
    const s = llm.skus.find((x) => x.sku_id === state.selectedSkuId) || llm.skus[0];
    const role = ROLE_LABELS[s.workload_role] || { text: s.workload_role, cls: "" };
    document.getElementById("sku-inspector").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <strong style="font-size:14px;">${esc(s.vendor)} ${esc(s.model)}</strong>
        <span class="tag ${role.cls}">${esc(role.text)}</span>
      </div>
      <div class="slider-hint">${esc(s.rack_system)}</div>
      <div>
        <div class="inspector-kv"><span class="muted">制程 / 封装</span><span class="mono">${esc(s.foundry_node)} · ${esc(s.packaging)}</span></div>
        <div class="inspector-kv"><span class="muted">显存与带宽</span><span class="mono">${s.memory_gb}GB ${esc(s.memory_type)} · ${fmt(s.bandwidth_tb_s, 1)} TB/s</span></div>
        <div class="inspector-kv"><span class="muted">FP4 / FP8 算力</span><span class="mono">${fmt(s.fp4_pflops, 1)} / ${fmt(s.fp8_pflops, 1)} PFLOPS</span></div>
        <div class="inspector-kv"><span class="muted">训练 / 推理占比</span><span class="mono">${s.training_share_pct}% / ${s.inference_share_pct}%</span></div>
        <div class="inspector-kv"><span class="muted">TDP / 能效</span><span class="mono">${s.tdp_w}W · ${s.fp4_per_kw} PF/kW</span></div>
        <div class="inspector-kv"><span class="muted">估算 ASP / 带宽成本</span><span class="mono">$${s.est_asp_usd_k}k · $${fmt(s.usd_per_tb_s, 0)}/(TB/s)</span></div>
        <div class="inspector-kv"><span class="muted">26E → 27E 出货</span><span class="mono pos">${fmt(s.shipments_2026_k, 0)}k → ${fmt(s.shipments_2027_k, 0)}k</span></div>
        <div class="inspector-kv"><span class="muted">27E 芯片销售额</span><span class="mono">$${fmt(s.rev_2027_usd_b, 2)}B</span></div>
      </div>
      <div class="slider-hint"><strong>核心客户：</strong>${esc(s.key_customers)}</div>
      <div class="slider-hint"><strong>瓶颈追踪：</strong>${esc(s.bottleneck_note)}</div>`;
  }

  function initClusterCalculator(llm) {
    const modelSel = document.getElementById("calc-model");
    const tokEl = document.getElementById("calc-tok");
    const ctxEl = document.getElementById("calc-ctx");
    const utilEl = document.getElementById("calc-util");

    llm.workload_benchmarks.forEach((b) => {
      modelSel.insertAdjacentHTML("beforeend", `<option value="${esc(b.id)}">${esc(b.name)}</option>`);
    });
    modelSel.value = "moe_671b";

    const candidateIds = [
      "nvda_vr200_rubin",
      "nvda_b300_gb300",
      "amd_mi450_helios",
      "google_tpu_v8i",
      "msft_maia_200",
      "aws_trainium3",
      "huawei_ascend_950_960",
      "groq_lpu_3",
    ];

    const recalc = () => {
      const bm = llm.workload_benchmarks.find((x) => x.id === modelSel.value) || llm.workload_benchmarks[0];
      const dailyTokB = Number(tokEl.value);
      const ctxK = Number(ctxEl.value);
      const util = Number(utilEl.value) / 100;

      document.getElementById("calc-tok-val").textContent = `${dailyTokB}B tok/day`;
      document.getElementById("calc-ctx-val").textContent = `${ctxK}k tokens`;
      document.getElementById("calc-util-val").textContent = `${Math.round(util * 100)}%`;
      document.getElementById("calc-model-hint").textContent =
        `总参数 ${bm.total_params_b}B (激活 ${bm.active_params_b}B) · 权重 ~${fmt(bm.total_params_b * bm.bytes_per_param, 0)}GB · 每万字 KV-Cache ~${fmt((bm.kv_cache_mb_per_1k_tok * 10) / 1024, 2)}GB`;

      const tokPerSec = (dailyTokB * 1e9) / 86400;
      // Bytes read per generated token (active weights + amortized KV cache read per step)
      const activeWeightGB = bm.active_params_b * bm.bytes_per_param;
      const kvPerStreamGB = (bm.kv_cache_mb_per_1k_tok * ctxK) / 1024;
      const bytesPerTokGB = activeWeightGB / 32 + kvPerStreamGB * 0.15; // batch=32 amortized weights + KV read
      const totalReqBwTBps = (tokPerSec * bytesPerTokGB) / 1000;
      const totalReqFlopsPF = (tokPerSec * bm.flops_per_token_g) / 1e6;
      const minMemForWeightsGB = bm.total_params_b * bm.bytes_per_param * 1.45; // weights + KV headroom

      const rows = candidateIds
        .map((id) => llm.skus.find((x) => x.sku_id === id))
        .filter(Boolean)
        .map((s) => {
          const effBw = s.bandwidth_tb_s * util;
          const effFlops = s.fp4_pflops * util * 0.65;
          const byBw = Math.ceil(totalReqBwTBps / Math.max(effBw, 0.05));
          const byCompute = Math.ceil(totalReqFlopsPF / Math.max(effFlops, 0.05));
          const minReplicaChips = Math.ceil(minMemForWeightsGB / Math.max(s.memory_gb, 0.5));
          const chipsNeeded = Math.max(byBw, byCompute, minReplicaChips);
          const totalMemTB = (chipsNeeded * s.memory_gb) / 1000;
          const totalPwrMW = (chipsNeeded * s.tdp_w) / 1e6;
          const capexM = (chipsNeeded * s.est_asp_usd_k) / 1000;
          const driver =
            chipsNeeded === minReplicaChips
              ? "单副本显存容量受限 (SRAM/显存切片)"
              : byBw >= byCompute
              ? "Decode 显存带宽主导"
              : "Prefill / 矩阵算力主导";
          return { s, chipsNeeded, totalMemTB, totalPwrMW, capexM, driver };
        })
        .sort((a, b) => a.capexM - b.capexM);

      document.getElementById("calc-tbody").innerHTML = rows
        .map(
          (r) => `
        <tr>
          <td><strong>${esc(r.s.vendor)} ${esc(r.s.model)}</strong></td>
          <td class="mono muted">${r.s.memory_gb}GB ${esc(r.s.memory_type)} (${fmt(r.s.bandwidth_tb_s, 1)} TB/s)</td>
          <td class="num"><strong>${fmt(r.chipsNeeded, 0)}</strong></td>
          <td class="num">${fmt(r.totalMemTB, 1)}</td>
          <td class="num">${fmt(r.totalPwrMW, 2)}</td>
          <td class="num pos">$${fmt(r.capexM, 1)}M</td>
          <td class="muted">${esc(r.driver)}</td>
        </tr>`
        )
        .join("");
    };

    modelSel.addEventListener("change", recalc);
    tokEl.addEventListener("input", recalc);
    ctxEl.addEventListener("input", recalc);
    utilEl.addEventListener("input", recalc);
    recalc();
  }

  function initSkuTable(llm) {
    const searchEl = document.getElementById("llm-search");

    const getFiltered = () => {
      const q = searchEl.value.trim().toLowerCase();
      const rf = state.roleFilter;
      return llm.skus
        .filter((s) => {
          if (rf === "training" && !["training_dominant", "hybrid_train_infer"].includes(s.workload_role)) return false;
          if (rf === "inference_pure" && s.inference_share_pct < 70) return false;
          if (["hyperscaler_asic", "china_domestic", "specialized_non_hbm"].includes(rf) && s.family !== rf) return false;
          if (q && !`${s.vendor} ${s.model} ${s.foundry_node} ${s.packaging} ${s.memory_type} ${s.key_customers} ${s.bottleneck_note}`.toLowerCase().includes(q)) return false;
          return true;
        })
        .sort((a, b) => {
          const av = a[state.sortKey];
          const bv = b[state.sortKey];
          return state.sortDir === "asc" ? av - bv : bv - av;
        });
    };

    const draw = () => {
      const rows = getFiltered();
      document.getElementById("llm-sku-tbody").innerHTML = rows
        .map((s) => {
          const role = ROLE_LABELS[s.workload_role] || { text: s.workload_role, cls: "" };
          return `
            <tr>
              <td><strong>${esc(s.vendor)}</strong> ${esc(s.model)}</td>
              <td><span class="tag ${role.cls}">${esc(role.text)} ${s.training_share_pct}/${s.inference_share_pct}</span></td>
              <td class="mono muted">${esc(s.foundry_node)} · ${esc(s.packaging)}</td>
              <td class="num">${s.memory_gb}GB <span class="muted">${esc(s.memory_type)}</span></td>
              <td class="num">${fmt(s.bandwidth_tb_s, 1)}</td>
              <td class="num">${fmt(s.fp4_pflops, 1)}</td>
              <td class="num">${s.tdp_w}</td>
              <td class="num">${fmt(s.shipments_2026_k, 1)}</td>
              <td class="num"><strong>${fmt(s.shipments_2027_k, 1)}</strong></td>
              <td class="num pos">$${fmt(s.rev_2027_usd_b, 1)}B</td>
              <td class="muted">${esc(s.bottleneck_note)}</td>
            </tr>`;
        })
        .join("");
    };

    document.querySelectorAll("#llm-role-pills .pill-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.roleFilter = btn.dataset.filter;
        document.querySelectorAll("#llm-role-pills .pill-btn").forEach((b) => b.classList.toggle("active", b === btn));
        draw();
      });
    });

    document.querySelectorAll("#llm-sku-table th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.sort;
        if (state.sortKey === k) {
          state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
        } else {
          state.sortKey = k;
          state.sortDir = "desc";
        }
        draw();
      });
    });

    searchEl.addEventListener("input", draw);

    document.getElementById("llm-export-csv").addEventListener("click", () => {
      const header = ["SKU_ID", "Vendor", "Model", "Family", "Role", "Train_Pct", "Infer_Pct", "Node", "Memory_Type", "Memory_GB", "BW_TB_s", "FP4_PFLOPS", "TDP_W", "Ship_2026_k", "Ship_2027_k", "Rev_2027_USD_B"];
      const lines = [header.join(",")];
      getFiltered().forEach((s) => {
        lines.push([s.sku_id, `"${s.vendor}"`, `"${s.model}"`, s.family, s.workload_role, s.training_share_pct, s.inference_share_pct, `"${s.foundry_node}"`, `"${s.memory_type}"`, s.memory_gb, s.bandwidth_tb_s, s.fp4_pflops, s.tdp_w, s.shipments_2026_k, s.shipments_2027_k, s.rev_2027_usd_b].join(","));
      });
      const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `semi_osint_llm_chips_${llm.as_of_date}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });

    draw();
  }

  async function boot() {
    try {
      const snap = await loadSnapshot();
      const llm = snap.llm_compute;
      if (!llm) throw new Error("快照缺少 llm_compute 字段，请重新运行 semi-osint build-dashboard。");
      state.llm = llm;

      renderTopMetaAndKpis(llm);
      renderTrainInferSplit(llm);
      renderFamilyMix(llm);
      renderFrontier(llm);
      initClusterCalculator(llm);
      initSkuTable(llm);

      document.querySelectorAll(".split-metric-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.splitMetric = btn.dataset.metric;
          document.querySelectorAll(".split-metric-btn").forEach((b) => b.classList.toggle("active", b === btn));
          renderTrainInferSplit(llm);
        });
      });

      document.querySelectorAll(".fam-mode-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.familyMode = btn.dataset.mode;
          document.querySelectorAll(".fam-mode-btn").forEach((b) => b.classList.toggle("active", b === btn));
          renderFamilyMix(llm);
        });
      });

      document.querySelectorAll(".frontier-yr-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.frontierYear = btn.dataset.yr;
          document.querySelectorAll(".frontier-yr-btn").forEach((b) => b.classList.toggle("active", b === btn));
          renderFrontier(llm);
        });
      });
    } catch (err) {
      document.querySelector(".workspace").innerHTML = `
        <div class="panel"><h2>无法加载 LLM 芯片追踪数据</h2><p class="panel-desc">${esc(err.message)}</p></div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();

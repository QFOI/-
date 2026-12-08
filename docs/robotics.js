/* Semi-OSINT Embodied Robotics Hardware Chain — pure JS / inline SVG renderer. */
(() => {
  "use strict";

  const state = {
    data: null,
    selectedNode: "c_dy_tb",
    graphProduct: "ALL",
    bomProduct: "p_yam",
    signalStatus: "ALL",
    shipments2027: 100000,
  };

  const COLORS = { red: "#ef4444", amber: "#f59e0b", green: "#10b981", pending: "#64748b" };
  const LEVEL_TEXT = { red: "红色", amber: "琥珀", green: "绿色", pending: "待接入" };

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(val, digits = 1) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  function money(val, digits = 0) {
    if (val === null || val === undefined) return "—";
    return `$${fmt(val, digits)}`;
  }

  function truncate(str, len = 16) {
    const s = String(str ?? "");
    return s.length > len ? `${s.slice(0, len - 1)}…` : s;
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

  function nodeMap() {
    return Object.fromEntries(state.data.nodes.map((n) => [n.id, n]));
  }

  function productMap() {
    return Object.fromEntries(state.data.products.map((p) => [p.id, p]));
  }

  function levelTag(level) {
    const cls = level === "red" ? "tag-crimson" : level === "amber" ? "tag-amber" : level === "green" ? "tag-emerald" : "tag";
    return `<span class="tag ${cls}">${LEVEL_TEXT[level] || level}</span>`;
  }

  function confTag(conf) {
    const cls = conf === "A" ? "tag-emerald" : conf === "B" ? "tag-blue" : "tag-amber";
    return `<span class="tag ${cls}">${esc(conf || "—")}</span>`;
  }

  function productLabel(p) {
    if (p.id === "p_yam") return "YAM";
    if (p.id === "p_fr3") return "FR3";
    if (p.id === "p_unitree_g1") return "G1";
    if (p.id === "p_optimus") return "Optimus";
    return p.name;
  }

  function renderMetaAndKpis(data) {
    document.getElementById("robotics-as-of").textContent = data.as_of_date;
    document.getElementById("robotics-node-count").textContent = `${data.counts.node_count} 节点`;
    document.getElementById("robotics-red-count").textContent = `${data.counts.red_count} 个`;
    document.getElementById("robotics-red-count").style.color = data.counts.red_count ? "#ef4444" : "#10b981";
    document.getElementById("robotics-cliff-days").textContent = `${data.headline.nearest_cliff.days_left} 天`;

    const top = data.headline.top_chokepoint;
    const topNode = nodeMap()[top.id];
    const cliff = data.headline.nearest_cliff;
    const shipments = data.demand_pull.shipments;
    const harmonic = data.demand_pull.rows.find((r) => r.node_id === "k_harmonic");
    const kpis = [
      {
        tone: "blue",
        label: "链条覆盖度",
        tag: `${data.counts.chokepoint_count} 个卡点`,
        value: `${data.counts.node_count} 节点 / ${data.counts.product_count} 整机`,
        sub: `T0–T3 分层 ${Object.values(data.counts.nodes_by_tier).join(" / ")} · ${data.counts.edge_count} 条依赖边`,
      },
      {
        tone: "crimson",
        label: "最高风险卡点",
        tag: `风险分 ${top.risk_score}/100`,
        value: top.name,
        sub: topNode?.policy_note || "—",
      },
      {
        tone: "amber",
        label: "最近政策悬崖",
        tag: cliff.deadline,
        value: `${cliff.days_left} 天后到期`,
        sub: cliff.name,
      },
      {
        tone: "emerald",
        label: "人形机器人出货与谐波需求",
        tag: "2026E → 2027E",
        value: `${fmt(shipments.y2026.value / 10000, 1)}万 → ${fmt(shipments.y2027.value / 10000, 1)}万台`,
        sub: `2027E 谐波减速器需求 ${fmt(harmonic?.demand.y2027 / 10000, 1)} 万台（60% 渗透）`,
      },
    ];
    document.getElementById("robotics-kpis").innerHTML = kpis.map((k) => `
      <div class="kpi-card tone-${k.tone}">
        <div class="kpi-label"><span>${esc(k.label)}</span><span class="mono muted">${esc(k.tag)}</span></div>
        <div class="kpi-value">${esc(k.value)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>`).join("");
  }

  function graphCoordinates(data) {
    const W = 1030;
    const H = 720;
    const colX = [15, 205, 395, 585, 820];
    const coords = {};
    for (let tier = 0; tier <= 3; tier += 1) {
      const nodes = data.nodes.filter((n) => n.tier === tier);
      const step = Math.min(43, (H - 70) / Math.max(nodes.length - 1, 1));
      const start = (H - (nodes.length - 1) * step) / 2;
      nodes.forEach((n, i) => {
        coords[n.id] = { x: colX[tier], y: start + i * step, w: 160, h: 28 };
      });
    }
    const products = data.products;
    const stepP = Math.min(125, (H - 110) / Math.max(products.length - 1, 1));
    const startP = (H - (products.length - 1) * stepP) / 2;
    products.forEach((p, i) => {
      coords[p.id] = { x: colX[4], y: startP + i * stepP, w: 190, h: 46 };
    });
    return { coords, W, H, colX };
  }

  function selectedDependencySet(data) {
    if (state.graphProduct === "ALL") return null;
    const p = productMap()[state.graphProduct];
    const ids = new Set([p.id]);
    p.bom.forEach((line) => line.dependency_ids.forEach((id) => ids.add(id)));
    return ids;
  }

  function renderGraph(data) {
    const { coords, W, H, colX } = graphCoordinates(data);
    const active = selectedDependencySet(data);
    const inActive = (id) => !active || active.has(id);

    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="机器人硬件供应链图谱">`;
    const tierLabels = ["T0 大宗商品", "T1 材料 / 母机", "T2 核心零部件", "T3 模组", "T4 整机终端"];
    tierLabels.forEach((label, i) => {
      svg += `<text x="${colX[i]}" y="18" fill="#9fb0c4" font-size="12" font-weight="700">${label}</text>`;
      svg += `<line x1="${colX[i] + 100}" y1="28" x2="${colX[i] + 100}" y2="${H - 12}" stroke="#243040" stroke-dasharray="3,5"/>`;
    });

    data.edges.forEach((e) => {
      const a = coords[e.from];
      const b = coords[e.to];
      if (!a || !b) return;
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      const mid = (x1 + x2) / 2;
      const highlighted = !active || (active.has(e.from) && active.has(e.to));
      svg += `<path d="M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}" fill="none" stroke="${highlighted ? "#52657d" : "#263242"}" stroke-width="${highlighted ? 1.25 : 0.7}" opacity="${highlighted ? 0.55 : 0.12}"/>`;
    });

    data.nodes.forEach((n) => {
      const c = coords[n.id];
      const selected = n.id === state.selectedNode;
      const dim = !inActive(n.id);
      const color = COLORS[n.risk_level] || COLORS.green;
      svg += `<g class="chain-node" data-node="${esc(n.id)}" style="cursor:pointer" opacity="${dim ? 0.22 : 1}">
        <title>${esc(n.id)} · ${esc(n.name)} · 风险 ${n.risk_score}</title>
        <rect x="${c.x}" y="${c.y}" width="${c.w}" height="${c.h}" rx="4" fill="#19222e" stroke="${selected ? "#ffffff" : color}" stroke-width="${selected ? 2.2 : 1.4}"/>
        <circle cx="${c.x + 11}" cy="${c.y + 14}" r="4.5" fill="${color}"/>
        <text x="${c.x + 22}" y="${c.y + 18}" fill="#e6edf3" font-size="11">${esc(truncate(n.name, 13))}</text>
      </g>`;
    });

    data.products.forEach((p) => {
      const c = coords[p.id];
      const dim = !inActive(p.id);
      svg += `<g class="chain-product" data-product-node="${esc(p.id)}" opacity="${dim ? 0.25 : 1}">
        <title>${esc(p.id)} · ${esc(p.name)}</title>
        <rect x="${c.x}" y="${c.y}" width="${c.w}" height="${c.h}" rx="6" fill="#1e2937" stroke="#3b82f6" stroke-width="1.5"/>
        <text x="${c.x + 12}" y="${c.y + 20}" fill="#e6edf3" font-size="12" font-weight="700">${esc(productLabel(p))}</text>
        <text x="${c.x + 12}" y="${c.y + 36}" fill="#9fb0c4" font-size="10.5">BOM ${money(p.bom_total_usd, 0)} · ${p.chokepoints.length} 个暴露卡点</text>
      </g>`;
    });
    svg += "</svg>";
    document.getElementById("chart-chain-graph").innerHTML = svg;
    document.querySelectorAll(".chain-node").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedNode = el.dataset.node;
        renderGraph(data);
      });
    });
    renderInspector(data);
  }

  function renderGraphProductButtons(data) {
    const wrap = document.getElementById("graph-product-pills");
    const items = [{ id: "ALL", label: "全部" }].concat(data.products.map((p) => ({ id: p.id, label: productLabel(p) })));
    wrap.innerHTML = items.map((x) => `<button class="seg-btn ${state.graphProduct === x.id ? "active" : ""}" data-graph-product="${esc(x.id)}" type="button">${esc(x.label)}</button>`).join("");
    wrap.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.graphProduct = btn.dataset.graphProduct;
        renderGraphProductButtons(data);
        renderGraph(data);
      });
    });
  }

  function riskBar(label, value, color) {
    return `<div style="margin:7px 0;">
      <div style="display:flex;justify-content:space-between;font-size:11px;color:#9fb0c4;"><span>${esc(label)}</span><span class="mono">${fmt(value, 1)}</span></div>
      <div style="height:6px;background:#243040;border-radius:3px;overflow:hidden;"><div style="width:${Math.min(value, 100)}%;height:100%;background:${color};"></div></div>
    </div>`;
  }

  function renderInspector(data) {
    const nodes = nodeMap();
    const n = nodes[state.selectedNode] || data.nodes[0];
    state.selectedNode = n.id;
    const price = n.price ? `${fmt(n.price.value, 2)} ${esc(n.price.unit)} (${esc(n.price.as_of)})` : "—";
    const related = data.signals.filter((s) => s.node_id === n.id);
    const products = n.products_exposed.map((pid) => productMap()[pid]).filter(Boolean);
    const factorLabels = {
      concentration: "供应商集中度", country: "国家集中度", substitutability: "不可替代性",
      lead_time: "交期压力", policy: "政策烈度", tightness: "供需紧张度",
    };
    document.getElementById("node-inspector").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">
        <strong style="font-size:14px;">${esc(n.name)}</strong>${levelTag(n.risk_level)}
      </div>
      <div class="slider-hint">${esc(n.name_en || "")} · T${n.tier} ${esc(n.category || "")} · 风险分 <span class="mono" style="color:${COLORS[n.risk_level]}">${n.risk_score}</span></div>
      <div class="inspector-kv"><span class="muted">主要持有者</span><span>${esc(n.holders || "—")}</span></div>
      <div class="inspector-kv"><span class="muted">CR3 / 最大国 / 中国</span><span class="mono">${n.top3_share_pct}% / ${n.max_country_share_pct}% / ${n.china_share_pct ?? "—"}%</span></div>
      <div class="inspector-kv"><span class="muted">替代性(1易-5难) / 交期</span><span class="mono">${n.substitutability} / ${n.lead_time_weeks} 周</span></div>
      <div class="inspector-kv"><span class="muted">政策烈度 / 供需</span><span class="mono">${n.policy_severity}/3 · ${n.supply_tightness}/100</span></div>
      <div class="inspector-kv"><span class="muted">价格</span><span class="mono">${price}</span></div>
      <div class="slider-hint"><strong>政策说明：</strong>${esc(n.policy_note || "—")}</div>
      <div>${Object.entries(n.risk_factors).map(([k, v]) => riskBar(factorLabels[k] || k, v, COLORS[n.risk_level])).join("")}</div>
      <div class="slider-hint"><strong>节点备注：</strong>${esc(n.note || "—")}</div>
      <div class="inspector-kv"><span class="muted">置信度</span><span>${confTag(n.confidence)}</span></div>
      <div class="slider-hint"><strong>暴露整机：</strong>${products.length ? products.map((p) => esc(productLabel(p))).join(" / ") : "无直接 BOM 暴露"}</div>
      <div class="slider-hint"><strong>相关信号：</strong>${related.length ? related.map((s) => `${LEVEL_TEXT[s.status] || s.status} · ${esc(s.name)}`).join("<br>") : "暂无"}</div>`;
  }

  function renderBomTabs(data) {
    const wrap = document.getElementById("bom-product-tabs");
    wrap.innerHTML = data.products.map((p) => `<button class="seg-btn ${state.bomProduct === p.id ? "active" : ""}" data-bom-product="${esc(p.id)}" type="button">${esc(productLabel(p))}</button>`).join("");
    wrap.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.bomProduct = btn.dataset.bomProduct;
        renderBomTabs(data);
        renderBom(data);
      });
    });
  }

  function renderBom(data) {
    const p = productMap()[state.bomProduct] || data.products[0];
    const nodes = nodeMap();
    const priceHtml = p.price_usd ? money(p.price_usd, 0) : `<span class="tag tag-amber">无公开售价</span>`;
    document.getElementById("product-spec-card").innerHTML = `
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;"><strong>${esc(p.vendor)} ${esc(p.name)}</strong><span>${priceHtml} ${confTag(p.price_confidence)}</span></div>
      <div class="slider-hint">${esc(p.segment || "")} · ${esc(p.final_assembly || "")}</div>
      ${Object.entries(p.specs || {}).map(([k, v]) => `<div class="inspector-kv"><span class="muted">${esc(k)}</span><span>${esc(v)}</span></div>`).join("")}
      <div class="inspector-kv"><span class="muted">BOM 成本 / 隐含毛利</span><span class="mono">${money(p.bom_total_usd, 0)} / ${p.implied_gross_margin_pct === null ? "—" : `${p.implied_gross_margin_pct}%`}</span></div>
      <div class="slider-hint"><strong>价格说明：</strong>${esc(p.price_note || "—")}</div>
      <div class="slider-hint"><strong>BOM 说明：</strong>${esc(p.bom_note || "—")}</div>`;

    const colors = ["#3b82f6", "#06b6d4", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#64748b", "#84cc16", "#ec4899", "#14b8a6", "#f97316", "#a3a3a3"];
    let x = 0;
    let bar = `<svg viewBox="0 0 760 58"><text x="0" y="12" fill="#9fb0c4" font-size="11">BOM 成本份额堆叠（总计 ${money(p.bom_total_usd, 0)}）</text>`;
    p.bom.forEach((line, i) => {
      const w = Math.max(1.5, (line.share_pct / 100) * 740);
      bar += `<rect x="${x}" y="22" width="${w}" height="20" fill="${colors[i % colors.length]}"><title>${esc(line.line)} · ${line.share_pct}%</title></rect>`;
      x += w;
    });
    bar += `<text x="0" y="54" fill="#6e8198" font-size="10">悬停色块查看项目；详细份额见下表</text></svg>`;
    document.getElementById("bom-stacked-bar").innerHTML = bar;

    document.getElementById("bom-tbody").innerHTML = p.bom.map((line) => {
      const risky = line.dependency_ids.map((id) => nodes[id]).filter((n) => n && n.is_chokepoint && ["red", "amber"].includes(n.risk_level));
      return `<tr>
        <td><strong>${esc(line.line)}</strong>${line.note ? `<div class="slider-hint">${esc(line.note)}</div>` : ""}</td>
        <td class="num">${fmt(line.qty, 0)}</td>
        <td class="num">${money(line.unit_cost_usd, 2)}</td>
        <td class="num"><strong>${money(line.line_cost_usd, 2)}</strong></td>
        <td class="num">${fmt(line.share_pct, 2)}%</td>
        <td>${esc(line.supplier || "—")}</td>
        <td>${esc(line.origin || "—")}</td>
        <td>${confTag(line.confidence)}</td>
        <td>${risky.length ? risky.slice(0, 3).map((n) => `<span class="tag ${n.risk_level === "red" ? "tag-crimson" : "tag-amber"}" title="${esc(n.name)}">${esc(truncate(n.name, 8))}</span>`).join(" ") : '<span class="tag tag-emerald">低</span>'}</td>
      </tr>`;
    }).join("");

    document.getElementById("product-chokepoints").innerHTML = p.chokepoints.slice(0, 8).map((c) => `
      <div style="padding:10px 0;border-bottom:1px solid #243040;">
        <div style="display:flex;justify-content:space-between;gap:8px;"><strong>${esc(c.name)}</strong>${levelTag(c.risk_level)}</div>
        <div class="slider-hint">T${c.tier} · 风险分 ${c.risk_score} · 暴露 BOM ${fmt(c.exposed_bom_share_pct, 2)}%</div>
        <div style="height:7px;background:#243040;border-radius:3px;margin-top:7px;overflow:hidden;"><div style="width:${Math.min(c.exposed_bom_share_pct, 100)}%;height:100%;background:${COLORS[c.risk_level]};"></div></div>
      </div>`).join("") || '<p class="panel-desc">无显著卡点暴露。</p>';
  }

  function renderMatrix(data) {
    const products = data.exposure_matrix.product_ids.map((pid) => productMap()[pid]);
    const nodes = nodeMap();
    const rows = data.exposure_matrix.node_ids.map((nid) => {
      const n = nodes[nid];
      const cells = data.exposure_matrix.product_ids.map((pid) => {
        const v = data.exposure_matrix.values[nid][pid] || 0;
        const alpha = Math.min(0.86, v / 70);
        const bg = v > 0 ? `background:rgba(239,68,68,${alpha.toFixed(2)});` : "";
        return `<td class="num" style="${bg}color:${v > 18 ? "#fff" : "#e6edf3"}">${fmt(v, 1)}%</td>`;
      }).join("");
      return `<tr><td><strong>${esc(n.name)}</strong><div class="slider-hint">T${n.tier} · ${esc(n.category || "")}</div></td><td class="num"><strong style="color:${COLORS[n.risk_level]}">${n.risk_score}</strong></td><td>${levelTag(n.risk_level)}</td>${cells}</tr>`;
    }).join("");
    document.getElementById("exposure-matrix-wrap").innerHTML = `<table class="data-table"><thead><tr><th>卡点节点</th><th class="num">风险分</th><th>等级</th>${products.map((p) => `<th class="num">${esc(productLabel(p))}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
  }

  function materialCost(p, multipliers) {
    const b = p.material_baseline;
    return b.cost_ndpr_usd * multipliers.ndpr + b.cost_dy_usd * multipliers.dy
      + b.cost_copper_usd * multipliers.cu + b.cost_aluminum_usd * multipliers.al;
  }

  function affectedShare(p) {
    const dyOn = document.getElementById("shock-dy").checked;
    const computeOn = document.getElementById("shock-compute").checked;
    const grinderOn = document.getElementById("shock-grinder").checked;
    const wanted = [];
    const notes = [];
    if (dyOn) {
      if (p.magnet_price_basis === "export") wanted.push("c_dy_tb");
      else notes.push("国内采购不受出口许可约束");
    }
    if (computeOn) wanted.push("k_compute");
    if (grinderOn) wanted.push("m_thread_grinder");
    const hitLines = p.bom.filter((line) => wanted.some((id) => line.dependency_ids.includes(id)));
    const share = hitLines.reduce((sum, line) => sum + (line.line_cost_usd / p.bom_total_usd) * 100, 0);
    return { share, hitCount: hitLines.length, notes };
  }

  function renderStress(data) {
    const multipliers = {
      ndpr: Number(document.getElementById("mul-ndpr").value),
      dy: Number(document.getElementById("mul-dy").value),
      cu: Number(document.getElementById("mul-cu").value),
      al: Number(document.getElementById("mul-al").value),
    };
    document.getElementById("mul-ndpr-val").textContent = `${multipliers.ndpr.toFixed(1)}×`;
    document.getElementById("mul-dy-val").textContent = `${multipliers.dy.toFixed(1)}×`;
    document.getElementById("mul-cu-val").textContent = `${multipliers.cu.toFixed(1)}×`;
    document.getElementById("mul-al-val").textContent = `${multipliers.al.toFixed(1)}×`;

    document.getElementById("stress-tbody").innerHTML = data.products.map((p) => {
      const base = p.material_baseline.total_usd;
      const shocked = materialCost(p, multipliers);
      const delta = shocked - base;
      const deltaPct = delta / p.bom_total_usd * 100;
      const aff = affectedShare(p);
      const maxImpact = Math.max(deltaPct, aff.share);
      const status = maxImpact >= 50 ? "red" : maxImpact >= 20 ? "amber" : maxImpact > 2 ? "amber" : "green";
      const note = aff.notes.length ? `<div class="slider-hint">${esc(aff.notes.join("；"))}</div>` : "";
      return `<tr>
        <td><strong>${esc(productLabel(p))}</strong><div class="slider-hint">${esc(p.vendor)}</div></td>
        <td class="num">${money(base, 2)}</td>
        <td class="num">${money(shocked, 2)}</td>
        <td class="num ${delta >= 0 ? "pos" : ""}">${delta >= 0 ? "+" : ""}${money(delta, 2)}</td>
        <td class="num">${fmt(deltaPct, 2)}%</td>
        <td><strong>${fmt(aff.share, 1)}%</strong> <span class="muted">(${aff.hitCount} 行)</span>${note}</td>
        <td>${levelTag(status)}</td>
      </tr>`;
    }).join("");
  }

  function initStress(data) {
    ["mul-ndpr", "mul-dy", "mul-cu", "mul-al", "shock-dy", "shock-compute", "shock-grinder"].forEach((id) => {
      document.getElementById(id).addEventListener("input", () => renderStress(data));
      document.getElementById(id).addEventListener("change", () => renderStress(data));
    });
    renderStress(data);
  }

  function renderDemand(data) {
    const slider = document.getElementById("shipments-2027-slider");
    const target = Number(slider.value);
    state.shipments2027 = target;
    document.getElementById("shipments-2027-val").textContent = `${fmt(target / 10000, 1)} 万台`;
    const s = data.demand_pull.shipments;
    document.getElementById("shipments-source").textContent = `2027 来源：${s.y2027.source}`;
    document.getElementById("demand-tbody").innerHTML = data.demand_pull.rows.map((r) => {
      const demand27 = target * r.content_per_robot;
      const util = r.disclosed_capacity ? demand27 / r.disclosed_capacity * 100 : null;
      const cls = util !== null && util > 100 ? "neg" : "pos";
      return `<tr>
        <td><strong>${esc(r.label)}</strong><div class="slider-hint">${esc(r.node_id)} · ${r.units_per_robot}${esc(r.unit)}/台 × ${r.penetration_pct}% 渗透</div></td>
        <td class="num">${fmt(r.content_per_robot, 2)} ${esc(r.unit)}</td>
        <td class="num">${fmt(r.demand.y2025, 0)}</td>
        <td class="num">${fmt(r.demand.y2026, 0)}</td>
        <td class="num"><strong>${fmt(demand27, 0)}</strong></td>
        <td class="num">${r.disclosed_capacity ? fmt(r.disclosed_capacity, 0) : "未披露"}</td>
        <td class="num ${cls}">${util === null ? "—" : `${fmt(util, 1)}%`}</td>
        <td class="muted">${esc(r.capacity_note || "")}</td>
      </tr>`;
    }).join("");
  }

  function signalValue(s) {
    if (s.kind === "deadline") return `${s.days_left} 天`;
    if (s.kind === "pending") return "待接入";
    if (s.value === null || s.value === undefined) return "—";
    return `${fmt(s.value, 2)} ${esc(s.unit || "")}`;
  }

  function signalThreshold(s) {
    if (s.kind === "numeric") return `琥珀 ≥ ${s.amber}${esc(s.unit || "")} · 红 ≥ ${s.red}${esc(s.unit || "")}`;
    if (s.kind === "deadline") return `琥珀 ≤ ${s.amber_days}天 · 红 ≤ ${s.red_days}天`;
    if (s.kind === "status") return "事件状态";
    return "等待连接器接入";
  }

  function filteredSignals(data) {
    const q = document.getElementById("signal-search").value.trim().toLowerCase();
    return data.signals.filter((s) => {
      if (state.signalStatus !== "ALL" && s.status !== state.signalStatus) return false;
      if (!q) return true;
      return `${s.name} ${s.note || ""} ${s.source || ""} ${s.node_id}`.toLowerCase().includes(q);
    });
  }

  function renderSignals(data) {
    const rows = filteredSignals(data);
    document.getElementById("signals-tbody").innerHTML = rows.map((s) => `<tr>
      <td><span class="tag ${s.status === "red" ? "tag-crimson" : s.status === "amber" ? "tag-amber" : s.status === "green" ? "tag-emerald" : ""}">● ${LEVEL_TEXT[s.status] || s.status}</span></td>
      <td><strong>${esc(s.name)}</strong></td>
      <td class="mono">${esc(signalValue(s))}</td>
      <td class="muted">${esc(signalThreshold(s))}</td>
      <td class="muted">${esc(s.frequency || "—")}<br><span class="mono">${esc(s.as_of || "—")}</span></td>
      <td class="muted">${esc(s.source || "—")}</td>
      <td>${confTag(s.confidence)}</td>
      <td><button class="btn-secondary signal-node-link" data-node="${esc(s.node_id)}" type="button">${esc(s.node_id)}</button></td>
      <td class="muted">${esc(s.note || "")}</td>
    </tr>`).join("");
    document.querySelectorAll(".signal-node-link").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedNode = btn.dataset.node;
        renderGraph(data);
        document.getElementById("chart-chain-graph").scrollIntoView({ behavior: "smooth", block: "center" });
      });
    });
  }

  function initSignals(data) {
    document.querySelectorAll("#signal-status-pills .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.signalStatus = btn.dataset.status;
        document.querySelectorAll("#signal-status-pills .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderSignals(data);
      });
    });
    document.getElementById("signal-search").addEventListener("input", () => renderSignals(data));
    document.getElementById("signal-export-csv").addEventListener("click", () => {
      const header = ["id", "node_id", "name", "kind", "status", "value", "unit", "days_left", "as_of", "frequency", "source", "confidence", "note"];
      const lines = [header.join(",")];
      filteredSignals(data).forEach((s) => {
        lines.push(header.map((k) => `"${String(s[k] ?? "").replace(/"/g, '""')}"`).join(","));
      });
      const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `semi_osint_robotics_signals_${data.as_of_date}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });
    renderSignals(data);
  }

  function renderCliffs(data) {
    document.getElementById("cliff-strip").innerHTML = data.policy_cliffs.map((c) => `
      <div class="mini-kpi">
        <div class="mini-kpi-label">${esc(c.deadline)} · ${levelTag(c.status)}</div>
        <div class="mini-kpi-val" style="color:${COLORS[c.status]}">${c.days_left} 天</div>
        <div class="slider-hint"><strong>${esc(c.name)}</strong><br>${esc(c.scope)}</div>
      </div>`).join("") + `
      <div class="mini-kpi">
        <div class="mini-kpi-label">置信度图例</div>
        <div class="mini-kpi-val">A 官方 · B 基准 · C 估算</div>
        <div class="slider-hint">C 级数值为拆解 / 模型估计，适合监测方向与量级，不应用于精确报价。</div>
      </div>`;
  }

  async function boot() {
    try {
      const snap = await loadSnapshot();
      const data = snap.robotics_supply;
      if (!data) throw new Error("快照缺少 robotics_supply 字段，请重新运行 semi-osint build-dashboard。");
      state.data = data;
      state.shipments2027 = data.demand_pull.shipments.y2027.value;
      document.getElementById("shipments-2027-slider").value = state.shipments2027;

      renderMetaAndKpis(data);
      renderGraphProductButtons(data);
      renderGraph(data);
      renderBomTabs(data);
      renderBom(data);
      renderMatrix(data);
      initStress(data);
      renderDemand(data);
      document.getElementById("shipments-2027-slider").addEventListener("input", () => renderDemand(data));
      initSignals(data);
      renderCliffs(data);
    } catch (err) {
      document.querySelector(".workspace").innerHTML = `<div class="panel"><h2>无法加载机器人硬件链数据</h2><p class="panel-desc">${esc(err.message)}</p></div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();

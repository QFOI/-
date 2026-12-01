"""Automated supply-chain anomaly detection, severity scoring, and brief generation."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from semi_osint.storage.db import utc_now_iso


class AlertItem(BaseModel):
    alert_id: str
    as_of_date: str
    severity: str       # CRITICAL | WARNING | WATCH | OK
    domain: str         # memory | ai_compute | geopolitics | logistics | mops
    title: str
    summary: str
    metric_value: str
    threshold_rule: str
    created_at: str


def evaluate_alerts(
    *,
    conservation: dict[str, Any],
    memory_div: dict[str, Any],
    china_eco: dict[str, Any],
    mops_rows: list[dict[str, Any]],
    logistics_rows: list[dict[str, Any]],
) -> list[AlertItem]:
    """Evaluate all 6 structural risk & inflection rules across the supply chain."""
    as_of = conservation["as_of_date"]
    now = utc_now_iso()
    alerts: list[AlertItem] = []

    # 1. NAND 2027 Oversupply Reversal Alert
    nand_spot = float(memory_div["nand_revenue"]["spot_recent_drop_pct"])
    nand_supply = float(memory_div["nand_revenue"]["bit_supply_2027_pct"])
    if nand_spot <= -15.0 and nand_supply >= 25.0:
        alerts.append(
            AlertItem(
                alert_id="MEM_NAND_2027_REVERSAL",
                as_of_date=as_of,
                severity="CRITICAL",
                domain="memory",
                title="3D NAND 2027 供需逆转红色预警（与 DRAM/HBM 剧烈劈叉）",
                summary=(
                    f"NAND 现货近期回调 {nand_spot:.1f}%，2027 比特供给增速达 +{nand_supply:.1f}% "
                    f"（YMTC 独揽 2027 全球新增 NAND 晶圆的 {memory_div['nand_revenue']['ymtc_share_of_2027_wafer_adds_pct']:.1f}%），"
                    "叠加中国 CSP 砍单，1Q27 合约价预计率先转跌。"
                ),
                metric_value=f"Spot {nand_spot:.1f}% | 2027 Bit Supply +{nand_supply:.1f}%",
                threshold_rule="spot_drop <= -15% AND bit_supply_2027 >= 25%",
                created_at=now,
            )
        )

    # 2. 2027 AI Bottleneck Shift Alert (CoWoS -> HBM4 / ABF / Test)
    ai26 = conservation["ai_reconciliation"]["y2026"]
    ai27 = conservation["ai_reconciliation"]["y2027"]
    if ai26["binding_constraint"] != ai27["binding_constraint"]:
        alerts.append(
            AlertItem(
                alert_id="AI_BOTTLENECK_SHIFT_2027",
                as_of_date=as_of,
                severity="CRITICAL",
                domain="ai_compute",
                title="2027 AI 算力硬瓶颈发生结构性迁移",
                summary=(
                    f"物理守恒核验显示：2026 年核心木桶短板为 [{ai26['binding_constraint']}]，"
                    f"但 2027 年随着 CoWoS+EMIB-T 扩至 {ai27['total_2p5d_wafers_k']:.0f}k 片，"
                    f"核心瓶颈已切换至 [{ai27['binding_constraint']}]（海外封顶 {ai27['overseas_effective_accel_m']:.2f}M 颗，"
                    f"全球合计 {ai27['global_effective_accel_m']:.2f}M 颗）。"
                ),
                metric_value=f"2026: {ai26['binding_constraint']} -> 2027: {ai27['binding_constraint']}",
                threshold_rule="binding_constraint(2026) != binding_constraint(2027)",
                created_at=now,
            )
        )

    # 3. Conventional DRAM Crowding Out Consumer Electronics
    conv_yoy = float(memory_div["big3_wafer_cannibalization"]["conventional_dram_wpm_yoy_pct"])
    if conv_yoy < 0.0:
        alerts.append(
            AlertItem(
                alert_id="MEM_DRAM_CROWDING_OUT",
                as_of_date=as_of,
                severity="WARNING",
                domain="memory",
                title="三大原厂通用 DRAM 晶圆供给负增长（HBM 抽血效应）",
                summary=(
                    f"HBM 占用三大原厂 DRAM 晶圆由 23% 升至 30%，导致非 HBM 通用 DRAM 晶圆净变动 "
                    f"{conv_yoy:+.1f}%，直接引发 2026 手机（{memory_div['consumer_crowding_out']['smartphone_2026_yoy_pct']:.1f}%）"
                    f"与 PC（{memory_div['consumer_crowding_out']['pc_2026_yoy_pct']:.1f}%）需求破坏。"
                ),
                metric_value=f"Big3 Conv DRAM WPM YoY {conv_yoy:+.1f}%",
                threshold_rule="big3_conventional_dram_wpm_yoy < 0%",
                created_at=now,
            )
        )

    # 4. China Gallium / Germanium Export Control Suspension Window Countdown
    gg = china_eco["gallium_germanium_window"]
    days_left = int(gg["days_remaining"])
    if 0 <= days_left <= 65:
        alerts.append(
            AlertItem(
                alert_id="GEO_GALLIUM_GERMANIUM_WINDOW",
                as_of_date=as_of,
                severity="WARNING",
                domain="geopolitics",
                title=f"中国镓/锗/锑暂停出口管制窗口仅剩 {days_left} 天",
                summary=(
                    f"中国商务部两用物项临时暂停窗口（{gg['start_date']} 至 {gg['end_date']}）正在倒计时。"
                    "中国掌控 99% 原生镓供给，若 2027-01-27 后未续期，GaAs/GaN 射频功率与光通信激光器供应链将再受冲击。"
                ),
                metric_value=f"{days_left} days left (ends {gg['end_date']})",
                threshold_rule="0 <= days_remaining <= 65",
                created_at=now,
            )
        )

    # 5. Logistics Air/Sea Chokepoint Stress
    critical_hubs = [r for r in logistics_rows if r.get("congestion_level") == "CRITICAL"]
    if critical_hubs:
        hub_names = ", ".join(r["hub_id"] for r in critical_hubs)
        alerts.append(
            AlertItem(
                alert_id="LOGISTICS_CHOKEPOINT_STRESS",
                as_of_date=as_of,
                severity="WARNING",
                domain="logistics",
                title=f"核心海空货运枢纽处于临界拥堵（{hub_names}）",
                summary=(
                    f"检测到 {len(critical_hubs)} 个半导体核心运输节点处于 CRITICAL 级负荷（{hub_names}）："
                    "TPE/ICN 赴美全货机满载推高 Drewry 空运至 $4.47/kg（亚欧 +15%），红海绕行与霍尔木兹液氦溢价仍存。"
                ),
                metric_value=f"{len(critical_hubs)} CRITICAL hubs ({hub_names})",
                threshold_rule="any(hub.congestion_level == 'CRITICAL')",
                created_at=now,
            )
        )

    # 6. Taiwan MOPS AI Server ODM vs Foundry Momentum Divergence Check
    odm_yoy = [float(r["yoy_pct"]) for r in mops_rows if r.get("sector_role") == "ai_server_odm" and r.get("yoy_pct") is not None]
    foundry_yoy = [float(r["yoy_pct"]) for r in mops_rows if r.get("ticker") == "2330" and r.get("yoy_pct") is not None]
    if odm_yoy and foundry_yoy:
        avg_odm = sum(odm_yoy) / len(odm_yoy)
        tsmc_yoy = foundry_yoy[0]
        spread = avg_odm - tsmc_yoy
        severity = "WATCH" if abs(spread) >= 25.0 else "OK"
        alerts.append(
            AlertItem(
                alert_id="MOPS_ODM_FOUNDRY_SPREAD",
                as_of_date=as_of,
                severity=severity,
                domain="mops",
                title="台股 MOPS AI 服务器 ODM 营收增速显著领跑代工（机柜放量验证）",
                summary=(
                    f"台湾五大 AI 服务器 ODM 最新月营收平均同比 +{avg_odm:.1f}%，高于 TSMC 单月同比 +{tsmc_yoy:.1f}% "
                    f"（剪刀差 {spread:+.1f} pct），印证整机柜（GB300/VR200）高单价交付正加速变现，需持续跟踪存货周转。"
                ),
                metric_value=f"ODM Avg +{avg_odm:.1f}% vs TSMC +{tsmc_yoy:.1f}%",
                threshold_rule="|odm_avg_yoy - tsmc_yoy| >= 25 pct",
                created_at=now,
            )
        )

    return alerts


def render_markdown_brief(
    *,
    conservation: dict[str, Any],
    memory_div: dict[str, Any],
    china_eco: dict[str, Any],
    alerts: list[AlertItem],
    connector_runs: list[dict[str, Any]],
) -> str:
    """Render an automated Markdown intelligence brief for local reading or CI artifacts."""
    as_of = conservation["as_of_date"]
    wsts = conservation["wsts_reconciliation"]
    si26 = conservation["silicon_conservation"]["y2026"]
    si27 = conservation["silicon_conservation"]["y2027"]
    ai26 = conservation["ai_reconciliation"]["y2026"]
    ai27 = conservation["ai_reconciliation"]["y2027"]
    units = conservation["unit_ledger"]["totals"]

    lines = [
        f"# 半导体全栈 OSINT 自动监控简报（{as_of}）",
        "",
        "## 1. 核心物理守恒快照",
        f"- **WSTS 全球半导体产值**：2026E `${wsts['total_2026_b']:.1f}B` (+{wsts['implied_yoy_2026_pct']:.1f}%) → 2027E `${wsts['total_2027_b']:.1f}B` (+{wsts['implied_yoy_2027_pct']:.1f}%)",
        f"- **SEMI 全球硅片面积**：2026E `{si26['msi']:,.0f} MSI`（{si26['w300_eq_yr_m']:.2f}M 12寸等效片，耗电子级多晶硅 {si26['eg_polysilicon_mt']:,.0f} MT）→ 2027E `{si27['msi']:,.0f} MSI`",
        f"- **全球芯片物理总颗数**：2026E `{units['y2026_b']:,.2f}B`（约 1.13 万亿颗，ASP `${units['blended_asp_2026_usd']:.2f}`）→ 2027E 产能 `{units['y2027_b']:,.2f}B`（ASP `${units['blended_asp_2027_usd']:.2f}`）",
        f"- **AI 算力四向守恒**：2026E 有效上限 `{ai26['global_effective_accel_m']:.2f}M` 颗（短板：`{ai26['binding_constraint']}`）→ 2027E 有效上限 `{ai27['global_effective_accel_m']:.2f}M` 颗（短板迁移至：`{ai27['binding_constraint']}`）",
        f"- **存储周期劈叉指数**：`{memory_div['divergence_score_0_100']}/100` — {memory_div['regime_label']}",
        f"- **中国大陆自主链**：Top3 代工+长鑫+长存 2026E `{china_eco['capacity_rollup_12eq_k_wpm']['combined_tier1_2026_k']}k` → 2027E `{china_eco['capacity_rollup_12eq_k_wpm']['combined_tier1_2027_k']}k` 12寸等效 WPM；镓锗暂停窗口剩余 `{china_eco['gallium_germanium_window']['days_remaining']}` 天",
        "",
        "## 2. 活跃异常预警列表",
    ]
    for a in alerts:
        lines.append(f"- **[{a.severity}] `{a.alert_id}` — {a.title}**")
        lines.append(f"  - 指标：`{a.metric_value}` | 规则：`{a.threshold_rule}`")
        lines.append(f"  - 研判：{a.summary}")

    lines.extend(["", "## 3. 10 维 OSINT 连接器运行状态", "| 维度 | 连接器 | 合规级别 | 模式 | 状态 | 入库条数 | 说明 |", "| :---: | :--- | :---: | :---: | :---: | :---: | :--- |"])
    for r in connector_runs:
        lines.append(
            f"| D{r['dimension']} | `{r['connector_name']}` | {r['compliance_tier']} | {r['source_mode']} | {r['status']} | {r['records_ingested']} | {r['message']} |"
        )
    return "\n".join(lines) + "\n"

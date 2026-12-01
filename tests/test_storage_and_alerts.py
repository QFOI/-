"""Tests for SQLite idempotency, memory divergence model, China ecosystem, and all 6 alert rules."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from semi_osint.config import load_baselines
from semi_osint.models.alerts import evaluate_alerts, render_markdown_brief
from semi_osint.models.china_ecosystem import compute_china_ecosystem
from semi_osint.models.conservation import compute_full_conservation_snapshot
from semi_osint.models.memory_divergence import compute_memory_divergence
from semi_osint.storage.db import SemiOsintDB


def test_sqlite_idempotent_upserts(tmp_path: Path) -> None:
    db = SemiOsintDB(tmp_path / "idemp.sqlite")
    row = {
        "ticker": "2330",
        "market": "TWSE",
        "company_name": "TSMC",
        "sector_role": "foundry_leading",
        "period_ym": "2026-10",
        "revenue_ntd_k": 340000000.0,
        "mom_pct": 5.0,
        "yoy_pct": 31.0,
        "cum_revenue_ntd_k": 3100000000.0,
        "source_mode": "replay",
        "fetched_at": "2026-12-01T00:00:00+00:00",
    }
    db.upsert_mops_rows([row])
    db.upsert_mops_rows([{**row, "revenue_ntd_k": 345000000.0}])

    rows = db.latest_mops()
    assert len(rows) == 1
    assert rows[0]["revenue_ntd_k"] == 345000000.0


def test_memory_divergence_and_china_ecosystem() -> None:
    baselines = load_baselines()
    mem = compute_memory_divergence(baselines)
    assert mem["divergence_score_0_100"] >= 75.0
    assert "EXTREME_SPLIT" in mem["regime_label"]
    assert mem["big3_wafer_cannibalization"]["conventional_dram_wpm_yoy_pct"] < 0.0
    assert mem["nand_revenue"]["ymtc_share_of_2027_wafer_adds_pct"] > 50.0

    cn = compute_china_ecosystem(baselines, reference_date=date(2026, 12, 1))
    assert cn["gallium_germanium_window"]["is_active"] is True
    assert cn["gallium_germanium_window"]["days_remaining"] == 57
    assert cn["capacity_rollup_12eq_k_wpm"]["combined_tier1_2027_k"] > cn["capacity_rollup_12eq_k_wpm"]["combined_tier1_2026_k"]
    assert cn["ascend_hbm_constraint"]["est_remaining_m_stacks"] == 4.3


def test_all_6_alerts_trigger_and_brief_renders() -> None:
    baselines = load_baselines()
    cons = compute_full_conservation_snapshot(baselines)
    mem = compute_memory_divergence(baselines)
    cn = compute_china_ecosystem(baselines)

    mops_sample = [
        {"ticker": "2330", "sector_role": "foundry_leading", "yoy_pct": 32.0},
        {"ticker": "6669", "sector_role": "ai_server_odm", "yoy_pct": 95.0},
    ]
    logistics_sample = [
        {"hub_id": "TPE", "congestion_level": "CRITICAL"},
        {"hub_id": "HORMUZ", "congestion_level": "HIGH"},
    ]

    alerts = evaluate_alerts(
        conservation=cons,
        memory_div=mem,
        china_eco=cn,
        mops_rows=mops_sample,
        logistics_rows=logistics_sample,
    )
    ids = {a.alert_id for a in alerts}
    assert ids == {
        "MEM_NAND_2027_REVERSAL",
        "AI_BOTTLENECK_SHIFT_2027",
        "MEM_DRAM_CROWDING_OUT",
        "GEO_GALLIUM_GERMANIUM_WINDOW",
        "LOGISTICS_CHOKEPOINT_STRESS",
        "MOPS_ODM_FOUNDRY_SPREAD",
    }

    md = render_markdown_brief(
        conservation=cons,
        memory_div=mem,
        china_eco=cn,
        alerts=alerts,
        connector_runs=[],
    )
    assert "半导体全栈 OSINT 自动监控简报" in md
    assert "MEM_NAND_2027_REVERSAL" in md
    assert "AI_BOTTLENECK_SHIFT_2027" in md

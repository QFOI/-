"""Unit tests for the dedicated LLM Training & Inference Chip Tracker (2025-2027E)."""

from __future__ import annotations

from semi_osint.config import load_baselines, load_llm_chips
from semi_osint.models.conservation import compute_full_conservation_snapshot
from semi_osint.models.llm_compute import compute_llm_chip_tracker


def test_llm_chip_ledger_reconciles_1_to_1_with_conservation() -> None:
    """The 17 HBM-bearing LLM SKUs must reconcile 1:1 with the 4-way physical conservation engine."""
    baselines = load_baselines()
    cons = compute_full_conservation_snapshot(baselines)
    llm = compute_llm_chip_tracker(load_llm_chips())

    assert llm["sku_count"] == 20
    assert llm["reconciliation_with_conservation"]["is_reconciled"] is True

    r26 = llm["rollups"]["y2026"]
    r27 = llm["rollups"]["y2027"]

    assert r26["overseas_hbm_units_m"] == cons["ai_reconciliation"]["y2026"]["overseas_effective_accel_m"]
    assert r27["overseas_hbm_units_m"] == cons["ai_reconciliation"]["y2027"]["overseas_effective_accel_m"]
    assert r26["hbm_units_m"] == cons["ai_reconciliation"]["y2026"]["global_effective_accel_m"]
    assert r27["hbm_units_m"] == cons["ai_reconciliation"]["y2027"]["global_effective_accel_m"]


def test_llm_training_vs_inference_structural_shift() -> None:
    """Inference share must rise from 2025 -> 2026E -> 2027E, and non-HBM silicon must be isolated."""
    llm = compute_llm_chip_tracker(load_llm_chips())
    r25 = llm["rollups"]["y2025"]
    r26 = llm["rollups"]["y2026"]
    r27 = llm["rollups"]["y2027"]

    assert r27["inference_unit_share_pct"] > r26["inference_unit_share_pct"] > r25["inference_unit_share_pct"]
    assert r27["inference_unit_share_pct"] >= 65.0
    assert r27["non_hbm_units_m"] > r26["non_hbm_units_m"] > 0.0
    assert r27["custom_asic_share_of_overseas_hbm_pct"] > r26["custom_asic_share_of_overseas_hbm_pct"]
    assert r27["silicon_power_gw_total"] > r26["silicon_power_gw_total"] > 15.0
    assert r27["fp4_exaflops_total"] > r26["fp4_exaflops_total"] * 2.0


def test_sku_workload_shares_and_efficiency_metrics() -> None:
    """Every SKU's training + inference percentages must sum to 100% with valid efficiency ratios."""
    llm = compute_llm_chip_tracker(load_llm_chips())
    for sku in llm["skus"]:
        assert sku["training_share_pct"] + sku["inference_share_pct"] == 100.0
        assert sku["fp4_per_kw"] > 0.0
        assert sku["bw_tb_s_per_kw"] > 0.0
        assert sku["usd_per_tb_s"] > 0.0

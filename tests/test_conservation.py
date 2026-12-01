"""Unit tests for physical conservation invariants (2025 -> 2026E -> 2027E)."""

from __future__ import annotations

import pytest

from semi_osint.config import load_baselines
from semi_osint.models.conservation import (
    AiSupplyParams,
    compute_ai_bottleneck_reconciliation,
    compute_full_conservation_snapshot,
    compute_silicon_conservation,
    compute_wsts_reconciliation,
)


def test_silicon_conservation_invariants() -> None:
    """SEMI 14,420 MSI (2026E) must reconcile to ~131.61M 300mm-eq wafers and ~40,800 MT EG-Poly."""
    res = compute_silicon_conservation(14420.0, poly_grams_per_300mm_eq=310.0, installed_total_eq200_m=35.75)
    assert res["msi"] == 14420.0
    assert 131.0 <= res["w300_eq_yr_m"] <= 132.2
    assert 40500 <= res["eg_polysilicon_mt"] <= 41100
    assert 70.0 <= res["implied_prime_wafer_util_pct"] <= 75.0
    assert res["implied_total_fab_load_pct"] > res["implied_prime_wafer_util_pct"]


def test_ai_bottleneck_shifts_from_2026_to_2027() -> None:
    """2026E binding constraint must be CoWoS-L, shifting to HBM4/ABF in 2027E."""
    baselines = load_baselines()
    ai26 = compute_ai_bottleneck_reconciliation(AiSupplyParams(**baselines["ai_supply_params"]["y2026"]))
    ai27 = compute_ai_bottleneck_reconciliation(AiSupplyParams(**baselines["ai_supply_params"]["y2027"]))

    assert ai26["binding_constraint"] == "CoWoS / EMIB-T 封装上限"
    assert 15.0 <= ai26["global_effective_accel_m"] <= 16.0

    assert ai27["binding_constraint"] == "HBM 比特供给上限"
    assert 22.8 <= ai27["global_effective_accel_m"] <= 24.5
    assert ai26["binding_constraint"] != ai27["binding_constraint"]


def test_ai_simulator_hbm_share_and_abf_sensitivity() -> None:
    """Adjusting HBM wafer share scales HBM bit supply; severe ABF shortfall flips binding bottleneck."""
    baselines = load_baselines()
    p27 = dict(baselines["ai_supply_params"]["y2027"])

    # Scaling HBM wafer share up from 30% -> 36% increases HBM ceiling by 20%
    p_more_hbm = AiSupplyParams(**p27, baseline_hbm_wafer_share_pct=30.0)
    base_res = compute_ai_bottleneck_reconciliation(p_more_hbm)

    p27_scaled = dict(p27)
    p27_scaled["hbm_wafer_share_pct"] = 36.0
    scaled_res = compute_ai_bottleneck_reconciliation(
        AiSupplyParams(**p27_scaled, baseline_hbm_wafer_share_pct=30.0)
    )
    assert scaled_res["ceilings_overseas_m"]["HBM 比特供给上限"] == pytest.approx(
        base_res["ceilings_overseas_m"]["HBM 比特供给上限"] * 1.2,
        rel=0.01,
    )

    # Goldman bear case: ABF fulfillment drops to 66% -> ABF becomes binding constraint
    p27_bear = dict(p27)
    p27_bear["abf_tglass_fulfillment_pct"] = 66.0
    bear_res = compute_ai_bottleneck_reconciliation(AiSupplyParams(**p27_bear))
    assert bear_res["binding_constraint"] == "ABF / T-Glass 载板上限"
    assert bear_res["overseas_effective_accel_m"] < base_res["overseas_effective_accel_m"]


def test_wsts_and_full_ledger_reconciliation() -> None:
    """WSTS category sum matches official Autumn 2026 headline within 1.5%, and units total ~1.13T."""
    baselines = load_baselines()
    wsts = compute_wsts_reconciliation(baselines["wsts_revenue_usd_b"])
    assert wsts["total_2025_b"] == pytest.approx(791.7, abs=0.5)
    assert abs(wsts["total_2026_b"] - 1800.0) / 1800.0 < 0.015
    assert abs(wsts["total_2027_b"] - 2600.0) / 2600.0 < 0.015

    snap = compute_full_conservation_snapshot(baselines)
    totals = snap["unit_ledger"]["totals"]
    assert 1120.0 <= totals["y2026_b"] <= 1140.0
    assert 1220.0 <= totals["y2027_b"] <= 1250.0
    assert totals["blended_asp_2027_usd"] > totals["blended_asp_2026_usd"] > totals["blended_asp_2025_usd"]

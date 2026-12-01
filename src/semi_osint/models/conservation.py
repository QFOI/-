"""Physical conservation engine for global semiconductor supply (2025 -> 2026E -> 2027E).

Enforces four physical invariants:
1. Silicon Area <-> Electronic-Grade Polysilicon (MT) <-> Wafer Starts
2. Installed Fab Capacity (300mm + 200mm + <=150mm) <-> Implied Fab Utilization
3. Four-Way AI Accelerator Ceiling:
   CoWoS/EMIB-T Packaging <-> HBM Bit Supply <-> ABF/T-Glass Substrate <-> ATE Final Test
4. WSTS Global Revenue <-> Physical Chip Units (14 categories) <-> Blended ASP
"""

from __future__ import annotations

import math
from typing import Any

from pydantic import BaseModel, Field

AREA_300MM_IN2 = math.pi * (300.0 / 2.0 / 25.4) ** 2   # ~109.56 in^2
AREA_200MM_IN2 = math.pi * (200.0 / 2.0 / 25.4) ** 2   # ~48.69 in^2
RATIO_300_TO_200 = AREA_300MM_IN2 / AREA_200MM_IN2     # exact 2.25


class AiSupplyParams(BaseModel):
    """Parameter set for AI accelerator physical conservation simulation."""

    tsmc_cowos_wafers_k: float = Field(gt=0)
    intel_emib_t_wafers_k: float = Field(ge=0, default=0.0)
    non_accel_cowos_share: float = Field(ge=0.0, lt=0.8)
    cowos_good_pkgs_per_wafer: float = Field(gt=0)
    big3_dram_wpm_k: float = Field(gt=0)
    hbm_wafer_share_pct: float = Field(gt=0, le=60.0)
    hbm_total_supply_gb_b: float = Field(gt=0)
    avg_hbm_per_accel_gb: float = Field(gt=0)
    hbm_sell_through_eff: float = Field(gt=0, le=1.0)
    abf_tglass_fulfillment_pct: float = Field(gt=0, le=120.0)
    ate_test_capacity_mult: float = Field(gt=0)
    china_domestic_accel_m: float = Field(ge=0)
    baseline_hbm_wafer_share_pct: float | None = Field(default=None, gt=0, le=60.0)


def compute_silicon_conservation(
    msi: float,
    *,
    poly_grams_per_300mm_eq: float = 310.0,
    installed_total_eq200_m: float | None = None,
    compound_non_si_eq200_m: float = 1.5,
) -> dict[str, float]:
    """Convert SEMI MSI wafer shipments into 300mm/200mm wafer counts & EG-polysilicon MT."""
    w300_yr_m = msi / AREA_300MM_IN2
    w300_mo_m = w300_yr_m / 12.0
    w200_yr_m = msi / AREA_200MM_IN2
    w200_mo_m = w200_yr_m / 12.0
    eg_poly_mt = w300_yr_m * 1e6 * (poly_grams_per_300mm_eq / 1000.0) / 1000.0

    result: dict[str, float] = {
        "msi": round(msi, 1),
        "w300_eq_yr_m": round(w300_yr_m, 2),
        "w300_eq_mo_m": round(w300_mo_m, 2),
        "w200_eq_mo_m": round(w200_mo_m, 2),
        "eg_polysilicon_mt": round(eg_poly_mt, 0),
    }
    if installed_total_eq200_m is not None and installed_total_eq200_m > compound_non_si_eq200_m:
        si_installed = installed_total_eq200_m - compound_non_si_eq200_m
        prime_util_pct = (w200_mo_m / si_installed) * 100.0
        result["installed_eq200_m"] = round(installed_total_eq200_m, 2)
        result["implied_prime_wafer_util_pct"] = round(prime_util_pct, 1)
        result["implied_total_fab_load_pct"] = round(min(98.0, prime_util_pct + 9.0), 1)
    return result


def compute_ai_bottleneck_reconciliation(
    params: AiSupplyParams,
    *,
    baseline_test_ceiling_m: float = 15.8,
) -> dict[str, Any]:
    """Solve the four-way physical supply ceiling for data-center AI accelerators.

    Returns exact packaging, HBM, ABF/T-glass, and ATE test ceilings (in millions of
    overseas HBM-bearing accelerator packages), identifies the binding constraint, and
    adds domestic China accelerators to produce the global effective supply ceiling.
    """
    total_2p5d_wafers_k = params.tsmc_cowos_wafers_k + params.intel_emib_t_wafers_k
    total_2p5d_pkgs_m = (total_2p5d_wafers_k * 1000.0 * params.cowos_good_pkgs_per_wafer) / 1e6
    non_accel_pkgs_m = total_2p5d_pkgs_m * params.non_accel_cowos_share
    packaging_ceiling_overseas_m = max(0.0, total_2p5d_pkgs_m - non_accel_pkgs_m)

    # HBM physical bit conservation (scales linearly if user adjusts HBM wafer share vs baseline)
    ref_share = params.baseline_hbm_wafer_share_pct or params.hbm_wafer_share_pct
    effective_hbm_gb_b = params.hbm_total_supply_gb_b * (params.hbm_wafer_share_pct / ref_share)
    hbm_wpm_k = params.big3_dram_wpm_k * (params.hbm_wafer_share_pct / 100.0)
    hbm_stacks_36gb_eq_m = (effective_hbm_gb_b * 1e9) / 36.0 / 1e6
    hbm_ceiling_overseas_m = (
        effective_hbm_gb_b * 1e9 * params.hbm_sell_through_eff
    ) / params.avg_hbm_per_accel_gb / 1e6

    # ABF / T-Glass substrate ceiling relative to packaging demand
    abf_ceiling_overseas_m = packaging_ceiling_overseas_m * (
        params.abf_tglass_fulfillment_pct / 100.0
    )

    # ATE Final Test + SLT ceiling
    ate_test_ceiling_overseas_m = baseline_test_ceiling_m * params.ate_test_capacity_mult

    ceilings = {
        "CoWoS / EMIB-T 封装上限": round(packaging_ceiling_overseas_m, 2),
        "HBM 比特供给上限": round(hbm_ceiling_overseas_m, 2),
        "ABF / T-Glass 载板上限": round(abf_ceiling_overseas_m, 2),
        "ATE 终测机台吞吐上限": round(ate_test_ceiling_overseas_m, 2),
    }
    binding_name = min(ceilings, key=lambda k: ceilings[k])
    overseas_effective_m = ceilings[binding_name]
    global_effective_m = round(overseas_effective_m + params.china_domestic_accel_m, 2)

    return {
        "total_2p5d_wafers_k": round(total_2p5d_wafers_k, 1),
        "total_2p5d_packages_m": round(total_2p5d_pkgs_m, 2),
        "non_accel_cowos_packages_m": round(non_accel_pkgs_m, 2),
        "hbm_wafer_input_k_wpm": round(hbm_wpm_k, 1),
        "effective_hbm_supply_gb_b": round(effective_hbm_gb_b, 2),
        "hbm_stacks_36gb_eq_m": round(hbm_stacks_36gb_eq_m, 1),
        "ceilings_overseas_m": ceilings,
        "binding_constraint": binding_name,
        "overseas_effective_accel_m": overseas_effective_m,
        "china_domestic_accel_m": round(params.china_domestic_accel_m, 2),
        "global_effective_accel_m": global_effective_m,
    }


def compute_wsts_reconciliation(wsts_cfg: dict[str, Any]) -> dict[str, Any]:
    """Reconcile WSTS category revenue (2025 -> 2026E -> 2027E) against official headlines."""
    y25 = wsts_cfg["y2025"]
    g26 = wsts_cfg["growth_2026"]
    g27 = wsts_cfg["growth_2027"]

    categories = []
    tot25 = tot26 = tot27 = 0.0
    for cat, v25 in y25.items():
        v26 = v25 * (1.0 + g26[cat])
        v27 = v26 * (1.0 + g27[cat])
        tot25 += v25
        tot26 += v26
        tot27 += v27
        categories.append(
            {
                "category": cat,
                "y2025_b": round(v25, 1),
                "y2026_b": round(v26, 1),
                "y2027_b": round(v27, 1),
                "yoy_2026_pct": round(g26[cat] * 100.0, 1),
                "yoy_2027_pct": round(g27[cat] * 100.0, 1),
            }
        )

    implied_yoy_26 = ((tot26 / tot25) - 1.0) * 100.0
    implied_yoy_27 = ((tot27 / tot26) - 1.0) * 100.0
    return {
        "categories": categories,
        "total_2025_b": round(tot25, 1),
        "total_2026_b": round(tot26, 1),
        "total_2027_b": round(tot27, 1),
        "implied_yoy_2026_pct": round(implied_yoy_26, 1),
        "implied_yoy_2027_pct": round(implied_yoy_27, 1),
        "official_headline": wsts_cfg["headline_official"],
    }


def compute_full_conservation_snapshot(baselines: dict[str, Any]) -> dict[str, Any]:
    """Run all four physical conservation models and return a complete reconciled ledger."""
    sw = baselines["silicon_wafers"]
    fc = baselines["global_fab_capacity_wpm"]

    silicon = {
        "y2025": compute_silicon_conservation(
            sw["msi_2025"],
            poly_grams_per_300mm_eq=sw["poly_grams_per_300mm_eq"],
            installed_total_eq200_m=fc["y2025"]["total_eq200_m"],
        ),
        "y2026": compute_silicon_conservation(
            sw["msi_2026"],
            poly_grams_per_300mm_eq=sw["poly_grams_per_300mm_eq"],
            installed_total_eq200_m=fc["y2026"]["total_eq200_m"],
        ),
        "y2027": compute_silicon_conservation(
            sw["msi_2027_mid"],
            poly_grams_per_300mm_eq=sw["poly_grams_per_300mm_eq"],
            installed_total_eq200_m=fc["y2027"]["total_eq200_m"],
        ),
    }

    ai_2026 = compute_ai_bottleneck_reconciliation(
        AiSupplyParams(**baselines["ai_supply_params"]["y2026"]),
        baseline_test_ceiling_m=15.8,
    )
    ai_2027 = compute_ai_bottleneck_reconciliation(
        AiSupplyParams(**baselines["ai_supply_params"]["y2027"]),
        baseline_test_ceiling_m=15.8,
    )

    wsts = compute_wsts_reconciliation(baselines["wsts_revenue_usd_b"])

    # Unit ledger rollup
    ledger_rows = []
    tot25_b = tot26_b = tot27_b = 0.0
    ic26_b = osd26_b = ic27_b = osd27_b = 0.0
    for item in baselines["chip_unit_ledger_billions"]:
        v25, v26, v27 = float(item["y2025"]), float(item["y2026"]), float(item["y2027"])
        tot25_b += v25
        tot26_b += v26
        tot27_b += v27
        if item["group"] == "IC":
            ic26_b += v26
            ic27_b += v27
        else:
            osd26_b += v26
            osd27_b += v27
        ledger_rows.append(
            {
                **item,
                "yoy_2026_pct": round(((v26 / v25) - 1.0) * 100.0, 1) if v25 > 0 else 0.0,
                "yoy_2027_pct": round(((v27 / v26) - 1.0) * 100.0, 1) if v26 > 0 else 0.0,
            }
        )

    # Bottom-up 300mm memory capacity vs SEMI 300mm memory total
    dram_26 = sum(x["wpm_2026_k"] for x in baselines["company_capacities"]["dram"])
    dram_27 = sum(x["wpm_2027_k"] for x in baselines["company_capacities"]["dram"])
    nand_26 = sum(x["wpm_2026_k"] for x in baselines["company_capacities"]["nand"])
    nand_27 = sum(x["wpm_2027_k"] for x in baselines["company_capacities"]["nand"])

    return {
        "as_of_date": baselines["metadata"]["as_of_date"],
        "silicon_conservation": silicon,
        "fab_capacity_summary": {
            "global_installed": fc,
            "memory_bottom_up_300mm_wpm_k": {
                "dram_2026_k": dram_26,
                "dram_2027_k": dram_27,
                "nand_2026_k": nand_26,
                "nand_2027_k": nand_27,
                "combined_2026_m": round((dram_26 + nand_26) / 1000.0, 2),
                "combined_2027_m": round((dram_27 + nand_27) / 1000.0, 2),
                "semi_benchmark_2026_m": fc["semi_300mm_memory_wpm"]["y2026"],
                "semi_benchmark_2027_m": fc["semi_300mm_memory_wpm"]["y2027"],
            },
        },
        "ai_reconciliation": {
            "y2026": ai_2026,
            "y2027": ai_2027,
            "params_2026": baselines["ai_supply_params"]["y2026"],
            "params_2027": baselines["ai_supply_params"]["y2027"],
            "vendor_mix": baselines["ai_vendor_mix_2026_2027"],
        },
        "wsts_reconciliation": wsts,
        "unit_ledger": {
            "rows": ledger_rows,
            "totals": {
                "y2025_b": round(tot25_b, 2),
                "y2026_b": round(tot26_b, 2),
                "y2027_b": round(tot27_b, 2),
                "yoy_2026_pct": round(((tot26_b / tot25_b) - 1.0) * 100.0, 1),
                "yoy_2027_pct": round(((tot27_b / tot26_b) - 1.0) * 100.0, 1),
                "ic_2026_b": round(ic26_b, 1),
                "osd_2026_b": round(osd26_b, 1),
                "ic_2027_b": round(ic27_b, 1),
                "osd_2027_b": round(osd27_b, 1),
                "blended_asp_2025_usd": round(wsts["total_2025_b"] / tot25_b, 2),
                "blended_asp_2026_usd": round(wsts["total_2026_b"] / tot26_b, 2),
                "blended_asp_2027_usd": round(wsts["total_2027_b"] / tot27_b, 2),
            },
        },
    }

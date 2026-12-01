"""Memory Cycle Divergence Model: DRAM/HBM Tightness vs 2027 3D NAND Reversal."""

from __future__ import annotations

from typing import Any


def compute_memory_divergence(baselines: dict[str, Any]) -> dict[str, Any]:
    """Quantify DRAM/HBM wafer cannibalization, NAND oversupply risk, and consumer squeeze."""
    mem = baselines["memory_divergence_baseline"]
    dram_list = baselines["company_capacities"]["dram"]
    nand_list = baselines["company_capacities"]["nand"]

    big3_26 = sum(x["wpm_2026_k"] for x in dram_list if x["company"] in {"Samsung", "SK hynix", "Micron"})
    big3_27 = sum(x["wpm_2027_k"] for x in dram_list if x["company"] in {"Samsung", "SK hynix", "Micron"})

    hbm_share_26 = baselines["ai_supply_params"]["y2026"]["hbm_wafer_share_pct"] / 100.0
    hbm_share_27 = baselines["ai_supply_params"]["y2027"]["hbm_wafer_share_pct"] / 100.0

    hbm_wpm_26 = big3_26 * hbm_share_26
    hbm_wpm_27 = big3_27 * hbm_share_27
    conv_big3_26 = big3_26 - hbm_wpm_26
    conv_big3_27 = big3_27 - hbm_wpm_27
    conv_big3_yoy_pct = ((conv_big3_27 / conv_big3_26) - 1.0) * 100.0

    # Effective wafer area cannibalized by HBM (3.2x wafer penalty vs DDR5 per bit)
    penalty = float(mem["dram_hbm_wafer_penalty_x"])
    dram_rev_yoy_27 = ((mem["dram_rev_2027_b"] / mem["dram_rev_2026_b"]) - 1.0) * 100.0
    nand_rev_yoy_27 = ((mem["nand_rev_2027_b"] / mem["nand_rev_2026_b"]) - 1.0) * 100.0

    # Composite Divergence Score (0-100): higher = sharper split between DRAM tightness & NAND glut
    divergence_score = min(
        100.0,
        round(
            (dram_rev_yoy_27 - nand_rev_yoy_27) * 0.9
            + abs(float(mem["nand_spot_recent_drop_pct"])) * 1.4
            + max(0.0, -conv_big3_yoy_pct) * 3.5,
            1,
        ),
    )

    ymtc = next(x for x in nand_list if "YMTC" in x["company"])
    ymtc_add_wpm_k = ymtc["wpm_2027_k"] - ymtc["wpm_2026_k"]
    total_nand_add_wpm_k = sum(x["wpm_2027_k"] - x["wpm_2026_k"] for x in nand_list)
    ymtc_share_of_new_nand_wafers_pct = (
        (ymtc_add_wpm_k / total_nand_add_wpm_k) * 100.0 if total_nand_add_wpm_k > 0 else 0.0
    )

    return {
        "divergence_score_0_100": divergence_score,
        "regime_label": "EXTREME_SPLIT (DRAM/HBM紧缺 vs NAND 2027过剩反转)"
        if divergence_score >= 70
        else "MODERATE_SPLIT",
        "dram_revenue": {
            "y2026_b": mem["dram_rev_2026_b"],
            "y2027_b": mem["dram_rev_2027_b"],
            "yoy_2027_pct": round(dram_rev_yoy_27, 1),
            "hbm_wafer_penalty_x": penalty,
            "contract_12m_mult": mem["dram_contract_yoy_mult"],
        },
        "nand_revenue": {
            "y2026_b": mem["nand_rev_2026_b"],
            "y2027_b": mem["nand_rev_2027_b"],
            "yoy_2027_pct": round(nand_rev_yoy_27, 1),
            "bit_supply_2027_pct": mem["nand_2027_bit_supply_growth_pct"],
            "spot_recent_drop_pct": mem["nand_spot_recent_drop_pct"],
            "q1_2027_contract_est_pct": mem["nand_1q27_contract_forecast_pct"],
            "ymtc_share_of_2027_wafer_adds_pct": round(ymtc_share_of_new_nand_wafers_pct, 1),
        },
        "big3_wafer_cannibalization": {
            "big3_total_2026_k": big3_26,
            "big3_total_2027_k": big3_27,
            "hbm_wpm_2026_k": round(hbm_wpm_26, 1),
            "hbm_wpm_2027_k": round(hbm_wpm_27, 1),
            "conventional_dram_wpm_2026_k": round(conv_big3_26, 1),
            "conventional_dram_wpm_2027_k": round(conv_big3_27, 1),
            "conventional_dram_wpm_yoy_pct": round(conv_big3_yoy_pct, 1),
        },
        "consumer_crowding_out": {
            "smartphone_2026_yoy_pct": mem["smartphone_2026_yoy_pct"],
            "smartphone_2027_yoy_pct": mem["smartphone_2027_yoy_pct"],
            "pc_2026_yoy_pct": mem["pc_2026_yoy_pct"],
        },
        "korea_export_signal": {
            "nov_2026_chip_exports_b": mem["korea_nov_2026_chip_exports_b"],
            "nov_2026_yoy_pct": mem["korea_nov_2026_yoy_pct"],
        },
        "dram_vendors": dram_list,
        "nand_vendors": nand_list,
    }

"""China Domestic Semiconductor Ecosystem Independent Tracking Model (2026-2027)."""

from __future__ import annotations

from datetime import date
from typing import Any


def compute_china_ecosystem(
    baselines: dict[str, Any],
    *,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Compute China fab rollup, domestic WFE localization, Ascend HBM runway & Ga/Ge window."""
    cn = baselines["china_ecosystem_baseline"]
    ref = reference_date or date.fromisoformat(baselines["metadata"]["as_of_date"])

    foundries = [
        f
        for f in baselines["company_capacities"]["foundries"]
        if f["region"] == "China"
    ]
    cxmt = next(x for x in baselines["company_capacities"]["dram"] if "CXMT" in x["company"])
    ymtc = next(x for x in baselines["company_capacities"]["nand"] if "YMTC" in x["company"])

    cn_foundry_26_12eq = sum(f["wpm_2026_12eq_k"] for f in foundries)
    cn_foundry_27_12eq = sum(f["wpm_2027_12eq_k"] for f in foundries)

    # Huawei HBM stockpile remaining runway (stacks)
    stockpile_total = float(cn["huawei_hbm_stockpile_stacks_m"])
    consumed_end26 = float(cn["huawei_hbm_consumed_by_end26_m"])
    remaining_stacks = max(0.0, stockpile_total - consumed_end26)
    # At ~6-8 HBM stacks per Ascend 910C/950 package -> remaining implied packages
    remaining_stockpile_pkgs_m = round(remaining_stacks / 7.0, 2)

    # Gallium / Germanium export control suspension window countdown
    win_start = date.fromisoformat(cn["gallium_germanium_suspension_start"])
    win_end = date.fromisoformat(cn["gallium_germanium_suspension_end"])
    days_remaining = (win_end - ref).days
    window_active = win_start <= ref <= win_end

    return {
        "as_of_date": ref.isoformat(),
        "capacity_rollup_12eq_k_wpm": {
            "top3_foundries_2026_k": cn_foundry_26_12eq,
            "top3_foundries_2027_k": cn_foundry_27_12eq,
            "cxmt_dram_2026_k": cxmt["wpm_2026_k"],
            "cxmt_dram_2027_k": cxmt["wpm_2027_k"],
            "ymtc_nand_2026_k": ymtc["wpm_2026_k"],
            "ymtc_nand_2027_k": ymtc["wpm_2027_k"],
            "combined_tier1_2026_k": cn_foundry_26_12eq + cxmt["wpm_2026_k"] + ymtc["wpm_2026_k"],
            "combined_tier1_2027_k": cn_foundry_27_12eq + cxmt["wpm_2027_k"] + ymtc["wpm_2027_k"],
        },
        "foundries": foundries,
        "memory_champions": [cxmt, ymtc],
        "nbs_physical_ic_output": {
            "y2025_billion_units": cn["nbs_ic_output_2025_b"],
            "h1_2026_billion_units": cn["nbs_ic_output_1h26_b"],
            "y2026e_billion_units": cn["nbs_ic_output_2026e_b"],
            "daily_avg_h1_2026_b": round(cn["nbs_ic_output_1h26_b"] / 181.0, 2),
            "accounting_note": "NBS口径含前道晶圆制造与境内大规模OSAT封装测试产成品，并入全球总账需剔除跨国封测重复计数。",
        },
        "wfe_localization": cn["domestic_wfe_localization"],
        "ascend_hbm_constraint": {
            "pre_dec24_stockpile_m_stacks": stockpile_total,
            "est_consumed_through_2026_m_stacks": consumed_end26,
            "est_remaining_m_stacks": round(remaining_stacks, 2),
            "est_remaining_packages_m": remaining_stockpile_pkgs_m,
            "cxmt_hbm3_yield_pct": cn["cxmt_hbm3_yield_pct"],
        },
        "gallium_germanium_window": {
            "start_date": win_start.isoformat(),
            "end_date": win_end.isoformat(),
            "is_active": window_active,
            "days_remaining": days_remaining,
        },
    }

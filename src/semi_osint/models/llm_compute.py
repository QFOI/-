"""LLM Training vs. Inference Chip Tracking & Compute-Physics Rollup Engine (2025-2027E)."""

from __future__ import annotations

from typing import Any


def _rollup_year(skus: list[dict[str, Any]], year_key: str) -> dict[str, Any]:
    """Aggregate units, FP4/FP8 ExaFLOPS, HBM GB, bandwidth PB/s, power GW, and revenue."""
    total_hbm_units_k = 0.0
    overseas_hbm_k = 0.0
    china_hbm_k = 0.0
    non_hbm_units_k = 0.0

    train_units_k = 0.0
    infer_units_k = 0.0
    train_fp4_ef = 0.0
    infer_fp4_ef = 0.0
    train_fp8_ef = 0.0
    infer_fp8_ef = 0.0
    train_hbm_gb_b = 0.0
    infer_hbm_gb_b = 0.0
    train_bw_pbs = 0.0
    infer_bw_pbs = 0.0
    train_power_gw = 0.0
    infer_power_gw = 0.0
    total_rev_b = 0.0

    by_family_units_k: dict[str, float] = {
        "merchant_gpu": 0.0,
        "hyperscaler_asic": 0.0,
        "china_domestic": 0.0,
        "specialized_non_hbm": 0.0,
    }
    by_family_rev_b: dict[str, float] = {
        "merchant_gpu": 0.0,
        "hyperscaler_asic": 0.0,
        "china_domestic": 0.0,
        "specialized_non_hbm": 0.0,
    }

    for s in skus:
        qty_k = float(s[year_key])
        qty = qty_k * 1000.0
        tr_w = float(s["training_share_pct"]) / 100.0
        in_w = float(s["inference_share_pct"]) / 100.0

        fam = str(s["family"])
        rev_b = (qty * float(s["est_asp_usd_k"]) * 1000.0) / 1e9
        total_rev_b += rev_b
        by_family_units_k[fam] = by_family_units_k.get(fam, 0.0) + qty_k
        by_family_rev_b[fam] = by_family_rev_b.get(fam, 0.0) + rev_b

        if s["uses_hbm"]:
            total_hbm_units_k += qty_k
            if s["region"] == "China":
                china_hbm_k += qty_k
            else:
                overseas_hbm_k += qty_k
            hbm_gb_b = (qty * float(s["memory_gb"])) / 1e9
            train_hbm_gb_b += hbm_gb_b * tr_w
            infer_hbm_gb_b += hbm_gb_b * in_w
        else:
            non_hbm_units_k += qty_k

        # Compute in ExaFLOPS (1 ExaFLOPS = 1,000 PFLOPS)
        fp4_ef = (qty * float(s["fp4_pflops"])) / 1000.0
        fp8_ef = (qty * float(s["fp8_pflops"])) / 1000.0
        bw_pbs = (qty * float(s["bandwidth_tb_s"])) / 1000.0
        pwr_gw = (qty * float(s["tdp_w"])) / 1e9

        train_units_k += qty_k * tr_w
        infer_units_k += qty_k * in_w
        train_fp4_ef += fp4_ef * tr_w
        infer_fp4_ef += fp4_ef * in_w
        train_fp8_ef += fp8_ef * tr_w
        infer_fp8_ef += fp8_ef * in_w
        train_bw_pbs += bw_pbs * tr_w
        infer_bw_pbs += bw_pbs * in_w
        train_power_gw += pwr_gw * tr_w
        infer_power_gw += pwr_gw * in_w

    total_fp4_ef = train_fp4_ef + infer_fp4_ef
    total_hbm_gb_b = train_hbm_gb_b + infer_hbm_gb_b
    total_bw_pbs = train_bw_pbs + infer_bw_pbs
    total_pwr_gw = train_power_gw + infer_power_gw
    hbm_gpu_plus_asic = by_family_units_k["merchant_gpu"] + by_family_units_k["hyperscaler_asic"]

    return {
        "hbm_units_m": round(total_hbm_units_k / 1000.0, 2),
        "overseas_hbm_units_m": round(overseas_hbm_k / 1000.0, 2),
        "china_hbm_units_m": round(china_hbm_k / 1000.0, 2),
        "non_hbm_units_m": round(non_hbm_units_k / 1000.0, 2),
        "all_units_m": round((total_hbm_units_k + non_hbm_units_k) / 1000.0, 2),
        "training_units_m": round(train_units_k / 1000.0, 2),
        "inference_units_m": round(infer_units_k / 1000.0, 2),
        "inference_unit_share_pct": round(
            (infer_units_k / (train_units_k + infer_units_k)) * 100.0, 1
        )
        if (train_units_k + infer_units_k) > 0
        else 0.0,
        "fp4_exaflops_total": round(total_fp4_ef, 0),
        "fp4_exaflops_training": round(train_fp4_ef, 0),
        "fp4_exaflops_inference": round(infer_fp4_ef, 0),
        "inference_fp4_share_pct": round((infer_fp4_ef / total_fp4_ef) * 100.0, 1)
        if total_fp4_ef > 0
        else 0.0,
        "fp8_exaflops_total": round(train_fp8_ef + infer_fp8_ef, 0),
        "hbm_consumed_gb_b": round(total_hbm_gb_b, 2),
        "hbm_training_gb_b": round(train_hbm_gb_b, 2),
        "hbm_inference_gb_b": round(infer_hbm_gb_b, 2),
        "bandwidth_added_pbs_total": round(total_bw_pbs, 0),
        "bandwidth_added_pbs_training": round(train_bw_pbs, 0),
        "bandwidth_added_pbs_inference": round(infer_bw_pbs, 0),
        "silicon_power_gw_total": round(total_pwr_gw, 2),
        "silicon_power_gw_training": round(train_power_gw, 2),
        "silicon_power_gw_inference": round(infer_power_gw, 2),
        "silicon_revenue_usd_b": round(total_rev_b, 1),
        "by_family_units_m": {k: round(v / 1000.0, 2) for k, v in by_family_units_k.items()},
        "by_family_revenue_usd_b": {k: round(v, 1) for k, v in by_family_rev_b.items()},
        "custom_asic_share_of_overseas_hbm_pct": round(
            (by_family_units_k["hyperscaler_asic"] / hbm_gpu_plus_asic) * 100.0, 1
        )
        if hbm_gpu_plus_asic > 0
        else 0.0,
    }


def compute_llm_chip_tracker(llm_cfg: dict[str, Any]) -> dict[str, Any]:
    """Compute SKU efficiency metrics, Training vs. Inference rollups, and HBM reconciliation."""
    raw_skus: list[dict[str, Any]] = llm_cfg["skus"]
    enriched_skus: list[dict[str, Any]] = []

    for s in raw_skus:
        tdp_kw = float(s["tdp_w"]) / 1000.0
        bw = float(s["bandwidth_tb_s"])
        fp4 = float(s["fp4_pflops"])
        asp_k = float(s["est_asp_usd_k"])
        q26 = float(s["shipments_2026_k"])
        q27 = float(s["shipments_2027_k"])

        enriched_skus.append(
            {
                **s,
                "yoy_2027_pct": round(((q27 / q26) - 1.0) * 100.0, 1) if q26 > 0 else 0.0,
                "rev_2026_usd_b": round((q26 * 1000.0 * asp_k * 1000.0) / 1e9, 2),
                "rev_2027_usd_b": round((q27 * 1000.0 * asp_k * 1000.0) / 1e9, 2),
                "fp4_per_kw": round(fp4 / tdp_kw, 2) if tdp_kw > 0 else 0.0,
                "bw_tb_s_per_kw": round(bw / tdp_kw, 2) if tdp_kw > 0 else 0.0,
                "usd_per_tb_s": round((asp_k * 1000.0) / bw, 0) if bw > 0 else 0.0,
                "hbm_2026_gb_m": round((q26 * 1000.0 * float(s["memory_gb"])) / 1e6, 1)
                if s["uses_hbm"]
                else 0.0,
                "hbm_2027_gb_m": round((q27 * 1000.0 * float(s["memory_gb"])) / 1e6, 1)
                if s["uses_hbm"]
                else 0.0,
            }
        )

    y2025 = _rollup_year(raw_skus, "shipments_2025_k")
    y2026 = _rollup_year(raw_skus, "shipments_2026_k")
    y2027 = _rollup_year(raw_skus, "shipments_2027_k")

    targets = llm_cfg["metadata"]["reconciliation_targets_m"]
    reconciliation = {
        "overseas_hbm_2026_diff_m": round(
            y2026["overseas_hbm_units_m"] - float(targets["overseas_hbm_2026_m"]), 3
        ),
        "overseas_hbm_2027_diff_m": round(
            y2027["overseas_hbm_units_m"] - float(targets["overseas_hbm_2027_m"]), 3
        ),
        "china_hbm_2026_diff_m": round(
            y2026["china_hbm_units_m"] - float(targets["china_domestic_2026_m"]), 3
        ),
        "china_hbm_2027_diff_m": round(
            y2027["china_hbm_units_m"] - float(targets["china_domestic_2027_m"]), 3
        ),
        "is_reconciled": (
            abs(y2026["overseas_hbm_units_m"] - float(targets["overseas_hbm_2026_m"])) < 0.05
            and abs(y2027["overseas_hbm_units_m"] - float(targets["overseas_hbm_2027_m"])) < 0.05
            and abs(y2026["china_hbm_units_m"] - float(targets["china_domestic_2026_m"])) < 0.05
            and abs(y2027["china_hbm_units_m"] - float(targets["china_domestic_2027_m"])) < 0.05
        ),
    }

    return {
        "as_of_date": llm_cfg["metadata"]["as_of_date"],
        "sku_count": len(enriched_skus),
        "rollups": {
            "y2025": y2025,
            "y2026": y2026,
            "y2027": y2027,
        },
        "reconciliation_with_conservation": reconciliation,
        "workload_benchmarks": llm_cfg["workload_benchmarks"],
        "skus": enriched_skus,
    }

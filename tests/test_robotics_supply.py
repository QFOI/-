"""Unit tests for the embodied robotics hardware supply-chain model."""

from __future__ import annotations

import copy

import pytest

from semi_osint.config import load_robotics_supply
from semi_osint.models.robotics_supply import compute_robotics_supply_chain


def _model() -> dict:
    return compute_robotics_supply_chain(load_robotics_supply())


def test_graph_counts_and_validation_fail_closed() -> None:
    model = _model()
    assert model["counts"]["node_count"] == 40
    assert model["counts"]["nodes_by_tier"] == {"0": 8, "1": 9, "2": 16, "3": 7}
    assert model["counts"]["product_count"] == 4

    broken = copy.deepcopy(load_robotics_supply())
    broken["nodes"][18]["inputs"].append("not_a_node")
    with pytest.raises(ValueError):
        compute_robotics_supply_chain(broken)

    bad_order = copy.deepcopy(load_robotics_supply())
    bad_order["nodes"][0]["inputs"] = ["m_ndfeb"]
    with pytest.raises(ValueError):
        compute_robotics_supply_chain(bad_order)

    duplicate = copy.deepcopy(load_robotics_supply())
    duplicate["products"][0]["id"] = duplicate["nodes"][0]["id"]
    with pytest.raises(ValueError):
        compute_robotics_supply_chain(duplicate)


def test_dysprosium_terbium_is_top_red_chokepoint_in_all_products() -> None:
    model = _model()
    node = next(n for n in model["nodes"] if n["id"] == "c_dy_tb")
    assert node["risk_score"] == 80.1
    assert node["risk_level"] == "red"
    assert model["headline"]["top_chokepoint"]["id"] == "c_dy_tb"
    for product in model["products"]:
        assert "c_dy_tb" in {c["node_id"] for c in product["chokepoints"]}


def test_chokepoint_exposure_matrix_values() -> None:
    model = _model()
    exposure = model["exposure_matrix"]["values"]["c_dy_tb"]
    assert exposure["p_yam"] == pytest.approx(55.81, abs=0.01)
    assert exposure["p_fr3"] == pytest.approx(22.69, abs=0.01)
    assert exposure["p_unitree_g1"] == pytest.approx(65.01, abs=0.01)
    assert exposure["p_optimus"] == pytest.approx(24.2, abs=0.01)

    products = {p["id"]: p for p in model["products"]}
    yam = products["p_yam"]
    assert all("k_harmonic" not in line["dependency_ids"] for line in yam["bom"])
    assert model["exposure_matrix"]["values"]["k_harmonic"]["p_yam"] == pytest.approx(0.0, abs=0.01)
    assert model["exposure_matrix"]["values"]["k_harmonic"]["p_fr3"] == pytest.approx(26.33, abs=0.01)


def test_bom_totals_margins_and_material_baseline() -> None:
    model = _model()
    products = {p["id"]: p for p in model["products"]}
    assert products["p_yam"]["bom_total_usd"] == pytest.approx(1720, abs=0.01)
    assert products["p_fr3"]["bom_total_usd"] == pytest.approx(17280, abs=0.01)
    assert products["p_unitree_g1"]["bom_total_usd"] == pytest.approx(7430, abs=0.01)
    assert products["p_optimus"]["bom_total_usd"] == pytest.approx(55002.0, abs=0.02)
    assert products["p_optimus"]["implied_gross_margin_pct"] is None
    assert products["p_yam"]["implied_gross_margin_pct"] == 42.6
    assert products["p_yam"]["material_baseline"]["share_of_bom_pct"] < 2.0
    assert products["p_fr3"]["material_baseline"]["share_of_bom_pct"] < 2.0


def test_policy_cliffs_and_demand_pull() -> None:
    model = _model()
    cliffs = {c["id"]: c for c in model["policy_cliffs"]}
    assert cliffs["cliff_re_oct2025_suspension"]["days_left"] == 34
    assert cliffs["cliff_re_oct2025_suspension"]["status"] == "amber"
    assert cliffs["cliff_us_ga_ge_sb"]["days_left"] == 51
    assert cliffs["cliff_us_ga_ge_sb"]["status"] == "amber"

    rows = {r["node_id"]: r for r in model["demand_pull"]["rows"]}
    assert rows["k_harmonic"]["demand"]["y2027"] == 840000
    assert rows["k_ft6"]["utilization_2027_pct"] == 166.7
    assert rows["k_roller_screw"]["utilization_2027_pct"] == 420.0


def test_signal_statuses_and_summary() -> None:
    model = _model()
    signals = {s["id"]: s for s in model["signals"]}
    assert signals["sig_ndpr"]["status"] == "green"
    assert signals["sig_dy_premium"]["status"] == "amber"
    assert signals["sig_grinder"]["status"] == "red"
    assert signals["sig_re_cliff"]["status"] == "amber"
    assert signals["sig_re_cliff"]["days_left"] == 34
    assert model["signal_summary"]["pending"] == 2

"""Embodied robotics hardware supply-chain dependency, chokepoint and BOM model."""

from __future__ import annotations

from datetime import date
from typing import Any


def _parse_date(value: str) -> date:
    return date.fromisoformat(str(value))


def compute_robotics_supply_chain(cfg: dict[str, Any]) -> dict[str, Any]:
    """Compute validated supply graph, chokepoint exposure, BOM economics and monitoring signals."""
    meta = cfg["metadata"]
    risk_cfg = cfg["risk_model"]
    weights = risk_cfg["weights"]
    levels = risk_cfg["levels"]
    as_of = _parse_date(meta["as_of_date"])

    raw_nodes = cfg["nodes"]
    raw_products = cfg["products"]
    node_ids = [n["id"] for n in raw_nodes]
    product_ids = [p["id"] for p in raw_products]
    all_graph_ids = node_ids + product_ids
    if len(all_graph_ids) != len(set(all_graph_ids)):
        raise ValueError("Duplicate robotics node or product id")
    node_by_id = {n["id"]: n for n in raw_nodes}

    for n in raw_nodes:
        for upstream in n.get("inputs", []) or []:
            if upstream not in node_by_id:
                raise ValueError(f"Unknown input node {upstream} for {n['id']}")
            if int(node_by_id[upstream]["tier"]) >= int(n["tier"]):
                raise ValueError(f"Input tier ordering violated: {upstream} -> {n['id']}")

    for p in raw_products:
        for line in p["bom"]:
            if line.get("node_id") is not None and line["node_id"] not in node_by_id:
                raise ValueError(f"Unknown BOM node {line['node_id']} for {p['id']}")

    for sig in cfg.get("signals", []):
        if sig.get("node_id") not in node_by_id:
            raise ValueError(f"Unknown signal node {sig.get('node_id')}")
    for row in cfg["humanoid_demand"]["content_per_unit"]:
        if row.get("node_id") not in node_by_id:
            raise ValueError(f"Unknown demand node {row.get('node_id')}")

    upstream_memo: dict[str, set[str]] = {}

    def upstreams(node_id: str) -> set[str]:
        if node_id in upstream_memo:
            return upstream_memo[node_id]
        result: set[str] = set()
        for upstream in node_by_id[node_id].get("inputs", []) or []:
            result.add(upstream)
            result.update(upstreams(upstream))
        upstream_memo[node_id] = result
        return result

    product_dependency_sets: dict[str, set[str]] = {}
    for p in raw_products:
        deps: set[str] = set()
        for line in p["bom"]:
            node_id = line.get("node_id")
            if node_id:
                deps.add(node_id)
                deps.update(upstreams(node_id))
        product_dependency_sets[p["id"]] = deps

    direct_downstream: dict[str, set[str]] = {n["id"]: set() for n in raw_nodes}
    for n in raw_nodes:
        for upstream in n.get("inputs", []) or []:
            direct_downstream[upstream].add(n["id"])
    for p in raw_products:
        for line in p["bom"]:
            node_id = line.get("node_id")
            if node_id:
                direct_downstream[node_id].add(p["id"])

    enriched_nodes: list[dict[str, Any]] = []
    for n in raw_nodes:
        factors = {
            "concentration": round(float(n["top3_share_pct"]), 1),
            "country": round(float(n["max_country_share_pct"]), 1),
            "substitutability": round((float(n["substitutability"]) - 1.0) / 4.0 * 100.0, 1),
            "lead_time": round(min(float(n["lead_time_weeks"]) / 52.0, 1.0) * 100.0, 1),
            "policy": round(float(n["policy_severity"]) / 3.0 * 100.0, 1),
            "tightness": round(float(n["supply_tightness"]), 1),
        }
        score = round(sum(float(weights[k]) * factors[k] for k in weights), 1)
        level = "red" if score >= float(levels["red_min"]) else "amber" if score >= float(levels["amber_min"]) else "green"
        enriched_nodes.append(
            {
                **n,
                "risk_factors": factors,
                "risk_score": score,
                "risk_level": level,
                "is_chokepoint": score >= float(risk_cfg["chokepoint_min_score"]),
                "upstream_ids": sorted(upstreams(n["id"])),
                "downstream_ids": sorted(direct_downstream[n["id"]]),
                "products_exposed": [pid for pid in product_ids if n["id"] in product_dependency_sets[pid]],
            }
        )

    edges: list[dict[str, str]] = []
    edge_keys: set[tuple[str, str]] = set()

    def add_edge(src: str, dst: str) -> None:
        key = (src, dst)
        if key not in edge_keys:
            edge_keys.add(key)
            edges.append({"from": src, "to": dst})

    for n in raw_nodes:
        for upstream in n.get("inputs", []) or []:
            add_edge(upstream, n["id"])
    for p in raw_products:
        for line in p["bom"]:
            if line.get("node_id"):
                add_edge(line["node_id"], p["id"])

    prices = cfg["commodity_prices"]
    mat_model = cfg["material_model"]
    chokepoint_nodes = sorted(
        [n for n in enriched_nodes if n["is_chokepoint"]],
        key=lambda n: (-n["risk_score"], n["id"]),
    )

    enriched_products: list[dict[str, Any]] = []
    product_exposure: dict[str, dict[str, float]] = {}
    for p in raw_products:
        lines: list[dict[str, Any]] = []
        bom_total = round(sum(float(line["qty"]) * float(line["unit_cost_usd"]) for line in p["bom"]), 2)
        for line in p["bom"]:
            line_cost = round(float(line["qty"]) * float(line["unit_cost_usd"]), 2)
            node_id = line.get("node_id")
            dependency_ids = [node_id, *sorted(upstreams(node_id))] if node_id else []
            lines.append(
                {
                    **line,
                    "line_cost_usd": line_cost,
                    "share_pct": round(line_cost / bom_total * 100.0, 2) if bom_total else 0.0,
                    "dependency_ids": dependency_ids,
                }
            )

        exposure_by_node: dict[str, float] = {}
        for n in chokepoint_nodes:
            exposure = round(
                sum(line["line_cost_usd"] / bom_total * 100.0 for line in lines if n["id"] in line["dependency_ids"]),
                2,
            ) if bom_total else 0.0
            exposure_by_node[n["id"]] = exposure

        chokepoints = [
            {
                "node_id": n["id"],
                "name": n["name"],
                "tier": n["tier"],
                "risk_score": n["risk_score"],
                "risk_level": n["risk_level"],
                "exposed_bom_share_pct": exposure_by_node[n["id"]],
            }
            for n in chokepoint_nodes
            if exposure_by_node[n["id"]] > 0
        ]
        chokepoints.sort(key=lambda x: (-x["risk_score"], -x["exposed_bom_share_pct"], x["node_id"]))
        product_exposure[p["id"]] = exposure_by_node

        intensity = p["material_intensity"]
        ndfeb_kg = float(intensity["ndfeb_kg"])
        ndpr_oxide_kg = round(ndfeb_kg * float(mat_model["ndpr_oxide_kg_per_kg_magnet"]), 4)
        dy_kg = round(ndfeb_kg * float(intensity["dy_pct_in_magnet"]) / 100.0, 4)
        dy_oxide_kg = round(dy_kg * float(mat_model["dy_oxide_kg_per_kg_dy"]), 4)
        cost_ndpr = round(ndpr_oxide_kg * float(prices["ndpr_oxide_usd_kg"]["value"]), 2)
        dy_price_key = "dy_oxide_domestic_usd_kg" if p.get("magnet_price_basis") == "domestic" else "dy_oxide_fob_usd_kg"
        cost_dy = round(dy_oxide_kg * float(prices[dy_price_key]["value"]), 2)
        cost_copper = round(float(intensity["copper_kg"]) * float(prices["copper_usd_t"]["value"]) / 1000.0, 2)
        cost_aluminum = round(float(intensity["aluminum_kg"]) * float(prices["aluminum_usd_t"]["value"]) / 1000.0, 2)
        total_material = round(cost_ndpr + cost_dy + cost_copper + cost_aluminum, 2)
        price = p.get("price_usd")

        enriched_products.append(
            {
                **p,
                "bom": lines,
                "bom_total_usd": bom_total,
                "implied_gross_margin_pct": round((float(price) - bom_total) / float(price) * 100.0, 1) if price else None,
                "chokepoints": chokepoints,
                "material_baseline": {
                    "ndpr_oxide_kg": ndpr_oxide_kg,
                    "dy_kg": dy_kg,
                    "dy_oxide_kg": dy_oxide_kg,
                    "cost_ndpr_usd": cost_ndpr,
                    "cost_dy_usd": cost_dy,
                    "cost_copper_usd": cost_copper,
                    "cost_aluminum_usd": cost_aluminum,
                    "total_usd": total_material,
                    "share_of_bom_pct": round(total_material / bom_total * 100.0, 2) if bom_total else 0.0,
                },
            }
        )

    cliffs: list[dict[str, Any]] = []
    for cliff in cfg["policy_cliffs"]:
        days_left = (_parse_date(cliff["deadline"]) - as_of).days
        cliffs.append(
            {
                **cliff,
                "days_left": days_left,
                "status": "red" if days_left <= 14 else "amber" if days_left <= 60 else "green",
            }
        )

    demand_src = cfg["humanoid_demand"]
    shipments = demand_src["shipments_units"]
    demand_rows: list[dict[str, Any]] = []
    for row in demand_src["content_per_unit"]:
        content = float(row["units_per_robot"]) * float(row["penetration_pct"]) / 100.0
        demand = {
            year: round(float(shipments[year]["value"]) * content, 0)
            for year in ("y2025", "y2026", "y2027")
        }
        capacity = row.get("disclosed_capacity")
        demand_rows.append(
            {
                **row,
                "content_per_robot": content,
                "demand": demand,
                "utilization_2027_pct": round(demand["y2027"] / float(capacity) * 100.0, 1) if capacity else None,
            }
        )

    signals: list[dict[str, Any]] = []
    summary = {"red": 0, "amber": 0, "green": 0, "pending": 0}
    for sig in cfg["signals"]:
        item = dict(sig)
        kind = sig["kind"]
        if kind == "numeric":
            value = float(sig["value"])
            status = "red" if value >= float(sig["red"]) else "amber" if value >= float(sig["amber"]) else "green"
        elif kind == "deadline":
            days_left = (_parse_date(sig["deadline"]) - as_of).days
            item["days_left"] = days_left
            status = "red" if days_left <= int(sig["red_days"]) else "amber" if days_left <= int(sig["amber_days"]) else "green"
        elif kind == "status":
            status = sig["status"]
        else:
            status = "pending"
        item["status"] = status
        signals.append(item)
        summary[status] = summary.get(status, 0) + 1

    counts = {
        "node_count": len(enriched_nodes),
        "nodes_by_tier": {str(t): sum(1 for n in enriched_nodes if int(n["tier"]) == t) for t in range(4)},
        "product_count": len(enriched_products),
        "edge_count": len(edges),
        "chokepoint_count": len(chokepoint_nodes),
        "red_count": sum(1 for n in enriched_nodes if n["risk_level"] == "red"),
        "amber_count": sum(1 for n in enriched_nodes if n["risk_level"] == "amber"),
    }
    top = max(enriched_nodes, key=lambda n: n["risk_score"])
    nearest = min(cliffs, key=lambda c: c["days_left"])

    return {
        "as_of_date": meta["as_of_date"],
        "version": meta["version"],
        "fx_cny_per_usd": meta["fx_cny_per_usd"],
        "tiers": meta["tiers"],
        "risk_model": cfg["risk_model"],
        "commodity_prices": cfg["commodity_prices"],
        "material_model": cfg["material_model"],
        "nodes": enriched_nodes,
        "edges": edges,
        "products": enriched_products,
        "exposure_matrix": {
            "node_ids": [n["id"] for n in chokepoint_nodes],
            "product_ids": product_ids,
            "values": {
                n["id"]: {
                    pid: round(product_exposure[pid].get(n["id"], 0.0), 2)
                    for pid in product_ids
                }
                for n in chokepoint_nodes
            },
        },
        "policy_cliffs": cliffs,
        "demand_pull": {
            "shipments": shipments,
            "rows": demand_rows,
        },
        "signals": signals,
        "signal_summary": summary,
        "counts": counts,
        "headline": {
            "top_chokepoint": {"id": top["id"], "name": top["name"], "risk_score": top["risk_score"]},
            "nearest_cliff": nearest,
        },
    }

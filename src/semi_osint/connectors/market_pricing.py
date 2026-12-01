"""Dimension 8b OSINT Connector: Memory Spot/Contract Spreads, Foundry & Substrate Pricing Signals."""

from __future__ import annotations

from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.http_client import SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB


@register_connector
class MarketPricingConnector(BaseConnector):
    name = "market_pricing"
    dimension = 8
    compliance_tier = ComplianceTier.B_CURATED_SNAPSHOT
    fixture_filename = "market_pricing.json"
    description = "DRAM/HBM vs NAND spot-contract spreads, TSMC/UMC/NXP price hikes & ABF substrate gap"

    async def fetch_live(self) -> list[dict[str, Any]]:
        # Commercial pricing indexes (TrendForce/DRAMeXchange) are ingested via curated snapshots/CSV imports
        raise SourceUnavailableError(
            "Curated benchmark feed (TrendForce/DRAMeXchange/SupplyICs): use replay snapshot or CSV import"
        )

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_indicators(rows)

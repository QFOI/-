"""Dimension 6 OSINT Connector: Fab Industrial Power Grid & Ultrapure Water (UPW) Constraints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.http_client import SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB

# Taipower Open Data live load JSON endpoint (Taiwan Grid Reserve & Peak Load)
TAIPOWER_LOAD_URL = "https://www.taipower.com.tw/d006/loadGraph/loadGraph/data/loadpara.json"


@register_connector
class PowerWaterConnector(BaseConnector):
    name = "power_water"
    dimension = 6
    compliance_tier = ComplianceTier.B_CURATED_SNAPSHOT
    fixture_filename = "power_water.json"
    description = "Taipower grid load & Taiwan 52 TWh semi power share, US 3nm/2nm MW & Arizona UPW limits"

    async def fetch_live(self) -> list[dict[str, Any]]:
        payload = await self.http.get_json(TAIPOWER_LOAD_URL)
        records = payload.get("records", []) if isinstance(payload, dict) else []
        if not records:
            raise SourceUnavailableError("Taipower live load JSON returned no records")

        rows = self.load_fixture()
        latest = records[0]
        as_of = datetime.now(UTC).strftime("%Y-%m-%d")
        load_mw = float(latest.get("curr_load", 0.0)) * 10.0  # 10MW units -> MW
        reserve_pct = float(latest.get("fore_peak_resv_rate", 0.0))
        rows.append(
            {
                "dimension": 6,
                "category": "power_water",
                "indicator_id": "taipower_live_grid_load_mw",
                "label": "Taipower Live System Load (MW)",
                "as_of_date": as_of,
                "value": round(load_mw, 1),
                "unit": "MW",
                "change_pct": reserve_pct,
                "status": "TIGHT" if reserve_pct < 10.0 else "NORMAL",
                "details_json": {"reserve_margin_pct": reserve_pct},
            }
        )
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_indicators(rows)

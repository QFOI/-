"""Dimension 8a OSINT Connector: Commodities, Specialty Gases, Silicon Wafers & Export Controls."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.http_client import SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB

# FRED global copper price monthly series (PCOPPUSDM) when FRED_API_KEY is configured
FRED_OBS_URL = "https://api.stlouisfed.org/fred/series/observations"


@register_connector
class CommoditiesMaterialsConnector(BaseConnector):
    name = "commodities_materials"
    dimension = 8
    compliance_tier = ComplianceTier.A_PUBLIC_KEYED
    fixture_filename = "commodities_materials.json"
    description = "Copper/Tin/Polysilicon, SEMI MSI wafers, Qatar Helium risk, T-glass/ABF & Gallium-Germanium window"

    async def fetch_live(self) -> list[dict[str, Any]]:
        api_key = self.settings.fred_api_key.strip()
        if not api_key:
            raise SourceUnavailableError("FRED_API_KEY not configured")

        params = {
            "series_id": "PCOPPUSDM",
            "api_key": api_key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 2,
        }
        payload = await self.http.get_json(FRED_OBS_URL, params=params)
        obs = payload.get("observations", [])
        if not obs:
            raise SourceUnavailableError("FRED returned no copper observations")

        latest = obs[0]
        val = float(latest["value"])
        rows = self.load_fixture()
        as_of = datetime.now(UTC).strftime("%Y-%m-%d")
        for r in rows:
            if r["indicator_id"] == "copper_world_bank_usd_t":
                r["value"] = round(val, 1)
                r["as_of_date"] = as_of
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_indicators(rows)

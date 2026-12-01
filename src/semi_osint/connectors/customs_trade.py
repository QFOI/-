"""Dimension 4 OSINT Connector: Global Customs Trade Flows & National IC Production Statistics."""

from __future__ import annotations

from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.http_client import SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB

# UN Comtrade public preview API (no key required for limited preview; full API uses subscription key)
UN_COMTRADE_PREVIEW_URL = "https://comtradeapi.un.org/public/v1/preview/C/M/HS"


@register_connector
class CustomsTradeConnector(BaseConnector):
    name = "customs_trade"
    dimension = 4
    compliance_tier = ComplianceTier.B_CURATED_SNAPSHOT
    fixture_filename = "customs_trade.json"
    description = "Korea KCS 10-day/monthly semi exports, Taiwan MOF HS8541/8542, China NBS IC units & UN Comtrade"

    async def fetch_live(self) -> list[dict[str, Any]]:
        # Query UN Comtrade public preview for Korea (410) monthly HS 8542 exports as live probe
        params = {
            "reporterCode": "410",
            "cmdCode": "8542",
            "flowCode": "X",
            "partnerCode": "0",
        }
        payload = await self.http.get_json(UN_COMTRADE_PREVIEW_URL, params=params)
        data = payload.get("data", []) if isinstance(payload, dict) else []
        if not data:
            raise SourceUnavailableError("UN Comtrade public preview returned no HS 8542 records")

        # Merge live Comtrade records with curated high-frequency Korea/Taiwan/China NBS baseline
        rows = self.load_fixture()
        latest = sorted(data, key=lambda d: str(d.get("period", "")))[-1]
        val_b = round(float(latest.get("primaryValue", 0.0)) / 1e9, 2)
        p = str(latest.get("period", "202611"))
        period_fmt = f"{p[:4]}-{p[4:6]}" if len(p) >= 6 else p
        rows.append(
            {
                "reporter": "Korea",
                "metric_code": "UN_COMTRADE_KR_HS8542_LIVE",
                "period": period_fmt,
                "value": val_b,
                "unit": "USD_B",
                "yoy_pct": None,
                "notes": "Live UN Comtrade public preview HS 8542 export value",
            }
        )
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_trade_customs(rows)

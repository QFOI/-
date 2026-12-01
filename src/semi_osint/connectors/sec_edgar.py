"""Dimension 7 OSINT Connector: SEC EDGAR XBRL CompanyFacts (US-listed semi leaders)."""

from __future__ import annotations

from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.storage.db import SemiOsintDB

SEC_COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"

# Ordered XBRL tag candidates for each standardized supply-chain financial metric
METRIC_TAG_CANDIDATES: dict[str, list[tuple[str, str]]] = {
    "revenue_usd_m": [
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "Revenues"),
        ("us-gaap", "SalesRevenueNet"),
        ("ifrs-full", "Revenue"),
    ],
    "capex_usd_m": [
        ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment"),
        ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets"),
        ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"),
    ],
    "inventory_usd_m": [
        ("us-gaap", "InventoryNet"),
        ("ifrs-full", "Inventories"),
    ],
}


def parse_sec_companyfacts(
    payload: dict[str, Any],
    *,
    cik: str,
    ticker: str,
    company_name: str,
    role: str,
) -> list[dict[str, Any]]:
    """Extract the most recent quarterly/annual fact per metric from SEC XBRL JSON."""
    facts = payload.get("facts", {})
    out: list[dict[str, Any]] = []

    for metric, candidates in METRIC_TAG_CANDIDATES.items():
        all_valid: list[dict[str, Any]] = []
        for taxonomy, tag in candidates:
            tag_obj = facts.get(taxonomy, {}).get(tag)
            if not tag_obj:
                continue
            units = tag_obj.get("units", {})
            usd_rows = units.get("USD") or []
            all_valid.extend(
                r
                for r in usd_rows
                if r.get("form") in {"10-Q", "10-K", "20-F", "6-K"}
                and r.get("end")
                and r.get("val") is not None
            )

        if all_valid:
            all_valid.sort(key=lambda r: (str(r.get("end", "")), str(r.get("filed", ""))))
            latest_entry = all_valid[-1]
        else:
            latest_entry = None

        if latest_entry:
            fp = str(latest_entry.get("fp") or "FY")
            fy = str(latest_entry.get("fy") or "")
            out.append(
                {
                    "cik": cik.zfill(10),
                    "ticker": ticker,
                    "company_name": company_name,
                    "role": role,
                    "metric": metric,
                    "period_end": str(latest_entry["end"]),
                    "fiscal_period": f"{fp}{fy}" if fy else fp,
                    "value": round(float(latest_entry["val"]) / 1e6, 2),
                    "unit": "USD_M",
                }
            )
    return out


@register_connector
class SecEdgarConnector(BaseConnector):
    name = "sec_edgar"
    dimension = 7
    compliance_tier = ComplianceTier.S_OFFICIAL_OPEN
    fixture_filename = "sec_edgar.json"
    description = "SEC EDGAR XBRL CompanyFacts (quarterly revenue, CapEx, inventory for global semi leaders)"

    async def fetch_live(self) -> list[dict[str, Any]]:
        companies = self.watchlist.get("sec_edgar", {}).get("companies", [])
        rows: list[dict[str, Any]] = []
        headers = {"User-Agent": self.settings.sec_user_agent}
        for comp in companies:
            cik10 = str(comp["cik"]).zfill(10)
            url = SEC_COMPANY_FACTS_URL.format(cik10=cik10)
            payload = await self.http.get_json(url, headers=headers)
            rows.extend(
                parse_sec_companyfacts(
                    payload,
                    cik=cik10,
                    ticker=comp["ticker"],
                    company_name=comp["name"],
                    role=comp["role"],
                )
            )
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_sec_facts(rows)

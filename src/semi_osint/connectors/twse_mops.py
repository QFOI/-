"""Dimension 5 OSINT Connector: Taiwan TWSE / TPEx Mandatory Monthly Revenue (MOPS)."""

from __future__ import annotations

from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.storage.db import SemiOsintDB

TWSE_MONTHLY_REV_URL = "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"
TPEX_MONTHLY_REV_URL = "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"


def roc_ym_to_iso(roc_ym: str) -> str:
    """Convert ROC year-month (e.g. '11510' or '115/10') to ISO 'YYYY-MM' ('2026-10')."""
    cleaned = "".join(ch for ch in str(roc_ym).strip() if ch.isdigit())
    if len(cleaned) == 5:
        roc_year = int(cleaned[:3])
        month = int(cleaned[3:5])
        return f"{roc_year + 1911:04d}-{month:02d}"
    if len(cleaned) == 4:
        roc_year = int(cleaned[:2])
        month = int(cleaned[2:4])
        return f"{roc_year + 1911:04d}-{month:02d}"
    if len(cleaned) == 6:
        return f"{cleaned[:4]}-{cleaned[4:6]}"
    return str(roc_ym)


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    text = str(val).replace(",", "").strip()
    if not text or text in {"-", "N/A", "null"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_twse_payload(
    payload: list[dict[str, Any]],
    watch_map: dict[str, dict[str, str]],
    market: str = "TWSE",
) -> list[dict[str, Any]]:
    """Normalize TWSE/TPEx JSON array rows filtered to the semiconductor watchlist."""
    rows: list[dict[str, Any]] = []
    for item in payload:
        ticker = str(item.get("公司代號") or item.get("SecuritiesCompanyCode") or "").strip()
        if ticker not in watch_map:
            continue
        meta = watch_map[ticker]
        raw_ym = item.get("資料年月") or item.get("Date") or ""
        rev_k = _to_float(item.get("營業收入-當月營收"))
        if rev_k is None:
            continue
        rows.append(
            {
                "ticker": ticker,
                "market": market,
                "company_name": meta["name"],
                "sector_role": meta["role"],
                "period_ym": roc_ym_to_iso(str(raw_ym)),
                "revenue_ntd_k": rev_k,
                "mom_pct": _to_float(item.get("營業收入-上月比較增減(%)")),
                "yoy_pct": _to_float(item.get("營業收入-去年同月增減(%)")),
                "cum_revenue_ntd_k": _to_float(item.get("累計營業收入-當月累計營收")),
            }
        )
    return rows


@register_connector
class TwseMopsConnector(BaseConnector):
    name = "twse_mops"
    dimension = 5
    compliance_tier = ComplianceTier.S_OFFICIAL_OPEN
    fixture_filename = "twse_mops.json"
    description = "Taiwan TWSE & TPEx mandatory monthly operating revenue (filed by 10th of each month)"

    async def fetch_live(self) -> list[dict[str, Any]]:
        cfg = self.watchlist.get("twse_mops", {})
        twse_map = {str(x["ticker"]): x for x in cfg.get("listed_twse", [])}
        tpex_map = {str(x["ticker"]): x for x in cfg.get("otc_tpex", [])}

        twse_data = await self.http.get_json(TWSE_MONTHLY_REV_URL)
        rows = parse_twse_payload(twse_data if isinstance(twse_data, list) else [], twse_map, "TWSE")

        # Best-effort fetch for TPEx OTC companies (Aspeed, GlobalWafers, Vanguard)
        if tpex_map:
            try:
                tpex_data = await self.http.get_json(TPEX_MONTHLY_REV_URL)
                rows.extend(
                    parse_twse_payload(
                        tpex_data if isinstance(tpex_data, list) else [], tpex_map, "TPEX"
                    )
                )
            except Exception:
                pass
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_mops_rows(rows)

"""Connector unit and HTTP mock tests (TWSE MOPS, SEC EDGAR, STAC, OpenSky, graceful fallback)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx

from semi_osint.config import Settings, load_watchlist
from semi_osint.connectors import CONNECTOR_REGISTRY
from semi_osint.connectors.air_cargo_adsb import OPENSKY_STATES_URL, AirCargoAdsbConnector
from semi_osint.connectors.maritime_ais import MaritimeAisConnector
from semi_osint.connectors.satellite_stac import CDSE_STAC_SEARCH_URL, SatelliteStacConnector
from semi_osint.connectors.sec_edgar import SEC_COMPANY_FACTS_URL, SecEdgarConnector
from semi_osint.connectors.twse_mops import (
    TPEX_MONTHLY_REV_URL,
    TWSE_MONTHLY_REV_URL,
    TwseMopsConnector,
    roc_ym_to_iso,
)
from semi_osint.http_client import RateLimitedHttpClient
from semi_osint.storage.db import SemiOsintDB


def test_all_10_connectors_registered() -> None:
    assert len(CONNECTOR_REGISTRY) == 10
    expected = {
        "satellite_stac",
        "maritime_ais",
        "air_cargo_adsb",
        "customs_trade",
        "twse_mops",
        "power_water",
        "sec_edgar",
        "commodities_materials",
        "market_pricing",
        "telemetry_alt",
    }
    assert set(CONNECTOR_REGISTRY.keys()) == expected


def test_roc_calendar_conversion() -> None:
    assert roc_ym_to_iso("11510") == "2026-10"
    assert roc_ym_to_iso("115/11") == "2026-11"
    assert roc_ym_to_iso("9912") == "2010-12"
    assert roc_ym_to_iso("202611") == "2026-11"


@pytest.mark.asyncio
async def test_twse_mops_live_mock_and_replay_fallback(tmp_path: Path) -> None:
    db = SemiOsintDB(tmp_path / "test.sqlite")
    settings = Settings(SEMI_OSINT_DB_PATH=str(tmp_path / "test.sqlite"))
    watchlist = load_watchlist()

    with respx.mock(assert_all_called=False) as mock:
        mock.get(TWSE_MONTHLY_REV_URL).mock(
            return_value=httpx.Response(
                200,
                json=[
                    {
                        "資料年月": "11511",
                        "公司代號": "2330",
                        "營業收入-當月營收": "355000000",
                        "營業收入-上月比較增減(%)": "4.2",
                        "營業收入-去年同月增減(%)": "32.5",
                        "累計營業收入-當月累計營收": "3400000000",
                    },
                    {
                        "資料年月": "11511",
                        "公司代號": "9999",
                        "營業收入-當月營收": "100",
                    },
                ],
            )
        )
        mock.get(TPEX_MONTHLY_REV_URL).mock(return_value=httpx.Response(200, json=[]))

        async with RateLimitedHttpClient() as client:
            conn = TwseMopsConnector(settings=settings, watchlist=watchlist, http_client=client)
            res = await conn.sync(db=db, mode="live")

    assert res.status == "ok"
    assert res.source_mode == "live"
    assert res.records_ingested == 1
    latest = db.latest_mops()
    assert latest[0]["ticker"] == "2330"
    assert latest[0]["period_ym"] == "2026-11"
    assert latest[0]["revenue_ntd_k"] == 355000000.0


@pytest.mark.asyncio
async def test_sec_edgar_live_mock(tmp_path: Path) -> None:
    db = SemiOsintDB(tmp_path / "sec.sqlite")
    settings = Settings(SEMI_OSINT_DB_PATH=str(tmp_path / "sec.sqlite"))
    mini_watch = {
        "sec_edgar": {
            "companies": [
                {"cik": "0001045810", "ticker": "NVDA", "name": "NVIDIA", "role": "ai_gpu"}
            ]
        }
    }
    mock_url = SEC_COMPANY_FACTS_URL.format(cik10="0001045810")
    payload = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            {"form": "10-Q", "end": "2026-10-25", "filed": "2026-11-20", "fp": "Q3", "fy": 2027, "val": 62500000000}
                        ]
                    }
                },
                "InventoryNet": {
                    "units": {
                        "USD": [
                            {"form": "10-Q", "end": "2026-10-25", "filed": "2026-11-20", "fp": "Q3", "fy": 2027, "val": 11200000000}
                        ]
                    }
                },
            }
        }
    }
    with respx.mock() as mock:
        mock.get(mock_url).mock(return_value=httpx.Response(200, json=payload))
        async with RateLimitedHttpClient() as client:
            conn = SecEdgarConnector(settings=settings, watchlist=mini_watch, http_client=client)
            res = await conn.sync(db=db, mode="live")

    assert res.status == "ok"
    assert res.records_ingested == 2
    facts = {r["metric"]: r["value"] for r in db.latest_sec_facts()}
    assert facts["revenue_usd_m"] == 62500.0
    assert facts["inventory_usd_m"] == 11200.0


@pytest.mark.asyncio
async def test_stac_and_opensky_live_mocks(tmp_path: Path) -> None:
    db = SemiOsintDB(tmp_path / "geo.sqlite")
    settings = Settings(SEMI_OSINT_DB_PATH=str(tmp_path / "geo.sqlite"))
    mini_watch = {
        "satellite_fabs": [
            {"id": "tsmc_az", "name": "TSMC Fab 21", "operator": "TSMC", "region": "USA", "node": "N4/N3", "bbox": [-112.2, 33.7, -112.1, 33.8]}
        ],
        "air_cargo_hubs": [
            {"code": "TPE", "name": "Taipei Taoyuan", "bbox": [120.9, 24.9, 121.5, 25.3]}
        ],
    }

    with respx.mock() as mock:
        mock.post(CDSE_STAC_SEARCH_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "features": [
                        {"properties": {"datetime": "2026-11-29T18:10:00Z", "eo:cloud_cover": 4.2}},
                        {"properties": {"datetime": "2026-11-20T18:10:00Z", "eo:cloud_cover": 15.0}},
                    ]
                },
            )
        )
        mock.get(OPENSKY_STATES_URL).mock(
            return_value=httpx.Response(
                200,
                json={"states": [[None] * 8 + [False] for _ in range(48)]},
            )
        )

        async with RateLimitedHttpClient() as client:
            sat = SatelliteStacConnector(settings=settings, watchlist=mini_watch, http_client=client)
            sat_res = await sat.sync(db=db, mode="live")

            air = AirCargoAdsbConnector(settings=settings, watchlist=mini_watch, http_client=client)
            air_res = await air.sync(db=db, mode="live")

    assert sat_res.status == "ok" and sat_res.records_ingested == 1
    assert db.latest_satellite()[0]["cloud_cover_pct"] == 4.2
    assert air_res.status == "ok" and air_res.records_ingested == 1
    assert db.latest_logistics()[0]["congestion_level"] == "CRITICAL"


@pytest.mark.asyncio
async def test_auto_mode_degrades_gracefully_without_api_key(tmp_path: Path) -> None:
    db = SemiOsintDB(tmp_path / "degrade.sqlite")
    settings = Settings(SEMI_OSINT_DB_PATH=str(tmp_path / "degrade.sqlite"), AISSTREAM_API_KEY="")
    watchlist = load_watchlist()

    async with RateLimitedHttpClient() as client:
        conn = MaritimeAisConnector(settings=settings, watchlist=watchlist, http_client=client)
        res_auto = await conn.sync(db=db, mode="auto")
        res_live = await conn.sync(db=db, mode="live")

    assert res_auto.status == "degraded"
    assert res_auto.source_mode == "replay"
    assert res_auto.records_ingested >= 5

    assert res_live.status == "error"
    assert res_live.records_ingested == 0

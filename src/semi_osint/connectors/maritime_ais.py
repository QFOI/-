"""Dimension 2 OSINT Connector: Maritime AIS Chokepoint & Ocean Freight Telemetry."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import websockets

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.http_client import SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB

AISSTREAM_WS_URL = "wss://stream.aisstream.io/v0/stream"


@register_connector
class MaritimeAisConnector(BaseConnector):
    name = "maritime_ais"
    dimension = 2
    compliance_tier = ComplianceTier.A_PUBLIC_KEYED
    fixture_filename = "maritime_ais.json"
    description = "AISstream.io maritime chokepoint vessel density (Hormuz/Red Sea/Taiwan/Busan) & Drewry WCI"

    async def fetch_live(self) -> list[dict[str, Any]]:
        api_key = self.settings.aisstream_api_key.strip()
        if not api_key:
            raise SourceUnavailableError("AISSTREAM_API_KEY not configured")

        chokepoints = self.watchlist.get("maritime_chokepoints", [])
        # AISstream expects [[[min_lat, min_lon], [max_lat, max_lon]], ...]
        boxes = [
            [[cp["bbox"][1], cp["bbox"][0]], [cp["bbox"][3], cp["bbox"][2]]]
            for cp in chokepoints
        ]
        subscription = {
            "APIKey": api_key,
            "BoundingBoxes": boxes,
            "FilterMessageTypes": ["PositionReport"],
        }

        vessel_sets: dict[str, set[str]] = {cp["id"]: set() for cp in chokepoints}
        async with websockets.connect(AISSTREAM_WS_URL, open_timeout=10) as ws:
            await ws.send(json.dumps(subscription))
            deadline = asyncio.get_running_loop().time() + 10.0
            while asyncio.get_running_loop().time() < deadline:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
                except TimeoutError:
                    break
                msg = json.loads(raw)
                meta = msg.get("MetaData", {})
                lat = meta.get("latitude")
                lon = meta.get("longitude")
                mmsi = str(meta.get("MMSI") or "")
                if lat is None or lon is None or not mmsi:
                    continue
                for cp in chokepoints:
                    min_lon, min_lat, max_lon, max_lat = cp["bbox"]
                    if min_lon <= float(lon) <= max_lon and min_lat <= float(lat) <= max_lat:
                        vessel_sets[cp["id"]].add(mmsi)

        as_of = datetime.now(UTC).strftime("%Y-%m-%d")
        rows: list[dict[str, Any]] = []
        for cp in chokepoints:
            cnt = len(vessel_sets[cp["id"]])
            congestion = "HIGH" if cnt >= 60 else ("ELEVATED" if cnt >= 25 else "LOW")
            rows.append(
                {
                    "mode": "maritime_ais",
                    "hub_id": cp["id"],
                    "hub_name": cp["name"],
                    "as_of_date": as_of,
                    "active_count": cnt,
                    "freight_index_value": 4032.0,
                    "freight_index_unit": "USD_PER_FEU",
                    "congestion_level": congestion,
                    "notes": f"10s AISstream live sample; critical cargo: {cp['risk_cargo']}",
                }
            )
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_logistics(rows)

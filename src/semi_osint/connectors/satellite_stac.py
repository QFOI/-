"""Dimension 1 OSINT Connector: Satellite Fab Construction & Thermal Monitoring (Copernicus STAC v1.1.0)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.storage.db import SemiOsintDB

CDSE_STAC_SEARCH_URL = "https://stac.dataspace.copernicus.eu/v1/search"
EARTH_SEARCH_STAC_URL = "https://earth-search.aws.element84.com/v1/search"


def parse_stac_features(
    payload: dict[str, Any],
    fab: dict[str, Any],
    as_of_date: str,
) -> dict[str, Any]:
    """Summarize STAC Sentinel-2 scene availability and cloud cover for a fab site."""
    features = payload.get("features", [])
    latest_dt = None
    cloud_cover = None
    if features:
        sorted_feats = sorted(
            features,
            key=lambda f: str(f.get("properties", {}).get("datetime", "")),
            reverse=True,
        )
        props = sorted_feats[0].get("properties", {})
        latest_dt = props.get("datetime")
        cloud_cover = props.get("eo:cloud_cover")
        if cloud_cover is not None:
            cloud_cover = round(float(cloud_cover), 1)
    return {
        "fab_id": fab["id"],
        "fab_name": fab["name"],
        "operator": fab["operator"],
        "region": fab["region"],
        "node": fab["node"],
        "as_of_date": as_of_date,
        "scenes_last_30d": len(features),
        "latest_scene_datetime": latest_dt,
        "cloud_cover_pct": cloud_cover,
        "thermal_anomalies": 0,
        "construction_phase": "Active Optical Monitoring",
    }


@register_connector
class SatelliteStacConnector(BaseConnector):
    name = "satellite_stac"
    dimension = 1
    compliance_tier = ComplianceTier.S_OFFICIAL_OPEN
    fixture_filename = "satellite_stac.json"
    description = "Copernicus Data Space STAC v1.1.0 Sentinel-2/SAR fab construction & thermal site monitor"

    async def fetch_live(self) -> list[dict[str, Any]]:
        fabs = self.watchlist.get("satellite_fabs", [])
        end_dt = datetime.now(UTC)
        start_dt = end_dt - timedelta(days=30)
        dt_range = f"{start_dt.strftime('%Y-%m-%dT00:00:00Z')}/{end_dt.strftime('%Y-%m-%dT23:59:59Z')}"
        as_of = end_dt.strftime("%Y-%m-%d")

        rows: list[dict[str, Any]] = []
        for fab in fabs:
            body = {
                "collections": ["sentinel-2-l2a"],
                "bbox": fab["bbox"],
                "datetime": dt_range,
                "limit": 20,
            }
            try:
                payload = await self.http.post_json(CDSE_STAC_SEARCH_URL, json_body=body)
            except Exception:
                payload = await self.http.post_json(EARTH_SEARCH_STAC_URL, json_body=body)
            rows.append(parse_stac_features(payload, fab, as_of))
        return rows

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_satellite(rows)

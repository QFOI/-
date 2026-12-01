"""Dimensions 9 & 10 OSINT Connector: Cloud GPU Lead Times, Optical Modules, Teardowns & End-Device Telemetry."""

from __future__ import annotations

from typing import Any

from semi_osint.connectors.base import BaseConnector, ComplianceTier, register_connector
from semi_osint.http_client import SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB


@register_connector
class TelemetryAltConnector(BaseConnector):
    name = "telemetry_alt"
    dimension = 9
    compliance_tier = ComplianceTier.B_CURATED_SNAPSHOT
    fixture_filename = "telemetry_alt.json"
    description = "Cloud GPU lead-time telemetry, 800G/1.6T optics, Kirin 9050/SMIC N+3 teardowns & IDC/Counterpoint shipments"

    async def fetch_live(self) -> list[dict[str, Any]]:
        raise SourceUnavailableError(
            "Curated alternative telemetry feed (Ancapex/TechInsights/IDC/Counterpoint): using verified snapshot"
        )

    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        return db.upsert_indicators(rows)

"""Unified BaseConnector protocol and plugin registry for all 10 OSINT dimensions."""

from __future__ import annotations

import json
import uuid
from abc import ABC, abstractmethod
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from semi_osint.config import Settings
from semi_osint.http_client import RateLimitedHttpClient, SourceUnavailableError
from semi_osint.storage.db import SemiOsintDB, utc_now_iso

RunMode = Literal["auto", "live", "replay"]


class ComplianceTier(StrEnum):
    S_OFFICIAL_OPEN = "S"       # Official keyless open API (TWSE/SEC/CDSE STAC/WorldBank)
    A_PUBLIC_KEYED = "A"        # Free API key or account tier (AISstream/OpenSky/FIRMS/FRED)
    B_CURATED_SNAPSHOT = "B"    # Verified public filings / statistical briefings replay & import


class ConnectorResult(BaseModel):
    run_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    connector_name: str
    dimension: int
    compliance_tier: ComplianceTier
    source_mode: Literal["live", "replay"]
    status: Literal["ok", "degraded", "error"]
    records_ingested: int
    message: str
    fetched_at: str = Field(default_factory=utc_now_iso)


class BaseConnector(ABC):
    """Abstract base class for every semiconductor OSINT connector."""

    name: str
    dimension: int
    compliance_tier: ComplianceTier
    fixture_filename: str
    description: str

    def __init__(
        self,
        *,
        settings: Settings,
        watchlist: dict[str, Any],
        http_client: RateLimitedHttpClient,
    ) -> None:
        self.settings = settings
        self.watchlist = watchlist
        self.http = http_client

    def load_fixture(self) -> list[dict[str, Any]]:
        path: Path = self.settings.fixtures_dir / self.fixture_filename
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return list(data) if isinstance(data, list) else data.get("records", [])

    @abstractmethod
    async def fetch_live(self) -> list[dict[str, Any]]:
        """Fetch live normalized rows from upstream OSINT source."""

    @abstractmethod
    def persist(self, db: SemiOsintDB, rows: list[dict[str, Any]]) -> int:
        """Persist normalized rows idempotently to SQLite."""

    async def sync(self, db: SemiOsintDB, mode: RunMode = "auto") -> ConnectorResult:
        """Run connector with explicit live/auto/replay provenance tracking."""
        now = utc_now_iso()
        source_mode: Literal["live", "replay"] = "replay"
        status: Literal["ok", "degraded", "error"] = "ok"
        message = ""
        rows: list[dict[str, Any]] = []

        if mode == "replay":
            rows = self.load_fixture()
            for r in rows:
                r["source_mode"] = "replay"
                r["fetched_at"] = now
            message = f"Loaded verified replay fixture ({self.fixture_filename})"
        else:
            try:
                rows = await self.fetch_live()
                if not rows:
                    raise SourceUnavailableError("Live endpoint returned 0 matching records")
                source_mode = "live"
                for r in rows:
                    r["source_mode"] = "live"
                    r["fetched_at"] = now
                message = f"Live ingestion succeeded ({len(rows)} records)"
            except Exception as exc:
                if mode == "live":
                    result = ConnectorResult(
                        connector_name=self.name,
                        dimension=self.dimension,
                        compliance_tier=self.compliance_tier,
                        source_mode="live",
                        status="error",
                        records_ingested=0,
                        message=f"Live mode failed: {exc}",
                        fetched_at=now,
                    )
                    db.record_connector_run(**result.model_dump())
                    return result
                rows = self.load_fixture()
                source_mode = "replay"
                status = "degraded"
                for r in rows:
                    r["source_mode"] = "replay"
                    r["fetched_at"] = now
                message = f"Live unavailable ({exc}); degraded cleanly to verified replay snapshot"

        ingested = self.persist(db, rows)
        result = ConnectorResult(
            connector_name=self.name,
            dimension=self.dimension,
            compliance_tier=self.compliance_tier,
            source_mode=source_mode,
            status=status,
            records_ingested=ingested,
            message=message,
            fetched_at=now,
        )
        db.record_connector_run(**result.model_dump())
        return result


CONNECTOR_REGISTRY: dict[str, type[BaseConnector]] = {}


def register_connector(cls: type[BaseConnector]) -> type[BaseConnector]:
    CONNECTOR_REGISTRY[cls.name] = cls
    return cls

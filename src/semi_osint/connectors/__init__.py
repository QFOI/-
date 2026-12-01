"""Import all 10 OSINT dimension connectors so they register in CONNECTOR_REGISTRY."""

from . import (  # noqa: F401
    air_cargo_adsb,
    commodities_materials,
    customs_trade,
    maritime_ais,
    market_pricing,
    power_water,
    satellite_stac,
    sec_edgar,
    telemetry_alt,
    twse_mops,
)
from .base import CONNECTOR_REGISTRY, BaseConnector, ComplianceTier, ConnectorResult, RunMode

__all__ = [
    "CONNECTOR_REGISTRY",
    "BaseConnector",
    "ComplianceTier",
    "ConnectorResult",
    "RunMode",
]

"""Configuration loading for semi-osint."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def find_project_root() -> Path:
    """Resolve repository root containing config/ directory."""
    cwd = Path.cwd()
    for candidate in [cwd, *cwd.parents]:
        if (candidate / "config" / "watchlist.yaml").exists():
            return candidate
    pkg_root = Path(__file__).resolve().parents[2]
    if (pkg_root / "config" / "watchlist.yaml").exists():
        return pkg_root
    return cwd


class Settings(BaseSettings):
    """Runtime settings populated from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sec_user_agent: str = Field(
        default="SemiOSINT-Research research@example.com",
        alias="SEC_USER_AGENT",
    )
    aisstream_api_key: str = Field(default="", alias="AISSTREAM_API_KEY")
    opensky_username: str = Field(default="", alias="OPENSKY_USERNAME")
    opensky_password: str = Field(default="", alias="OPENSKY_PASSWORD")
    nasa_firms_map_key: str = Field(default="", alias="NASA_FIRMS_MAP_KEY")
    fred_api_key: str = Field(default="", alias="FRED_API_KEY")
    alert_webhook_url: str = Field(default="", alias="SEMI_ALERT_WEBHOOK_URL")
    db_path: str = Field(default="data/semi_osint.sqlite", alias="SEMI_OSINT_DB_PATH")
    http_timeout_seconds: float = 6.0

    @property
    def root_dir(self) -> Path:
        return find_project_root()

    @property
    def resolved_db_path(self) -> Path:
        path = Path(self.db_path)
        return path if path.is_absolute() else self.root_dir / path

    @property
    def fixtures_dir(self) -> Path:
        return self.root_dir / "data" / "fixtures"

    @property
    def history_dir(self) -> Path:
        return self.root_dir / "data" / "history"

    @property
    def reports_dir(self) -> Path:
        return self.root_dir / "data" / "reports"

    @property
    def docs_dir(self) -> Path:
        return self.root_dir / "docs"


def load_yaml_config(filename: str, root: Path | None = None) -> dict[str, Any]:
    """Load a YAML configuration file from `config/`."""
    base = root or find_project_root()
    path = base / "config" / filename
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_watchlist(root: Path | None = None) -> dict[str, Any]:
    return load_yaml_config("watchlist.yaml", root=root)


def load_baselines(root: Path | None = None) -> dict[str, Any]:
    return load_yaml_config("baselines_2026_2027.yaml", root=root)


def load_llm_chips(root: Path | None = None) -> dict[str, Any]:
    return load_yaml_config("llm_chips_2026_2027.yaml", root=root)


def load_robotics_supply(root: Path | None = None) -> dict[str, Any]:
    return load_yaml_config("robotics_supply_chain_2026_2027.yaml", root=root)

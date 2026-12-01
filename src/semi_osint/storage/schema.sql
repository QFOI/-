-- ==============================================================================
-- semi-osint Point-in-Time SQLite Schema
-- Tracks ingestion provenance (source_mode: live|replay), timestamps, and
-- normalized semiconductor supply-chain observations across all 10 OSINT dims.
-- ==============================================================================

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS connector_runs (
    run_id TEXT PRIMARY KEY,
    connector_name TEXT NOT NULL,
    dimension INTEGER NOT NULL,
    compliance_tier TEXT NOT NULL,
    source_mode TEXT NOT NULL,         -- 'live' | 'replay'
    status TEXT NOT NULL,              -- 'ok' | 'degraded' | 'error'
    records_ingested INTEGER DEFAULT 0,
    message TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mops_monthly_revenue (
    ticker TEXT NOT NULL,
    market TEXT NOT NULL,              -- 'TWSE' | 'TPEX'
    company_name TEXT NOT NULL,
    sector_role TEXT NOT NULL,         -- foundry|osat|test|ai_server_odm|substrate|bmc|wafer|memory|ic_design
    period_ym TEXT NOT NULL,           -- YYYY-MM
    revenue_ntd_k REAL NOT NULL,
    mom_pct REAL,
    yoy_pct REAL,
    cum_revenue_ntd_k REAL,
    source_mode TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (ticker, period_ym)
);

CREATE TABLE IF NOT EXISTS sec_facts (
    cik TEXT NOT NULL,
    ticker TEXT NOT NULL,
    company_name TEXT NOT NULL,
    role TEXT NOT NULL,
    metric TEXT NOT NULL,              -- revenue_usd_m | capex_usd_m | inventory_usd_m | purchase_commitments_usd_m
    period_end TEXT NOT NULL,          -- YYYY-MM-DD
    fiscal_period TEXT NOT NULL,       -- e.g. Q2FY27, Q3FY26, FY2025
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    source_mode TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (cik, metric, period_end, fiscal_period)
);

CREATE TABLE IF NOT EXISTS trade_customs (
    reporter TEXT NOT NULL,            -- Korea | Taiwan | China_NBS | Global
    metric_code TEXT NOT NULL,         -- e.g. KR_SEMI_EXPORTS_MONTHLY, TW_HS8541_8542, CN_NBS_IC_UNITS
    period TEXT NOT NULL,              -- YYYY-MM or YYYY-H1
    value REAL NOT NULL,
    unit TEXT NOT NULL,                -- USD_B | BILLION_UNITS
    yoy_pct REAL,
    notes TEXT,
    source_mode TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (reporter, metric_code, period)
);

CREATE TABLE IF NOT EXISTS logistics_telemetry (
    mode TEXT NOT NULL,                -- maritime_ais | air_cargo_adsb
    hub_id TEXT NOT NULL,              -- hormuz | bab_el_mandeb | TPE | ICN | PHX ...
    hub_name TEXT NOT NULL,
    as_of_date TEXT NOT NULL,          -- YYYY-MM-DD
    active_count INTEGER NOT NULL,     -- vessels in chokepoint or cargo aircraft near hub
    freight_index_value REAL,          -- e.g. WCI $/FEU or Drewry Air $/kg
    freight_index_unit TEXT,
    congestion_level TEXT NOT NULL,    -- LOW | ELEVATED | HIGH | CRITICAL
    notes TEXT,
    source_mode TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (mode, hub_id, as_of_date)
);

CREATE TABLE IF NOT EXISTS satellite_observations (
    fab_id TEXT NOT NULL,
    fab_name TEXT NOT NULL,
    operator TEXT NOT NULL,
    region TEXT NOT NULL,
    node TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    scenes_last_30d INTEGER NOT NULL,
    latest_scene_datetime TEXT,
    cloud_cover_pct REAL,
    thermal_anomalies INTEGER DEFAULT 0,
    construction_phase TEXT,
    source_mode TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (fab_id, as_of_date)
);

CREATE TABLE IF NOT EXISTS indicator_observations (
    dimension INTEGER NOT NULL,        -- 6 (power/water), 8 (commodities/pricing), 9/10 (telemetry)
    category TEXT NOT NULL,            -- power_water | commodity | market_pricing | alt_telemetry
    indicator_id TEXT NOT NULL,
    label TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    change_pct REAL,
    status TEXT NOT NULL,              -- NORMAL | TIGHT | CRITICAL | REVERSAL
    details_json TEXT,
    source_mode TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (category, indicator_id, as_of_date)
);

CREATE TABLE IF NOT EXISTS reconciliation_runs (
    run_id TEXT PRIMARY KEY,
    as_of_date TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts_log (
    alert_id TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    severity TEXT NOT NULL,            -- CRITICAL | WARNING | WATCH | OK
    domain TEXT NOT NULL,              -- memory | ai_compute | geopolitics | logistics | mops
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    metric_value TEXT,
    threshold_rule TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (alert_id, as_of_date)
);

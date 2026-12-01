"""SQLite database access and idempotent point-in-time UPSERT helpers."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


class SemiOsintDB:
    """Thin, deterministic SQLite persistence layer for semi-osint."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        schema_file = Path(__file__).with_name("schema.sql")
        sql = schema_file.read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.executescript(sql)

    def record_connector_run(
        self,
        *,
        run_id: str,
        connector_name: str,
        dimension: int,
        compliance_tier: str,
        source_mode: str,
        status: str,
        records_ingested: int,
        message: str,
        fetched_at: str | None = None,
    ) -> None:
        ts = fetched_at or utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO connector_runs
                (run_id, connector_name, dimension, compliance_tier, source_mode, status,
                 records_ingested, message, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    connector_name,
                    dimension,
                    compliance_tier,
                    source_mode,
                    status,
                    records_ingested,
                    message,
                    ts,
                ),
            )

    def upsert_mops_rows(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO mops_monthly_revenue
                (ticker, market, company_name, sector_role, period_ym, revenue_ntd_k,
                 mom_pct, yoy_pct, cum_revenue_ntd_k, source_mode, fetched_at)
                VALUES (:ticker, :market, :company_name, :sector_role, :period_ym, :revenue_ntd_k,
                        :mom_pct, :yoy_pct, :cum_revenue_ntd_k, :source_mode, :fetched_at)
                """,
                rows,
            )
        return len(rows)

    def upsert_sec_facts(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO sec_facts
                (cik, ticker, company_name, role, metric, period_end, fiscal_period,
                 value, unit, source_mode, fetched_at)
                VALUES (:cik, :ticker, :company_name, :role, :metric, :period_end, :fiscal_period,
                        :value, :unit, :source_mode, :fetched_at)
                """,
                rows,
            )
        return len(rows)

    def upsert_trade_customs(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO trade_customs
                (reporter, metric_code, period, value, unit, yoy_pct, notes, source_mode, fetched_at)
                VALUES (:reporter, :metric_code, :period, :value, :unit, :yoy_pct, :notes,
                        :source_mode, :fetched_at)
                """,
                rows,
            )
        return len(rows)

    def upsert_logistics(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO logistics_telemetry
                (mode, hub_id, hub_name, as_of_date, active_count, freight_index_value,
                 freight_index_unit, congestion_level, notes, source_mode, fetched_at)
                VALUES (:mode, :hub_id, :hub_name, :as_of_date, :active_count, :freight_index_value,
                        :freight_index_unit, :congestion_level, :notes, :source_mode, :fetched_at)
                """,
                rows,
            )
        return len(rows)

    def upsert_satellite(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO satellite_observations
                (fab_id, fab_name, operator, region, node, as_of_date, scenes_last_30d,
                 latest_scene_datetime, cloud_cover_pct, thermal_anomalies,
                 construction_phase, source_mode, fetched_at)
                VALUES (:fab_id, :fab_name, :operator, :region, :node, :as_of_date, :scenes_last_30d,
                        :latest_scene_datetime, :cloud_cover_pct, :thermal_anomalies,
                        :construction_phase, :source_mode, :fetched_at)
                """,
                rows,
            )
        return len(rows)

    def upsert_indicators(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        normalized = []
        for row in rows:
            item = dict(row)
            details = item.get("details_json")
            if isinstance(details, (dict, list)):
                item["details_json"] = json.dumps(details, ensure_ascii=False)
            elif details is None:
                item["details_json"] = "{}"
            normalized.append(item)
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO indicator_observations
                (dimension, category, indicator_id, label, as_of_date, value, unit,
                 change_pct, status, details_json, source_mode, fetched_at)
                VALUES (:dimension, :category, :indicator_id, :label, :as_of_date, :value, :unit,
                        :change_pct, :status, :details_json, :source_mode, :fetched_at)
                """,
                normalized,
            )
        return len(normalized)

    def save_reconciliation(self, *, run_id: str, as_of_date: str, payload: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO reconciliation_runs (run_id, as_of_date, payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (run_id, as_of_date, json.dumps(payload, ensure_ascii=False), utc_now_iso()),
            )

    def upsert_alerts(self, alerts: list[dict[str, Any]]) -> int:
        if not alerts:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO alerts_log
                (alert_id, as_of_date, severity, domain, title, summary,
                 metric_value, threshold_rule, created_at)
                VALUES (:alert_id, :as_of_date, :severity, :domain, :title, :summary,
                        :metric_value, :threshold_rule, :created_at)
                """,
                alerts,
            )
        return len(alerts)

    def fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def latest_connector_runs(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            """
            SELECT c.*
            FROM connector_runs c
            INNER JOIN (
                SELECT connector_name, MAX(fetched_at) AS max_ts
                FROM connector_runs
                GROUP BY connector_name
            ) latest
            ON c.connector_name = latest.connector_name AND c.fetched_at = latest.max_ts
            ORDER BY c.dimension ASC, c.connector_name ASC
            """
        )

    def latest_mops(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            """
            SELECT m.*
            FROM mops_monthly_revenue m
            INNER JOIN (
                SELECT ticker, MAX(period_ym) AS max_p
                FROM mops_monthly_revenue
                GROUP BY ticker
            ) latest
            ON m.ticker = latest.ticker AND m.period_ym = latest.max_p
            ORDER BY m.revenue_ntd_k DESC
            """
        )

    def latest_sec_facts(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            """
            SELECT s.*
            FROM sec_facts s
            INNER JOIN (
                SELECT cik, metric, MAX(period_end) AS max_d
                FROM sec_facts
                GROUP BY cik, metric
            ) latest
            ON s.cik = latest.cik AND s.metric = latest.metric AND s.period_end = latest.max_d
            ORDER BY s.ticker ASC, s.metric ASC
            """
        )

    def latest_trade_customs(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            "SELECT * FROM trade_customs ORDER BY period DESC, reporter ASC"
        )

    def latest_logistics(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            """
            SELECT l.*
            FROM logistics_telemetry l
            INNER JOIN (
                SELECT mode, hub_id, MAX(as_of_date) AS max_d
                FROM logistics_telemetry
                GROUP BY mode, hub_id
            ) latest
            ON l.mode = latest.mode AND l.hub_id = latest.hub_id AND l.as_of_date = latest.max_d
            ORDER BY l.mode ASC, l.hub_id ASC
            """
        )

    def latest_satellite(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            """
            SELECT s.*
            FROM satellite_observations s
            INNER JOIN (
                SELECT fab_id, MAX(as_of_date) AS max_d
                FROM satellite_observations
                GROUP BY fab_id
            ) latest
            ON s.fab_id = latest.fab_id AND s.as_of_date = latest.max_d
            ORDER BY s.region ASC, s.fab_id ASC
            """
        )

    def latest_indicators(self, category: str | None = None) -> list[dict[str, Any]]:
        if category:
            rows = self.fetch_all(
                """
                SELECT i.*
                FROM indicator_observations i
                INNER JOIN (
                    SELECT category, indicator_id, MAX(as_of_date) AS max_d
                    FROM indicator_observations
                    WHERE category = ?
                    GROUP BY category, indicator_id
                ) latest
                ON i.category = latest.category AND i.indicator_id = latest.indicator_id
                   AND i.as_of_date = latest.max_d
                ORDER BY i.indicator_id ASC
                """,
                (category,),
            )
        else:
            rows = self.fetch_all(
                """
                SELECT i.*
                FROM indicator_observations i
                INNER JOIN (
                    SELECT category, indicator_id, MAX(as_of_date) AS max_d
                    FROM indicator_observations
                    GROUP BY category, indicator_id
                ) latest
                ON i.category = latest.category AND i.indicator_id = latest.indicator_id
                   AND i.as_of_date = latest.max_d
                ORDER BY i.dimension ASC, i.category ASC, i.indicator_id ASC
                """
            )
        for row in rows:
            try:
                row["details"] = json.loads(row.get("details_json") or "{}")
            except ValueError:
                row["details"] = {}
        return rows

    def latest_alerts(self) -> list[dict[str, Any]]:
        return self.fetch_all(
            """
            SELECT * FROM alerts_log
            WHERE as_of_date = (SELECT MAX(as_of_date) FROM alerts_log)
            ORDER BY
                CASE severity
                    WHEN 'CRITICAL' THEN 1
                    WHEN 'WARNING' THEN 2
                    WHEN 'WATCH' THEN 3
                    ELSE 4
                END,
                alert_id ASC
            """
        )

    def table_counts(self) -> dict[str, int]:
        tables = [
            "connector_runs",
            "mops_monthly_revenue",
            "sec_facts",
            "trade_customs",
            "logistics_telemetry",
            "satellite_observations",
            "indicator_observations",
            "reconciliation_runs",
            "alerts_log",
        ]
        counts: dict[str, int] = {}
        with self._connect() as conn:
            for tbl in tables:
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        return counts

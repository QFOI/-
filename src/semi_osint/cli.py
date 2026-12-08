"""Typer CLI entry point for semi-osint global semiconductor supply chain engine."""

from __future__ import annotations

import asyncio
import functools
import http.server
import socketserver
import uuid
from pathlib import Path
from typing import Any

import httpx
import typer
from rich.console import Console
from rich.table import Table

from semi_osint.config import (
    Settings,
    load_baselines,
    load_llm_chips,
    load_robotics_supply,
    load_watchlist,
)
from semi_osint.connectors import CONNECTOR_REGISTRY, ConnectorResult, RunMode
from semi_osint.dashboard.builder import build_dashboard_snapshot
from semi_osint.http_client import RateLimitedHttpClient
from semi_osint.models.alerts import AlertItem, evaluate_alerts, render_markdown_brief
from semi_osint.models.china_ecosystem import compute_china_ecosystem
from semi_osint.models.conservation import compute_full_conservation_snapshot
from semi_osint.models.llm_compute import compute_llm_chip_tracker
from semi_osint.models.memory_divergence import compute_memory_divergence
from semi_osint.models.robotics_supply import compute_robotics_supply_chain
from semi_osint.storage.db import SemiOsintDB

app = typer.Typer(
    name="semi-osint",
    help="Global Semiconductor Supply Chain OSINT Engine, Physical Conservation Models & Dashboard.",
    no_args_is_help=True,
)
console = Console()


def _init_runtime(db_override: str | None = None) -> tuple[Settings, SemiOsintDB, dict[str, Any], dict[str, Any]]:
    settings = Settings()
    if db_override:
        settings.db_path = db_override
    db = SemiOsintDB(settings.resolved_db_path)
    watchlist = load_watchlist(root=settings.root_dir)
    baselines = load_baselines(root=settings.root_dir)
    return settings, db, watchlist, baselines


async def _run_sync_async(
    *,
    settings: Settings,
    db: SemiOsintDB,
    watchlist: dict[str, Any],
    mode: RunMode,
    selected: list[str] | None,
) -> list[ConnectorResult]:
    names = selected or sorted(
        CONNECTOR_REGISTRY.keys(),
        key=lambda n: (CONNECTOR_REGISTRY[n].dimension, n),
    )
    unknown = [n for n in names if n not in CONNECTOR_REGISTRY]
    if unknown:
        raise typer.BadParameter(
            f"Unknown connector(s): {', '.join(unknown)}. "
            f"Valid: {', '.join(sorted(CONNECTOR_REGISTRY.keys()))}"
        )

    async with RateLimitedHttpClient(timeout=settings.http_timeout_seconds, max_retries=1) as client:
        tasks = [
            CONNECTOR_REGISTRY[name](settings=settings, watchlist=watchlist, http_client=client).sync(
                db=db, mode=mode
            )
            for name in names
        ]
        results = list(await asyncio.gather(*tasks))
    return results


async def _send_webhook(webhook_url: str, as_of_date: str, alerts: list[AlertItem]) -> bool:
    payload = {
        "text": f"[semi-osint {as_of_date}] {len(alerts)} active semiconductor supply chain alerts",
        "as_of_date": as_of_date,
        "alerts": [a.model_dump() for a in alerts],
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(webhook_url, json=payload)
            return resp.status_code < 400
    except Exception:
        return False


def _print_connector_table(results: list[ConnectorResult]) -> None:
    table = Table(title="10-Dimension Semiconductor OSINT Sync Results")
    table.add_column("Dim", justify="center", style="cyan")
    table.add_column("Connector", style="bold")
    table.add_column("Tier", justify="center")
    table.add_column("Mode", justify="center")
    table.add_column("Status", justify="center")
    table.add_column("Rows", justify="right")
    table.add_column("Details")

    for r in results:
        status_style = {"ok": "green", "degraded": "yellow", "error": "red"}.get(r.status, "white")
        table.add_row(
            f"D{r.dimension}",
            r.connector_name,
            r.compliance_tier.value,
            r.source_mode,
            f"[{status_style}]{r.status}[/{status_style}]",
            str(r.records_ingested),
            r.message,
        )
    console.print(table)


@app.command()
def sync(
    mode: str = typer.Option("auto", "--mode", "-m", help="Ingestion mode: auto | live | replay"),
    only: str | None = typer.Option(
        None, "--only", help="Comma-separated connector names to run (default: all 10)"
    ),
    db_path: str | None = typer.Option(None, "--db", help="Override SQLite database path"),
) -> None:
    """Ingest semiconductor OSINT data across all 10 dimensions into SQLite."""
    if mode not in {"auto", "live", "replay"}:
        raise typer.BadParameter("mode must be one of: auto, live, replay")
    settings, db, watchlist, _ = _init_runtime(db_path)
    selected = [s.strip() for s in only.split(",") if s.strip()] if only else None
    results = asyncio.run(
        _run_sync_async(
            settings=settings,
            db=db,
            watchlist=watchlist,
            mode=mode,  # type: ignore[arg-type]
            selected=selected,
        )
    )
    _print_connector_table(results)


@app.command()
def reconcile(
    db_path: str | None = typer.Option(None, "--db", help="Override SQLite database path"),
) -> None:
    """Run 4-way physical conservation, memory divergence, and China ecosystem models."""
    settings, db, _, baselines = _init_runtime(db_path)
    llm_cfg = load_llm_chips(root=settings.root_dir)
    robotics_cfg = load_robotics_supply(root=settings.root_dir)
    conservation = compute_full_conservation_snapshot(baselines)
    memory_div = compute_memory_divergence(baselines)
    china_eco = compute_china_ecosystem(baselines)
    llm_compute = compute_llm_chip_tracker(llm_cfg)
    robotics_supply = compute_robotics_supply_chain(robotics_cfg)

    run_id = uuid.uuid4().hex[:12]
    payload = {
        "conservation": conservation,
        "memory_divergence": memory_div,
        "china_ecosystem": china_eco,
        "llm_compute": llm_compute,
        "robotics_supply": robotics_supply,
    }
    db.save_reconciliation(
        run_id=run_id,
        as_of_date=conservation["as_of_date"],
        payload=payload,
    )

    wsts = conservation["wsts_reconciliation"]
    si26 = conservation["silicon_conservation"]["y2026"]
    ai26 = conservation["ai_reconciliation"]["y2026"]
    ai27 = conservation["ai_reconciliation"]["y2027"]
    units = conservation["unit_ledger"]["totals"]
    llm26 = llm_compute["rollups"]["y2026"]
    llm27 = llm_compute["rollups"]["y2027"]

    table = Table(title=f"Physical Conservation Reconciliation (run={run_id}, as_of={conservation['as_of_date']})")
    table.add_column("Domain", style="cyan")
    table.add_column("2026E")
    table.add_column("2027E Forecast")
    table.add_column("Key Physical Signal")

    table.add_row(
        "WSTS Global Revenue",
        f"${wsts['total_2026_b']:,.1f}B (+{wsts['implied_yoy_2026_pct']}%)",
        f"${wsts['total_2027_b']:,.1f}B (+{wsts['implied_yoy_2027_pct']}%)",
        "Great Divergence: Price/Mix >> Unit Volume",
    )
    table.add_row(
        "SEMI Silicon Area & Poly",
        f"{si26['msi']:,.0f} MSI ({si26['eg_polysilicon_mt']:,.0f} MT Poly)",
        f"{conservation['silicon_conservation']['y2027']['msi']:,.0f} MSI",
        f"2026 Implied Prime Util: {si26['implied_prime_wafer_util_pct']}%",
    )
    table.add_row(
        "Global Physical Units",
        f"{units['y2026_b']:,.2f}B units (${units['blended_asp_2026_usd']} ASP)",
        f"{units['y2027_b']:,.2f}B units (${units['blended_asp_2027_usd']} ASP)",
        f"IC {units['ic_2026_b']}B + O-S-D {units['osd_2026_b']}B",
    )
    table.add_row(
        "AI Accelerators (4-Way)",
        f"{ai26['global_effective_accel_m']}M ({ai26['binding_constraint']})",
        f"{ai27['global_effective_accel_m']}M ({ai27['binding_constraint']})",
        "Bottleneck shifts CoWoS -> HBM4 / ABF",
    )
    table.add_row(
        "LLM Train vs Inference",
        f"Infer {llm26['inference_unit_share_pct']}% ({llm26['silicon_power_gw_total']} GW)",
        f"Infer {llm27['inference_unit_share_pct']}% ({llm27['silicon_power_gw_total']} GW)",
        f"20 SKUs | Custom ASIC {llm27['custom_asic_share_of_overseas_hbm_pct']}% of overseas HBM",
    )
    table.add_row(
        "Embodied Robotics Chain",
        f"{robotics_supply['counts']['node_count']} nodes | {robotics_supply['counts']['red_count']} red chokepoints",
        f"{robotics_supply['counts']['product_count']} products | {robotics_supply['counts']['edge_count']} edges",
        f"Top: {robotics_supply['headline']['top_chokepoint']['name']} | cliff {robotics_supply['headline']['nearest_cliff']['days_left']}d",
    )
    table.add_row(
        "Memory Divergence",
        f"Score {memory_div['divergence_score_0_100']}/100",
        f"DRAM +{memory_div['dram_revenue']['yoy_2027_pct']}% vs NAND +{memory_div['nand_revenue']['yoy_2027_pct']}%",
        memory_div["regime_label"],
    )
    table.add_row(
        "China Domestic Tier-1",
        f"{china_eco['capacity_rollup_12eq_k_wpm']['combined_tier1_2026_k']}k 12\"-eq WPM",
        f"{china_eco['capacity_rollup_12eq_k_wpm']['combined_tier1_2027_k']}k 12\"-eq WPM",
        f"Ga/Ge window: {china_eco['gallium_germanium_window']['days_remaining']} days left",
    )
    console.print(table)


@app.command()
def alerts(
    db_path: str | None = typer.Option(None, "--db", help="Override SQLite database path"),
    brief_out: str | None = typer.Option(None, "--brief-out", help="Custom path for Markdown brief"),
    notify: bool = typer.Option(False, "--notify/--no-notify", help="POST alerts to SEMI_ALERT_WEBHOOK_URL"),
) -> None:
    """Evaluate all 6 supply-chain anomaly rules and write Markdown intelligence brief."""
    settings, db, _, baselines = _init_runtime(db_path)
    conservation = compute_full_conservation_snapshot(baselines)
    memory_div = compute_memory_divergence(baselines)
    china_eco = compute_china_ecosystem(baselines)

    items = evaluate_alerts(
        conservation=conservation,
        memory_div=memory_div,
        china_eco=china_eco,
        mops_rows=db.latest_mops(),
        logistics_rows=db.latest_logistics(),
    )
    db.upsert_alerts([a.model_dump() for a in items])

    brief_md = render_markdown_brief(
        conservation=conservation,
        memory_div=memory_div,
        china_eco=china_eco,
        alerts=items,
        connector_runs=db.latest_connector_runs(),
    )
    out_path = Path(brief_out) if brief_out else (settings.reports_dir / "latest_brief.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(brief_md, encoding="utf-8")

    table = Table(title=f"Active Semiconductor Supply Chain Alerts ({len(items)})")
    table.add_column("Severity", justify="center")
    table.add_column("Alert ID", style="bold")
    table.add_column("Domain", justify="center")
    table.add_column("Title")
    table.add_column("Metric")

    for a in items:
        sev_style = {"CRITICAL": "bold red", "WARNING": "yellow", "WATCH": "cyan", "OK": "green"}.get(
            a.severity, "white"
        )
        table.add_row(f"[{sev_style}]{a.severity}[/{sev_style}]", a.alert_id, a.domain, a.title, a.metric_value)
    console.print(table)
    console.print(f"[green]Markdown brief written:[/green] {out_path}")

    if notify and settings.alert_webhook_url:
        sent = asyncio.run(_send_webhook(settings.alert_webhook_url, conservation["as_of_date"], items))
        console.print(f"Webhook notification: {'sent' if sent else 'failed'}")


@app.command(name="build-dashboard")
def build_dashboard(
    db_path: str | None = typer.Option(None, "--db", help="Override SQLite database path"),
) -> None:
    """Build docs/data/snapshot.json, snapshot.js, and point-in-time archive."""
    settings, db, _, baselines = _init_runtime(db_path)
    snapshot, paths = build_dashboard_snapshot(db, settings, baselines=baselines)
    console.print(
        f"[green]Dashboard snapshot built[/green] (as_of={snapshot['metadata']['as_of_date']}, "
        f"alerts={len(snapshot['alerts'])}, mops={len(snapshot['mops'])}, "
        f"satellite={len(snapshot['satellite'])})"
    )
    for label, path in paths.items():
        console.print(f"  - {label}: {path}")


@app.command()
def run(
    mode: str = typer.Option("auto", "--mode", "-m", help="Ingestion mode: auto | live | replay"),
    only: str | None = typer.Option(None, "--only", help="Comma-separated connector subset"),
    db_path: str | None = typer.Option(None, "--db", help="Override SQLite database path"),
    notify: bool = typer.Option(False, "--notify/--no-notify", help="POST alerts to webhook"),
) -> None:
    """Execute full end-to-end pipeline: sync -> reconcile -> alerts -> build-dashboard."""
    sync(mode=mode, only=only, db_path=db_path)
    reconcile(db_path=db_path)
    alerts(db_path=db_path, brief_out=None, notify=notify)
    build_dashboard(db_path=db_path)


@app.command()
def serve(
    port: int = typer.Option(8080, "--port", "-p", help="Local HTTP server port"),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
) -> None:
    """Serve the interactive 4-view dashboard from docs/ locally."""
    settings = Settings()
    docs_dir = settings.docs_dir
    if not (docs_dir / "index.html").exists():
        console.print(f"[red]Missing {docs_dir / 'index.html'}[/red]")
        raise typer.Exit(code=1)

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(docs_dir))
    console.print(f"Serving semi-osint dashboard from {docs_dir} on http://{host}:{port}")
    with socketserver.TCPServer((host, port), handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            console.print("\nServer stopped.")


@app.command()
def status(
    db_path: str | None = typer.Option(None, "--db", help="Override SQLite database path"),
) -> None:
    """Display SQLite database counts, latest connector status, and active alerts."""
    settings, db, _, _ = _init_runtime(db_path)
    counts = db.table_counts()
    table = Table(title=f"semi-osint Database Status ({settings.resolved_db_path})")
    table.add_column("Table", style="cyan")
    table.add_column("Rows", justify="right")
    for tbl, cnt in counts.items():
        table.add_row(tbl, str(cnt))
    console.print(table)

    runs = db.latest_connector_runs()
    if runs:
        run_table = Table(title="Latest Connector Runs")
        run_table.add_column("Dim", justify="center")
        run_table.add_column("Connector")
        run_table.add_column("Mode", justify="center")
        run_table.add_column("Status", justify="center")
        run_table.add_column("Rows", justify="right")
        for r in runs:
            run_table.add_row(
                f"D{r['dimension']}",
                r["connector_name"],
                r["source_mode"],
                r["status"],
                str(r["records_ingested"]),
            )
        console.print(run_table)


if __name__ == "__main__":
    app()

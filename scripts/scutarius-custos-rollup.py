#!/usr/bin/env python3
"""Scutarius Custos daily rollup: Loki (7d raw) -> PostgreSQL (unlimited stats).

For each covered day this script queries Loki's HTTP API for the previous
day's aggregated counts (one LogQL count_over_time per table, evaluated at
the end of the day in the configured timezone), then replaces that day's
rows in PostgreSQL in a single transaction. Re-running a day is safe
(idempotent upsert-by-delete+insert), so backfills are just --days N.

PostgreSQL access goes through the `psql` client (installed by install.sh);
credentials come from the environment (systemd EnvironmentFile), e.g.
PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD. Loki fields used for grouping
are pushed by Alloy as structured metadata, host/eve_type/service as labels.

Usage:
  scutarius-custos-rollup.py [--date YYYY-MM-DD] [--days N] [--dry-run]
Defaults: yesterday (Europe/Berlin, override with CUSTOS_TIMEZONE env),
LOKI_URL env or http://127.0.0.1:3100.
"""

import argparse
import http.client
import json
import os
import subprocess
import sys
import tempfile
import time as time_module
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

# table -> (logql template with {range} placeholder, [(column, kind), ...])
# kind: "text" or "int". Dimension order must match the table definition.
TABLES = {
    "daily_suricata_alerts": (
        'sum by (host, category, signature, severity, src_ip, dest_ip, dest_port, proto) '
        '(count_over_time({{job="suricata", eve_type="alert"}} '
        '| json category="alert.category", signature="alert.signature", '
        'severity="alert.severity", src_ip="src_ip", dest_ip="dest_ip", '
        'dest_port="dest_port", proto="proto" | __error__="" [{range}]))',
        [
            ("host", "text"), ("category", "text"), ("signature", "text"),
            ("severity", "int"), ("src_ip", "text"), ("dest_ip", "text"),
            ("dest_port", "int"), ("proto", "text"),
        ],
    ),
    "daily_suricata_events": (
        'sum by (host, eve_type, app_proto) '
        '(count_over_time({{job="suricata"}} | json app_proto="app_proto" | __error__="" [{range}]))',
        [("host", "text"), ("eve_type", "text"), ("app_proto", "text")],
    ),
    "daily_firewall": (
        'sum by (host, in_iface, out_iface, action, proto, src_ip, dest_ip, dest_port) '
        '(count_over_time({{job="firewall"}} [{range}]))',
        [
            ("host", "text"), ("in_iface", "text"), ("out_iface", "text"),
            ("action", "text"), ("proto", "text"), ("src_ip", "text"),
            ("dest_ip", "text"), ("dest_port", "int"),
        ],
    ),
    "daily_auth": (
        'sum by (host, service, result, username, src_ip) '
        '(count_over_time({{job="auth"}} [{range}]))',
        [
            ("host", "text"), ("service", "text"), ("result", "text"),
            ("username", "text"), ("src_ip", "text"),
        ],
    ),
    "daily_audit": (
        'sum by (host, audit_type, audit_key, username, result, exe) '
        '(count_over_time({{job="audit"}} [{range}]))',
        [
            ("host", "text"), ("audit_type", "text"), ("audit_key", "text"),
            ("username", "text"), ("result", "text"), ("exe", "text"),
        ],
    ),
}

MAX_ROWS_PER_TABLE_DAY = 20000


def loki_query(loki_url, query, at_ns, timeout):
    params = urllib.parse.urlencode({"query": query, "time": str(at_ns)})
    url = loki_url.rstrip("/") + "/loki/api/v1/query?" + params
    # Retry transient failures (Loki still starting: ingester not yet in the
    # ring answers 503/504 for a while). Parse errors (400) fail immediately.
    for attempt in range(6):
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:500]
            if exc.code >= 500 and attempt < 5:
                print(f"rollup: Loki HTTP {exc.code}, retrying ...", file=sys.stderr)
                time_module.sleep(5 * (attempt + 1))
                continue
            raise SystemExit(
                f"rollup: Loki query failed (HTTP {exc.code}) "
                f"for query {query!r}: {body}"
            ) from exc
        except (urllib.error.URLError, http.client.HTTPException,
                TimeoutError, ConnectionError) as exc:
            if attempt < 5:
                print(f"rollup: Loki unreachable ({exc}), retrying ...", file=sys.stderr)
                time_module.sleep(5 * (attempt + 1))
                continue
            raise SystemExit(f"rollup: cannot reach Loki at {loki_url}: {exc}") from exc
    if payload.get("status") != "success":
        raise SystemExit(f"rollup: Loki query failed: {payload.get('error') or payload}")
    return payload["data"]["result"]


def to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def sql_text(value):
    # Single-quote a SQL string literal; collapse whitespace/newlines.
    cleaned = " ".join(str(value).split())
    return "'" + cleaned.replace("'", "''") + "'"


def sql_value(value, kind):
    return str(to_int(value)) if kind == "int" else sql_text(value or "")


def fetch_day_rows(loki_url, day, tz, timeout):
    """Return {table: [row-dict, ...]} aggregated for one local day."""
    start = datetime.combine(day, time.min, tzinfo=tz)
    end = start + timedelta(days=1)
    end_ns = int(end.timestamp() * 1_000_000_000) - 1  # last ns of the day
    rows = {}
    for table, (template, dims) in TABLES.items():
        query = template.format(range="86400s")
        series = loki_query(loki_url, query, end_ns, timeout)
        table_rows = []
        for entry in series:
            metric = entry.get("metric", {})
            value = entry.get("value", [None, "0"])[1]
            row = {name: metric.get(name, "") for name, _kind in dims}
            if kind_map := dict(dims):
                for name, kind in kind_map.items():
                    row[name] = to_int(row[name]) if kind == "int" else str(row[name])
            row["event_count"] = to_int(value)
            if row["event_count"] > 0:
                table_rows.append(row)
        table_rows.sort(key=lambda r: r["event_count"], reverse=True)
        if len(table_rows) > MAX_ROWS_PER_TABLE_DAY:
            print(
                f"rollup: WARNING {table} {day}: {len(table_rows)} groups, "
                f"capping to top {MAX_ROWS_PER_TABLE_DAY}",
                file=sys.stderr,
            )
            table_rows = table_rows[:MAX_ROWS_PER_TABLE_DAY]
        rows[table] = table_rows
    return rows


def write_day(day, rows_by_table):
    """Replace one day in PostgreSQL via psql (single transaction)."""
    statements = ["BEGIN;"]
    for table, (_template, dims) in TABLES.items():
        statements.append(f"DELETE FROM {table} WHERE day = DATE '{day.isoformat()}';")
        columns = ["day"] + [name for name, _kind in dims] + ["event_count"]
        chunk = []
        for row in rows_by_table.get(table, []):
            values = [f"DATE '{day.isoformat()}'"]
            values += [sql_value(row[name], kind) for name, kind in dims]
            values.append(str(row["event_count"]))
            chunk.append("(" + ", ".join(values) + ")")
            if len(chunk) >= 200:
                statements.append(
                    f"INSERT INTO {table} ({', '.join(columns)}) VALUES "
                    + ",\n".join(chunk) + ";"
                )
                chunk = []
        if chunk:
            statements.append(
                f"INSERT INTO {table} ({', '.join(columns)}) VALUES "
                + ",\n".join(chunk) + ";"
            )
    statements.append("COMMIT;")
    sql = "\n".join(statements) + "\n"

    with tempfile.NamedTemporaryFile(
        "w", suffix=".sql", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(sql)
        path = handle.name
    try:
        proc = subprocess.run(
            ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-f", path],
            capture_output=True,
            text=True,
            timeout=600,
        )
    finally:
        os.unlink(path)
    if proc.returncode != 0:
        raise SystemExit(f"rollup: psql failed for {day}:\n{proc.stderr.strip()}")


ROLLUP_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS rollup_runs (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    day DATE NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'error')),
    groups_count INTEGER NOT NULL DEFAULT 0,
    events_count INTEGER NOT NULL DEFAULT 0
);
"""


def exec_sql(sql):
    with tempfile.NamedTemporaryFile(
        "w", suffix=".sql", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(sql)
        path = handle.name
    try:
        proc = subprocess.run(
            ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-f", path],
            capture_output=True, text=True, timeout=120,
        )
    finally:
        os.unlink(path)
    if proc.returncode != 0:
        raise SystemExit(f"rollup: psql (bookkeeping) failed:\n{proc.stderr.strip()}")


def record_run(day, started_at, finished_at, status, groups_count, events_count):
    """Best-effort rollup_runs row for the status page (never fails the rollup)."""
    try:
        duration = int((finished_at - started_at).total_seconds())
        exec_sql(
            "INSERT INTO rollup_runs (day, started_at, finished_at, "
            "duration_seconds, status, groups_count, events_count) VALUES ("
            f"DATE '{day.isoformat()}', "
            f"{sql_text(started_at.isoformat())}::timestamptz, "
            f"{sql_text(finished_at.isoformat())}::timestamptz, "
            f"{duration}, {sql_text(status)}, {int(groups_count)}, {int(events_count)});"
        )
    except SystemExit as exc:
        print(f"rollup: could not record run for {day}: {exc}", file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--date",
        help="Last day to roll up (YYYY-MM-DD, default: yesterday in timezone)",
    )
    parser.add_argument(
        "--days", type=int, default=1,
        help="Number of days ending at --date to roll up (default: 1)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Query Loki and print row counts, but do not write to PostgreSQL",
    )
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args(argv)

    tz_name = os.environ.get("CUSTOS_TIMEZONE", "Europe/Berlin")
    try:
        tz = ZoneInfo(tz_name)
    except Exception as exc:  # pragma: no cover - invalid env guard
        raise SystemExit(f"rollup: unknown timezone {tz_name!r}: {exc}") from exc

    loki_url = os.environ.get("LOKI_URL", "http://127.0.0.1:3100")

    if args.date:
        try:
            end_day = date.fromisoformat(args.date)
        except ValueError as exc:
            raise SystemExit(f"rollup: invalid --date {args.date!r}: {exc}") from exc
    else:
        end_day = datetime.now(tz).date() - timedelta(days=1)
    if args.days < 1:
        raise SystemExit("rollup: --days must be >= 1")

    start_day = end_day - timedelta(days=args.days - 1)
    if not args.dry_run:
        exec_sql(ROLLUP_RUNS_DDL)
    day = start_day
    while day <= end_day:
        day_started = datetime.now(timezone.utc)
        try:
            rows = fetch_day_rows(loki_url, day, tz, args.timeout)
            summary = {t: len(r) for t, r in rows.items()}
            total_events = {
                t: sum(r["event_count"] for r in rs) for t, rs in rows.items()
            }
            print(
                f"rollup {day}: groups={summary} events={total_events}",
                file=sys.stderr,
            )
            if not args.dry_run:
                write_day(day, rows)
                record_run(day, day_started, datetime.now(timezone.utc), "ok",
                           sum(summary.values()), sum(total_events.values()))
        except SystemExit:
            if not args.dry_run:
                record_run(day, day_started, datetime.now(timezone.utc), "error", 0, 0)
            raise
        day += timedelta(days=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

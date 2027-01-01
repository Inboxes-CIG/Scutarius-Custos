"""PostgreSQL access for the Custos app (stdlib + psycopg)."""
import os

import psycopg
from psycopg.rows import dict_row


def get_dsn() -> str:
    host = os.environ.get("CUSTOS_PG_HOST") or os.environ.get("PGHOST", "postgres")
    port = os.environ.get("CUSTOS_PG_PORT") or os.environ.get("PGPORT", "5432")
    db = os.environ.get("CUSTOS_PG_DATABASE") or os.environ.get("PGDATABASE", "scutarius_custos")
    user = os.environ.get("CUSTOS_PG_USER") or os.environ.get("PGUSER", "custos_rollup")
    password = os.environ.get("CUSTOS_PG_PASSWORD") or os.environ.get("PGPASSWORD", "")
    return f"host={host} port={port} dbname={db} user={user} password={password}"


def connect():
    return psycopg.connect(get_dsn())


def cursor(conn):
    return conn.cursor(row_factory=dict_row)


DDL = [
    """
    CREATE TABLE IF NOT EXISTS app_users (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        display_name TEXT NOT NULL DEFAULT '',
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'viewer' CHECK (role IN ('admin', 'viewer')),
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        last_login_at TIMESTAMPTZ
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alert_rules (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        key TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        enabled BOOLEAN NOT NULL DEFAULT TRUE,
        threshold INTEGER NOT NULL DEFAULT 1,
        window_minutes INTEGER NOT NULL DEFAULT 15,
        params JSONB NOT NULL DEFAULT '{}'::jsonb,
        silenced_until TIMESTAMPTZ,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alert_incidents (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        rule_key TEXT NOT NULL,
        dedupe_key TEXT NOT NULL,
        bucket_start TIMESTAMPTZ NOT NULL,
        title TEXT NOT NULL,
        detail JSONB NOT NULL DEFAULT '{}'::jsonb,
        occurrence_count INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acked')),
        first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
        last_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
        notified_at TIMESTAMPTZ,
        last_notified_at TIMESTAMPTZ,
        acked_by TEXT,
        acked_at TIMESTAMPTZ,
        ack_note TEXT NOT NULL DEFAULT '',
        UNIQUE (rule_key, dedupe_key, bucket_start)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_alert_incidents_status
        ON alert_incidents (status, first_seen DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS app_update_status (
        id INTEGER PRIMARY KEY,
        current_version TEXT NOT NULL DEFAULT '',
        latest_version TEXT,
        update_available BOOLEAN NOT NULL DEFAULT FALSE,
        release_url TEXT NOT NULL DEFAULT '',
        published_at TIMESTAMPTZ,
        checked_at TIMESTAMPTZ,
        error TEXT NOT NULL DEFAULT '',
        installed_version TEXT,
        updater_last_run TIMESTAMPTZ,
        updater_status TEXT NOT NULL DEFAULT '',
        updater_message TEXT NOT NULL DEFAULT ''
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rollup_runs (
        id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        day DATE NOT NULL,
        started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        finished_at TIMESTAMPTZ,
        duration_seconds INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'error')),
        groups_count INTEGER NOT NULL DEFAULT 0,
        events_count INTEGER NOT NULL DEFAULT 0
    )
    """,
]


def init_schema() -> None:
    with connect() as conn:
        with cursor(conn) as cur:
            for stmt in DDL:
                cur.execute(stmt)
        conn.commit()

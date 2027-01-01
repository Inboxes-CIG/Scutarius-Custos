-- Scutarius Custos archive schema (PostgreSQL)
-- Unlimited retention for daily rollups. Raw logs live in Loki for 7 days;
-- this database keeps only the daily aggregates written by the rollup job.

CREATE TABLE IF NOT EXISTS daily_suricata_alerts (
    day         DATE        NOT NULL,
    host        TEXT        NOT NULL DEFAULT '',
    category    TEXT        NOT NULL DEFAULT '',
    signature   TEXT        NOT NULL DEFAULT '',
    severity    INTEGER     NOT NULL DEFAULT 0,
    src_ip      TEXT        NOT NULL DEFAULT '',
    dest_ip     TEXT        NOT NULL DEFAULT '',
    dest_port   INTEGER     NOT NULL DEFAULT 0,
    proto       TEXT        NOT NULL DEFAULT '',
    event_count BIGINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (day, host, category, signature, severity, src_ip, dest_ip, dest_port, proto)
);
CREATE INDEX IF NOT EXISTS idx_dsa_day ON daily_suricata_alerts (day);

CREATE TABLE IF NOT EXISTS daily_suricata_events (
    day         DATE        NOT NULL,
    host        TEXT        NOT NULL DEFAULT '',
    eve_type    TEXT        NOT NULL DEFAULT '',
    app_proto   TEXT        NOT NULL DEFAULT '',
    event_count BIGINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (day, host, eve_type, app_proto)
);
CREATE INDEX IF NOT EXISTS idx_dse_day ON daily_suricata_events (day);

CREATE TABLE IF NOT EXISTS daily_firewall (
    day         DATE        NOT NULL,
    host        TEXT        NOT NULL DEFAULT '',
    in_iface    TEXT        NOT NULL DEFAULT '',
    out_iface   TEXT        NOT NULL DEFAULT '',
    action      TEXT        NOT NULL DEFAULT '',
    proto       TEXT        NOT NULL DEFAULT '',
    src_ip      TEXT        NOT NULL DEFAULT '',
    dest_ip     TEXT        NOT NULL DEFAULT '',
    dest_port   INTEGER     NOT NULL DEFAULT 0,
    event_count BIGINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (day, host, in_iface, out_iface, action, proto, src_ip, dest_ip, dest_port)
);
CREATE INDEX IF NOT EXISTS idx_df_day ON daily_firewall (day);

CREATE TABLE IF NOT EXISTS daily_auth (
    day         DATE        NOT NULL,
    host        TEXT        NOT NULL DEFAULT '',
    service     TEXT        NOT NULL DEFAULT '',
    result      TEXT        NOT NULL DEFAULT '',
    username    TEXT        NOT NULL DEFAULT '',
    src_ip      TEXT        NOT NULL DEFAULT '',
    event_count BIGINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (day, host, service, result, username, src_ip)
);
CREATE INDEX IF NOT EXISTS idx_da_day ON daily_auth (day);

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

CREATE TABLE IF NOT EXISTS daily_audit (
    day         DATE        NOT NULL,
    host        TEXT        NOT NULL DEFAULT '',
    audit_type  TEXT        NOT NULL DEFAULT '',
    audit_key   TEXT        NOT NULL DEFAULT '',
    username    TEXT        NOT NULL DEFAULT '',
    result      TEXT        NOT NULL DEFAULT '',
    exe         TEXT        NOT NULL DEFAULT '',
    event_count BIGINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (day, host, audit_type, audit_key, username, result, exe)
);
CREATE INDEX IF NOT EXISTS idx_dau_day ON daily_audit (day);

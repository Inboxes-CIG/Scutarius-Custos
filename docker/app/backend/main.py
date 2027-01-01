"""Scutarius Custos web app: API (FastAPI) + static frontend.

The app replaces Grafana: it queries Loki (via the Loki HTTP API) and the
PostgreSQL archive (daily rollup tables) and serves the Scutarius-themed
SPA. Authentication uses a signed session cookie with roles admin/viewer;
an SMTP alert engine evaluates preset rules every minute.
"""
import base64
import json
import os
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import alerts, auth, db, loki

VERSION = os.environ.get("CUSTOS_VERSION", "0.2.0-dev")
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
COOKIE_NAME = "custos_session"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,32}$")


# --------------------------------------------------------------------------
# Startup / seeding
# --------------------------------------------------------------------------

def _init_with_retry() -> None:
    last_exc = None
    for _ in range(30):
        try:
            db.init_schema()
            return
        except Exception as exc:  # postgres still starting
            last_exc = exc
            time.sleep(2)
    raise RuntimeError(f"database init failed: {last_exc}")


def seed_admin() -> None:
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT count(*) AS n FROM app_users")
            if cur.fetchone()["n"] > 0:
                return
            username = os.environ.get("CUSTOS_ADMIN_USER", "admin").strip() or "admin"
            password = os.environ.get("CUSTOS_ADMIN_PASSWORD", "").strip()
            if not password:
                password = secrets.token_urlsafe(12)
                print(f"WARNING: created bootstrap admin '{username}' with "
                      f"generated password (set CUSTOS_ADMIN_PASSWORD in .env): "
                      f"{password}", flush=True)
            cur.execute(
                "INSERT INTO app_users (username, display_name, password_hash, role) "
                "VALUES (%s,%s,%s,'admin')",
                (username, username, auth.hash_password(password)))
        conn.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _init_with_retry()
    seed_admin()
    with db.connect() as conn:
        alerts.seed_rules(conn)
    thread = threading.Thread(target=alerts.run_forever, daemon=True, name="alerts")
    thread.start()
    yield


app = FastAPI(title="Scutarius Custos", docs_url=None, redoc_url=None,
              openapi_url=None, lifespan=lifespan)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def now_ns() -> int:
    return int(time.time() * 1e9)


def user_public(row: dict) -> dict:
    return {
        "id": row["id"], "username": row["username"],
        "display_name": row.get("display_name", ""), "role": row["role"],
        "is_active": row["is_active"],
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
        "last_login_at": row["last_login_at"].isoformat() if row.get("last_login_at") else None,
    }


def fetch_user_by_id(user_id: int):
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT * FROM app_users WHERE id = %s", (user_id,))
            return cur.fetchone()


def fetch_user_by_name(username: str):
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT * FROM app_users WHERE username = %s", (username,))
            return cur.fetchone()


def get_current_user(request: Request) -> dict:
    user = None
    token = request.cookies.get(COOKIE_NAME, "")
    if token:
        uid = auth.parse_session_token(token)
        if uid is not None:
            user = fetch_user_by_id(uid)
    if user is None:
        header = request.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                decoded = base64.b64decode(header[6:]).decode()
                name, password = decoded.split(":", 1)
                candidate = fetch_user_by_name(name)
                if candidate and candidate["is_active"] and \
                        auth.verify_password(password, candidate["password_hash"]):
                    user = candidate
            except Exception:
                user = None
    if user is None or not user["is_active"]:
        raise HTTPException(status_code=401, detail="Nicht angemeldet")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Nur für Admins")
    return user


def validate_filter_value(value: str) -> str:
    value = (value or "").strip()
    if any(ch in value for ch in ('"', "\\", "\n", "\r", "`")):
        raise HTTPException(status_code=400, detail="Ungültiger Filterwert")
    return value


def validate_password(password: str) -> None:
    if len(password or "") < 8:
        raise HTTPException(status_code=400, detail="Passwort muss mindestens 8 Zeichen lang sein")


def loki_fail(exc: loki.LokiError) -> HTTPException:
    return HTTPException(status_code=502, detail=f"Loki nicht erreichbar: {exc}")


def ts_series(selector: str, group_by: str, range_s: int):
    step = loki.step_for(range_s)
    query = f"sum by ({group_by}) (count_over_time({selector} [{step}s]))"
    end = now_ns()
    try:
        result = loki.query_range(query, end - range_s * 1_000_000_000, end, step_s=step)
    except loki.LokiError as exc:
        raise loki_fail(exc) from exc
    return loki.series_points(result)


def topk_instant(selector: str, group_by: str, range_s: int, k: int = 10):
    query = f"topk({k}, sum by ({group_by}) (count_over_time({selector} [{range_s}s])))"
    try:
        result = loki.query_instant(query, at_ns=now_ns())
    except loki.LokiError as exc:
        raise loki_fail(exc) from exc
    rows = []
    for entry in result:
        value = entry.get("value")
        try:
            rows.append({"metric": entry.get("metric", {}),
                         "value": float(value[1]) if value else 0.0})
        except (TypeError, ValueError, IndexError):
            continue
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows


def instant_total(selector: str, range_s: int) -> float:
    query = f"sum(count_over_time({selector} [{range_s}s]))"
    try:
        result = loki.query_instant(query, at_ns=now_ns())
    except loki.LokiError as exc:
        raise loki_fail(exc) from exc
    return loki.scalar(result)


def build_events(source="all", range_s=86400, host="", eve_type="", category="",
                 severity="", src_ip="", dest_ip="", dest_port="", proto="",
                 service="", result="", username="", audit_type="", audit_key="",
                 q="", limit=100, before=None):
    host = validate_filter_value(host)
    q = (q or "").strip()
    if "`" in q:
        raise HTTPException(status_code=400, detail="Ungültiger Suchtext")
    selector_parts = []
    filters = []

    def sm(field, value):
        value = validate_filter_value(value)
        if value:
            filters.append(f'| {field}="{value}"')

    if source == "suricata":
        if eve_type:
            selector_parts.append(f'eve_type="{validate_filter_value(eve_type)}"')
        base = "suricata"
        sm("severity", severity); sm("category", category)
        sm("src_ip", src_ip); sm("dest_ip", dest_ip); sm("dest_port", dest_port)
    elif source == "firewall":
        base = "firewall"
        sm("src_ip", src_ip); sm("dest_ip", dest_ip); sm("dest_port", dest_port)
        sm("proto", proto)
    elif source == "auth":
        if service:
            selector_parts.append(f'service="{validate_filter_value(service)}"')
        base = "auth"
        sm("result", result); sm("username", username); sm("src_ip", src_ip)
    elif source == "audit":
        base = "audit"
        sm("audit_type", audit_type); sm("result", result)
        sm("username", username); sm("audit_key", audit_key)
    elif source == "misc":
        base = "misc"
    else:
        base = 'suricata|firewall|auth|audit|misc'
        selector_parts = []  # job regex below handles source
        sm("src_ip", src_ip) if src_ip else None
    if source == "all":
        selector = '{job=~"suricata|firewall|auth|audit|misc"'
    else:
        selector = '{job="' + base + '"'
    if host:
        selector += f',host="{host}"'
    for part in selector_parts:
        selector += "," + part
    selector += "}"
    query = selector + "".join(filters)
    if q:
        query += f" |= `{q}`"
    end = int(before) if before else now_ns()
    start = end - int(range_s) * 1_000_000_000
    try:
        result = loki.query_range(query, start, end, limit=int(limit),
                                  direction="backward")
    except loki.LokiError as exc:
        raise loki_fail(exc) from exc
    events = []
    for stream in result:
        fields = dict(stream.get("stream", {}))
        for pair in stream.get("values", []):
            try:
                ts_ns = int(pair[0])
            except (TypeError, ValueError, IndexError):
                continue
            events.append({
                "ts": ts_ns // 1_000_000, "ts_ns": ts_ns,
                "source": fields.get("job", ""), "host": fields.get("host", ""),
                "fields": fields, "line": pair[1] if len(pair) > 1 else "",
            })
    events.sort(key=lambda e: e["ts_ns"], reverse=True)
    next_before = events[-1]["ts_ns"] - 1 if events and len(events) >= int(limit) else None
    return events, next_before


# --------------------------------------------------------------------------
# Health / settings
# --------------------------------------------------------------------------

@app.get("/healthz")
@app.get("/api/healthz")
def healthz():
    db_ok = False
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        db_ok = True
    except Exception:
        db_ok = False
    return JSONResponse(
        {"status": "ok" if db_ok else "degraded", "db": db_ok,
         "loki": loki.ready(), "version": VERSION},
        status_code=200 if db_ok else 503)


@app.get("/api/settings/status")
def settings_status(user: dict = Depends(get_current_user)):
    s = alerts.smtp_settings()
    return {
        "version": VERSION,
        "loki_url": loki.loki_url(),
        "loki_ready": loki.ready(),
        "smtp": {
            "configured": alerts.smtp_configured(s),
            "host": s["host"], "port": s["port"], "from": s["from"],
            "to": s["to"], "starttls": s["starttls"],
            "username_set": bool(s["username"]),
        },
    }


# --------------------------------------------------------------------------
# Auth / users
# --------------------------------------------------------------------------

class LoginIn(BaseModel):
    username: str
    password: str


class PasswordIn(BaseModel):
    old_password: str
    new_password: str


class UserIn(BaseModel):
    username: str
    password: str
    role: str = "viewer"
    display_name: str = ""


class UserUpdateIn(BaseModel):
    display_name: str | None = None
    role: str | None = None
    is_active: bool | None = None
    password: str | None = None


def _set_session_cookie(response: JSONResponse, user_id: int) -> None:
    response.set_cookie(COOKIE_NAME, auth.make_session_token(user_id),
                        httponly=True, samesite="lax", path="/",
                        max_age=auth.SESSION_TTL_SECONDS)


@app.post("/api/auth/login")
def login(payload: LoginIn):
    user = fetch_user_by_name(payload.username.strip())
    if (user is None or not user["is_active"]
            or not auth.verify_password(payload.password, user["password_hash"])):
        raise HTTPException(status_code=401, detail="Benutzername oder Passwort falsch")
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("UPDATE app_users SET last_login_at = now() WHERE id = %s",
                        (user["id"],))
        conn.commit()
    response = JSONResponse({
        "user": user_public(user),
        "version": VERSION,
    })
    _set_session_cookie(response, user["id"])
    return response


@app.post("/api/auth/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE_NAME, path="/")
    return response


@app.get("/api/auth/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user_public(user), "version": VERSION}


@app.post("/api/auth/change-password")
def change_password(payload: PasswordIn, user: dict = Depends(get_current_user)):
    if not auth.verify_password(payload.old_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Aktuelles Passwort falsch")
    validate_password(payload.new_password)
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("UPDATE app_users SET password_hash = %s WHERE id = %s",
                        (auth.hash_password(payload.new_password), user["id"]))
        conn.commit()
    return {"ok": True}


@app.get("/api/users")
def list_users(_user: dict = Depends(require_admin)):
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT * FROM app_users ORDER BY username")
            rows = cur.fetchall()
    return {"users": [user_public(r) for r in rows]}


@app.post("/api/users")
def create_user(payload: UserIn, _user: dict = Depends(require_admin)):
    username = payload.username.strip()
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400,
                            detail="Benutzername: 3–32 Zeichen, Buchstaben/Ziffern/_ . -")
    if payload.role not in ("admin", "viewer"):
        raise HTTPException(status_code=400, detail="Rolle muss admin oder viewer sein")
    validate_password(payload.password)
    if fetch_user_by_name(username) is not None:
        raise HTTPException(status_code=409, detail="Benutzer existiert bereits")
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(
                "INSERT INTO app_users (username, display_name, password_hash, role) "
                "VALUES (%s,%s,%s,%s) RETURNING *",
                (username, payload.display_name.strip(),
                 auth.hash_password(payload.password), payload.role))
            row = cur.fetchone()
        conn.commit()
    return {"user": user_public(row)}


@app.put("/api/users/{user_id}")
def update_user(user_id: int, payload: UserUpdateIn,
                current: dict = Depends(require_admin)):
    target = fetch_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden")
    if payload.role is not None and payload.role not in ("admin", "viewer"):
        raise HTTPException(status_code=400, detail="Rolle muss admin oder viewer sein")
    if current["id"] == user_id:
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(status_code=400, detail="Du kannst deine eigene Rolle nicht ändern")
        if payload.is_active is False:
            raise HTTPException(status_code=400, detail="Du kannst dich nicht selbst deaktivieren")
    sets, params = [], []
    if payload.display_name is not None:
        sets.append("display_name = %s"); params.append(payload.display_name.strip())
    if payload.role is not None:
        sets.append("role = %s"); params.append(payload.role)
    if payload.is_active is not None:
        sets.append("is_active = %s"); params.append(payload.is_active)
    if payload.password:
        validate_password(payload.password)
        sets.append("password_hash = %s"); params.append(auth.hash_password(payload.password))
    if not sets:
        return {"user": user_public(target)}
    params.append(user_id)
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(f"UPDATE app_users SET {', '.join(sets)} WHERE id = %s RETURNING *",
                        params)
            row = cur.fetchone()
        conn.commit()
    return {"user": user_public(row)}


@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, current: dict = Depends(require_admin)):
    if current["id"] == user_id:
        raise HTTPException(status_code=400, detail="Du kannst dich nicht selbst löschen")
    target = fetch_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Benutzer nicht gefunden")
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT count(*) AS n FROM app_users WHERE role='admin' AND is_active")
            admins = cur.fetchone()["n"]
            if target["role"] == "admin" and target["is_active"] and admins <= 1:
                raise HTTPException(status_code=400, detail="Letzter Admin darf nicht gelöscht werden")
            cur.execute("DELETE FROM app_users WHERE id = %s", (user_id,))
        conn.commit()
    return {"ok": True}


# --------------------------------------------------------------------------
# Pages / stats (Loki)
# --------------------------------------------------------------------------

@app.get("/api/overview")
def overview(range: str = Query("24h"), _user: dict = Depends(get_current_user)):
    range_s = loki.parse_range(range)
    alerts_sel = '{job="suricata", eve_type="alert"}'
    open_incidents = 0
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute("SELECT count(*) AS n FROM alert_incidents WHERE status='open'")
                open_incidents = cur.fetchone()["n"]
    except Exception:
        open_incidents = 0
    latest, _ = build_events(source="suricata", range_s=range_s, eve_type="alert", limit=10)
    return {
        "range": loki.range_label(range_s),
        "kpis": {
            "suricata_alerts": instant_total(alerts_sel, range_s),
            "firewall": instant_total('{job="firewall"}', range_s),
            "auth_failed": instant_total('{job="auth"} | result="Failed"', range_s),
            "audit": instant_total('{job="audit"}', range_s),
        },
        "severity_series": ts_series(alerts_sel, "severity", range_s),
        "eve_series": ts_series('{job="suricata"}', "eve_type", range_s),
        "top_alert_src": topk_instant(alerts_sel, "src_ip", range_s, k=8),
        "top_firewall_src": topk_instant('{job="firewall"}', "src_ip", range_s, k=8),
        "latest_alerts": latest,
        "open_incidents": open_incidents,
    }


@app.get("/api/suricata/stats")
def suricata_stats(range: str = Query("7d"), _user: dict = Depends(get_current_user)):
    range_s = loki.parse_range(range)
    sel = '{job="suricata", eve_type="alert"}'
    recent = {}
    for kind in ("dns", "http", "tls"):
        events, _ = build_events(source="suricata", range_s=range_s, eve_type=kind, limit=8)
        recent[kind] = events
    alerts_recent, _ = build_events(source="suricata", range_s=range_s,
                                     eve_type="alert", limit=15)
    return {
        "range": loki.range_label(range_s),
        "total_alerts": instant_total(sel, range_s),
        "category_top": topk_instant(sel, "category", range_s, k=10),
        "signature_top": topk_instant(sel, "signature", range_s, k=12),
        "port_top": topk_instant(sel, "dest_port", range_s, k=10),
        "severity_series": ts_series(sel, "severity", range_s),
        "eve_proto_series": ts_series('{job="suricata"}', "eve_type, app_proto", range_s),
        "recent": recent,
        "alerts_recent": alerts_recent,
    }


@app.get("/api/firewall/stats")
def firewall_stats(range: str = Query("7d"), _user: dict = Depends(get_current_user)):
    range_s = loki.parse_range(range)
    sel = '{job="firewall"}'
    recent, _ = build_events(source="firewall", range_s=range_s, limit=15)
    return {
        "range": loki.range_label(range_s),
        "total": instant_total(sel, range_s),
        "proto_series": ts_series(sel, "proto", range_s),
        "port_top": topk_instant(sel, "dest_port", range_s, k=12),
        "src_top": topk_instant(sel, "src_ip", range_s, k=12),
        "iface_top": topk_instant(sel, "in_iface", range_s, k=8),
        "recent": recent,
    }


@app.get("/api/auth/stats")
def auth_stats(range: str = Query("7d"), _user: dict = Depends(get_current_user)):
    range_s = loki.parse_range(range)
    failed_sel = '{job="auth"} | result="Failed"'
    recent, _ = build_events(source="auth", range_s=range_s, limit=20)
    sudo_recent, _ = build_events(source="auth", range_s=range_s, q="sudo:", limit=10)
    return {
        "range": loki.range_label(range_s),
        "failed_total": instant_total(failed_sel, range_s),
        "accepted_total": instant_total('{job="auth"} | result="Accepted"', range_s),
        "failed_series": ts_series(failed_sel, "service", range_s),
        "failed_vs_accepted": {
            "failed": ts_series(failed_sel, "service", range_s),
            "accepted": ts_series('{job="auth"} | result="Accepted"', "service", range_s),
        },
        "src_top": topk_instant(failed_sel, "src_ip", range_s, k=12),
        "user_top": topk_instant(failed_sel, "username", range_s, k=10),
        "service_top": topk_instant('{job="auth"}', "service", range_s, k=6),
        "recent": recent,
        "sudo_recent": sudo_recent,
    }


@app.get("/api/audit/stats")
def audit_stats(range: str = Query("7d"), _user: dict = Depends(get_current_user)):
    range_s = loki.parse_range(range)
    sel = '{job="audit"}'
    failures, _ = build_events(source="audit", range_s=range_s, result="fail", limit=15)
    return {
        "range": loki.range_label(range_s),
        "total": instant_total(sel, range_s),
        "type_top": topk_instant(sel, "audit_type", range_s, k=12),
        "fail_exe_top": topk_instant('{job="audit"} | result="fail"', "exe", range_s, k=10),
        "user_top": topk_instant(sel, "username", range_s, k=10),
        "recent_failures": failures,
    }


@app.get("/api/events")
def events_search(
    source: str = Query("all"), range: str = Query("24h"), host: str = "",
    eve_type: str = "", category: str = "", severity: str = "", src_ip: str = "",
    dest_ip: str = "", dest_port: str = "", proto: str = "", service: str = "",
    result: str = "", username: str = "", audit_type: str = "", audit_key: str = "",
    q: str = "", limit: int = Query(100, ge=1, le=500), before: int | None = None,
    _user: dict = Depends(get_current_user),
):
    if source not in ("all", "suricata", "firewall", "auth", "audit", "misc"):
        raise HTTPException(status_code=400, detail="Unbekannte Quelle")
    events, next_before = build_events(
        source=source, range_s=loki.parse_range(range), host=host,
        eve_type=eve_type, category=category, severity=severity, src_ip=src_ip,
        dest_ip=dest_ip, dest_port=dest_port, proto=proto, service=service,
        result=result, username=username, audit_type=audit_type,
        audit_key=audit_key, q=q, limit=limit, before=before)
    return {"events": events, "next_before": next_before}


# --------------------------------------------------------------------------
# Archive (PostgreSQL daily rollups)
# --------------------------------------------------------------------------

@app.get("/api/archive")
def archive(days: int = Query(365, ge=0, le=3650),
            _user: dict = Depends(get_current_user)):
    if days not in (30, 90, 365, 1095, 0):
        days = 365
    date_filter = "WHERE day >= CURRENT_DATE - (%s::int * INTERVAL '1 day')" if days else ""
    params = [days] if days else []

    def series(sql):
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute(sql, params)
                return cur.fetchall()

    def clean(rows):
        out = []
        for r in rows:
            item = {}
            if "day" in r and r["day"] is not None:
                day = r["day"]
                item["day"] = day.isoformat() if hasattr(day, "isoformat") else str(day)
            for k, v in r.items():
                if k == "day":
                    continue
                item[k] = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
            out.append(item)
        return out

    alerts_daily = clean(series(
        f"SELECT day, COALESCE(SUM(event_count),0) AS value "
        f"FROM daily_suricata_alerts {date_filter} GROUP BY day ORDER BY day"))
    events_daily = clean(series(
        f"SELECT day, eve_type, COALESCE(SUM(event_count),0) AS value "
        f"FROM daily_suricata_events {date_filter} GROUP BY day, eve_type ORDER BY day"))
    auth_daily = clean(series(
        f"SELECT day, COALESCE(SUM(event_count),0) AS value FROM daily_auth "
        f"{'WHERE result=' + chr(39) + 'Failed' + chr(39) + (' AND day >= CURRENT_DATE - (%s::int * INTERVAL ' + chr(39) + '1 day' + chr(39) + ')' if days else '')} "
        f"GROUP BY day ORDER BY day"))
    firewall_daily = clean(series(
        f"SELECT day, COALESCE(SUM(event_count),0) AS value "
        f"FROM daily_firewall {date_filter} GROUP BY day ORDER BY day"))
    top_blocked = clean(series(
        f"SELECT src_ip, COALESCE(SUM(event_count),0) AS value FROM daily_firewall "
        f"{date_filter} GROUP BY src_ip ORDER BY value DESC LIMIT 15"))
    top_signatures = clean(series(
        f"SELECT signature, category, COALESCE(SUM(event_count),0) AS value "
        f"FROM daily_suricata_alerts {date_filter} GROUP BY signature, category "
        f"ORDER BY value DESC LIMIT 15"))
    top_auth_fail = clean(series(
        f"SELECT src_ip, COALESCE(SUM(event_count),0) AS value FROM daily_auth "
        f"{'WHERE result=' + chr(39) + 'Failed' + chr(39) + (' AND day >= CURRENT_DATE - (%s::int * INTERVAL ' + chr(39) + '1 day' + chr(39) + ')' if days else '')} "
        f"GROUP BY src_ip ORDER BY value DESC LIMIT 10"))
    return {
        "days": days,
        "series": {
            "alerts": alerts_daily, "events_by_type": events_daily,
            "auth_failed": auth_daily, "firewall": firewall_daily,
        },
        "top_blocked": top_blocked,
        "top_signatures": top_signatures,
        "top_auth_fail": top_auth_fail,
    }


# --------------------------------------------------------------------------
# Alerts
# --------------------------------------------------------------------------

def rule_public(row: dict) -> dict:
    out = dict(row)
    for key in ("silenced_until", "updated_at"):
        if out.get(key) is not None:
            out[key] = out[key].isoformat()
    return out


def incident_public(row: dict) -> dict:
    out = dict(row)
    for key in ("bucket_start", "first_seen", "last_seen", "notified_at",
                "last_notified_at", "acked_at"):
        if out.get(key) is not None:
            out[key] = out[key].isoformat()
    return out


@app.get("/api/alerts/rules")
def list_rules(_user: dict = Depends(get_current_user)):
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT * FROM alert_rules ORDER BY id")
            rows = cur.fetchall()
    return {"rules": [rule_public(r) for r in rows]}


class RuleUpdateIn(BaseModel):
    enabled: bool | None = None
    threshold: int | None = None
    window_minutes: int | None = None
    params: dict | None = None


@app.put("/api/alerts/rules/{key}")
def update_rule(key: str, payload: RuleUpdateIn,
                _user: dict = Depends(require_admin)):
    if payload.threshold is not None and not (1 <= payload.threshold <= 100000):
        raise HTTPException(status_code=400, detail="Schwelle muss zwischen 1 und 100000 liegen")
    if payload.window_minutes is not None and not (1 <= payload.window_minutes <= 10080):
        raise HTTPException(status_code=400, detail="Zeitfenster muss 1–10080 Minuten betragen")
    sets, params = ["updated_at = now()"], []
    if payload.enabled is not None:
        sets.append("enabled = %s"); params.append(payload.enabled)
    if payload.threshold is not None:
        sets.append("threshold = %s"); params.append(payload.threshold)
    if payload.window_minutes is not None:
        sets.append("window_minutes = %s"); params.append(payload.window_minutes)
    if payload.params is not None:
        sets.append("params = %s"); params.append(json.dumps(payload.params))
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(f"SELECT * FROM alert_rules WHERE key = %s", (key,))
            existing = cur.fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail="Regel nicht gefunden")
            if len(sets) > 1:
                params.append(key)
                cur.execute(
                    f"UPDATE alert_rules SET {', '.join(sets)} WHERE key = %s RETURNING *",
                    params)
                existing = cur.fetchone()
        conn.commit()
    return {"rule": rule_public(existing)}


class SilenceIn(BaseModel):
    hours: int = 24


@app.post("/api/alerts/rules/{key}/silence")
def silence_rule(key: str, payload: SilenceIn,
                 _user: dict = Depends(require_admin)):
    if not (0 <= payload.hours <= 720):
        raise HTTPException(status_code=400, detail="Stille Dauer muss 0–720 Stunden betragen")
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            if payload.hours == 0:
                cur.execute("UPDATE alert_rules SET silenced_until = NULL, updated_at = now() "
                            "WHERE key = %s RETURNING *", (key,))
            else:
                cur.execute("UPDATE alert_rules SET silenced_until = now() + "
                            "(%s::int * INTERVAL '1 hour'), updated_at = now() "
                            "WHERE key = %s RETURNING *", (payload.hours, key))
            row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Regel nicht gefunden")
        conn.commit()
    return {"rule": rule_public(row)}


@app.get("/api/alerts/incidents")
def list_incidents(status: str = Query("open"), limit: int = Query(100, ge=1, le=500),
                   _user: dict = Depends(get_current_user)):
    if status not in ("open", "acked", "all"):
        raise HTTPException(status_code=400, detail="Status muss open, acked oder all sein")
    sql = "SELECT * FROM alert_incidents"
    params = []
    if status != "all":
        sql += " WHERE status = %s"; params.append(status)
    sql += " ORDER BY first_seen DESC LIMIT %s"; params.append(limit)
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    return {"incidents": [incident_public(r) for r in rows]}


class AckIn(BaseModel):
    note: str = ""


@app.post("/api/alerts/incidents/{incident_id}/ack")
def ack_incident(incident_id: int, payload: AckIn,
                 user: dict = Depends(require_admin)):
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(
                "UPDATE alert_incidents SET status='acked', acked_by=%s, "
                "acked_at=now(), ack_note=%s WHERE id=%s RETURNING *",
                (user["username"], payload.note.strip(), incident_id))
            row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Incident nicht gefunden")
        conn.commit()
    return {"incident": incident_public(row)}


@app.post("/api/alerts/test")
def test_mail(_user: dict = Depends(require_admin)):
    if not alerts.smtp_configured():
        raise HTTPException(status_code=400,
                            detail="SMTP ist nicht konfiguriert (CUSTOS_SMTP_HOST/FROM/TO in der .env setzen)")
    body = ("Dies ist eine Testmail von Scutarius Custos.\n\n"
            f"Zeitpunkt: {datetime.now(timezone.utc).isoformat()}\n"
            "Wenn du diese Mail siehst, ist der SMTP-Versand korrekt eingerichtet.\n")
    try:
        alerts.send_mail("[Scutarius Custos] Testmail", body)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"SMTP-Versand fehlgeschlagen: {exc}") from exc
    return {"ok": True}


# --------------------------------------------------------------------------
# Static frontend
# --------------------------------------------------------------------------

if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


@app.get("/")
def index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file, headers={"Cache-Control": "no-cache, must-revalidate"})
    return JSONResponse({"service": "Scutarius Custos", "version": VERSION})


@app.get("/favicon.svg")
def favicon():
    fav = FRONTEND_DIR / "assets" / "favicon.svg"
    if fav.exists():
        return FileResponse(fav, media_type="image/svg+xml")
    return JSONResponse({"detail": "not found"}, status_code=404)

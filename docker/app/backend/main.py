"""Scutarius Custos web app: API (FastAPI) + static frontend.

The app replaces Grafana: it queries Loki (via the Loki HTTP API) and the
PostgreSQL archive (daily rollup tables) and serves the Scutarius-themed
SPA. Authentication uses a signed session cookie with roles admin/viewer;
an SMTP alert engine evaluates preset rules every minute.
"""
import base64
import concurrent.futures
import contextvars
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import alerts, auth, db, geoip, loki, update_check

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
    geoip.start_updater()
    update_check.start_checker()
    yield


app = FastAPI(title="Scutarius Custos", docs_url=None, redoc_url=None,
              openapi_url=None, lifespan=lifespan)

_locale_var = contextvars.ContextVar("custos_locale", default="de")


def current_locale() -> str:
    return _locale_var.get()


def tr(de_text: str, en_text: str) -> str:
    return en_text if current_locale() == "en" else de_text


@app.middleware("http")
async def locale_middleware(request, call_next):
    lang = "en" if request.headers.get("accept-language", "").lower().startswith("en") else "de"
    token = _locale_var.set(lang)
    try:
        return await call_next(request)
    finally:
        _locale_var.reset(token)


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
        raise HTTPException(status_code=401, detail=tr("Nicht angemeldet", "Not logged in"))
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail=tr("Nur für Admins", "Admins only"))
    return user


def validate_filter_value(value: str) -> str:
    value = (value or "").strip()
    if any(ch in value for ch in ('"', "\\", "\n", "\r", "`")):
        raise HTTPException(status_code=400, detail=tr("Ungültiger Filterwert", "Invalid filter value"))
    return value


def validate_password(password: str) -> None:
    if len(password or "") < 8:
        raise HTTPException(status_code=400, detail=tr("Passwort muss mindestens 8 Zeichen lang sein", "Password must be at least 8 characters long"))


def loki_fail(exc: loki.LokiError) -> HTTPException:
    return HTTPException(status_code=502, detail=tr("Loki nicht erreichbar: ", "Loki unreachable: ") + str(exc))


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


def flatten_events(result):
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
    return events


def build_events(source="all", range_s=86400, host="", eve_type="", category="",
                 severity="", src_ip="", dest_ip="", dest_port="", proto="",
                 service="", result="", username="", audit_type="", audit_key="",
                 q="", limit=100, before=None):
    host = validate_filter_value(host)
    q = (q or "").strip()
    if "`" in q:
        raise HTTPException(status_code=400, detail=tr("Ungültiger Suchtext", "Invalid search text"))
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
    events = flatten_events(result)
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
        raise HTTPException(status_code=401, detail=tr("Benutzername oder Passwort falsch", "Wrong username or password"))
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
        raise HTTPException(status_code=400, detail=tr("Aktuelles Passwort falsch", "Current password is wrong"))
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
                            detail=tr("Benutzername: 3–32 Zeichen, Buchstaben/Ziffern/_ . -", "Username: 3–32 characters, letters/digits/_ . -"))
    if payload.role not in ("admin", "viewer"):
        raise HTTPException(status_code=400, detail=tr("Rolle muss admin oder viewer sein", "Role must be admin or viewer"))
    validate_password(payload.password)
    if fetch_user_by_name(username) is not None:
        raise HTTPException(status_code=409, detail=tr("Benutzer existiert bereits", "User already exists"))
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
        raise HTTPException(status_code=404, detail=tr("Benutzer nicht gefunden", "User not found"))
    if payload.role is not None and payload.role not in ("admin", "viewer"):
        raise HTTPException(status_code=400, detail=tr("Rolle muss admin oder viewer sein", "Role must be admin or viewer"))
    if current["id"] == user_id:
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(status_code=400, detail=tr("Du kannst deine eigene Rolle nicht ändern", "You cannot change your own role"))
        if payload.is_active is False:
            raise HTTPException(status_code=400, detail=tr("Du kannst dich nicht selbst deaktivieren", "You cannot deactivate yourself"))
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
        raise HTTPException(status_code=400, detail=tr("Du kannst dich nicht selbst löschen", "You cannot delete yourself"))
    target = fetch_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=404, detail=tr("Benutzer nicht gefunden", "User not found"))
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute("SELECT count(*) AS n FROM app_users WHERE role='admin' AND is_active")
            admins = cur.fetchone()["n"]
            if target["role"] == "admin" and target["is_active"] and admins <= 1:
                raise HTTPException(status_code=400, detail=tr("Letzter Admin darf nicht gelöscht werden", "The last admin cannot be deleted"))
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
    flow_top = []
    try:
        merged = {}
        for alias, field in (("bts", "bytes_toserver"), ("btc", "bytes_toclient")):
            # Regexp extraction instead of the JSON parser: it also matches
            # stored lines with a leading space from real senders.
            flow_query = (
                f'sum by (src_ip, dest_ip) (sum_over_time('
                f'{{job="suricata", eve_type="flow"}} | regexp "{field}\\":(?P<{alias}>[0-9]+)" '
                f'| __error__="" | unwrap {alias} [{range_s}s]))'
            )
            for entry in loki.query_instant(flow_query, at_ns=now_ns()):
                metric = entry.get("metric", {})
                value = entry.get("value")
                try:
                    amount = float(value[1]) if value else 0.0
                except (TypeError, ValueError, IndexError):
                    continue
                key = (metric.get("src_ip", ""), metric.get("dest_ip", ""))
                merged[key] = merged.get(key, 0.0) + amount
        flow_top = [
            {"metric": {"src_ip": src, "dest_ip": dst}, "value": total}
            for (src, dst), total in sorted(merged.items(), key=lambda kv: kv[1], reverse=True)[:10]
        ]
    except Exception:
        flow_top = []
    return {
        "range": loki.range_label(range_s),
        "total_alerts": instant_total(sel, range_s),
        "flow_top": flow_top,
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
        raise HTTPException(status_code=400, detail=tr("Unbekannte Quelle", "Unknown source"))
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
        raise HTTPException(status_code=400, detail=tr("Schwelle muss zwischen 1 und 100000 liegen", "Threshold must be between 1 and 100000"))
    if payload.window_minutes is not None and not (1 <= payload.window_minutes <= 10080):
        raise HTTPException(status_code=400, detail=tr("Zeitfenster muss 1–10080 Minuten betragen", "Window must be 1–10080 minutes"))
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
                raise HTTPException(status_code=404, detail=tr("Regel nicht gefunden", "Rule not found"))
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
        raise HTTPException(status_code=400, detail=tr("Stille Dauer muss 0–720 Stunden betragen", "Silence duration must be 0–720 hours"))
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
                raise HTTPException(status_code=404, detail=tr("Regel nicht gefunden", "Rule not found"))
        conn.commit()
    return {"rule": rule_public(row)}


@app.get("/api/alerts/incidents")
def list_incidents(status: str = Query("open"), limit: int = Query(100, ge=1, le=500),
                   _user: dict = Depends(get_current_user)):
    if status not in ("open", "acked", "all"):
        raise HTTPException(status_code=400, detail=tr("Status muss open, acked oder all sein", "Status must be open, acked or all"))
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
                raise HTTPException(status_code=404, detail=tr("Incident nicht gefunden", "Incident not found"))
        conn.commit()
    return {"incident": incident_public(row)}


@app.post("/api/alerts/test")
def test_mail(_user: dict = Depends(require_admin)):
    if not alerts.smtp_configured():
        raise HTTPException(status_code=400,
                            detail=tr("SMTP ist nicht konfiguriert (CUSTOS_SMTP_HOST/FROM/TO in der .env setzen)",
                                      "SMTP is not configured (set CUSTOS_SMTP_HOST/FROM/TO in .env)"))
    try:
        alerts.send_mail(alerts.mail_texts()["test_subject"], alerts.test_mail_body())
    except Exception as exc:
        raise HTTPException(status_code=502,
                            detail=tr("SMTP-Versand fehlgeschlagen: ", "SMTP delivery failed: ") + str(exc)) from exc
    return {"ok": True}


# --------------------------------------------------------------------------
# GeoIP: status, IP dossier, world map
# --------------------------------------------------------------------------

def _ptr_lookup(ip: str):
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
            name = ex.submit(socket.gethostbyaddr, ip).result(timeout=3)
        return name[0] if name else None
    except Exception:
        return None


@app.get("/api/geoip/status")
def geoip_status_endpoint(_user: dict = Depends(get_current_user)):
    return geoip.status()


@app.get("/api/ip/dossier")
def ip_dossier(ip: str = Query(...), _user: dict = Depends(get_current_user)):
    try:
        addr = ipaddress.ip_address(ip.strip())
    except ValueError:
        raise HTTPException(status_code=400,
                            detail=tr("Ungültige IP-Adresse", "Invalid IP address"))
    ip = str(addr)
    range_s = 7 * 86400
    geo = geoip.lookup(ip)
    ptr = None if geo.get("private") else _ptr_lookup(ip)
    counts = {
        "suricata_alerts_src": instant_total(f'{{job="suricata", eve_type="alert"}} | src_ip="{ip}"', range_s),
        "suricata_src": instant_total(f'{{job="suricata"}} | src_ip="{ip}"', range_s),
        "suricata_dst": instant_total(f'{{job="suricata"}} | dest_ip="{ip}"', range_s),
        "firewall_src": instant_total(f'{{job="firewall"}} | src_ip="{ip}"', range_s),
        "firewall_dst": instant_total(f'{{job="firewall"}} | dest_ip="{ip}"', range_s),
        "auth_src": instant_total(f'{{job="auth"}} | src_ip="{ip}"', range_s),
    }
    end = now_ns()
    start = end - range_s * 1_000_000_000
    first_seen = last_seen = None
    try:
        q_src = f'{{job=~"suricata|firewall|auth"}} | src_ip="{ip}"'
        fwd = flatten_events(loki.query_range(q_src, start, end, limit=1, direction="forward"))
        if fwd:
            first_seen = fwd[0]["ts"]
        bwd = flatten_events(loki.query_range(q_src, start, end, limit=1, direction="backward"))
        if bwd:
            last_seen = bwd[0]["ts"]
    except loki.LokiError:
        pass
    timeline = []
    try:
        for query, lim in ((f'{{job=~"suricata|firewall|auth"}} | src_ip="{ip}"', 150),
                           (f'{{job=~"suricata|firewall"}} | dest_ip="{ip}"', 100)):
            result = loki.query_range(query, start, end, limit=lim, direction="backward")
            timeline.extend(flatten_events(result))
    except loki.LokiError as exc:
        raise loki_fail(exc) from exc
    timeline.sort(key=lambda e: e["ts_ns"], reverse=True)
    seen = set()
    merged = []
    for ev in timeline:
        key = (ev["ts_ns"], ev["line"])
        if key in seen:
            continue
        seen.add(key)
        merged.append(ev)
    hosts = sorted({e["host"] for e in merged if e.get("host")})
    archive_counts = {"firewall": 0.0, "alerts": 0.0, "auth": 0.0}
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                for key, table in (("firewall", "daily_firewall"),
                                   ("alerts", "daily_suricata_alerts"),
                                   ("auth", "daily_auth")):
                    cur.execute(
                        f"SELECT COALESCE(SUM(event_count),0) AS n FROM {table} WHERE src_ip = %s",
                        (ip,))
                    archive_counts[key] = float(cur.fetchone()["n"])
    except Exception:
        pass
    return {
        "ip": ip,
        "geo": geo,
        "ptr": ptr,
        "first_seen": first_seen,
        "last_seen": last_seen,
        "counts_7d": counts,
        "top_ports": {
            "firewall": topk_instant(f'{{job="firewall"}} | src_ip="{ip}"', "dest_port", range_s, k=8),
            "suricata": topk_instant(f'{{job="suricata", eve_type="alert"}} | src_ip="{ip}"', "dest_port", range_s, k=8),
        },
        "signatures": topk_instant(f'{{job="suricata", eve_type="alert"}} | src_ip="{ip}"', "signature", range_s, k=8),
        "auth": {
            "failed": instant_total(f'{{job="auth"}} | src_ip="{ip}" | result="Failed"', range_s),
            "accepted": instant_total(f'{{job="auth"}} | src_ip="{ip}" | result="Accepted"', range_s),
            "users": topk_instant(f'{{job="auth"}} | src_ip="{ip}"', "username", range_s, k=8),
        },
        "archive": archive_counts,
        "hosts": hosts,
        "timeline": merged[:200],
    }


_world_cache = {}


def _worldmap_payload(source: str, range_s: int) -> dict:
    cache_key = (source, range_s)
    cached = _world_cache.get(cache_key)
    if cached and time.time() - cached[0] < 60:
        return cached[1]
    if source == "both":
        fw = _worldmap_payload("firewall", range_s)
        su = _worldmap_payload("suricata", range_s)
        countries = {}
        for part in (fw, su):
            for code, count in (part.get("countries") or {}).items():
                countries[code] = countries.get(code, 0) + count
        points_map = {}
        for part in (fw, su):
            for pt in part.get("points") or []:
                key = (pt.get("lon"), pt.get("lat"))
                slot = points_map.get(key)
                if slot is None:
                    points_map[key] = dict(pt)
                else:
                    slot["count"] += pt.get("count", 0)
        payload = {
            "source": "both",
            "range": fw.get("range"),
            "truncated": bool(fw.get("truncated") or su.get("truncated")),
            "total_events": fw.get("total_events", 0) + su.get("total_events", 0),
            "private_count": fw.get("private_count", 0) + su.get("private_count", 0),
            "unlocated_count": fw.get("unlocated_count", 0) + su.get("unlocated_count", 0),
            "countries": countries,
            "points": sorted(points_map.values(), key=lambda p: p["count"], reverse=True)[:300],
            "target": fw.get("target") or su.get("target"),
            "generated_at": int(time.time() * 1000),
        }
        _world_cache[cache_key] = (time.time(), payload)
        return payload
    if source == "suricata":
        events, next_before = build_events(source="suricata", range_s=range_s,
                                           eve_type="alert", limit=5000)
    else:
        events, next_before = build_events(source="firewall", range_s=range_s, limit=5000)
    countries = {}
    points_map = {}
    dest_counts = {}
    private_count = 0
    unlocated = 0
    for ev in events:
        fields = ev.get("fields") or {}
        dest_ip = fields.get("dest_ip", "")
        if dest_ip:
            dest_counts[dest_ip] = dest_counts.get(dest_ip, 0) + 1
        ip = fields.get("src_ip", "")
        if not ip:
            continue
        geo = geoip.lookup(ip)
        if geo.get("private"):
            private_count += 1
            continue
        code = (geo.get("country_code") or "").upper()
        country_name = geo.get("country_name") or code
        if not geo.get("found") or not code:
            unlocated += 1
            continue
        # Keyed by country name: the vendored ECharts world map uses names.
        countries[country_name] = countries.get(country_name, 0) + 1
        lat, lon = geo.get("latitude"), geo.get("longitude")
        if lat is not None and lon is not None:
            try:
                key = (round(float(lat), 1), round(float(lon), 1))
            except (TypeError, ValueError):
                continue
            slot = points_map.get(key)
            if slot is None:
                points_map[key] = {"lon": key[1], "lat": key[0], "count": 0,
                                   "country_code": code,
                                   "country": geo.get("country_name"),
                                   "city": geo.get("city")}
            points_map[key]["count"] += 1
    points = sorted(points_map.values(), key=lambda p: p["count"], reverse=True)[:300]
    # Own location for rocket targets: most frequent public dest_ip (the
    # sensor's WAN address that inbound traffic is aimed at), geolocated.
    target = None
    for dip, _cnt in sorted(dest_counts.items(), key=lambda kv: -kv[1]):
        geo = geoip.lookup(dip)
        if geo.get("private") or not geo.get("found"):
            continue
        lat, lon = geo.get("latitude"), geo.get("longitude")
        if lat is None or lon is None:
            continue
        try:
            target = {"ip": dip, "lon": float(lon), "lat": float(lat),
                      "city": geo.get("city"), "country": geo.get("country_name")}
        except (TypeError, ValueError):
            continue
        break
    payload = {
        "source": source,
        "range": loki.range_label(range_s),
        "truncated": next_before is not None,
        "total_events": len(events),
        "private_count": private_count,
        "unlocated_count": unlocated,
        "countries": countries,
        "points": points,
        "target": target,
        "generated_at": int(time.time() * 1000),
    }
    _world_cache[cache_key] = (time.time(), payload)
    return payload


@app.get("/api/worldmap")
def worldmap(source: str = Query("firewall"), range: str = Query("7d"),
             _user: dict = Depends(get_current_user)):
    if source not in ("firewall", "suricata", "both"):
        raise HTTPException(status_code=400,
                            detail=tr("Quelle muss firewall, suricata oder both sein",
                                      "Source must be firewall, suricata or both"))
    return _worldmap_payload(source, loki.parse_range(range))


@app.get("/api/worldmap/live")
def worldmap_live(source: str = Query("firewall"), since: int = Query(0),
                  _user: dict = Depends(get_current_user)):
    if source not in ("firewall", "suricata", "both"):
        raise HTTPException(status_code=400,
                            detail=tr("Quelle muss firewall, suricata oder both sein",
                                      "Source must be firewall, suricata or both"))
    end = now_ns()
    start = int(since) if since else end - 60 * 1_000_000_000
    selectors = []
    if source in ("firewall", "both"):
        selectors.append('{job="firewall"}')
    if source in ("suricata", "both"):
        selectors.append('{job="suricata", eve_type="alert"}')
    impacts = []
    next_since = start
    all_events = []
    try:
        for selector in selectors:
            result = loki.query_range(selector, start, end, limit=500, direction="forward")
            all_events.extend(flatten_events(result))
    except loki.LokiError as exc:
        raise loki_fail(exc) from exc
    all_events.sort(key=lambda e: e["ts_ns"])
    for ev in all_events:
        if ev["ts_ns"] > next_since:
            next_since = ev["ts_ns"]
        if ev["ts_ns"] <= start and since:
            continue
        ip = (ev.get("fields") or {}).get("src_ip", "")
        if not ip:
            continue
        geo = geoip.lookup(ip)
        if geo.get("private") or not geo.get("found"):
            continue
        lat, lon = geo.get("latitude"), geo.get("longitude")
        if lat is None or lon is None:
            continue
        try:
            lat_f, lon_f = float(lat), float(lon)
        except (TypeError, ValueError):
            continue
        impacts.append({
            "ts": ev["ts"], "ts_ns": ev["ts_ns"], "src_ip": ip,
            "source": ev.get("source", ""),
            "country_code": geo.get("country_code"),
            "country": geo.get("country_name"), "city": geo.get("city"),
            "lon": lon_f, "lat": lat_f,
        })
    return {"impacts": impacts, "next_since": next_since, "server_now": end}


def _update_status_dict() -> dict:
    data = {
        "enabled": update_check.enabled(),
        "current_version": VERSION,
        "latest_version": None,
        "update_available": False,
        "release_url": "",
        "published_at": None,
        "checked_at": None,
        "error": "",
        "installed_version": None,
        "updater_last_run": None,
        "updater_status": "",
        "updater_message": "",
    }
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute("SELECT * FROM app_update_status WHERE id = 1")
                row = cur.fetchone()
        if row:
            for key in ("current_version", "latest_version", "update_available",
                        "release_url", "error", "installed_version",
                        "updater_status", "updater_message"):
                if row.get(key) is not None:
                    data[key] = row[key]
            for key in ("published_at", "checked_at", "updater_last_run"):
                if row.get(key) is not None:
                    data[key] = row[key].isoformat()
    except Exception:
        pass
    return data


@app.get("/api/update/status")
def update_status_endpoint(_user: dict = Depends(get_current_user)):
    return _update_status_dict()


@app.get("/api/status")
def status_page(_user: dict = Depends(require_admin)):
    remote_dir = os.environ.get("CUSTOS_REMOTE_DIR", "/var/log/remote")
    files = []
    try:
        for name in sorted(os.listdir(remote_dir)):
            path = os.path.join(remote_dir, name)
            if os.path.isfile(path):
                st = os.stat(path)
                files.append({
                    "name": name, "size_bytes": st.st_size,
                    "modified_at": datetime.fromtimestamp(
                        st.st_mtime, tz=timezone.utc).isoformat(),
                })
    except OSError:
        pass
    try:
        usage = shutil.disk_usage(remote_dir)
        disk = {"total": usage.total, "used": usage.used, "free": usage.free}
    except OSError:
        disk = None
    db_ok = False
    db_size = None
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute("SELECT pg_database_size(current_database()) AS n")
                db_size = int(cur.fetchone()["n"])
        db_ok = True
    except Exception:
        pass
    runs = []
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute("SELECT * FROM rollup_runs ORDER BY id DESC LIMIT 5")
                for row in cur.fetchall():
                    item = dict(row)
                    for key in ("day", "started_at", "finished_at"):
                        if item.get(key) is not None:
                            item[key] = item[key].isoformat()
                    runs.append(item)
    except Exception:
        pass
    parser_errors = {}
    for job in ("suricata", "firewall", "auth", "audit", "misc"):
        try:
            parser_errors[job] = instant_total(f'{{job="{job}"}} | __error__!=""', 86400)
        except Exception:
            parser_errors[job] = None
    lag = None
    try:
        latest, _nb = build_events(source="all", range_s=7 * 86400, limit=1)
        if latest:
            lag = max(0, int((now_ns() - latest[0]["ts_ns"]) / 1_000_000_000))
    except Exception:
        pass
    open_incidents = 0
    try:
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                cur.execute("SELECT count(*) AS n FROM alert_incidents WHERE status='open'")
                open_incidents = cur.fetchone()["n"]
    except Exception:
        pass
    s = alerts.smtp_settings()
    return {
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "loki_ready": loki.ready(),
        "db_ok": db_ok,
        "db_size_bytes": db_size,
        "ingest_lag_seconds": lag,
        "receiver_files": files,
        "disk": disk,
        "rollup_runs": runs,
        "parser_errors_24h": parser_errors,
        "geoip": geoip.status(),
        "smtp": {
            "configured": alerts.smtp_configured(s),
            "host": s["host"], "port": s["port"], "from": s["from"], "to": s["to"],
        },
        "open_incidents": open_incidents,
        "update": _update_status_dict(),
    }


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

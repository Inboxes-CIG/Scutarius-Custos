"""Alert rules, evaluation loop and SMTP notification (Scutarius Custos)."""
import json
import os
import smtplib
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from . import db, loki

REPEAT_NOTICE_HOURS = 4

DEFAULT_RULES = [
    {
        "key": "suricata_severity",
        "name": "Suricata: hohe Severity",
        "description": "Suricata-Alerts mit der konfigurierten Severity innerhalb des Zeitfensters.",
        "enabled": True, "threshold": 1, "window_minutes": 5,
        "params": {"severity": "1"},
    },
    {
        "key": "auth_failed_burst",
        "name": "Auth: Fehlversuch-Burst",
        "description": "Fehlgeschlagene Logins (SSH u. a.) pro Quell-IP innerhalb des Zeitfensters.",
        "enabled": True, "threshold": 10, "window_minutes": 10, "params": {},
    },
    {
        "key": "firewall_burst",
        "name": "Firewall: Block-Burst",
        "description": "Firewall-Events pro Quell-IP innerhalb des Zeitfensters.",
        "enabled": True, "threshold": 50, "window_minutes": 60, "params": {},
    },
    {
        "key": "audit_sensitive",
        "name": "Audit: sensible Ereignisse",
        "description": "auditd USER_CMD/USER_AUTH/USER_LOGIN/EXECVE (z. B. sudo) pro Host/Benutzer/Programm.",
        "enabled": True, "threshold": 1, "window_minutes": 15, "params": {},
    },
    {
        "key": "audit_fail_burst",
        "name": "Audit: Fehler-Burst",
        "description": "auditd-Ereignisse mit res=fail pro Programm innerhalb des Zeitfensters.",
        "enabled": True, "threshold": 10, "window_minutes": 15, "params": {},
    },
    {
        "key": "portscan_suspect",
        "name": "Firewall: Portscan-Verdacht",
        "description": "Eine Quell-IP kontaktiert viele verschiedene Zielports innerhalb des Zeitfensters.",
        "enabled": True, "threshold": 20, "window_minutes": 10, "params": {},
    },
    {
        "key": "dns_long_subdomain",
        "name": "DNS: lange Subdomain",
        "description": "DNS-Anfragen mit sehr langen Namen (ab 60 Zeichen) pro Quell-IP — möglicher Tunnel/DGA.",
        "enabled": True, "threshold": 10, "window_minutes": 15, "params": {},
    },
    {
        "key": "dns_nxdomain_rate",
        "name": "DNS: NXDOMAIN-Rate",
        "description": "Viele NXDOMAIN-Antworten pro Quell-IP innerhalb des Zeitfensters.",
        "enabled": True, "threshold": 20, "window_minutes": 15, "params": {},
    },
]

# Localized rule names for e-mail subjects/bodies.
RULE_MAIL_NAMES = {
    "suricata_severity": ("Suricata: hohe Severity", "Suricata: high severity"),
    "auth_failed_burst": ("Auth: Fehlversuch-Burst", "Auth: failed-login burst"),
    "firewall_burst": ("Firewall: Block-Burst", "Firewall: block burst"),
    "audit_sensitive": ("Audit: sensible Ereignisse", "Audit: sensitive events"),
    "audit_fail_burst": ("Audit: Fehler-Burst", "Audit: failure burst"),
    "portscan_suspect": ("Firewall: Portscan-Verdacht", "Firewall: possible port scan"),
    "dns_long_subdomain": ("DNS: lange Subdomain", "DNS: long subdomain"),
    "dns_nxdomain_rate": ("DNS: NXDOMAIN-Rate", "DNS: NXDOMAIN rate"),
}

MAIL_TEXT = {
    "de": {
        "alarm": "Scutarius Custos Alarm",
        "rule": "Regel",
        "events": "Ereignisse im Zeitfenster",
        "threshold": "Schwelle",
        "minutes": "Minuten",
        "time": "Zeitpunkt",
        "details": "Details",
        "test_subject": "[Scutarius Custos] Testmail",
        "test_body": "Dies ist eine Testmail von Scutarius Custos.\n\nZeitpunkt: {time}\nWenn du diese Mail siehst, ist der SMTP-Versand korrekt eingerichtet.\n",
    },
    "en": {
        "alarm": "Scutarius Custos alarm",
        "rule": "Rule",
        "events": "Events in window",
        "threshold": "Threshold",
        "minutes": "minutes",
        "time": "Time",
        "details": "Details",
        "test_subject": "[Scutarius Custos] test mail",
        "test_body": "This is a test mail from Scutarius Custos.\n\nTime: {time}\nIf you receive this mail, SMTP delivery is configured correctly.\n",
    },
}


def mail_lang() -> str:
    return "en" if os.environ.get("CUSTOS_MAIL_LANGUAGE", "de").lower().startswith("en") else "de"


def mail_texts() -> dict:
    return MAIL_TEXT[mail_lang()]


def mail_title(rule, breach) -> str:
    names = RULE_MAIL_NAMES.get(rule["key"])
    localized = names[1 if mail_lang() == "en" else 0] if names else rule["name"]
    title = breach["title"]
    if ": " in title:
        return localized + ": " + title.split(": ", 1)[1]
    return localized


def test_mail_body() -> str:
    return mail_texts()["test_body"].format(time=datetime.now(timezone.utc).isoformat())


def seed_rules(conn) -> None:
    with db.cursor(conn) as cur:
        cur.execute("SELECT key FROM alert_rules")
        existing = {row["key"] for row in cur.fetchall()}
        for rule in DEFAULT_RULES:
            if rule["key"] in existing:
                continue
            cur.execute(
                "INSERT INTO alert_rules (key, name, description, enabled, "
                "threshold, window_minutes, params) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (rule["key"], rule["name"], rule["description"], rule["enabled"],
                 rule["threshold"], rule["window_minutes"], json.dumps(rule["params"])),
            )
    conn.commit()


def smtp_settings() -> dict:
    return {
        "host": os.environ.get("CUSTOS_SMTP_HOST", "").strip(),
        "port": int(os.environ.get("CUSTOS_SMTP_PORT", "587") or 587),
        "username": os.environ.get("CUSTOS_SMTP_USERNAME", "").strip(),
        "password": os.environ.get("CUSTOS_SMTP_PASSWORD", ""),
        "from": os.environ.get("CUSTOS_SMTP_FROM", "").strip(),
        "to": [x.strip() for x in os.environ.get("CUSTOS_SMTP_TO", "").split(",") if x.strip()],
        "starttls": os.environ.get("CUSTOS_SMTP_STARTTLS", "true").lower() not in ("false", "0", "no"),
    }


def smtp_configured(settings=None) -> bool:
    s = settings or smtp_settings()
    return bool(s["host"] and s["from"] and s["to"])


def send_mail(subject: str, body: str) -> None:
    s = smtp_settings()
    if not smtp_configured(s):
        raise RuntimeError("SMTP ist nicht konfiguriert (CUSTOS_SMTP_HOST/FROM/TO fehlen in der .env)")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = s["from"]
    msg["To"] = ", ".join(s["to"])
    msg.set_content(body)
    if s["port"] == 465:
        server = smtplib.SMTP_SSL(s["host"], s["port"], timeout=20)
        try:
            if s["username"]:
                server.login(s["username"], s["password"])
            server.send_message(msg)
        finally:
            server.quit()
    else:
        with smtplib.SMTP(s["host"], s["port"], timeout=20) as server:
            if s["starttls"]:
                server.starttls()
            if s["username"]:
                server.login(s["username"], s["password"])
            server.send_message(msg)


def _breaches_for_rule(rule) -> list:
    window_s = int(rule["window_minutes"]) * 60
    key = rule["key"]
    breaches = []
    now_ns = int(time.time() * 1e9)
    if key == "suricata_severity":
        severity = str((rule.get("params") or {}).get("severity") or "1")
        query = (f'sum by (signature, src_ip, dest_ip) '
                 f'(count_over_time({{job="suricata", eve_type="alert"}} '
                 f'| severity="{severity}" [{window_s}s]))')
        dims = ("signature", "src_ip", "dest_ip")
    elif key == "auth_failed_burst":
        query = (f'sum by (src_ip) (count_over_time({{job="auth"}} '
                 f'| result="Failed" [{window_s}s]))')
        dims = ("src_ip",)
    elif key == "firewall_burst":
        query = f'sum by (src_ip) (count_over_time({{job="firewall"}} [{window_s}s]))'
        dims = ("src_ip",)
    elif key == "audit_sensitive":
        query = (f'sum by (host, username, exe, audit_type) '
                 f'(count_over_time({{job="audit"}} '
                 f'| audit_type=~"USER_CMD|USER_AUTH|USER_LOGIN|EXECVE" [{window_s}s]))')
        dims = ("host", "username", "exe", "audit_type")
    elif key == "audit_fail_burst":
        query = (f'sum by (host, exe) (count_over_time({{job="audit"}} '
                 f'| result="fail" [{window_s}s]))')
        dims = ("host", "exe")
    elif key == "dns_long_subdomain":
        query = (f'sum by (src_ip) (count_over_time({{job="suricata", eve_type="dns"}} '
                 f'| dns_query=~".{{60,}}" [{window_s}s]))')
        dims = ("src_ip",)
    elif key == "dns_nxdomain_rate":
        query = (f'sum by (src_ip) (count_over_time({{job="suricata", eve_type="dns"}} '
                 f'| dns_rcode=~"(?i:nxdomain)|^3$" [{window_s}s]))')
        dims = ("src_ip",)
    elif key == "portscan_suspect":
        return _portscan_breaches(rule, window_s)
    else:
        return breaches
    series = loki.query_instant(query, at_ns=now_ns)
    threshold = int(rule["threshold"])
    for entry in series:
        metric = entry.get("metric", {})
        value = entry.get("value")
        count = 0
        try:
            count = int(float(value[1])) if value else 0
        except (TypeError, ValueError, IndexError):
            continue
        if count < threshold:
            continue
        dedupe = "|".join(str(metric.get(d, "")) for d in dims)
        detail = {d: metric.get(d, "") for d in dims}
        detail["count"] = count
        detail["threshold"] = threshold
        detail["window_minutes"] = int(rule["window_minutes"])
        breaches.append({
            "dedupe_key": dedupe,
            "title": f"{rule['name']}: " + ", ".join(
                f"{d}={metric.get(d, '')}" for d in dims if metric.get(d)),
            "detail": detail,
            "count": count,
        })
    return breaches


def _portscan_breaches(rule, window_s) -> list:
    """Distinct destination ports per source IP within the window."""
    from collections import Counter

    now_ns = int(time.time() * 1e9)
    start_ns = now_ns - window_s * 1_000_000_000
    series = loki.query_range('{job="firewall"}', start_ns, now_ns,
                              limit=5000, direction="backward")
    per_src = {}
    for entry in series:
        # Log query results carry labels under "stream" (metric queries use "metric").
        fields = entry.get("stream") or entry.get("metric", {})
        src_ip = fields.get("src_ip", "")
        dest_port = fields.get("dest_port", "")
        if not src_ip:
            continue
        bucket = per_src.setdefault(src_ip, {"ports": set(), "count": 0, "port_counts": Counter()})
        bucket["count"] += len(entry.get("values", []))
        if dest_port:
            bucket["ports"].add(str(dest_port))
            bucket["port_counts"][str(dest_port)] += 1
    threshold = int(rule["threshold"])
    breaches = []
    for src_ip, bucket in per_src.items():
        distinct = len(bucket["ports"])
        if distinct < threshold:
            continue
        top_ports = [p for p, _c in bucket["port_counts"].most_common(10)]
        detail = {
            "src_ip": src_ip, "distinct_ports": distinct,
            "events": bucket["count"], "threshold": threshold,
            "window_minutes": int(rule["window_minutes"]),
            "top_ports": top_ports,
        }
        breaches.append({
            "dedupe_key": src_ip,
            "title": f"{rule['name']}: src_ip={src_ip}",
            "detail": detail,
            "count": distinct,
        })
    return breaches


def _mail_body(rule, breach, incident_id) -> str:
    texts = mail_texts()
    public_url = os.environ.get("CUSTOS_PUBLIC_URL", "").rstrip("/")
    lines = [
        texts["alarm"],
        "",
        mail_title(rule, breach),
        "",
        f"{texts['rule']}: {mail_title(rule, breach).split(':')[0]} ({rule['key']})",
        f"{texts['events']}: {breach['count']} "
        f"({texts['threshold']}: {rule['threshold']} in {rule['window_minutes']} {texts['minutes']})",
        "",
        json.dumps(breach["detail"], ensure_ascii=False, indent=2),
        "",
        f"{texts['time']}: {datetime.now(timezone.utc).isoformat()}",
    ]
    if public_url:
        lines += ["", f"{texts['details']}: {public_url}/#/alerts (Incident #{incident_id})"]
    return "\n".join(lines) + "\n"


def evaluate_all() -> int:
    """Run once over all enabled rules; returns number of breaches seen."""
    now = datetime.now(timezone.utc)
    notices = []
    breaches_total = 0
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(
                "SELECT * FROM alert_rules WHERE enabled = TRUE "
                "AND (silenced_until IS NULL OR silenced_until <= now())")
            rules = cur.fetchall()
        conn.commit()
    for rule in rules:
        try:
            breaches = _breaches_for_rule(rule)
        except Exception as exc:  # Loki down etc. — next cycle retries
            print(f"alerts: rule {rule['key']} evaluation failed: {exc}", flush=True)
            continue
        breaches_total += len(breaches)
        window_s = int(rule["window_minutes"]) * 60
        bucket_start = datetime.fromtimestamp(
            int(now.timestamp()) // window_s * window_s, tz=timezone.utc)
        for breach in breaches:
            with db.connect() as conn:
                with db.cursor(conn) as cur:
                    cur.execute(
                        """
                        INSERT INTO alert_incidents
                            (rule_key, dedupe_key, bucket_start, title, detail,
                             occurrence_count, first_seen, last_seen)
                        VALUES (%s,%s,%s,%s,%s,%s,now(),now())
                        ON CONFLICT (rule_key, dedupe_key, bucket_start) DO UPDATE SET
                            occurrence_count = EXCLUDED.occurrence_count,
                            last_seen = now(),
                            detail = EXCLUDED.detail,
                            title = EXCLUDED.title
                        RETURNING id, status, last_notified_at
                        """,
                        (rule["key"], breach["dedupe_key"], bucket_start,
                         breach["title"], json.dumps(breach["detail"]),
                         breach["count"]),
                    )
                    row = cur.fetchone()
                conn.commit()
            last_notified = row["last_notified_at"]
            repeat_due = (
                last_notified is None
                or (now - last_notified) >= timedelta(hours=REPEAT_NOTICE_HOURS))
            if row["status"] == "open" and repeat_due and smtp_configured():
                notices.append((rule, breach, row["id"]))
    for rule, breach, incident_id in notices:
        error = ""
        try:
            send_mail(f"[Scutarius Custos] {mail_title(rule, breach)}",
                      _mail_body(rule, breach, incident_id))
        except Exception as exc:  # recorded below; retry after repeat interval
            error = str(exc)
            print(f"alerts: mail for incident #{incident_id} failed: {error}", flush=True)
        with db.connect() as conn:
            with db.cursor(conn) as cur:
                if error:
                    cur.execute(
                        "UPDATE alert_incidents SET last_notified_at = now(), "
                        "detail = detail || %s::jsonb WHERE id = %s",
                        (json.dumps({"notify_error": error}), incident_id))
                else:
                    cur.execute(
                        "UPDATE alert_incidents SET notified_at = COALESCE(notified_at, now()), "
                        "last_notified_at = now() WHERE id = %s", (incident_id,))
            conn.commit()
    return breaches_total


def run_forever() -> None:
    while True:
        try:
            evaluate_all()
        except Exception as exc:
            print(f"alerts: evaluation cycle failed: {exc}", flush=True)
        time.sleep(60)

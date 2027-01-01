"""Daily check for newer GitHub releases (display only).

The container never updates itself (no Docker socket, no git access by
design): it only records whether a newer release exists. Running the actual
update is the host-side update.sh script, which writes its result into the
same table.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from . import db

REPO = os.environ.get("CUSTOS_UPDATE_REPO", "Inboxes-CIG/Scutarius-Custos")
INTERVAL_SECONDS = 86400


def enabled() -> bool:
    return os.environ.get("CUSTOS_UPDATE_CHECK", "on").strip().lower() not in ("off", "false", "0", "no")


def current_version() -> str:
    return os.environ.get("CUSTOS_VERSION", "0.3.0").strip()


def _parse_version(value: str):
    match = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", (value or "").strip())
    if not match:
        return (0, 0, 0)
    return tuple(int(x) for x in match.groups())


def _upsert(latest, release_url, published_at, available, error):
    with db.connect() as conn:
        with db.cursor(conn) as cur:
            cur.execute(
                """
                INSERT INTO app_update_status
                    (id, current_version, latest_version, update_available,
                     release_url, published_at, checked_at, error)
                VALUES (1, %s, %s, %s, %s, %s, now(), %s)
                ON CONFLICT (id) DO UPDATE SET
                    current_version = EXCLUDED.current_version,
                    latest_version = COALESCE(EXCLUDED.latest_version, app_update_status.latest_version),
                    update_available = EXCLUDED.update_available,
                    release_url = COALESCE(NULLIF(EXCLUDED.release_url, ''), app_update_status.release_url),
                    published_at = COALESCE(EXCLUDED.published_at, app_update_status.published_at),
                    checked_at = now(),
                    error = EXCLUDED.error
                """,
                (current_version(), latest, available, release_url or "",
                 published_at, error),
            )
        conn.commit()


def check_once() -> None:
    if not enabled():
        return
    url = f"https://api.github.com/repos/{REPO}/releases/latest"
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Scutarius-Custos-Updater",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latest = (data.get("tag_name") or "").strip()
        if not latest:
            raise RuntimeError("GitHub response without tag_name")
        available = _parse_version(latest) > _parse_version(current_version())
        _upsert(latest, data.get("html_url") or "", data.get("published_at"),
                available, "")
        print(f"updates: checked GitHub, latest={latest} "
              f"(current={current_version()}, available={available})", flush=True)
    except Exception as exc:
        _upsert(None, "", None, False, str(exc)[:300])
        print(f"updates: GitHub check failed: {exc}", flush=True)


def run_forever() -> None:
    while True:
        try:
            check_once()
        except Exception as exc:
            print(f"updates: check cycle failed: {exc}", flush=True)
        time.sleep(INTERVAL_SECONDS)


def start_checker() -> None:
    if not enabled():
        print("updates: update check disabled (CUSTOS_UPDATE_CHECK)", flush=True)
        return
    thread = threading.Thread(target=run_forever, daemon=True, name="update-checker")
    thread.start()

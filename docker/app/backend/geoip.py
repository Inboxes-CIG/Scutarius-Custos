"""Automatic GeoIP database handling (DB-IP Lite MMDB, no key required).

The updater downloads the monthly DB-IP Lite city and ASN databases on first
start and refreshes them weekly in the background (atomic replace; the old
database stays active on failure). Lookups merge both readers and handle
MaxMind-style nested records as well as DB-IP's flat records.
"""
import gzip
import ipaddress
import os
import shutil
import threading
import time
from datetime import datetime, timedelta, timezone

try:
    import maxminddb
except Exception:  # pragma: no cover - dependency present in the image
    maxminddb = None

GEOIP_DIR = os.environ.get("GEOIP_DIR", "/var/lib/geoip")
FILES = {
    "city": {
        "dest": os.path.join(GEOIP_DIR, "dbip-city-lite.mmdb"),
        "template": "https://download.db-ip.com/free/dbip-city-lite-{ym}.mmdb.gz",
    },
    "asn": {
        "dest": os.path.join(GEOIP_DIR, "dbip-asn-lite.mmdb"),
        "template": "https://download.db-ip.com/free/dbip-asn-lite-{ym}.mmdb.gz",
    },
}
REFRESH_AFTER_DAYS = 6
_lock = threading.Lock()
_readers = {"city": None, "asn": None}
_status = {
    kind: {"present": False, "size_bytes": 0, "updated_at": None,
           "last_error": "", "last_check_at": None}
    for kind in FILES
}
_cache = {}


def _candidate_months():
    now = datetime.now(timezone.utc)
    months = []
    cursor = now.replace(day=1)
    for _ in range(3):
        months.append(cursor.strftime("%Y-%m"))
        year = cursor.year + (cursor.month - 1) // 12
        month = (cursor.month - 2) % 12 + 1
        cursor = cursor.replace(year=year, month=month)
    return months


def _open_readers():
    if maxminddb is None:
        return
    for kind, cfg in FILES.items():
        path = cfg["dest"]
        reader = None
        if os.path.exists(path):
            try:
                reader = maxminddb.open_database(path)
            except Exception as exc:
                _status[kind]["last_error"] = f"cannot open database: {exc}"
        with _lock:
            old = _readers.get(kind)
            _readers[kind] = reader
            _cache.clear()
        if old is not None:
            try:
                old.close()
            except Exception:
                pass


def _download(template: str, dest: str) -> bool:
    import urllib.error
    import urllib.request

    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    last_error = "no candidate month succeeded"
    for ym in _candidate_months():
        url = template.format(ym=ym)
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Scutarius-Custos/0.3 (geoip-updater)"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                if resp.status != 200:
                    last_error = f"HTTP {resp.status} for {url}"
                    continue
                with open(tmp, "wb") as fh:
                    with gzip.GzipFile(fileobj=resp) as gz:
                        shutil.copyfileobj(gz, fh, length=1024 * 256)
            os.replace(tmp, dest)
            return True
        except Exception as exc:
            last_error = f"{url}: {exc}"
            try:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            except OSError:
                pass
            continue
    raise RuntimeError(last_error)


def ensure_fresh() -> None:
    for kind, cfg in FILES.items():
        dest = cfg["dest"]
        st = _status[kind]
        st["last_check_at"] = datetime.now(timezone.utc).isoformat()
        needs = True
        if os.path.exists(dest):
            age = datetime.now(timezone.utc) - datetime.fromtimestamp(
                os.path.getmtime(dest), tz=timezone.utc)
            needs = age > timedelta(days=REFRESH_AFTER_DAYS)
            st["present"] = True
            st["size_bytes"] = os.path.getsize(dest)
            st["updated_at"] = datetime.fromtimestamp(
                os.path.getmtime(dest), tz=timezone.utc).isoformat()
        if needs:
            try:
                if _download(cfg["template"], dest):
                    st["present"] = True
                    st["size_bytes"] = os.path.getsize(dest)
                    st["updated_at"] = datetime.fromtimestamp(
                        os.path.getmtime(dest), tz=timezone.utc).isoformat()
                    st["last_error"] = ""
                    print(f"geoip: updated {kind} database", flush=True)
            except Exception as exc:
                st["last_error"] = str(exc)[:300]
                print(f"geoip: {kind} update failed (keeping previous): {exc}", flush=True)
    _open_readers()


def run_forever() -> None:
    while True:
        try:
            ensure_fresh()
        except Exception as exc:
            print(f"geoip: updater cycle failed: {exc}", flush=True)
        time.sleep(6 * 3600)


def start_updater() -> None:
    thread = threading.Thread(target=run_forever, daemon=True, name="geoip-updater")
    thread.start()


def status() -> dict:
    out = {}
    for kind, st in _status.items():
        dest = FILES[kind]["dest"]
        entry = dict(st)
        entry["present"] = os.path.exists(dest)
        if entry["present"]:
            entry["size_bytes"] = os.path.getsize(dest)
            entry["updated_at"] = datetime.fromtimestamp(
                os.path.getmtime(dest), tz=timezone.utc).isoformat()
        entry["reader_open"] = _readers.get(kind) is not None
        out[kind] = entry
    out["dir"] = GEOIP_DIR
    return out


def _dig(record, *paths):
    for path in paths:
        cur = record
        ok = True
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                ok = False
                break
        if ok and cur not in (None, ""):
            return cur
    return None


def _record_for(reader, ip):
    if reader is None:
        return None
    try:
        record = reader.get(ip)
    except Exception:
        return None
    return record if isinstance(record, dict) else None


def lookup(ip: str) -> dict:
    """Merged GeoIP record for an IP (city + ASN), tolerant to DB shapes."""
    ip = (ip or "").strip()
    result = {
        "ip": ip, "found": False, "private": False,
        "country_code": None, "country_name": None, "region": None,
        "city": None, "latitude": None, "longitude": None,
        "asn": None, "asn_org": None,
    }
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return result
    result["private"] = bool(
        addr.is_private or addr.is_loopback or addr.is_reserved
        or addr.is_link_local or addr.is_multicast or addr.is_unspecified)
    if ip in _cache:
        return dict(_cache[ip])
    city_rec = _record_for(_readers.get("city"), ip)
    if city_rec:
        result["found"] = True
        result["country_code"] = _dig(
            city_rec, "country_code", "country.iso_code", "country.isoCode",
            "registered_country.iso_code")
        result["country_name"] = _dig(
            city_rec, "country_name", "country.names.en", "country.name")
        result["region"] = _dig(
            city_rec, "region_name", "region", "subdivisions.0.names.en")
        result["city"] = _dig(city_rec, "city_name", "city.names.en", "city")
        result["latitude"] = _dig(city_rec, "latitude", "location.latitude")
        result["longitude"] = _dig(city_rec, "longitude", "location.longitude")
    asn_rec = _record_for(_readers.get("asn"), ip)
    if asn_rec:
        result["found"] = True
        asn_val = _dig(asn_rec, "asn", "autonomous_system_number")
        if asn_val is not None:
            result["asn"] = f"AS{asn_val}" if not str(asn_val).startswith("AS") else str(asn_val)
        result["asn_org"] = _dig(
            asn_rec, "asn_organization", "organization",
            "autonomous_system_organization")
    if len(_cache) > 50000:
        _cache.clear()
    _cache[ip] = dict(result)
    return result

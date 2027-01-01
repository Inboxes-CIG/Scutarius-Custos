"""Minimal Loki HTTP client (stdlib urllib) + range helpers."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

RANGES = {"1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800}


def loki_url() -> str:
    return (os.environ.get("LOKI_URL") or "http://loki:3100").rstrip("/")


def parse_range(value) -> int:
    return RANGES.get(value or "", 86400)


def range_label(seconds: int) -> str:
    return RANGES_INV.get(seconds, "24h")


RANGES_INV = {v: k for k, v in RANGES.items()}


def step_for(range_seconds: int) -> int:
    if range_seconds <= 3600:
        return 60
    if range_seconds <= 21600:
        return 300
    if range_seconds <= 86400:
        return 900
    return 3600


class LokiError(Exception):
    def __init__(self, status, body=""):
        super().__init__(f"Loki HTTP {status}: {body[:300]}")
        self.status = status
        self.body = body


def _get(path: str, params: dict, timeout: int = 30):
    url = loki_url() + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise LokiError(exc.code, body) from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise LokiError(0, str(exc)) from exc


def ready(timeout: int = 3) -> bool:
    try:
        req = urllib.request.Request(loki_url() + "/ready")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def query_range(query: str, start_ns: int, end_ns: int, step_s=None,
                limit: int = 1000, direction: str = "backward"):
    params = {"query": query, "start": start_ns, "end": end_ns,
              "limit": limit, "direction": direction}
    if step_s:
        params["step"] = f"{step_s}s"
    payload = _get("/loki/api/v1/query_range", params, timeout=60)
    return payload["data"]["result"]


def query_instant(query: str, at_ns=None):
    params = {"query": query}
    if at_ns:
        params["time"] = at_ns
    payload = _get("/loki/api/v1/query", params, timeout=60)
    return payload["data"]["result"]


def series_points(series):
    """Loki matrix result -> [{name, metric, points:[[ts_ms,val],...]}]."""
    out = []
    for entry in series:
        vals = entry.get("values") or []
        if not vals and "value" in entry:
            vals = [entry["value"]]
        points = []
        for pair in vals:
            try:
                raw = float(pair[0])
                value = float(pair[1])
            except (TypeError, ValueError, IndexError):
                continue
            # Loki metric results carry epoch seconds; log lines use ns.
            if raw > 1e14:        # nanoseconds
                ts_ms = raw / 1_000_000
            elif raw > 1e11:      # milliseconds
                ts_ms = raw
            else:                 # seconds
                ts_ms = raw * 1000
            points.append([int(ts_ms), value])
        metric = entry.get("metric", {})
        out.append({"metric": metric, "points": points})
    return out


def scalar(series) -> float:
    total = 0.0
    for entry in series:
        value = entry.get("value")
        if value is not None:
            try:
                total += float(value[1])
            except (TypeError, ValueError, IndexError):
                pass
        else:
            for pair in entry.get("values", []):
                try:
                    total += float(pair[1])
                except (TypeError, ValueError, IndexError):
                    continue
    return total

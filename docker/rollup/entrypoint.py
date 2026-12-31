#!/usr/bin/env python3
"""Rollup container loop: run the daily rollup, then sleep until local midnight.

Parity with the native systemd timer (daily 00:15): on start the rollup for
*yesterday* runs immediately (idempotent), subsequent runs happen at each
local midnight (timezone from CUSTOS_TIMEZONE, default Europe/Berlin).
"""

import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROLLUP = "/usr/local/bin/scutarius-custos-rollup.py"


def log(message):
    print(f"[custos-rollup] {message}", flush=True)


def seconds_until_midnight(tz):
    now = datetime.now(tz)
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), tzinfo=tz)
    return max(60, (midnight - now).total_seconds())


def main():
    tz_name = os.environ.get("CUSTOS_TIMEZONE", "Europe/Berlin")
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    while True:
        log(f"running rollup (timezone={tz_name}) ...")
        proc = subprocess.run([sys.executable, ROLLUP])
        log(f"rollup finished with exit code {proc.returncode}")
        wait = seconds_until_midnight(tz)
        log(f"sleeping {int(wait)}s until next midnight ({tz_name})")
        try:
            time.sleep(wait)
        except KeyboardInterrupt:
            log("interrupted, exiting")
            return 0


if __name__ == "__main__":
    sys.exit(main())

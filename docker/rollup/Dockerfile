# Scutarius Custos rollup container (Docker variant)
# Runs the same daily Loki -> PostgreSQL rollup as the native systemd timer;
# entrypoint.py additionally sleeps until the next local midnight.
FROM python:3.13-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client tzdata \
 && rm -rf /var/lib/apt/lists/*

COPY scripts/scutarius-custos-rollup.py /usr/local/bin/scutarius-custos-rollup.py
COPY docker/rollup/entrypoint.py /usr/local/bin/custos-rollup-entrypoint.py
RUN chmod +x /usr/local/bin/scutarius-custos-rollup.py \
             /usr/local/bin/custos-rollup-entrypoint.py

ENTRYPOINT ["python3", "/usr/local/bin/custos-rollup-entrypoint.py"]

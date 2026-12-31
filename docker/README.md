# Scutarius Custos — Docker-Variante

Dieselbe Anwendung wie die native Installation (siehe [`../README.md`](../README.md)),
aber als Docker-Compose-Stack statt systemd. Konfigurationen, Parser,
Dashboards und Datenbankschema kommen aus denselben Dateien wie nativ
(`../configs/`); nur die Endpunkte im Compose-Netz (`loki:3100`,
`postgres:5432`) werden per Umgebungsvariable umgeschaltet.

## Schnellstart

Voraussetzung: Docker Engine + Compose v2 auf dem Receiver-Host.

```bash
cd docker
cp .env.example .env
# In .env anpassen (LAN-IP des Hosts + starke Passwörter, z. B. openssl rand -hex 24):
#   RECEIVER_BIND_IP / GRAFANA_BIND_IP = LAN-IP dieses Hosts
#   GRAFANA_ADMIN_PASSWORD, CUSTOS_ROLLUP_PASSWORD = neu generieren
docker compose up -d --build
docker compose ps
```

Danach Grafana öffnen: `http://<LAN-IP>:3000` (User `admin`).

## Sender aktivieren

Wie nativ: Das Snippet aus `../configs/sender/60-scutarius-to-custos.conf`
auf dem Scutarius-Host einspielen, `CUSTOS_RECEIVER_IP` = LAN-IP des
Docker-Hosts (Port `RSYSLOG_PORT`, Default 514):

```bash
sudo sed "s/CUSTOS_RECEIVER_IP/<LAN-IP-des-Docker-Hosts>/" \
    ../configs/sender/60-scutarius-to-custos.conf \
  | sudo tee /etc/rsyslog.d/60-scutarius-to-custos.conf
sudo systemctl restart rsyslog    # auf dem SENDER
```

## Dienste

| Service | Image | Zweck / Ports |
|---|---|---|
| `receiver` | selbst gebaut (`ubuntu:24.04` + rsyslog) | TCP/514 vom Sender → Volume `remote-logs` |
| `alloy` | `grafana/alloy:v1.9.2` | parst die Receiver-Dateien → Loki |
| `loki` | `grafana/loki:3.4.2` | nur intern (`loki:3100`), kein Host-Port |
| `postgres` | `postgres:17-alpine` | Archiv `scutarius_custos`, nur intern (`postgres:5432`) |
| `grafana` | `grafana/grafana:12.1.0` | `${GRAFANA_BIND_IP}:3000` im LAN |
| `rollup` | selbst gebaut (`python:3.13-slim`) | täglicher Loki→PostgreSQL-Rollup um Mitternacht (`CUSTOS_TIMEZONE`) |

Alle Daten liegen in benannten Volumes (`loki-data`, `postgres-data`,
`grafana-data`, `alloy-data`, `remote-logs`).

## Unterschiede zur nativen Variante

- **Ein DB-User:** Container nutzen `custos_rollup` auch für Grafana
  (nativ getrennt: Rollup schreibend, Grafana nur lesend).
- **Empfangsdateien:** `0644` statt `0640`, damit Alloy als fremde UID
  im gemeinsamen Volume lesen kann.
- **Rollup-Takt:** Container-Loop schläft bis Mitternacht statt systemd-Timer.
- Loki lauscht auf `0.0.0.0`, ist aber nur im Compose-Netz erreichbar
  (kein `ports:`-Mapping) — wie nativ kein Zugriff von außen.

## Betrieb

```bash
docker compose logs -f loki alloy receiver     # Logs ansehen
docker compose exec rollup python3 /usr/local/bin/scutarius-custos-rollup.py --dry-run
docker compose exec rollup python3 /usr/local/bin/scutarius-custos-rollup.py --days 7   # Backfill
docker compose pull && docker compose up -d --build   # Update
```

Backup: `docker compose exec postgres pg_dump -U custos_rollup scutarius_custos > backup.sql`
plus die Volumes (v. a. `postgres-data`) und `docker/.env` (Secrets!).

## Troubleshooting

- `port is already allocated`: Host-Port 514/3000 belegt → `RSYSLOG_PORT`/
  `GRAFANA_PORT` in `.env` anpassen oder Altprozess stoppen.
- Keine Logs in Grafana: `docker compose logs receiver alloy` prüfen,
  Sender-IP in `RECEIVER_BIND_IP` bzw. Host-Firewall (TCP/514 nur vom Sender).
- DB-Probleme: `docker compose logs postgres`; Schema wird beim ersten
  Start automatisch aus `../configs/postgres/schema.sql` angelegt.

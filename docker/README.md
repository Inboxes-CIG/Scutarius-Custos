# Scutarius Custos — Docker-Variante (v0.2.0)

Docker-Compose-Stack: rsyslog-Receiver, Grafana Alloy, Loki, PostgreSQL,
täglicher Rollup und die **eigene Web-App** (FastAPI + ECharts, Scutarius-Themes).
Der **Sender auf dem Scutarius-Host ist unverändert** (in Scutarius als Option
eingebaut, Snippet in `../configs/sender/`). Seit v0.2.0 gibt es keine
Grafana-Instanz mehr und keinen nativen Installationsweg.

## Schnellstart

Voraussetzung: Docker Engine + Compose v2 auf dem Custos-Host.

```bash
cd docker
cp .env.example .env
# In .env anpassen:
#   RECEIVER_BIND_IP / APP_BIND_IP = LAN-IP dieses Hosts
#   CUSTOS_ADMIN_PASSWORD, CUSTOS_ROLLUP_PASSWORD, CUSTOS_SESSION_SECRET = neu generieren
#     (openssl rand -hex 24 bzw. -hex 32)
#   optional SMTP: CUSTOS_SMTP_* für Alarm-Mails
docker compose up -d --build
docker compose ps
```

Danach die App öffnen: `http://<LAN-IP>:8080` — Login mit dem Bootstrap-Admin
aus der `.env` (`CUSTOS_ADMIN_USER`/`CUSTOS_ADMIN_PASSWORD`), danach in der
UI unter „Benutzer & Konto“ das Passwort ändern und ggf. weitere Benutzer
(Admin/Viewer) anlegen.

## Sender

Unverändert: Der Scutarius-Sender schickt rsyslog per TCP/514 an diesen Host
(`RECEIVER_BIND_IP:<RSYSLOG_PORT>`). Der Receiver schreibt je Quelle eine
Datei (`/var/log/remote/<quelle>.log`, logrotate 7 Tage im Container),
Alloy parst sie nach Loki. Am Sender ist für v0.2.0 nichts anzupassen —
das Snippet in `../configs/sender/60-scutarius-to-custos.conf` beschreibt
die eingebaute Option nur zur Referenz.

## Dienste

| Service | Image | Zweck / Ports |
|---|---|---|
| `receiver` | selbst gebaut (`ubuntu:24.04` + rsyslog + logrotate/cron) | TCP/514 vom Sender → Volume `remote-logs` |
| `alloy` | `grafana/alloy:v1.9.2` | parst die Receiver-Dateien → Loki |
| `loki` | `grafana/loki:3.4.2` | nur intern (`loki:3100`), kein Host-Port, 7 Tage Retention |
| `postgres` | `postgres:17-alpine` | Archiv `scutarius_custos` + App-Daten (Benutzer, Alerts), nur intern |
| `app` | selbst gebaut (`python:3.13-slim`, FastAPI) | Web-App auf `${APP_BIND_IP}:${APP_PORT}` (UI, API, Alert-Engine) |
| `rollup` | selbst gebaut (`python:3.13-slim`) | täglicher Loki→PostgreSQL-Rollup um Mitternacht (`CUSTOS_TIMEZONE`) |
| `mailpit` | `axllent/mailpit:latest` | **Profil `mailtest`:** lokale SMTP-Senke + Web-UI auf `127.0.0.1:${MAILPIT_UI_PORT}` |

Alle Daten liegen in benannten Volumes (`remote-logs`, `loki-data`,
`alloy-data`, `postgres-data`, `geoip-data`). Die GeoIP-Datenbanken in
`geoip-data` (DB-IP Lite: Stadt + ASN) lädt die App beim Start selbst
herunter und aktualisiert sie wöchentlich — ein manueller Upload ist
nicht nötig (dafür braucht der Host einmalig Internetzugriff auf
`download.db-ip.com`; ohne Netz bleibt die zuletzt geladene DB aktiv).

## Alarm-Mails testen (Mailpit)

```bash
docker compose --profile mailtest up -d mailpit
# In .env zusätzlich setzen:
#   CUSTOS_SMTP_HOST=mailpit
#   CUSTOS_SMTP_PORT=1025
#   CUSTOS_SMTP_STARTTLS=false
#   CUSTOS_SMTP_FROM=custos@example.local
#   CUSTOS_SMTP_TO=admin@example.local
docker compose up -d app
# In der App: Alerts → „Testmail senden“, Postfach unter
# http://127.0.0.1:<MAILPIT_UI_PORT> (Host) öffnen.
docker compose --profile mailtest stop mailpit   # danach SMTP in .env wieder auf echt stellen
```

## Betrieb

```bash
docker compose logs -f app alloy loki receiver       # Logs ansehen
docker compose exec rollup python3 /usr/local/bin/scutarius-custos-rollup.py --dry-run
docker compose exec rollup python3 /usr/local/bin/scutarius-custos-rollup.py --days 7   # Backfill
docker compose pull && docker compose up -d --build   # Update
```

Backup: `docker compose exec postgres pg_dump -U custos_rollup scutarius_custos > backup.sql`
plus die Volumes (v. a. `postgres-data`) und `docker/.env` (Secrets!).

Hinweise:

- Der Bootstrap-Admin wird nur angelegt, wenn noch keine Benutzer existieren.
  Ein später geändertes `CUSTOS_ADMIN_PASSWORD` in der `.env` ändert das
  bestehende Passwort **nicht** — Passwörter in der UI ändern.
- `CUSTOS_SESSION_SECRET` nicht rotieren, sonst sind alle Nutzer abgemeldet.
- Die App-Tabellen (`app_users`, `alert_rules`, `alert_incidents`) legt die
  App beim Start selbst an; die Archiv-Tabellen (`daily_*`) kommen aus
  `../configs/postgres/schema.sql` (Init-Skript beim ersten Start).

## Troubleshooting

- `port is already allocated`: Host-Port 514/8080 belegt → `RSYSLOG_PORT`/
  `APP_PORT` in `.env` anpassen oder Altprozess stoppen.
- Keine Logs in der App: `docker compose logs receiver alloy` prüfen,
  Sender-IP in `RECEIVER_BIND_IP` bzw. Host-Firewall (TCP/514 nur vom Sender).
- Login schlägt fehl: Bootstrap-Admin wurde beim ersten Start aus der `.env`
  angelegt — aktuelles Passwort ggf. in der `.env` zum Erstanlage-Zeitpunkt
  prüfen; bei Verlust als Admin in die DB schauen (Passwort-Hash neu setzen
  geht nur über den SQL-Weg) oder `app_users` leeren und App neu starten
  (legt den Admin neu an).
- Keine Alarm-Mails: App-Log und in der App unter „Alerts“ den SMTP-Status
  prüfen; Testmail-Button gibt die SMTP-Fehlermeldung direkt zurück.
- DB-Probleme: `docker compose logs postgres`; Schema wird beim ersten
  Start automatisch aus `../configs/postgres/schema.sql` angelegt.

# Scutarius Custos

**Remote Log Receiver & Viewer für [Scutarius](https://github.com/Inboxes-CIG/Scutarius)** —
Lateinisch *custos* = Wächter: Der Wachposten neben dem Schildträger. Alle Logs
des Scutarius-Sensors landen auf einem zentralen Ubuntu-26.04-Server, werden
dort geparst, grafisch ausgewertet (Grafana/Loki) und nach 7 Tagen als
unbefristete Tagesstatistiken ins Archiv (PostgreSQL) überführt.

## Architektur

```text
Scutarius-Host (Sender)                     Custos-Server (Ubuntu 26.04, nativ/systemd)
───────────────────────                     ─────────────────────────────────────────
/var/log/suricata/eve.json  (alert/dns/      rsyslog TCP/514  (nur Sender-IP erlaubt)
 http/tls) ─┐                                schreibt Dateien pro Host/Quelle:
var/log/audit/audit.log     │  rsyslog        /var/log/remote/
var/log/auth.log            ├─ TCP/514 ─────►   {suricata,firewall,audit,auth}.log
var/log/kern.log (nftables) │  plain, LAN         │
                            ┘                     ▼ Grafana Alloy (parst pro Quelle)
                                              Loki (localhost:3100, Retention 7 Tage)
                                                  │            │
                                          Grafana (LAN:3000)   │ täglich 00:15
                                          Dashboards            ▼ Rollup (Python)
                                                        PostgreSQL scutarius_custos
                                                        (Tagesstatistiken, ohne Ablauf)
```

- **Rohdaten:** 7 Tage in Loki (Compactor-Retention `168h`), danach gelöscht.
- **Statistiken:** tägliche Rollups (pro Kategorie/Signatur/IP/Port/User/…)
  in PostgreSQL, **unbefristet**, über das Archiv-Dashboard in Grafana abgefragt.
- **Transport:** rsyslog über TCP/514, plain — bewusst nur im vertrauten LAN
  und auf die Sender-IP beschränkt (der Installer richtet eine UFW-Regel ein,
  falls UFW aktiv ist). Der Sender puffert per Disk-Queue, wenn der Receiver
  kurz nicht erreichbar ist.

## Voraussetzungen

- Ubuntu-Server 26.04 (eine VM/ein kleiner Host genügt für Scutarius)
- Einen Scutarius-Host mit rsyslog-Sendern (Snippet liegt bei, s. u.)
- Netzwerk: Sender → Receiver TCP/514, Browser → Grafana TCP/3000

## Docker-Variante

Alternativ zur nativen Installation gibt es einen gleichwertigen
Docker-Compose-Stack unter [`docker/`](docker/README.md) — dieselben
Configs/Parser/Dashboards, keine systemd-Units. Schnellstart:

```bash
cd docker && cp .env.example .env   # LAN-IP + Passwörter setzen
docker compose up -d --build
```

## Installation (Receiver, nativ)

```bash
git clone https://github.com/Inboxes-CIG/Scutarius-Custos.git
cd Scutarius-Custos
sudo bash install.sh --sender-ip 192.168.1.20
```

Der Installer (nativ, ohne Docker) richtet ein: rsyslog-Receiver, Loki +
Alloy (Binaries + systemd), Grafana (APT, nur Login, kein Anonym),
PostgreSQL (Datenbank `scutarius_custos`, je ein User für Rollup und Grafana),
das Rollup als systemd-Timer (täglich 00:15, Zeitzone `Europe/Berlin`) sowie
alle Dashboards per Provisioning. Passwörter werden generiert bzw. abgefragt
und unter `/etc/scutarius-custos/` (nur root lesbar) gespeichert.

## Sender auf dem Scutarius-Host aktivieren

```bash
sudo sed "s/CUSTOS_RECEIVER_IP/<LAN-IP-des-Receivers>/" \
    configs/sender/60-scutarius-to-custos.conf \
  | sudo tee /etc/rsyslog.d/60-scutarius-to-custos.conf
sudo systemctl restart rsyslog
```

Das Snippet leitet per `imfile` weiter: Suricata `eve.json`
(Alerts + DNS/HTTP/TLS), `audit.log`, `auth.log` und nftables-Zeilen aus
`kern.log` (gefiltert auf das Scutarius-Präfix `SCT_`, ggf. in der Datei
anpassen) — jeweils mit eigener Disk-Queue gegen Ausfälle.

## Prüfung nach der Installation

```bash
curl -s http://127.0.0.1:3100/ready                       # Loki bereit?
systemctl status loki alloy grafana-server rsyslog
# Testlog vom Sender schicken und in Grafana (Scutarius Custos > Overview) prüfen
sudo /usr/local/bin/scutarius-custos-rollup.py --dry-run   # Archiv-Zusammenfassung testen
sudo /usr/local/bin/scutarius-custos-rollup.py --days 7    # letzte 7 Tage archivieren (Backfill)
```

## Dashboards

Ordner **Scutarius Custos** in Grafana:

| Dashboard | Inhalt |
|---|---|
| Overview | Zähler 24h, Alerts nach Severity, eve-Typen, Top-Angreifer-IPs, Top-Block-IPs, letzte Alerts |
| Suricata | Alerts nach Kategorie/Signatur/Port, DNS/HTTP/TLS-Volumen, Detail-Logs |
| Firewall / Auth / Audit | Block-Timeline & Ports, SSH-Fehlversuche (Failed vs. Accepted), sudo, auditd nach Typ/Ergebnis |
| Archiv (Statistik) | Tages-Trends aus PostgreSQL (365 Tage +), Top-Block-IPs und -Signaturen über den gewählten Zeitraum |

Nützliche LogQL-Beispiele:

```logql
{job="suricata",eve_type="alert"} | json | severity="1"
topk(10, sum by (src_ip) (count_over_time({job="firewall"}[7d])))
{job="auth"} |= "Failed password"
{job="audit"} | result="fail"
```

## Betrieb & Wartung

- **Dienste:** `loki`, `alloy`, `grafana-server`, `rsyslog`, `postgresql`,
  Timer `scutarius-custos-rollup.timer`. Konfigurationen liegen unter
  `/etc/loki/`, `/etc/alloy/`, `/etc/rsyslog.d/`, `/etc/grafana/provisioning/`.
- **Logs:** `journalctl -u loki -u alloy -f`; empfangene Rohdateien unter
  `/var/log/remote/` (eine Datei pro Quelle, Logrotate: 7 Tage).
- **Backup:** Konfigurationen + Secrets aus `/etc/scutarius-custos/`
  (schützen wie Passwörter) und `pg_dump scutarius_custos`. Loki-Rohdaten
  brauchen kein Backup (7 Tage, danach Archiv-Statistik).
- **Update:** Repo aktualisieren, `sudo bash install.sh --sender-ip …`
  erneut ausführen (idempotent; Versions-Pins oben im Skript anpassbar).
- **Aufbewahrung ändern:** Loki `retention_period` in `/etc/loki/loki.yaml`
  (z. B. `336h` = 14 Tage) und danach `systemctl restart loki`.

## Sicherheitshinweise

- TCP/514 ist **Plaintext** — niemals über WAN/VPN-fremde Netze routen;
  Receiver-Firewall strikt auf die Sender-IP beschränken (Installer macht's).
- Loki-HTTP (3100) und PostgreSQL (5432) lauschen nur auf localhost.
  Lokis interner gRPC-Port (9096) lauscht dagegen auf allen Interfaces
  (Single-Binary-Kommunikation) — per Firewall auf localhost beschränken
  bzw. nicht aus dem LAN freigeben.
- Grafana nur im LAN, Login Pflicht, anonymer Zugriff deaktiviert.
- IPs und Felder mit hoher Kardinalität (src_ip, Signaturen, User) laufen als
  *Structured Metadata* in Loki, nicht als Index-Labels.

## Roadmap

- Phase 2: Grafana-Alerting (Telegram/Webhook/E-Mail) auf Basis der ersten
  Woche Baseline-Daten (z. B. Severity-1-Alerts, SSH-Burst, neue Angreifer-IPs)
- GeoIP-Anreicherung der Angreifer-IPs, Export der Archiv-Statistiken (CSV)

Status: v0.1.0 – Receiver, Parser, Dashboards und Statistik-Archiv.

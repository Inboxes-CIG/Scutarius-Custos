# Scutarius Custos

**Remote Log Receiver & Viewer für [Scutarius](https://github.com/Inboxes-CIG/Scutarius)** —
Lateinisch *custos* = Wächter: Der Wachposten neben dem Schildträger. Alle Logs
des Scutarius-Sensors landen auf einem zentralen Server, werden dort geparst,
in der eigenen Web-App grafisch ausgewertet und nach 7 Tagen als unbefristete
Tagesstatistiken ins Archiv (PostgreSQL) überführt.

> **Version 0.2.0** ersetzt Grafana durch die eigene Web-App (FastAPI + ECharts,
> Scutarius-Themes) und wird **nur noch als Docker-Compose-Stack** ausgeliefert.
> Der **Sender auf dem Scutarius-Host bleibt unverändert** — er ist in Scutarius
> als Option eingebaut und schickt weiterhin rsyslog über TCP/514 an den Receiver.

## Architektur

```text
Scutarius-Host (Sender, unverändert)        Custos-Server (Docker-Compose)
───────────────────────────────             ─────────────────────────────
/var/log/suricata/eve.json  (alert/dns/     receiver (rsyslog TCP/514,
 http/tls) ─┐                                nur Sender-IP per Host-Firewall)
var/log/audit/audit.log     │  rsyslog      schreibt /var/log/remote/<quelle>.log
var/log/auth.log            ├─ TCP/514 ───►      │
var/log/kern.log (nftables) │  plain, LAN       ▼ Grafana Alloy (parst pro Quelle)
                            ┘                   Loki (nur intern, Retention 7 Tage)
                                            rollup (täglich) ──► PostgreSQL
                                            app ◄── Loki-API + PostgreSQL
                                            (eigene Web-App, Scutarius-Themes,
                                             Rollen-Login, SMTP-Alarmierung)
```

- **Rohdaten:** 7 Tage in Loki (Compactor-Retention `168h`), danach gelöscht; die
  Empfangsdateien rotiert der Receiver per logrotate ebenfalls nach 7 Tagen.
- **Statistiken:** tägliche Rollups (pro Kategorie/Signatur/IP/Port/User/…) in
  PostgreSQL, **unbefristet**, in der App unter „Archiv“ ausgewertet.
- **GeoIP:** Die App lädt DB-IP-Lite-Datenbanken (Stadt + ASN) automatisch
  herunter und aktualisiert sie wöchentlich (Volume `geoip-data`) — genutzt
  für das IP-Dossier und die Weltkarte, ganz ohne manuelles Hochladen.
- **Transport:** rsyslog über TCP/514, plain — nur im vertrauten LAN, auf die
  Sender-IP beschränkt (Host-Firewall/`RECEIVER_BIND_IP`). Der Sender puffert
  per Disk-Queue, wenn der Receiver kurz nicht erreichbar ist.

## Installation (Docker)

Voraussetzung: Docker Engine + Compose v2 auf dem Custos-Host.

```bash
git clone https://github.com/Inboxes-CIG/Scutarius-Custos.git
cd Scutarius-Custos/docker
cp .env.example .env
# In .env anpassen: LAN-IPs, starke Passwörter (openssl rand -hex 24/32),
# CUSTOS_SESSION_SECRET, optional SMTP für Alarm-Mails.
docker compose up -d --build
docker compose ps
```

Danach die App öffnen: `http://<LAN-IP>:8080` (Bootstrap-Admin aus der `.env`,
Passwort danach in der UI ändern). Der Sender auf dem Scutarius-Host ist
bereits eingerichtet (Option in Scutarius selbst) bzw. zum Nachlesen als
Snippet in `configs/sender/60-scutarius-to-custos.conf` hinterlegt — an der
Sender-Konfiguration ändert sich für v0.2.0 nichts.

## Web-App

Die Oberfläche ist eine eigene App im Scutarius-Design (Deutsch/English
umschaltbar, Startwert aus der Browser-Sprache):
Sidebar-Shell, Karten/Badges/Tabs und die fünf Scutarius-Designs
(`ops`, `nightwatch`, `daylight`, `ironclad`, `terra`, je hell/dunkel) —
Umschalter in der Sidebar, Auswahl wird im Browser gespeichert
(`localStorage`, gleiche Keys wie Scutarius). Alarm-Mails folgen der per
`CUSTOS_MAIL_LANGUAGE` gesetzten Sprache (Standard Deutsch).

Seiten:

| Seite | Inhalt |
|---|---|
| Übersicht | Kennzahlen, Alerts nach Severity, eve-Typen, Top-Angreifer-/Block-IPs, neueste Alerts |
| Suricata | Kategorien/Signaturen/Ports, DNS-/HTTP-/TLS-Explorer, Alert-Details |
| Firewall | Ereignisse nach Protokoll, Top-Ports/IPs/Interfaces, neueste Events |
| Auth & Audit | Fehlgeschlagene vs. erfolgreiche Logins, betroffene IPs/User, sudo, auditd nach Typ/Fehler |
| Ereignissuche | Freie Suche über alle Quellen mit Filtern (IP, Port, Kategorie, User …) und Drill-downs aus allen Listen |
| Archiv | Tages-Trends aus PostgreSQL (30 Tage bis gesamt), Top-Block-IPs/-Signaturen |
| Weltkarte | Länderfärbung nach Häufigkeit (Firewall-Blocks/Suricata-Alerts umschaltbar) + optionale Live-Impulse, die bei neuen Logs an der Herkunftsstadt aufblitzen |
| IP-Dossier | Geo/ASN/PTR, Zähler, Top-Ports/Signaturen und Timeline zu einer IP (Aufruf aus allen Listen) |
| Status (Admin) | Dienstzustand, Ingest-Verzögerung, Empfänger-Dateien, Speicher, Rollup-Verlauf, Parser-Fehler, GeoIP-/SMTP-Status |
| Alerts | Alarmregeln (Schwellen/Fenster einstellbar, stummschaltbar), Incidents bestätigen, SMTP-Status/Testmail |
| Benutzer & Konto | Admin: Benutzer mit Rollen verwalten; alle: eigenes Passwort ändern |

**Zugriff:** Login mit Rollen — *Admin* (alles inkl. Benutzer und Regeln) und
*Viewer* (nur lesen). Sessions laufen als HttpOnly-Cookie, Passwörter werden
gehasht in PostgreSQL gespeichert. Die App lauscht nur auf der in der `.env`
gesetzten LAN-IP; Loki und PostgreSQL sind ohne Host-Port nur im
Compose-Netz erreichbar.

## Alarmierung (E-Mail/SMTP)

Voreingestellte Regeln (in der UI einstellbar: Schwelle, Zeitfenster, an/aus,
Stille-Dauer; Incidents lassen sich bestätigen):

- Suricata-Alerts mit konfigurierter Severity (Standard 1) im Zeitfenster
- Burst fehlgeschlagener Logins pro Quell-IP
- Burst von Firewall-Ereignissen pro Quell-IP
- Sensible auditd-Ereignisse (USER_CMD/USER_AUTH/USER_LOGIN/EXECVE, z. B. sudo)
- Portscan-Verdacht (viele verschiedene Zielports pro IP im Zeitfenster)
- DNS-Auffälligkeiten (lange Subdomains ≥60 Zeichen, hohe NXDOMAIN-Rate pro IP)
- Burst von auditd-Fehlschlägen pro Programm

Die App prüft jede Minute, de-dupliziert pro Regel+IP, speichert Incidents in
PostgreSQL und sendet Alarm-Mails über SMTP (`CUSTOS_SMTP_*` in der `.env`,
optional). Ohne SMTP-Konfiguration werden Alarme nur in der App angezeigt.

Zum Testen lässt sich eine lokale SMTP-Senke (Mailpit) mitstarten:

```bash
cd docker
docker compose --profile mailtest up -d mailpit
# In .env setzen: CUSTOS_SMTP_HOST=mailpit, CUSTOS_SMTP_PORT=1025,
# CUSTOS_SMTP_STARTTLS=false, CUSTOS_SMTP_FROM/APPS_FROM und CUSTOS_SMTP_TO
docker compose up -d app
# Postfach: http://127.0.0.1:<MAILPIT_UI_PORT> auf dem Host
```

## Prüfung nach der Installation

```bash
cd docker
docker compose ps
docker compose logs -f app          # App-Logs
# Testlog vom Sender schicken und in der App (Übersicht) prüfen
docker compose exec rollup python3 /usr/local/bin/scutarius-custos-rollup.py --dry-run
docker compose exec rollup python3 /usr/local/bin/scutarius-custos-rollup.py --days 7   # Backfill
```

## Updates

Die App prüft täglich die GitHub-Releases und zeigt in der Sidebar ein Badge,
wenn eine neuere Version verfügbar ist (Details auf der Status-Seite).
Aktualisiert wird hostseitig mit dem mitgelieferten Skript — Container
aktualisieren sich nie selbst:

```bash
cd /opt/scutarius-custos
./update.sh --check   # nur prüfen (Exit-Code 2 = Update verfügbar)
./update.sh           # Changelog ansehen, bestätigen, aktualisieren (mit Rollback bei Fehlschlag)
./update.sh --yes --tag v0.4.0
```

Der Updater sichert die alten Images als `:rollback-<Zeitstempel>`, baut den
Stack mit der neuen Version neu und fährt bei fehlgeschlagener
Health-Prüfung automatisch zurück. Mit `CUSTOS_UPDATE_CHECK=off` in der
`.env` ist die Anzeige-Prüfung deaktiviert (Offline-Betrieb).

## Betrieb & Wartung

- **Dienste:** `receiver`, `alloy`, `loki`, `postgres`, `rollup`, `app`
  (optional `mailpit` per Profil). Konfigurationen liegen unter `configs/`
  (rsyslog, Loki, Alloy, PostgreSQL-Schema).
- **Logs:** `docker compose logs -f app alloy loki receiver`.
- **Backup:** `docker/.env` (Secrets!) und
  `docker compose exec postgres pg_dump -U custos_rollup scutarius_custos > backup.sql`
  (enthält Archiv-Statistiken, Benutzer und Alarm-Incidents). Die Loki-Rohdaten
  brauchen kein Backup (7 Tage, danach Archiv-Statistik).
- **Update:** Repo aktualisieren, `docker compose pull && docker compose up -d --build`.
- **Aufbewahrung ändern:** Loki `retention_period` in `configs/loki/loki.yaml`
  (z. B. `336h` = 14 Tage) und danach `docker compose restart loki`.

## Sicherheitshinweise

- TCP/514 ist **Plaintext** — niemals über WAN/fremde Netze routen;
  Receiver-Port strikt auf die Sender-IP beschränken (`RECEIVER_BIND_IP`).
- Loki-HTTP (3100) und PostgreSQL (5432) haben keine Host-Ports und sind nur
  im Compose-Netz erreichbar. Lokis interner gRPC-Port (9096) lauscht im
  Container auf allen Interfaces — ebenfalls nur intern, nichts nach außen
  publizieren.
- Die App ist nur auf der LAN-IP erreichbar und erfordert einen Login
  (Admin/Viewer); der Bootstrap-Admin wird nur beim ersten Start angelegt —
  Passwort danach in der UI ändern.
- SMTP-Zugangsdaten stehen nur in der (gitignorierten) `docker/.env`.
- IPs und Felder mit hoher Kardinalität (src_ip, Signaturen, User) laufen als
  *Structured Metadata* in Loki, nicht als Index-Labels.

## Versionshistorie

- **0.3.0** — Weltkarte mit Länderfärbung + Live-Impulsen, IP-Dossier mit
  automatisch aktualisierter GeoIP-DB, Status-Seite (Admin), neue Detektionen
  (Portscan, DNS-Long-Subdomain, NXDOMAIN-Rate, Flow-Top-Talker) und
  vollständige DE/EN-Oberfläche inkl. lokalisierter Mails. Sender unverändert.
- **0.2.0** — Eigene Web-App statt Grafana, Scutarius-Themes, Rollen-Login,
  SMTP-Alarmierung; nur noch Docker (native Installation entfällt).
  Sender und Empfänger-Kette (rsyslog → Alloy → Loki → PostgreSQL) unverändert.
- **0.1.0** — Erste Version mit Loki + Grafana, nativ und Docker.

Status: v0.3.0

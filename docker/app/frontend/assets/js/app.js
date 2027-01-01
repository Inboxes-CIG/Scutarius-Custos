/* Scutarius Custos SPA — Vue 3 (vendored) + ECharts (vendored), no build step.
   Pages: overview, suricata, firewall, auth+audit, world map, ip dossier,
   search, archive, alerts, status (admin), users. DE/EN via STRINGS. */
(function () {
  "use strict";

  var ICONS = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    shield: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6l7-3z"/>',
    flame: '<path d="M12 3c1 3-2 4.5-2 7a4 4 0 0 0 8 0c0-1.5-.5-2.5-1-3.5C18.5 8 20 10 20 13a8 8 0 0 1-16 0c0-4 3-6 4.5-8 .3 1.2 1 2.2 2 2.5C10 6 11 4.5 12 3z"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 4l3 3M14 7l3 3"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3z"/>',
    archive: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v11h14V9M10 13h4"/>',
    bell: '<path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    pulse: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5 6.5-5s5.7 1.5 6.5 5"/><circle cx="17.5" cy="9" r="2.8"/><path d="M16 15.2c2.6.3 4.5 1.8 5.3 4.8"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>'
  };
  var charts = {};

  var STRINGS = {
    de: {
      "app.subtitle": "Remote Log Receiver & Viewer",
      "app.subtitleShort": "Log Receiver & Viewer",
      "app.logout": "Abmelden",
      "login.username": "Benutzername",
      "login.password": "Passwort",
      "login.submit": "Anmelden",
      "login.busy": "Anmelden …",
      "theme.toDark": "Zum Dunkelmodus wechseln",
      "theme.toLight": "Zum Hellmodus wechseln",
      "role.admin": "Administrator",
      "role.viewer": "Nur-Lese-Benutzer",
      "common.range": "Zeitraum",
      "common.refresh": "Aktualisieren",
      "common.search": "Suchen",
      "common.reset": "Zurücksetzen",
      "common.save": "Speichern",
      "common.delete": "Löschen",
      "common.change": "Ändern",
      "common.empty": "Keine Ereignisse.",
      "common.yes": "Ja",
      "common.no": "Nein",
      "common.all": "alle",
      "common.dossier": "Dossier",
      "common.severity": "Severity",
      "common.events": "Events",
      "common.alerts": "Alerts",
      "common.signature": "Signatur",
      "common.category": "Kategorie",
      "range.1h": "Letzte Stunde",
      "range.24h": "Letzte 24 Stunden",
      "range.7d": "Letzte 7 Tage",
      "range.30d": "30 Tage",
      "range.90d": "90 Tage",
      "range.1y": "1 Jahr",
      "range.3y": "3 Jahre",
      "range.all": "Gesamt",
      "nav.overview": "Übersicht",
      "nav.section.overview": "Übersicht",
      "nav.section.security": "Sicherheit",
      "nav.suricata": "Suricata",
      "nav.firewall": "Firewall",
      "nav.auth": "Auth & Audit",
      "nav.section.analysis": "Analyse",
      "nav.search": "Ereignissuche",
      "nav.world": "Weltkarte",
      "nav.archive": "Archiv",
      "nav.section.system": "System",
      "nav.alerts": "Alerts",
      "nav.status": "Status",
      "nav.users": "Benutzer & Konto",
      "ov.title": "Übersicht",
      "ov.sub": "Was auf dem Scutarius-Sensor passiert — letzte {range}.",
      "ov.kpi.alerts": "Suricata-Alerts",
      "ov.kpi.firewall": "Firewall-Ereignisse",
      "ov.kpi.authfailed": "Fehlgeschlagene Logins",
      "ov.kpi.audit": "Audit-Ereignisse",
      "ov.kpi.openalerts": "Offene Alarme",
      "ov.sev.title": "Alerts nach Severity",
      "ov.sev.sub": "Ereignisse pro Intervall",
      "ov.eve.title": "Suricata-Ereignistypen",
      "ov.topalertsrc": "Top Alert-Quell-IPs",
      "ov.topfwsrc": "Top blockierte IPs (Firewall)",
      "ov.latest": "Neueste Suricata-Alerts",
      "ov.world.title": "Weltkarte — Herkunftsländer",
      "ov.world.sub": "Firewall + Suricata, letzte 24 Stunden / 7 Tage",
      "su.title": "Suricata",
      "su.sub": "IDS-Alerts und Protokoll-Ereignisse (DNS/HTTP/TLS) — letzte {range}.",
      "su.kpi": "Alerts im Zeitraum",
      "su.category": "Top Kategorien",
      "su.signature": "Top Signaturen",
      "su.severity": "Alerts nach Severity",
      "su.ports": "Top Ziel-Ports",
      "su.eveproto": "Ereignisvolumen nach Typ und App-Protokoll",
      "su.flow": "Flow — Top-Talker (Bytes)",
      "su.flow.sub": "Quelle → Ziel, Summe aus beiden Richtungen",
      "su.flow.empty": "Keine Flow-Daten im Zeitraum (Sensor sendet ggf. keine flow-Events).",
      "su.dns": "DNS — neueste Anfragen",
      "su.http": "HTTP — neueste Ereignisse",
      "su.tls": "TLS — neueste SNI",
      "su.latest": "Neueste Alerts",
      "fw.title": "Firewall",
      "fw.sub": "nftables-/Firewall-Ereignisse vom Sensor — letzte {range}.",
      "fw.kpi": "Ereignisse im Zeitraum",
      "fw.proto": "Nach Protokoll",
      "fw.ports": "Top Ziel-Ports",
      "fw.src": "Top Quell-IPs",
      "fw.iface": "Top Eingangs-Interfaces",
      "fw.recent": "Neueste Ereignisse",
      "au.title": "Auth & Audit",
      "au.sub": "Logins, sudo und auditd-Ereignisse — letzte {range}.",
      "au.kpi.failed": "Fehlgeschlagene Logins",
      "au.kpi.accepted": "Erfolgreiche Logins",
      "au.kpi.audit": "Audit-Ereignisse",
      "au.section": "Authentifizierung",
      "au.vs": "Fehlgeschlagen vs. erfolgreich — nach Dienst",
      "au.srctop": "Top IPs mit Fehlversuchen",
      "au.usertop": "Top betroffene Benutzer",
      "au.servicetop": "Nach Dienst",
      "au.recent": "Neueste Auth-Ereignisse",
      "au.sudo": "sudo-Aktivität",
      "au.auditsection": "Audit (auditd)",
      "ad.type": "Top Typen",
      "ad.failexe": "Fehler nach Programm",
      "ad.usertop": "Top Benutzer",
      "ad.recentfail": "Neueste Fehlschläge",
      "wm.title": "Weltkarte",
      "wm.sub": "Herkunft geblockter Pakete und IDS-Alerts — Flächen nach Häufigkeit, Punkte nach Stadt. Live startet per Button.",
      "wm.source.fw": "Firewall-Blocks",
      "wm.source.su": "Suricata-Alerts",
      "wm.source.both": "Beides",
      "wm.live.on": "LIVE AN",
      "wm.live.off": "Live starten",
      "wm.note": "Events: {total} · lokal/privat: {private} · ohne Geo-Treffer: {unlocated}",
      "wm.truncated": " (Anzeige auf die neuesten 10.000 Events begrenzt)",
      "wm.home": "Eigene Position",
      "wm.rockets": "Live: rote Linien wachsen von der Quelle zu deiner Position (häufigste öffentliche Ziel-IP, GeoIP) und lösen sich dort wieder auf.",
      "ip.title": "IP-Dossier",
      "ip.sub": "Alle Ereignisse zu dieser Adresse — letzte 7 Tage in Loki, plus Archiv-Zähler.",
      "ip.noip": "Keine IP angegeben — Dossier über einen Link aus einer Liste öffnen.",
      "ip.geo.title": "Geolokalisierung",
      "ip.geo.country": "Land / Region / Stadt",
      "ip.geo.asn": "ASN / Organisation",
      "ip.geo.private": "Privat/reserviert",
      "ip.geo.local": "Lokale/private Adresse — keine Geo-Daten",
      "ip.geo.none": "Kein Geo-Eintrag gefunden",
      "ip.firstseen": "Erstes Auftreten (7 Tage)",
      "ip.lastseen": "Letztes Auftreten (7 Tage)",
      "ip.counts.title": "Zähler (7 Tage)",
      "ip.counts.alerts": "Suricata-Alerts (Quelle)",
      "ip.counts.fwsrc": "Firewall (Quelle)",
      "ip.counts.fwdst": "Firewall (Ziel)",
      "ip.counts.authsrc": "Auth-Fehlversuche/-Logins (Quelle)",
      "ip.counts.archive": "Archiv gesamt (Firewall+Alerts+Auth)",
      "ip.hosts": "Beteiligte Hosts",
      "ip.portsfw": "Top Ziel-Ports (Firewall)",
      "ip.portssu": "Top Ziel-Ports (Suricata)",
      "ip.signatures": "Top Signaturen",
      "ip.authusers": "Top Auth-Benutzer",
      "ip.timeline": "Timeline (Quelle + Ziel)",
      "ip.searchsrc": "Suche: als Quelle",
      "ip.searchdst": "Suche: als Ziel (Firewall)",
      "se.title": "Ereignissuche",
      "se.sub": "Freie Suche über alle Quellen (letzte 7 Tage aus Loki), Drill-downs aus den Seiten landen hier.",
      "se.source": "Quelle",
      "se.evetype": "Eve-Typ",
      "se.category": "Kategorie",
      "se.proto": "Protokoll",
      "se.service": "Dienst",
      "se.result": "Ergebnis",
      "se.user": "Benutzer",
      "se.audittype": "Audit-Typ",
      "se.srcip": "Quell-IP",
      "se.destip": "Ziel-IP",
      "se.destport": "Ziel-Port",
      "se.q": "Volltext",
      "se.qph": "Text in der Zeile (z. B. Signatur, IP, Domain)",
      "se.hits": "Treffer",
      "se.noresults": "Keine Treffer für diese Filter.",
      "se.noquery": "Filter setzen und „Suchen“ klicken.",
      "se.loadmore": "Ältere Treffer laden",
      "source.all": "Alle",
      "source.suricata": "Suricata",
      "source.firewall": "Firewall",
      "source.auth": "Auth",
      "source.audit": "Audit",
      "source.misc": "Sonstige",
      "ar.title": "Archiv",
      "ar.sub": "Unbefristete Tagesstatistiken aus PostgreSQL (Rohdaten selbst liegen nur 7 Tage in Loki).",
      "ar.alerts": "Tägliche Suricata-Alerts",
      "ar.events": "Suricata-Ereignisse nach Typ",
      "ar.auth": "Tägliche Auth-Fehlversuche",
      "ar.fw": "Tägliche Firewall-Ereignisse",
      "ar.topblocked": "Top blockierte IPs",
      "ar.topsignatures": "Top Alert-Signaturen",
      "al.title": "Alerts",
      "al.sub": "Regeln, Incidents und E-Mail-Benachrichtigung (SMTP).",
      "al.smtp.title": "E-Mail-Benachrichtigung",
      "al.smtp.ok": "SMTP konfiguriert",
      "al.smtp.off": "SMTP nicht konfiguriert",
      "al.smtp.from": "von",
      "al.smtp.to": "an",
      "al.smtp.hint": "Alarme werden gespeichert, aber keine Mails versandt. Trage CUSTOS_SMTP_HOST/FROM/TO in der Docker-.env ein.",
      "al.testmail": "Testmail senden",
      "al.rules": "Regeln",
      "al.tab.incidents": "Incidents",
      "al.tab.rules": "Regeln",
      "al.tab.email": "E-Mail (SMTP)",
      "al.smtp.port": "Port",
      "al.smtp.user": "Benutzername",
      "al.smtp.userset": "gesetzt",
      "al.smtp.note": "Werte aus der Docker-.env (CUSTOS_SMTP_*); zum Ändern .env anpassen und App neu starten.",
      "al.col.rule": "Regel",
      "al.col.active": "Aktiv",
      "al.col.threshold": "Schwelle",
      "al.col.window": "Fenster (Min.)",
      "al.col.params": "Parameter",
      "al.col.silence": "Stille bis",
      "al.col.time": "Zeit",
      "al.col.title": "Titel",
      "al.col.count": "Anzahl",
      "al.col.status": "Status",
      "al.col.notified": "Benachrichtigt",
      "al.param.severity": "Severity (1–3)",
      "al.silence24": "24 h still",
      "al.unsilence": "Aufheben",
      "al.viewernote": "Der Viewer kann Regeln nur ansehen. Änderungen und Bestätigungen sind Admin vorbehalten.",
      "al.incidents": "Incidents",
      "al.open": "offen",
      "al.acked": "bestätigt",
      "al.by": "von",
      "al.ack": "Bestätigen",
      "st.title": "Status",
      "st.sub": "Betriebszustand von Empfänger, Verarbeitung, Archiv und Benachrichtigung.",
      "st.lag": "Ingest-Verzögerung (s)",
      "st.openincidents": "Offene Incidents",
      "st.version": "App-Version",
      "st.receiverfiles": "Empfänger-Dateien",
      "st.files": "Datei",
      "st.size": "Größe",
      "st.modified": "Zuletzt geschrieben",
      "st.disk": "Speicher belegt",
      "st.rollup": "Letzte Rollup-Läufe",
      "st.rollup.day": "Tag",
      "st.rollup.status": "Status",
      "st.rollup.events": "Events",
      "st.rollup.finished": "Fertig",
      "st.rollup.empty": "Noch keine Läufe aufgezeichnet.",
      "st.parser": "Parser-Fehler (24 h)",
      "st.geoip": "GeoIP-Datenbanken (Auto-Update)",
      "st.geoip.missing": "fehlt — Download beim nächsten Zyklus",
      "st.smtp": "SMTP",
      "st.smtp.off": "nicht konfiguriert",
      "st.generated": "Stand",
      "st.adminonly": "Status ist nur für Admins verfügbar.",
      "us.title": "Benutzer & Konto",
      "us.sub": "Login-Konten mit Rollen (Admin / Nur-Lesen).",
      "us.ownpw.title": "Eigenes Passwort ändern",
      "us.ownpw.old": "Aktuelles Passwort",
      "us.ownpw.new": "Neues Passwort",
      "us.new.title": "Neuer Benutzer",
      "us.new.username": "Benutzername",
      "us.new.display": "Anzeigename",
      "us.new.password": "Passwort",
      "us.new.role": "Rolle",
      "us.new.create": "Anlegen",
      "us.list": "Benutzer",
      "us.col.user": "Benutzer",
      "us.col.name": "Name",
      "us.col.role": "Rolle",
      "us.col.active": "Aktiv",
      "us.col.lastlogin": "Letzter Login",
      "us.col.password": "Neues Passwort",
      "us.pw.placeholder": "(unverändert)",
      "us.adminonly": "Benutzerverwaltung ist nur für Admins verfügbar.",
      "modal.time": "Zeit",
      "modal.source": "Quelle",
      "modal.raw": "Rohzeile",
      "modal.rawjson": "Rohzeile (JSON)",
      "modal.dossier": "IP-Dossier öffnen",
      "modal.searchsrc": "Alle Events dieser Quell-IP",
      "modal.searchdst": "Ziel-IP suchen",
      "chart.nodata": "Keine Daten",
      "upd.badge": "{version} verfügbar",
      "upd.title": "Updates",
      "upd.current": "Installierte Version",
      "upd.latest": "Neueste Version",
      "upd.available": "Update verfügbar",
      "upd.checked": "Letzte Prüfung",
      "upd.error": "Fehler bei der Prüfung",
      "upd.updater": "Updater-Status",
      "upd.hint": "Auf dem Host ausführen (Repository-Verzeichnis):",
      "notice.rule_saved": "Regel „{name}“ gespeichert.",
      "notice.silenced": "Regel für {hours} h stummgeschaltet.",
      "notice.unsilenced": "Stummschaltung aufgehoben.",
      "notice.acked": "Incident bestätigt.",
      "notice.user_created": "Benutzer angelegt.",
      "notice.user_saved": "Benutzer gespeichert.",
      "notice.user_deleted": "Benutzer gelöscht.",
      "notice.pw_changed": "Passwort geändert.",
      "mail.test.ok": "Testmail versandt — Postfach prüfen.",
      "mail.test.fail": "Fehler: {err}",
      "prompt.acknote": "Notiz zur Bestätigung (optional):"
    },
    en: {
      "app.subtitle": "Remote Log Receiver & Viewer",
      "app.subtitleShort": "Log Receiver & Viewer",
      "app.logout": "Log out",
      "login.username": "Username",
      "login.password": "Password",
      "login.submit": "Log in",
      "login.busy": "Logging in …",
      "theme.toDark": "Switch to dark mode",
      "theme.toLight": "Switch to light mode",
      "role.admin": "Administrator",
      "role.viewer": "Read-only user",
      "common.range": "Range",
      "common.refresh": "Refresh",
      "common.search": "Search",
      "common.reset": "Reset",
      "common.save": "Save",
      "common.delete": "Delete",
      "common.change": "Change",
      "common.empty": "No events.",
      "common.yes": "Yes",
      "common.no": "No",
      "common.all": "all",
      "common.dossier": "Dossier",
      "common.severity": "Severity",
      "common.events": "Events",
      "common.alerts": "Alerts",
      "common.signature": "Signature",
      "common.category": "Category",
      "range.1h": "Last hour",
      "range.24h": "Last 24 hours",
      "range.7d": "Last 7 days",
      "range.30d": "30 days",
      "range.90d": "90 days",
      "range.1y": "1 year",
      "range.3y": "3 years",
      "range.all": "All",
      "nav.overview": "Overview",
      "nav.section.overview": "Overview",
      "nav.section.security": "Security",
      "nav.suricata": "Suricata",
      "nav.firewall": "Firewall",
      "nav.auth": "Auth & Audit",
      "nav.section.analysis": "Analysis",
      "nav.search": "Event Search",
      "nav.world": "World Map",
      "nav.archive": "Archive",
      "nav.section.system": "System",
      "nav.alerts": "Alerts",
      "nav.status": "Status",
      "nav.users": "Users & Account",
      "ov.title": "Overview",
      "ov.sub": "What is happening on the Scutarius sensor — last {range}.",
      "ov.kpi.alerts": "Suricata alerts",
      "ov.kpi.firewall": "Firewall events",
      "ov.kpi.authfailed": "Failed logins",
      "ov.kpi.audit": "Audit events",
      "ov.kpi.openalerts": "Open alerts",
      "ov.sev.title": "Alerts by severity",
      "ov.sev.sub": "events per interval",
      "ov.eve.title": "Suricata event types",
      "ov.topalertsrc": "Top alert source IPs",
      "ov.topfwsrc": "Top blocked IPs (firewall)",
      "ov.latest": "Latest Suricata alerts",
      "ov.world.title": "World map — origin countries",
      "ov.world.sub": "firewall + Suricata, last 24 hours / 7 days",
      "su.title": "Suricata",
      "su.sub": "IDS alerts and protocol events (DNS/HTTP/TLS) — last {range}.",
      "su.kpi": "Alerts in range",
      "su.category": "Top categories",
      "su.signature": "Top signatures",
      "su.severity": "Alerts by severity",
      "su.ports": "Top destination ports",
      "su.eveproto": "Event volume by type and app protocol",
      "su.flow": "Flow — top talkers (bytes)",
      "su.flow.sub": "source → destination, both directions",
      "su.flow.empty": "No flow data in this range (sensor may not send flow events).",
      "su.dns": "DNS — latest queries",
      "su.http": "HTTP — latest events",
      "su.tls": "TLS — latest SNI",
      "su.latest": "Latest alerts",
      "fw.title": "Firewall",
      "fw.sub": "nftables/firewall events from the sensor — last {range}.",
      "fw.kpi": "Events in range",
      "fw.proto": "By protocol",
      "fw.ports": "Top destination ports",
      "fw.src": "Top source IPs",
      "fw.iface": "Top inbound interfaces",
      "fw.recent": "Latest events",
      "au.title": "Auth & Audit",
      "au.sub": "Logins, sudo and auditd events — last {range}.",
      "au.kpi.failed": "Failed logins",
      "au.kpi.accepted": "Successful logins",
      "au.kpi.audit": "Audit events",
      "au.section": "Authentication",
      "au.vs": "Failed vs successful — by service",
      "au.srctop": "Top IPs with failures",
      "au.usertop": "Top affected users",
      "au.servicetop": "By service",
      "au.recent": "Latest auth events",
      "au.sudo": "sudo activity",
      "au.auditsection": "Audit (auditd)",
      "ad.type": "Top types",
      "ad.failexe": "Failures by executable",
      "ad.usertop": "Top users",
      "ad.recentfail": "Latest failures",
      "wm.title": "World Map",
      "wm.sub": "Origins of blocked packets and IDS alerts — areas by frequency, points by city. Live starts via button.",
      "wm.source.fw": "Firewall blocks",
      "wm.source.su": "Suricata alerts",
      "wm.source.both": "Both",
      "wm.live.on": "LIVE ON",
      "wm.live.off": "Start live",
      "wm.note": "Events: {total} · local/private: {private} · no geo match: {unlocated}",
      "wm.truncated": " (display limited to the newest 10,000 events)",
      "wm.home": "Own location",
      "wm.rockets": "Live: red lines grow from the source to your location (most frequent public destination IP, GeoIP) and dissolve there.",
      "ip.title": "IP Dossier",
      "ip.sub": "All events for this address — last 7 days in Loki, plus archive counters.",
      "ip.noip": "No IP given — open a dossier from a link in a list.",
      "ip.geo.title": "Geolocation",
      "ip.geo.country": "Country / region / city",
      "ip.geo.asn": "ASN / organisation",
      "ip.geo.private": "Private/reserved",
      "ip.geo.local": "Local/private address — no geo data",
      "ip.geo.none": "No geo entry found",
      "ip.firstseen": "First seen (7 days)",
      "ip.lastseen": "Last seen (7 days)",
      "ip.counts.title": "Counters (7 days)",
      "ip.counts.alerts": "Suricata alerts (source)",
      "ip.counts.fwsrc": "Firewall (source)",
      "ip.counts.fwdst": "Firewall (destination)",
      "ip.counts.authsrc": "Auth events (source)",
      "ip.counts.archive": "Archive total (firewall+alerts+auth)",
      "ip.hosts": "Hosts involved",
      "ip.portsfw": "Top destination ports (firewall)",
      "ip.portssu": "Top destination ports (Suricata)",
      "ip.signatures": "Top signatures",
      "ip.authusers": "Top auth users",
      "ip.timeline": "Timeline (source + destination)",
      "ip.searchsrc": "Search: as source",
      "ip.searchdst": "Search: as destination (firewall)",
      "se.title": "Event Search",
      "se.sub": "Free search across all sources (last 7 days from Loki); drill-downs from the pages land here.",
      "se.source": "Source",
      "se.evetype": "Event type",
      "se.category": "Category",
      "se.proto": "Protocol",
      "se.service": "Service",
      "se.result": "Result",
      "se.user": "User",
      "se.audittype": "Audit type",
      "se.srcip": "Source IP",
      "se.destip": "Destination IP",
      "se.destport": "Destination port",
      "se.q": "Full text",
      "se.qph": "Text in the line (e.g. signature, IP, domain)",
      "se.hits": "Hits",
      "se.noresults": "No hits for these filters.",
      "se.noquery": "Set filters and click Search.",
      "se.loadmore": "Load older hits",
      "source.all": "All",
      "source.suricata": "Suricata",
      "source.firewall": "Firewall",
      "source.auth": "Auth",
      "source.audit": "Audit",
      "source.misc": "Other",
      "ar.title": "Archive",
      "ar.sub": "Unlimited daily statistics from PostgreSQL (raw data itself lives only 7 days in Loki).",
      "ar.alerts": "Daily Suricata alerts",
      "ar.events": "Suricata events by type",
      "ar.auth": "Daily failed logins",
      "ar.fw": "Daily firewall events",
      "ar.topblocked": "Top blocked IPs",
      "ar.topsignatures": "Top alert signatures",
      "al.title": "Alerts",
      "al.sub": "Rules, incidents and e-mail notification (SMTP).",
      "al.smtp.title": "E-mail notification",
      "al.smtp.ok": "SMTP configured",
      "al.smtp.off": "SMTP not configured",
      "al.smtp.from": "from",
      "al.smtp.to": "to",
      "al.smtp.hint": "Alerts are stored but no mails are sent. Set CUSTOS_SMTP_HOST/FROM/TO in docker/.env.",
      "al.testmail": "Send test mail",
      "al.rules": "Rules",
      "al.tab.incidents": "Incidents",
      "al.tab.rules": "Rules",
      "al.tab.email": "E-Mail (SMTP)",
      "al.smtp.port": "Port",
      "al.smtp.user": "Username",
      "al.smtp.userset": "set",
      "al.smtp.note": "Values come from docker/.env (CUSTOS_SMTP_*); to change, edit .env and restart the app.",
      "al.col.rule": "Rule",
      "al.col.active": "Active",
      "al.col.threshold": "Threshold",
      "al.col.window": "Window (min.)",
      "al.col.params": "Parameter",
      "al.col.silence": "Silenced until",
      "al.col.time": "Time",
      "al.col.title": "Title",
      "al.col.count": "Count",
      "al.col.status": "Status",
      "al.col.notified": "Notified",
      "al.param.severity": "Severity (1–3)",
      "al.silence24": "Silence 24h",
      "al.unsilence": "Undo",
      "al.viewernote": "Viewers can only view rules. Changes and acknowledgements are admin-only.",
      "al.incidents": "Incidents",
      "al.open": "open",
      "al.acked": "acknowledged",
      "al.by": "by",
      "al.ack": "Acknowledge",
      "st.title": "Status",
      "st.sub": "Health of receiver, processing, archive and notification.",
      "st.lag": "Ingest lag (s)",
      "st.openincidents": "Open incidents",
      "st.version": "App version",
      "st.receiverfiles": "Receiver files",
      "st.files": "File",
      "st.size": "Size",
      "st.modified": "Last written",
      "st.disk": "Disk used",
      "st.rollup": "Recent rollup runs",
      "st.rollup.day": "Day",
      "st.rollup.status": "Status",
      "st.rollup.events": "Events",
      "st.rollup.finished": "Finished",
      "st.rollup.empty": "No runs recorded yet.",
      "st.parser": "Parser errors (24h)",
      "st.geoip": "GeoIP databases (auto-update)",
      "st.geoip.missing": "missing — download on next cycle",
      "st.smtp": "SMTP",
      "st.smtp.off": "not configured",
      "st.generated": "As of",
      "st.adminonly": "Status is admin-only.",
      "us.title": "Users & Account",
      "us.sub": "Login accounts with roles (admin / read-only).",
      "us.ownpw.title": "Change own password",
      "us.ownpw.old": "Current password",
      "us.ownpw.new": "New password",
      "us.new.title": "New user",
      "us.new.username": "Username",
      "us.new.display": "Display name",
      "us.new.password": "Password",
      "us.new.role": "Role",
      "us.new.create": "Create",
      "us.list": "Users",
      "us.col.user": "User",
      "us.col.name": "Name",
      "us.col.role": "Role",
      "us.col.active": "Active",
      "us.col.lastlogin": "Last login",
      "us.col.password": "New password",
      "us.pw.placeholder": "(unchanged)",
      "us.adminonly": "User management is admin-only.",
      "modal.time": "Time",
      "modal.source": "Source",
      "modal.raw": "Raw line",
      "modal.rawjson": "Raw line (JSON)",
      "modal.dossier": "Open IP dossier",
      "modal.searchsrc": "All events for this source IP",
      "modal.searchdst": "Search destination IP",
      "chart.nodata": "No data",
      "upd.badge": "{version} available",
      "upd.title": "Updates",
      "upd.current": "Installed version",
      "upd.latest": "Latest version",
      "upd.available": "Update available",
      "upd.checked": "Last checked",
      "upd.error": "Check error",
      "upd.updater": "Updater status",
      "upd.hint": "Run on the host (repository directory):",
      "notice.rule_saved": "Rule “{name}” saved.",
      "notice.silenced": "Rule silenced for {hours} h.",
      "notice.unsilenced": "Silence lifted.",
      "notice.acked": "Incident acknowledged.",
      "notice.user_created": "User created.",
      "notice.user_saved": "User saved.",
      "notice.user_deleted": "User deleted.",
      "notice.pw_changed": "Password changed.",
      "mail.test.ok": "Test mail sent — check the mailbox.",
      "mail.test.fail": "Error: {err}",
      "prompt.acknote": "Note for acknowledgement (optional):"
    }
  };

  var RULE_TEXT = {
    suricata_severity: { de: ["Suricata: hohe Severity", "Suricata-Alerts mit der konfigurierten Severity innerhalb des Zeitfensters."], en: ["Suricata: high severity", "Suricata alerts with the configured severity within the window."] },
    auth_failed_burst: { de: ["Auth: Fehlversuch-Burst", "Fehlgeschlagene Logins (SSH u. a.) pro Quell-IP innerhalb des Zeitfensters."], en: ["Auth: failed-login burst", "Failed logins (SSH etc.) per source IP within the window."] },
    firewall_burst: { de: ["Firewall: Block-Burst", "Firewall-Events pro Quell-IP innerhalb des Zeitfensters."], en: ["Firewall: block burst", "Firewall events per source IP within the window."] },
    audit_sensitive: { de: ["Audit: sensible Ereignisse", "auditd USER_CMD/USER_AUTH/USER_LOGIN/EXECVE (z. B. sudo) pro Host/Benutzer/Programm."], en: ["Audit: sensitive events", "auditd USER_CMD/USER_AUTH/USER_LOGIN/EXECVE (e.g. sudo) per host/user/program."] },
    audit_fail_burst: { de: ["Audit: Fehler-Burst", "auditd-Ereignisse mit res=fail pro Programm innerhalb des Zeitfensters."], en: ["Audit: failure burst", "auditd events with res=fail per program within the window."] },
    portscan_suspect: { de: ["Firewall: Portscan-Verdacht", "Eine Quell-IP kontaktiert viele verschiedene Zielports innerhalb des Zeitfensters."], en: ["Firewall: possible port scan", "One source IP contacts many different destination ports within the window."] },
    dns_long_subdomain: { de: ["DNS: lange Subdomain", "DNS-Anfragen mit sehr langen Namen (ab 60 Zeichen) pro Quell-IP — möglicher Tunnel/DGA."], en: ["DNS: long subdomain", "DNS queries with very long names (60+ chars) per source IP — possible tunnel/DGA."] },
    dns_nxdomain_rate: { de: ["DNS: NXDOMAIN-Rate", "Viele NXDOMAIN-Antworten pro Quell-IP innerhalb des Zeitfensters."], en: ["DNS: NXDOMAIN rate", "Many NXDOMAIN responses per source IP within the window."] }
  };

  function defaultSearchFilters() {
    return {
      source: "all", range: "24h", host: "", eve_type: "", category: "",
      severity: "", src_ip: "", dest_ip: "", dest_port: "", proto: "",
      service: "", result: "", username: "", audit_type: "", audit_key: "", q: ""
    };
  }

  var app = Vue.createApp({
    data: function () {
      return {
        user: null,
        version: "",
        lang: window.CustosLang ? window.CustosLang.get() : "de",
        loginForm: { username: "", password: "" },
        loginError: "",
        loginBusy: false,
        route: { page: "overview", params: new URLSearchParams() },
        navOpen: false,
        busy: false,
        pageError: "",
        pageNotice: "",
        theme: {
          mode: window.CustosTheme ? window.CustosTheme.mode() : "dark",
          designDraft: window.CustosTheme ? window.CustosTheme.design() : "ops",
          designs: window.CustosTheme ? window.CustosTheme.designs : ["ops", "nightwatch", "daylight", "ironclad", "terra"]
        },
        navSections: [
          { titleKey: "nav.section.overview", items: [{ page: "overview", labelKey: "nav.overview", icon: "grid" }] },
          { titleKey: "nav.section.security", items: [
            { page: "suricata", labelKey: "nav.suricata", icon: "shield" },
            { page: "firewall", labelKey: "nav.firewall", icon: "flame" },
            { page: "auth", labelKey: "nav.auth", icon: "key" }
          ] },
          { titleKey: "nav.section.analysis", items: [
            { page: "search", labelKey: "nav.search", icon: "search" },
            { page: "world", labelKey: "nav.world", icon: "globe" },
            { page: "archive", labelKey: "nav.archive", icon: "archive" }
          ] },
          { titleKey: "nav.section.system", items: [
            { page: "alerts", labelKey: "nav.alerts", icon: "bell" },
            { page: "status", labelKey: "nav.status", icon: "pulse", adminOnly: true },
            { page: "users", labelKey: "nav.users", icon: "users" }
          ] }
        ],
        ovRange: "24h",
        ov: { kpis: {}, severity_series: [], eve_series: [], top_alert_src: [], top_firewall_src: [], latest_alerts: [], open_incidents: 0 },
        suRange: "7d",
        su: { total_alerts: 0, category_top: [], signature_top: [], port_top: [], severity_series: [], eve_proto_series: [], flow_top: [], recent: { dns: [], http: [], tls: [] }, alerts_recent: [] },
        fwRange: "7d",
        fw: { total: 0, proto_series: [], port_top: [], src_top: [], iface_top: [], recent: [] },
        auRange: "7d",
        au: { failed_total: 0, accepted_total: 0, failed_series: [], failed_vs_accepted: { failed: [], accepted: [] }, src_top: [], user_top: [], service_top: [], recent: [], sudo_recent: [] },
        ad: { total: 0, type_top: [], fail_exe_top: [], user_top: [], recent_failures: [] },
        sf: defaultSearchFilters(),
        searchState: { events: [], next_before: null, searched: false },
        searchBusy: false,
        arDays: "365",
        arch: { series: { alerts: [], events_by_type: [], auth_failed: [], firewall: [] }, top_blocked: [], top_signatures: [], top_auth_fail: [] },
        alertRules: [],
        incidents: [],
        smtpStatus: { configured: false, host: "", port: 0, from: "", to: [] },
        alTab: "incidents",
        updateInfo: { update_available: false, latest_version: "", release_url: "" },
        testMailBusy: false,
        testMailMsg: "",
        users: [],
        newUser: { username: "", display_name: "", password: "", role: "viewer" },
        pwForm: { old_password: "", new_password: "" },
        selectedEvent: null,
        wmSource: "both",
        wmRange: "7d",
        wmLive: false,
        wmTimer: null,
        wmSince: 0,
        wmImpacts: [],
        wmImpactTimers: {},
        wmRockets: [],
        wmRocketTimers: {},
        wmRocketAnimTimer: null,
        worldData: { note: "" },
        worldOvNote: "",
        dossier: { ip: "", geo: null, ptr: null, counts_7d: {}, top_ports: { firewall: [], suricata: [] }, signatures: [], auth: { users: [] }, archive: {}, hosts: [], timeline: [], first_seen: null, last_seen: null },
        statusData: { generated_at: null, receiver_files: [], rollup_runs: [], parser_errors_24h: {}, disk: null, geoip: {}, open_incidents: 0 }
      };
    },
    computed: {
      isAdmin: function () { return !!(this.user && this.user.role === "admin"); },
      openIncidents: function () {
        var fromList = this.incidents.filter(function (i) { return i.status === "open"; }).length;
        return fromList || this.ov.open_incidents || 0;
      }
    },
    methods: {
      t: function (key, params) {
        var dict = STRINGS[this.lang] || STRINGS.de;
        var s = dict[key] || STRINGS.de[key] || key;
        if (params) {
          Object.keys(params).forEach(function (k) {
            s = s.split("{" + k + "}").join(params[k]);
          });
        }
        return s;
      },
      localeTag: function () { return this.lang === "en" ? "en-GB" : "de-DE"; },
      setLang: function (lang) {
        if (window.CustosLang) window.CustosLang.set(lang);
        this.lang = lang;
        document.documentElement.setAttribute("lang", lang);
      },
      icon: function (name) {
        return '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || "") + "</svg>";
      },
      designLabel: function (d) {
        return { ops: "Ops", nightwatch: "Nightwatch", daylight: "Daylight", ironclad: "Ironclad", terra: "Terra" }[d] || d;
      },
      syncThemeState: function () {
        if (!window.CustosTheme) return;
        this.theme.mode = window.CustosTheme.mode();
        this.theme.designDraft = window.CustosTheme.design();
      },
      applyDesignSelect: function () {
        if (window.CustosTheme) window.CustosTheme.setDesign(this.theme.designDraft);
        this.syncThemeState();
      },
      toggleMode: function () {
        if (window.CustosTheme) window.CustosTheme.toggleMode();
        this.syncThemeState();
      },
      palette: function () {
        var cs = getComputedStyle(document.documentElement);
        function v(name, fallback) {
          var val = cs.getPropertyValue(name).trim();
          return val || fallback;
        }
        return {
          accent: v("--ds-accent", "#4c93ff"),
          info: v("--ds-info", "#5eb4ff"),
          success: v("--ds-success", "#4ade80"),
          warning: v("--ds-warning", "#fbbf24"),
          danger: v("--ds-danger", "#f87171"),
          text: v("--ds-text", "#eef3fb"),
          muted: v("--ds-text-muted", "#9aabc4"),
          faint: v("--ds-text-faint", "#7d8fab"),
          border: v("--ds-border", "#263651"),
          surface: v("--ds-surface", "#111b2e"),
          surface2: v("--ds-surface-2", "#162238")
        };
      },
      chartColors: function () {
        var p = this.palette();
        return [p.accent, p.info, p.success, p.warning, p.danger, "#a78bfa", "#f472b6", "#2dd4bf", "#facc15", "#94a3b8", "#fb923c", "#818cf8"];
      },
      disposeChart: function (id) {
        if (charts[id]) { charts[id].dispose(); delete charts[id]; }
      },
      getChart: function (id) {
        var el = document.getElementById(id);
        if (!el || !window.echarts) return null;
        this.disposeChart(id);
        charts[id] = window.echarts.init(el);
        return charts[id];
      },
      rangeWindow: function (r) {
        var secs = { "1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800 }[r] || 86400;
        // Keep in sync with backend loki.step_for().
        var stepSecs = secs <= 3600 ? 60 : secs <= 21600 ? 300 : secs <= 86400 ? 900 : 3600;
        var now = Date.now();
        return { min: now - secs * 1000, max: now, stepMs: stepSecs * 1000 };
      },
      fillSteps: function (points, win) {
        if (!win || !win.stepMs || !points.length) return points;
        var step = win.stepMs;
        var sorted = points.slice().sort(function (a, b) { return a[0] - b[0]; });
        var byTs = {};
        sorted.forEach(function (p) { byTs[p[0]] = (byTs[p[0]] || 0) + p[1]; });
        var first = sorted[0][0];
        var start = first - Math.floor((first - win.min) / step) * step;
        var out = [];
        for (var t = start; t <= win.max; t += step) {
          out.push([t, byTs[t] || 0]);
        }
        return out;
      },
      lineChart: function (id, series, nameFn, win) {
        var chart = this.getChart(id);
        if (!chart) return;
        var p = this.palette();
        var colors = this.chartColors();
        var self = this;
        var echartsSeries = (series || []).map(function (s, idx) {
          var points = (s.points || []).filter(function (pt) { return pt && pt.length >= 2; });
          points = self.fillSteps(points, win);
          if (!points.length) return null;
          return {
            name: nameFn ? nameFn(s.metric || {}) : "",
            type: "line", smooth: true, symbol: "none", showSymbol: false,
            data: points, connectNulls: true,
            lineStyle: { width: 2, color: colors[idx % colors.length] },
            itemStyle: { color: colors[idx % colors.length] },
            areaStyle: { opacity: 0.10 },
            emphasis: { focus: "series" }
          };
        }).filter(Boolean);
        chart.setOption({
          color: colors,
          tooltip: { trigger: "axis", axisPointer: { type: "line" } },
          legend: { type: "scroll", bottom: 0, textStyle: { color: p.muted, fontSize: 11 } },
          grid: { left: 6, right: 12, top: 22, bottom: 26, containLabel: true },
          xAxis: Object.assign({ type: "time", axisLabel: { color: p.faint, fontSize: 11 }, splitLine: { show: false } }, win ? { min: win.min, max: win.max } : {}),
          yAxis: { type: "value", minInterval: 1, axisLabel: { color: p.faint, fontSize: 11 }, splitLine: { lineStyle: { color: p.border, type: "dashed", opacity: 0.5 } } },
          series: echartsSeries
        }, true);
        if (!echartsSeries.length) {
          chart.setOption({ title: { text: this.t("chart.nodata"), left: "center", top: "middle", textStyle: { color: p.faint, fontSize: 13, fontWeight: "normal" } } }, false);
        }
      },
      barChartH: function (id, rows, nameFn) {
        var chart = this.getChart(id);
        if (!chart) return;
        var p = this.palette();
        var labels = [];
        var values = [];
        (rows || []).forEach(function (r) {
          var label = nameFn ? nameFn(r.metric || {}) : "";
          if (label.length > 46) label = label.slice(0, 44) + "…";
          labels.push(label);
          values.push(Math.round(r.value || 0));
        });
        chart.setOption({
          tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
          grid: { left: 6, right: 16, top: 10, bottom: 4, containLabel: true },
          xAxis: { type: "value", minInterval: 1, axisLabel: { color: p.faint, fontSize: 11 }, splitLine: { lineStyle: { color: p.border, type: "dashed", opacity: 0.5 } } },
          yAxis: { type: "category", inverse: true, data: labels, axisLabel: { color: p.muted, fontSize: 12 }, axisLine: { show: false }, axisTick: { show: false } },
          series: [{
            type: "bar", data: values, barMaxWidth: 18,
            itemStyle: { color: p.accent, borderRadius: [0, 4, 4, 0] },
            label: { show: true, position: "right", color: p.muted, fontSize: 11 }
          }]
        }, true);
        if (!labels.length) {
          chart.setOption({ title: { text: this.t("chart.nodata"), left: "center", top: "middle", textStyle: { color: p.faint, fontSize: 13, fontWeight: "normal" } } }, false);
        }
      },
      api: async function (path, opts) {
        opts = opts || {};
        var resp = await fetch(path, {
          credentials: "same-origin",
          headers: Object.assign({ "Content-Type": "application/json", "Accept-Language": this.lang }, opts.headers || {}),
          method: opts.method || "GET",
          body: opts.body ? JSON.stringify(opts.body) : undefined
        });
        var data = null;
        try { data = await resp.json(); } catch (e) { data = null; }
        if (!resp.ok) {
          if (resp.status === 401 && path.indexOf("/api/auth/") !== 0) this.user = null;
          var detail = (data && data.detail) || ("HTTP " + resp.status);
          throw new Error(String(detail));
        }
        return data;
      },
      fmtNum: function (n) {
        if (n === null || n === undefined || n === "") return "—";
        var v = Number(n);
        if (isNaN(v)) return String(n);
        return new Intl.NumberFormat(this.localeTag()).format(Math.round(v));
      },
      fmtBytes: function (n) {
        if (n === null || n === undefined) return "—";
        var units = ["B", "KB", "MB", "GB", "TB"];
        var v = Number(n);
        var i = 0;
        while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
        return new Intl.NumberFormat(this.localeTag(), { maximumFractionDigits: i === 0 ? 0 : 1 }).format(Math.round(v * 10) / 10) + " " + units[i];
      },
      fmtTs: function (ms) {
        if (!ms) return "—";
        var d = new Date(Number(ms));
        return new Intl.DateTimeFormat(this.localeTag(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).format(d);
      },
      fmtTsIso: function (iso) {
        if (!iso) return "—";
        var d = new Date(iso);
        if (isNaN(d.getTime())) return String(iso);
        return new Intl.DateTimeFormat(this.localeTag(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).format(d);
      },
      fmtTsOrDash: function (iso) { return iso ? this.fmtTsIso(iso) : "—"; },
      rangeText: function (r) { return this.t("range." + r); },
      sevClass: function (sev) {
        if (String(sev) === "1") return "badge-danger";
        if (String(sev) === "2") return "badge-warning";
        return "";
      },
      sourceLabel: function (src) {
        return this.t("source." + (src || "misc"));
      },
      ruleName: function (rule) {
        var known = RULE_TEXT[rule.key];
        if (known && known[this.lang]) return known[this.lang][0];
        return rule.name;
      },
      ruleDesc: function (rule) {
        var known = RULE_TEXT[rule.key];
        if (known && known[this.lang]) return known[this.lang][1];
        return rule.description || "";
      },
      httpPath: function (ev) {
        var parsed = this.tryParseJson(ev.line);
        if (parsed && parsed.http && parsed.http.url) return parsed.http.url;
        return "";
      },
      tryParseJson: function (line) {
        try { return JSON.parse(line); } catch (e) { return null; }
      },
      prettyJson: function (line) {
        var parsed = this.tryParseJson(line);
        return parsed ? JSON.stringify(parsed, null, 2) : null;
      },
      addr: function (f, ipKey, portKey) {
        var ip = f[ipKey] || "";
        var port = f[portKey] || "";
        if (!ip) return "";
        return port ? ip + ":" + port : ip;
      },
      eventTitle: function (ev) {
        var f = ev.fields || {};
        if (ev.source === "suricata") {
          if (f.eve_type === "alert") return f.signature || "Suricata";
          if (f.eve_type === "dns") return f.dns_query || "DNS";
          if (f.eve_type === "http") return (f.http_host || "HTTP") + this.httpPath(ev);
          if (f.eve_type === "tls") return f.tls_sni || "TLS";
          if (f.eve_type === "flow") return (f.src_ip || "") + " → " + (f.dest_ip || "");
          return "Suricata · " + (f.eve_type || "");
        }
        if (ev.source === "firewall") {
          return [f.action, f.proto].filter(Boolean).join(" ") || "Firewall";
        }
        if (ev.source === "auth") {
          return [f.result, f.service, f.username].filter(Boolean).join(" · ") || "Auth";
        }
        if (ev.source === "audit") {
          return [f.audit_type, f.exe].filter(Boolean).join(" · ") || "Audit";
        }
        return (ev.line || "").slice(0, 90);
      },
      eventSub: function (ev) {
        var f = ev.fields || {};
        if (ev.source === "suricata") {
          var parts = [];
          var src = this.addr(f, "src_ip", "src_port");
          var dst = this.addr(f, "dest_ip", "dest_port");
          if (src || dst) parts.push(src + " → " + dst);
          if (f.proto) parts.push(f.proto);
          if (f.category) parts.push(f.category);
          return parts.join(" · ");
        }
        if (ev.source === "firewall") {
          var parts2 = [];
          var src2 = this.addr(f, "src_ip", "src_port");
          var dst2 = this.addr(f, "dest_ip", "dest_port");
          if (src2 || dst2) parts2.push(src2 + " → " + dst2);
          if (f.in_iface) parts2.push("in: " + f.in_iface);
          if (f.out_iface) parts2.push("out: " + f.out_iface);
          return parts2.join(" · ");
        }
        if (ev.source === "auth") {
          return f.src_ip ? ("von " + f.src_ip) : (ev.line || "").slice(0, 140);
        }
        if (ev.source === "audit") {
          var parts3 = [];
          if (f.username) parts3.push("user: " + f.username);
          if (f.result) parts3.push("res: " + f.result);
          if (f.audit_key) parts3.push("key: " + f.audit_key);
          return parts3.join(" · ") || (ev.line || "").slice(0, 140);
        }
        return (ev.line || "").slice(0, 160);
      },
      sortedFields: function (ev) {
        var skip = { filename: true, detected_level: true };
        var out = {};
        Object.keys(ev.fields || {}).filter(function (k) { return !skip[k]; }).sort()
          .forEach(function (k) { out[k] = ev.fields[k]; });
        return out;
      },
      openEvent: function (ev) { this.selectedEvent = ev; },
      openDossier: function (ip) {
        if (!ip) return;
        location.hash = "#/ip?ip=" + encodeURIComponent(ip);
      },
      drilldown: function (source, params) {
        var qs = new URLSearchParams();
        qs.set("source", source || "all");
        Object.keys(params || {}).forEach(function (k) {
          if (params[k]) qs.set(k, params[k]);
        });
        location.hash = "#/search?" + qs.toString();
      },
      parseRoute: function () {
        var hash = (location.hash || "#/").replace(/^#\/?/, "");
        var parts = hash.split("?");
        var page = parts[0] || "overview";
        var allowed = ["overview", "suricata", "firewall", "auth", "search", "world", "archive", "alerts", "status", "users", "ip"];
        if (allowed.indexOf(page) === -1) page = "overview";
        this.route = { page: page, params: new URLSearchParams(parts.slice(1).join("?")) };
      },
      withBusy: async function (fn) {
        this.busy = true;
        this.pageError = "";
        try { await fn(); }
        catch (e) { this.pageError = e.message || String(e); }
        finally { this.busy = false; }
      },
      loadPage: async function () {
        if (!this.user) return;
        if (this.route.page !== "world" && this.wmLive) this.stopLive(false);
        this.pageNotice = "";
        try {
          var page = this.route.page;
          if (page === "overview") await this.loadOverview();
          else if (page === "suricata") await this.loadSuricata();
          else if (page === "firewall") await this.loadFirewall();
          else if (page === "auth") await this.loadAuth();
          else if (page === "search") await this.loadSearchPage();
          else if (page === "world") await this.loadWorld();
          else if (page === "ip") await this.loadDossier();
          else if (page === "archive") await this.loadArchive();
          else if (page === "alerts") await this.loadAlertsPage();
          else if (page === "status") await this.loadStatus();
          else if (page === "users") await this.loadUsers();
        } catch (e) {
          this.pageError = e.message || String(e);
        }
      },
      loadOverview: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/overview?range=" + encodeURIComponent(self.ovRange));
          self.ov = Object.assign(self.ov, data);
          self.$nextTick(function () {
            self.lineChart("ov-severity", self.ov.severity_series, function (m) { return self.t("common.severity") + " " + (m.severity || ""); }, self.rangeWindow(self.ovRange));
            self.lineChart("ov-eve", self.ov.eve_series, function (m) { return m.eve_type || ""; }, self.rangeWindow(self.ovRange));
            self.barChartH("ov-alert-src", self.ov.top_alert_src, function (m) { return m.src_ip || "—"; });
            self.barChartH("ov-fw-src", self.ov.top_firewall_src, function (m) { return m.src_ip || "—"; });
          });
          self.loadWorldWidget();
        });
      },
      loadSuricata: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/suricata/stats?range=" + encodeURIComponent(self.suRange));
          self.su = Object.assign(self.su, data);
          if (!self.su.recent) self.su.recent = { dns: [], http: [], tls: [] };
          if (!self.su.flow_top) self.su.flow_top = [];
          self.$nextTick(function () {
            self.barChartH("su-category", self.su.category_top, function (m) { return m.category || "—"; });
            self.barChartH("su-signature", self.su.signature_top, function (m) { return m.signature || "—"; });
            self.barChartH("su-port", self.su.port_top, function (m) { return m.dest_port || "—"; });
            self.lineChart("su-severity", self.su.severity_series, function (m) { return self.t("common.severity") + " " + (m.severity || ""); }, self.rangeWindow(self.suRange));
            self.lineChart("su-eveproto", self.su.eve_proto_series, function (m) {
              return [m.eve_type, m.app_proto].filter(Boolean).join(" / ");
            }, self.rangeWindow(self.suRange));
            self.barChartH("su-flow", self.su.flow_top.map(function (r) {
              return { metric: r.metric || {}, value: r.value };
            }), function (m) { return (m.src_ip || "") + " → " + (m.dest_ip || ""); });
          });
        });
      },
      loadFirewall: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/firewall/stats?range=" + encodeURIComponent(self.fwRange));
          self.fw = Object.assign(self.fw, data);
          self.$nextTick(function () {
            self.lineChart("fw-proto", self.fw.proto_series, function (m) { return m.proto || "—"; }, self.rangeWindow(self.fwRange));
            self.barChartH("fw-port", self.fw.port_top, function (m) { return m.dest_port || "—"; });
            self.barChartH("fw-src", self.fw.src_top, function (m) { return m.src_ip || "—"; });
            self.barChartH("fw-iface", self.fw.iface_top, function (m) { return m.in_iface || "—"; });
          });
        });
      },
      loadAuth: async function () {
        var self = this;
        await this.withBusy(async function () {
          var results = await Promise.all([
            self.api("/api/auth/stats?range=" + encodeURIComponent(self.auRange)),
            self.api("/api/audit/stats?range=" + encodeURIComponent(self.auRange))
          ]);
          self.au = Object.assign(self.au, results[0]);
          self.ad = Object.assign(self.ad, results[1]);
          self.$nextTick(function () {
            var combined = [];
            ((self.au.failed_vs_accepted || {}).failed || []).forEach(function (s) {
              combined.push({ metric: Object.assign({}, s.metric, { _kind: "Failed" }), points: s.points });
            });
            ((self.au.failed_vs_accepted || {}).accepted || []).forEach(function (s) {
              combined.push({ metric: Object.assign({}, s.metric, { _kind: "Accepted" }), points: s.points });
            });
            self.lineChart("au-vs", combined, function (m) { return m._kind + " · " + (m.service || ""); }, self.rangeWindow(self.auRange));
            self.barChartH("au-src", self.au.src_top, function (m) { return m.src_ip || "—"; });
            self.barChartH("au-user", self.au.user_top, function (m) { return m.username || "—"; });
            self.barChartH("au-service", self.au.service_top, function (m) { return m.service || "—"; });
            self.barChartH("ad-type", self.ad.type_top, function (m) { return m.audit_type || "—"; });
            self.barChartH("ad-fail-exe", self.ad.fail_exe_top, function (m) { return m.exe || "—"; });
            self.barChartH("ad-user", self.ad.user_top, function (m) { return m.username || "—"; });
          });
        });
      },
      ensureWorldRegistered: async function () {
        if (window._custOsWorldRegistered) return true;
        if (!window._worldGeoPromise) {
          window._worldGeoPromise = fetch("/assets/maps/world.json")
            .then(function (r) { return r.json(); })
            .then(function (geo) {
              window.echarts.registerMap("custOS-world", geo);
              window._custOsWorldRegistered = true;
              return true;
            });
        }
        return window._worldGeoPromise;
      },
      worldOption: function (data, interactive) {
        var p = this.palette();
        // DB-IP country names -> ECharts world map names (only where they differ).
        var aliases = {
          "The Netherlands": "Netherlands",
          "Democratic Republic of the Congo": "Dem. Rep. Congo",
          "Dominican Republic": "Dominican Rep.",
          "Central African Republic": "Central African Rep.",
          "South Sudan": "S. Sudan",
          "Bosnia and Herzegovina": "Bosnia and Herz.",
          "North Macedonia": "Macedonia",
          "Eswatini": "Swaziland",
          "Czechia": "Czech Republic",
          "Timor-Leste": "East Timor",
          "Republic of the Congo": "Congo",
          "Türkiye": "Turkey",
          "United States of America": "United States"
        };
        var mapData = Object.keys(data.countries || {}).map(function (countryName) {
          return { name: aliases[countryName] || countryName, value: data.countries[countryName] };
        });
        var points = (data.points || []).map(function (pt) {
          return {
            name: [pt.city, pt.country].filter(Boolean).join(", "),
            value: [pt.lon, pt.lat, pt.count]
          };
        });
        var impactColor = this.wmSource === "suricata" ? p.danger : p.warning;
        var target = data.target || null;
        var homeName = this.t("wm.home") + (target ? ": " + [target.city, target.country].filter(Boolean).join(", ") : "");
        return {
          tooltip: {
            trigger: "item",
            formatter: function (params) {
              if (params.seriesType === "map") {
                return params.name + "<br/>" + params.value;
              }
              if (params.seriesType === "effectScatter" || params.seriesType === "scatter") {
                var v = params.value || [];
                return params.name + "<br/>" + (v[2] !== undefined ? v[2] : "");
              }
              return params.name;
            }
          },
          visualMap: {
            type: "piecewise",
            pieces: [
              { min: 1000, label: "1000+" },
              { min: 100, max: 999 },
              { min: 10, max: 99 },
              { min: 1, max: 9 },
              { max: 0, label: "0" }
            ],
            inRange: { color: [p.danger, p.warning, p.info, p.accent, p.surface2] },
            textStyle: { color: p.muted, fontSize: 11 },
            left: 12, bottom: 8, itemWidth: 14, itemHeight: 10,
            calculable: false
          },
          geo: {
            map: "custOS-world",
            roam: interactive,
            itemStyle: { areaColor: p.surface2, borderColor: p.border, borderWidth: 0.6 },
            emphasis: { label: { show: false }, itemStyle: { areaColor: p.accent } },
            select: { disabled: true }
          },
          series: [
            {
              id: "wm-map", type: "map", geoIndex: 0,
              data: mapData
            },
            {
              id: "wm-points", type: "scatter", coordinateSystem: "geo", geoIndex: 0, zlevel: 1,
              data: points,
              symbolSize: function (val) { return Math.min(16, 4 + Math.sqrt(val[2] || 1) * 1.4); },
              itemStyle: { color: p.accent, opacity: 0.75 },
              emphasis: { scale: 1.4 }
            },
            {
              id: "wm-impacts", type: "effectScatter", coordinateSystem: "geo", geoIndex: 0, zlevel: 2,
              animation: false,
              data: this.wmImpacts.map(function (i) {
                var c = i.kind === "suricata" ? p.danger : p.warning;
                return { name: i.name, value: i.value, itemStyle: { color: c, shadowBlur: 10, shadowColor: c } };
              }),
              symbolSize: 13,
              rippleEffect: { brushType: "stroke", scale: 4.2 },
              itemStyle: { color: impactColor, shadowBlur: 10, shadowColor: impactColor },
              tooltip: { show: false }
            },
            {
              // No moving symbol: the line itself grows from the source to
              // the target, then dissolves from the source end (see
              // tickRockets). Data is a slice of the sampled curve.
              id: "wm-rockets", type: "lines", coordinateSystem: "geo", geoIndex: 0, zlevel: 3,
              animation: false,
              silent: true,
              tooltip: { show: false },
              polyline: true,
              lineStyle: { width: 2.4, color: "#ff2d2d", opacity: 0.95, shadowBlur: 8, shadowColor: "#ff2d2d" },
              data: this.rocketLineData()
            },
            {
              id: "wm-home", type: "scatter", coordinateSystem: "geo", geoIndex: 0, zlevel: 4,
              data: target ? [{ name: homeName, value: [target.lon, target.lat] }] : [],
              symbol: "pin",
              symbolSize: 22,
              itemStyle: { color: p.accent, shadowBlur: 8, shadowColor: p.accent },
              emphasis: { scale: 1.3 }
            }
          ]
        };
      },
      renderWorldChart: function (id, data, interactive) {
        var chart = this.getChart(id);
        if (!chart) return;
        chart.setOption(this.worldOption(data, interactive), true);
      },
      loadWorldWidget: async function () {
        var self = this;
        try {
          await this.ensureWorldRegistered();
          var data = await this.api("/api/worldmap?source=both&range=" + encodeURIComponent(this.ovRange));
          this.worldOvNote = this.t("wm.note", {
            total: this.fmtNum(data.total_events),
            private: this.fmtNum(data.private_count),
            unlocated: this.fmtNum(data.unlocated_count)
          }) + (data.truncated ? this.t("wm.truncated") : "");
          this.$nextTick(function () {
            self.renderWorldChart("ov-world", data, false);
          });
        } catch (e) { /* widget is best-effort */ }
      },
      loadWorld: async function () {
        var self = this;
        await this.withBusy(async function () {
          await self.ensureWorldRegistered();
          var data = await self.api("/api/worldmap?source=" + encodeURIComponent(self.wmSource) +
                                     "&range=" + encodeURIComponent(self.wmRange));
          self.worldData = data;
          data.note = self.t("wm.note", {
            total: self.fmtNum(data.total_events),
            private: self.fmtNum(data.private_count),
            unlocated: self.fmtNum(data.unlocated_count)
          }) + (data.truncated ? self.t("wm.truncated") : "");
          self.$nextTick(function () {
            self.renderWorldChart("wm-map", data, true);
          });
        });
      },
      setWorldSource: function (src) {
        this.wmSource = src;
        this.stopLive(false);
        this.loadWorld();
      },
      updateImpactsChart: function () {
        var chart = charts["wm-map"];
        if (!chart) return;
        var p = this.palette();
        var data = this.wmImpacts.map(function (i) {
          var c = i.kind === "suricata" ? p.danger : p.warning;
          return { name: i.name, value: i.value, itemStyle: { color: c, shadowBlur: 10, shadowColor: c } };
        });
        chart.setOption({
          series: [
            { id: "wm-impacts", data: data },
            { id: "wm-rockets", data: this.rocketLineData() }
          ]
        });
      },
      rocketLineData: function () {
        return (this.wmRockets || []).map(function (r) {
          return {
            id: r.id,
            coords: r.coords && r.coords.length > 1 ? r.coords : r.pts.slice(0, 2),
            lineStyle: { color: "#ff2d2d", width: 2.4, opacity: 0.95, shadowBlur: 8, shadowColor: "#ff2d2d" }
          };
        });
      },
      rocketCurve: function (a, b) {
        // Quadratic Bezier from a to b, control point offset perpendicular
        // (same bowing side as ECharts curveness ~0.35 for geo lines).
        var n = 40;
        var dx = b[0] - a[0], dy = b[1] - a[1];
        var len = Math.sqrt(dx * dx + dy * dy) || 1;
        var cx = (a[0] + b[0]) / 2 + (-dy / len) * len * 0.18;
        var cy = (a[1] + b[1]) / 2 + (dx / len) * len * 0.18;
        var pts = [];
        for (var i = 0; i <= n; i++) {
          var t = i / n, u = 1 - t;
          pts.push([u * u * a[0] + 2 * u * t * cx + t * t * b[0],
                    u * u * a[1] + 2 * u * t * cy + t * t * b[1]]);
        }
        return pts;
      },
      sliceCurve: function (pts, tail, head) {
        function at(t) {
          var pos = Math.max(0, Math.min(1, t)) * (pts.length - 1);
          var i = Math.floor(pos), f = pos - i;
          if (i >= pts.length - 1) return pts[pts.length - 1].slice();
          return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f,
                  pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f];
        }
        var out = [at(tail)];
        for (var i = 0; i < pts.length; i++) {
          var t = i / (pts.length - 1);
          if (t > tail && t < head) out.push(pts[i]);
        }
        out.push(at(head));
        return out;
      },
      tickRockets: function () {
        // Phase 1 (0..50%): line grows from the source toward the target
        // (own location). The leading end reaches the target first.
        // Phase 2 (50..100%): the tail (source end) retracts toward the
        // target as well, so the line collapses into the own location.
        var now = Date.now();
        var growEnd = 0.5;
        var alive = [];
        for (var k = 0; k < this.wmRockets.length; k++) {
          var r = this.wmRockets[k];
          var p = (now - r.start) / r.dur;
          if (p >= 1) continue;
          var head, tail;
          if (p < growEnd) { head = p / growEnd; tail = 0; }
          else { head = 1; tail = (p - growEnd) / (1 - growEnd); }
          if (!r.arrived && head >= 1) {
            r.arrived = true;
            this.flashHome(r.kind, r.target);
          }
          r.coords = this.sliceCurve(r.pts, tail, head);
          alive.push(r);
        }
        this.wmRockets = alive;
        if (!alive.length && this.wmRocketAnimTimer) {
          clearInterval(this.wmRocketAnimTimer);
          this.wmRocketAnimTimer = null;
        }
        this.updateImpactsChart();
      },
      spawnRocket: function (imp) {
        var target = (this.worldData || {}).target;
        if (!target || target.lon === null || target.lon === undefined ||
            imp.lon === null || imp.lon === undefined ||
            imp.lat === null || imp.lat === undefined) return;
        var id = imp.ts_ns + "-" + imp.src_ip + "-rocket";
        if (this.wmRockets.some(function (r) { return r.id === id; })) return;
        var from = [imp.lon, imp.lat], to = [target.lon, target.lat];
        this.wmRockets.push({
          id: id,
          kind: imp.source || "firewall",
          target: target,
          pts: this.rocketCurve(from, to),
          coords: [from],
          start: Date.now(),
          dur: 2000,
          arrived: false
        });
        while (this.wmRockets.length > 20) this.wmRockets.shift();
        if (!this.wmRocketAnimTimer) {
          var self = this;
          this.wmRocketAnimTimer = setInterval(function () {
            if (!document.hidden) self.tickRockets();
          }, 33);
        }
        this.tickRockets();
      },
      flashHome: function (kind, target) {
        var id = "home-" + impId();
        function impId() { return Date.now() + "-" + Math.floor(Math.random() * 1e9); }
        this.wmImpacts.push({
          id: id,
          kind: kind || "firewall",
          name: this.t("wm.home"),
          value: [target.lon, target.lat]
        });
        while (this.wmImpacts.length > 60) {
          var old = this.wmImpacts.shift();
          if (this.wmImpactTimers[old.id]) { clearTimeout(this.wmImpactTimers[old.id]); delete this.wmImpactTimers[old.id]; }
        }
        var self = this;
        this.wmImpactTimers[id] = setTimeout(function () {
          self.wmImpacts = self.wmImpacts.filter(function (i) { return i.id !== id; });
          delete self.wmImpactTimers[id];
          self.updateImpactsChart();
        }, 2500);
      },
      addImpact: function (imp) {
        var id = imp.ts_ns + "-" + imp.src_ip;
        var exists = this.wmImpacts.some(function (i) { return i.id === id; });
        if (exists) return;
        this.wmImpacts.push({
          id: id,
          kind: imp.source || "firewall",
          name: [imp.city, imp.country || imp.country_code].filter(Boolean).join(", ") || imp.src_ip,
          value: [imp.lon, imp.lat]
        });
        while (this.wmImpacts.length > 60) {
          var old = this.wmImpacts.shift();
          if (this.wmImpactTimers[old.id]) { clearTimeout(this.wmImpactTimers[old.id]); delete this.wmImpactTimers[old.id]; }
        }
        this.updateImpactsChart();
        this.spawnRocket(imp);
        var self = this;
        this.wmImpactTimers[id] = setTimeout(function () {
          self.wmImpacts = self.wmImpacts.filter(function (i) { return i.id !== id; });
          delete self.wmImpactTimers[id];
          self.updateImpactsChart();
        }, 20000);
      },
      pollLive: async function () {
        if (!this.wmLive) return;
        try {
          var data = await this.api("/api/worldmap/live?source=" + encodeURIComponent(this.wmSource) +
                                    "&since=" + this.wmSince);
          if (data.next_since) this.wmSince = data.next_since;
          var self = this;
          (data.impacts || []).forEach(function (imp) { self.addImpact(imp); });
        } catch (e) { /* keep polling next cycle */ }
      },
      startLive: function () {
        this.wmLive = true;
        this.wmSince = Date.now() * 1000000;
        var self = this;
        this.pollLive();
        this.wmTimer = setInterval(function () {
          if (!document.hidden) self.pollLive();
        }, 3000);
      },
      stopLive: function (reload) {
        this.wmLive = false;
        if (this.wmTimer) { clearInterval(this.wmTimer); this.wmTimer = null; }
        var self = this;
        Object.keys(this.wmImpactTimers).forEach(function (k) { clearTimeout(self.wmImpactTimers[k]); });
        this.wmImpactTimers = {};
        this.wmImpacts = [];
        Object.keys(this.wmRocketTimers).forEach(function (k) { clearTimeout(self.wmRocketTimers[k]); });
        this.wmRocketTimers = {};
        this.wmRockets = [];
        if (this.wmRocketAnimTimer) { clearInterval(this.wmRocketAnimTimer); this.wmRocketAnimTimer = null; }
        this.updateImpactsChart();
      },
      toggleLive: function () {
        if (this.wmLive) this.stopLive(false);
        else this.startLive();
      },
      loadDossier: async function () {
        var self = this;
        var ip = this.route.params.get("ip");
        if (!ip) { this.dossier.ip = ""; return; }
        await this.withBusy(async function () {
          var data = await self.api("/api/ip/dossier?ip=" + encodeURIComponent(ip));
          self.dossier = Object.assign(self.dossier, data);
          self.$nextTick(function () {
            var tp = self.dossier.top_ports || {};
            self.barChartH("dp-ports-fw", tp.firewall || [], function (m) { return m.dest_port || "—"; });
            self.barChartH("dp-ports-su", tp.suricata || [], function (m) { return m.dest_port || "—"; });
            self.barChartH("dp-sig", self.dossier.signatures || [], function (m) { return m.signature || "—"; });
            self.barChartH("dp-authuser", (self.dossier.auth || {}).users || [], function (m) { return m.username || "—"; });
          });
        });
      },
      geoText: function () {
        var g = this.dossier.geo;
        if (!g) return "—";
        if (g.private) return this.t("ip.geo.local");
        if (!g.found) return this.t("ip.geo.none");
        return [g.country_name || g.country_code, g.region, g.city].filter(Boolean).join(" · ") || "—";
      },
      loadStatus: async function () {
        var self = this;
        if (!this.isAdmin) return;
        await this.withBusy(async function () {
          var data = await self.api("/api/status");
          self.statusData = Object.assign(self.statusData, data);
          if (data.smtp) self.smtpStatus = Object.assign({}, self.smtpStatus, data.smtp);
        });
      },
      diskPercent: function () {
        var d = this.statusData.disk;
        if (!d || !d.total) return "—";
        return Math.round((d.used / d.total) * 100);
      },
      loadSearchPage: async function () {
        var params = this.route.params;
        var hasParams = params && Array.from(params.keys()).length > 0;
        if (hasParams) {
          var keys = Object.keys(defaultSearchFilters());
          var self = this;
          keys.forEach(function (k) {
            if (params.has(k)) self.sf[k] = params.get(k);
          });
          await this.runSearch(true);
        }
      },
      runSearch: async function (reset) {
        var self = this;
        if (!reset && !this.searchState.next_before) return;
        this.searchBusy = true;
        this.pageError = "";
        try {
          if (reset) {
            this.searchState.events = [];
            this.searchState.next_before = null;
            this.searchState.searched = true;
          }
          var qs = new URLSearchParams();
          Object.keys(this.sf).forEach(function (k) {
            var v = self.sf[k];
            if (v !== "" && v !== null && v !== undefined) qs.set(k, v);
          });
          qs.set("limit", "100");
          if (!reset && this.searchState.next_before) qs.set("before", String(this.searchState.next_before));
          var data = await this.api("/api/events?" + qs.toString());
          var seen = {};
          this.searchState.events.forEach(function (e) { seen[e.ts_ns + "|" + e.source + "|" + e.line] = true; });
          (data.events || []).forEach(function (e) {
            var key = e.ts_ns + "|" + e.source + "|" + e.line;
            if (!seen[key]) { self.searchState.events.push(e); seen[key] = true; }
          });
          this.searchState.next_before = data.next_before;
        } catch (e) {
          this.pageError = e.message || String(e);
        } finally {
          this.searchBusy = false;
        }
      },
      clearSearchFilters: function () {
        this.sf = defaultSearchFilters();
        this.searchState = { events: [], next_before: null, searched: false };
      },
      loadArchive: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/archive?days=" + encodeURIComponent(self.arDays));
          self.arch = Object.assign(self.arch, data);
          self.$nextTick(function () {
            function dailySeries(rows, name) {
              return [{
                metric: { _name: name },
                points: (rows || []).map(function (r) { return [Date.parse(r.day + "T00:00:00"), r.value]; })
              }];
            }
            var arWin = null;
            if ((self.arch.series.alerts || []).length) {
              arWin = {
                min: Date.parse(self.arch.series.alerts[0].day + "T00:00:00") - 86400000,
                max: Date.now(),
                stepMs: 86400000
              };
            }
            self.lineChart("ar-alerts", dailySeries(self.arch.series.alerts, "Alerts"), function () { return "Alerts"; }, arWin);
            var byType = {};
            (self.arch.series.events_by_type || []).forEach(function (r) {
              if (!byType[r.eve_type]) byType[r.eve_type] = [];
              byType[r.eve_type].push([Date.parse(r.day + "T00:00:00"), r.value]);
            });
            var typeSeries = Object.keys(byType).map(function (t) {
              return { metric: { eve_type: t }, points: byType[t] };
            });
            self.lineChart("ar-events", typeSeries, function (m) { return m.eve_type || ""; }, arWin);
            self.lineChart("ar-auth", dailySeries(self.arch.series.auth_failed, "Fehlversuche"), function () { return "Failed"; }, arWin);
            self.lineChart("ar-fw", dailySeries(self.arch.series.firewall, "Firewall"), function () { return "Firewall"; }, arWin);
          });
        });
      },
      loadAlertsPage: async function () {
        var self = this;
        var tabParam = this.route.params ? this.route.params.get("tab") : null;
        if (tabParam && ["incidents", "rules", "email"].indexOf(tabParam) !== -1) this.alTab = tabParam;
        await this.withBusy(async function () {
          var results = await Promise.all([
            self.api("/api/alerts/rules"),
            self.api("/api/alerts/incidents?status=all&limit=100"),
            self.api("/api/settings/status")
          ]);
          self.alertRules = results[0].rules || [];
          self.incidents = results[1].incidents || [];
          self.smtpStatus = (results[2] && results[2].smtp) || self.smtpStatus;
        });
      },
      saveRule: async function (rule) {
        var self = this;
        await this.withBusy(async function () {
          var body = {
            enabled: !!rule.enabled,
            threshold: Number(rule.threshold),
            window_minutes: Number(rule.window_minutes),
            params: rule.params || {}
          };
          var data = await self.api("/api/alerts/rules/" + encodeURIComponent(rule.key), { method: "PUT", body: body });
          var idx = self.alertRules.findIndex(function (r) { return r.key === rule.key; });
          if (idx >= 0 && data.rule) self.alertRules[idx] = data.rule;
          self.pageNotice = self.t("notice.rule_saved", { name: self.ruleName(rule) });
        });
      },
      silenceRule: async function (rule, hours) {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/alerts/rules/" + encodeURIComponent(rule.key) + "/silence", { method: "POST", body: { hours: Number(hours) } });
          var idx = self.alertRules.findIndex(function (r) { return r.key === rule.key; });
          if (idx >= 0 && data.rule) self.alertRules[idx] = data.rule;
          self.pageNotice = hours > 0 ? self.t("notice.silenced", { hours: hours }) : self.t("notice.unsilenced");
        });
      },
      ackIncident: async function (inc) {
        var note = window.prompt(this.t("prompt.acknote"), "") || "";
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/alerts/incidents/" + inc.id + "/ack", { method: "POST", body: { note: note } });
          inc.status = "acked";
          inc.acked_by = self.user.username;
          self.pageNotice = self.t("notice.acked");
        });
      },
      sendTestMail: async function () {
        this.testMailBusy = true;
        this.testMailMsg = "";
        try {
          await this.api("/api/alerts/test", { method: "POST", body: {} });
          this.testMailMsg = this.t("mail.test.ok");
        } catch (e) {
          this.testMailMsg = this.t("mail.test.fail", { err: e.message || String(e) });
        } finally {
          this.testMailBusy = false;
        }
      },
      loadUsers: async function () {
        var self = this;
        if (!this.isAdmin) return;
        await this.withBusy(async function () {
          var data = await self.api("/api/users");
          self.users = (data.users || []).map(function (u) {
            u._new_password = "";
            return u;
          });
        });
      },
      createUser: async function () {
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/users", { method: "POST", body: self.newUser });
          self.newUser = { username: "", display_name: "", password: "", role: "viewer" };
          self.pageNotice = self.t("notice.user_created");
          await self.loadUsers();
        });
      },
      saveUser: async function (u) {
        var self = this;
        await this.withBusy(async function () {
          var body = { display_name: u.display_name, role: u.role, is_active: !!u.is_active };
          if (u._new_password) body.password = u._new_password;
          await self.api("/api/users/" + u.id, { method: "PUT", body: body });
          self.pageNotice = self.t("notice.user_saved");
          await self.loadUsers();
        });
      },
      removeUser: async function (u) {
        if (!window.confirm(this.t("notice.user_deleted") + ": " + u.username + "?")) return;
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/users/" + u.id, { method: "DELETE" });
          self.pageNotice = self.t("notice.user_deleted");
          await self.loadUsers();
        });
      },
      changeOwnPassword: async function () {
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/auth/change-password", { method: "POST", body: self.pwForm });
          self.pwForm = { old_password: "", new_password: "" };
          self.pageNotice = self.t("notice.pw_changed");
        });
      },
      doLogin: async function () {
        this.loginBusy = true;
        this.loginError = "";
        try {
          var data = await this.api("/api/auth/login", {
            method: "POST",
            body: { username: this.loginForm.username, password: this.loginForm.password }
          });
          this.user = data.user;
          this.version = data.version || "";
          this.loginForm.password = "";
          this.parseRoute();
          await this.loadPage();
          this.refreshOpenIncidents();
          this.loadUpdateStatus();
        } catch (e) {
          this.loginError = e.message || "Login failed";
        } finally {
          this.loginBusy = false;
        }
      },
      doLogout: async function () {
        try { await this.api("/api/auth/logout", { method: "POST", body: {} }); } catch (e) { /* ignore */ }
        this.stopLive(false);
        this.user = null;
        this.selectedEvent = null;
      },
      refreshOpenIncidents: async function () {
        try {
          var all = await this.api("/api/alerts/incidents?status=open&limit=100");
          this.incidents = (all.incidents || []).concat(
            this.incidents.filter(function (i) { return i.status !== "open"; }));
          this.ov.open_incidents = (all.incidents || []).length;
        } catch (e) { /* badge is best-effort */ }
      },
      loadUpdateStatus: async function () {
        try { this.updateInfo = await this.api("/api/update/status"); } catch (e) { /* badge is best-effort */ }
      },
      updaterText: function () {
        var u = this.statusData.update;
        if (!u || !u.updater_last_run) return "—";
        var txt = (u.updater_status || "") + " · " + this.fmtTsIso(u.updater_last_run);
        if (u.updater_message) txt += " — " + u.updater_message;
        return txt;
      },
      loadMe: async function () {
        try {
          var data = await this.api("/api/auth/me");
          this.user = data.user;
          this.version = data.version || "";
          return true;
        } catch (e) {
          this.user = null;
          return false;
        }
      }
    },
    mounted: async function () {
      var self = this;
      this.syncThemeState();
      if (window.CustosLang) this.lang = window.CustosLang.get();
      window.addEventListener("hashchange", function () {
        self.parseRoute();
        if (self.user) self.loadPage();
      });
      document.addEventListener("themechange", function () {
        self.syncThemeState();
        Object.keys(charts).forEach(function (id) { self.disposeChart(id); });
        if (self.user && self.route.page !== "search" && self.route.page !== "users") {
          self.loadPage();
        }
      });
      document.addEventListener("languagechange", function (e) {
        self.lang = (e.detail && e.detail.lang) || self.lang;
        if (self.user) self.loadPage();
      });
      var resizeTimer = null;
      window.addEventListener("resize", function () {
        if (resizeTimer) clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () {
          Object.keys(charts).forEach(function (id) { charts[id].resize(); });
        }, 150);
      });
      setInterval(function () {
        if (self.user && !document.hidden &&
            (self.route.page === "overview" || self.route.page === "alerts")) {
          self.loadPage();
        }
      }, 60000);
      this.parseRoute();
      var ok = await this.loadMe();
      if (ok) {
        await this.loadPage();
        this.refreshOpenIncidents();
        this.loadUpdateStatus();
      }
    }
  });

  app.mount("#app");
})();

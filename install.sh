#!/usr/bin/env bash
# Scutarius Custos - installer for Ubuntu 26.04 (native, systemd, no Docker)
#
# Installs: rsyslog receiver (TCP/514), Loki, Grafana Alloy, Grafana,
# PostgreSQL archive + daily rollup timer, Grafana dashboards.
#
# Usage (on the receiver host, as root, from the cloned repo):
#   sudo bash install.sh --sender-ip 192.168.1.20
# Optional: --grafana-bind-ip, --admin-password, --lan-cidr,
#           --timezone Europe/Berlin, --non-interactive
# Environment overrides: LOKI_VERSION, ALLOY_VERSION, SENDER_IP,
# GRAFANA_BIND_IP, GRAFANA_ADMIN_PASSWORD, LAN_CIDR, CUSTOS_TIMEZONE.
# Re-running is safe: configs are overwritten, DB passwords are reused
# from /etc/scutarius-custos/postgres.env, schema/rollups are idempotent.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOKI_VERSION="${LOKI_VERSION:-3.4.2}"
ALLOY_VERSION="${ALLOY_VERSION:-1.9.2}"
SENDER_IP="${SENDER_IP:-}"
GRAFANA_BIND_IP="${GRAFANA_BIND_IP:-}"
GRAFANA_ADMIN_PASSWORD="${GRAFANA_ADMIN_PASSWORD:-}"
LAN_CIDR="${LAN_CIDR:-}"
CUSTOS_TIMEZONE="${CUSTOS_TIMEZONE:-Europe/Berlin}"
NONINTERACTIVE="${NONINTERACTIVE:-0}"
FORCE_OS="${FORCE_OS:-0}"
STATE_DIR="/etc/scutarius-custos"

usage() {
    echo "Usage: sudo bash install.sh --sender-ip <IP> [options]"
    echo "  --grafana-bind-ip IP   LAN address Grafana listens on (default: auto-detect)"
    echo "  --admin-password PW    Grafana admin password (default: prompt/generated)"
    echo "  --lan-cidr CIDR        CIDR allowed to Grafana (default: <bind>/24)"
    echo "  --timezone TZ          Archive day boundary timezone (default: Europe/Berlin)"
    echo "  --non-interactive      never prompt (use env/args only)"
    exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --sender-ip) SENDER_IP="${2:?missing value}"; shift 2 ;;
        --grafana-bind-ip) GRAFANA_BIND_IP="${2:?missing value}"; shift 2 ;;
        --admin-password) GRAFANA_ADMIN_PASSWORD="${2:?missing value}"; shift 2 ;;
        --lan-cidr) LAN_CIDR="${2:?missing value}"; shift 2 ;;
        --timezone) CUSTOS_TIMEZONE="${2:?missing value}"; shift 2 ;;
        --non-interactive) NONINTERACTIVE=1; shift ;;
        -h|--help) usage 0 ;;
        *) echo "Unknown argument: $1" >&2; usage 1 ;;
    esac
done

log() { printf '\n==> %s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

[[ "$(id -u)" -eq 0 ]] || die "Please run as root (sudo bash install.sh ...)."

# --- OS check ---------------------------------------------------------------
# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "26.04" ]]; then
    warn "Expected Ubuntu 26.04, found: ${PRETTY_NAME:-unknown}"
    if [[ "${FORCE_OS}" != "1" ]]; then
        die "Re-run with FORCE_OS=1 if you know what you are doing."
    fi
fi

# --- Prompts / detection ------------------------------------------------------
is_tty() { [[ -t 0 && "${NONINTERACTIVE}" != "1" ]]; }

detect_bind_ip() {
    hostname -I 2>/dev/null | awk '{print $1}'
}

if [[ -z "${GRAFANA_BIND_IP}" ]]; then
    detected="$(detect_bind_ip)"
    if is_tty; then
        read -r -p "Grafana LAN IP [${detected}]: " GRAFANA_BIND_IP || true
        GRAFANA_BIND_IP="${GRAFANA_BIND_IP:-${detected}}"
    else
        GRAFANA_BIND_IP="${detected}"
    fi
fi
[[ -n "${GRAFANA_BIND_IP}" ]] || die "Could not detect LAN IP. Pass --grafana-bind-ip <IP>."
[[ "${GRAFANA_BIND_IP}" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "Invalid Grafana bind IP: ${GRAFANA_BIND_IP}"

if [[ -z "${SENDER_IP}" ]]; then
    if is_tty; then
        read -r -p "Scutarius sender IP (rsyslog TCP/514 allowlist): " SENDER_IP || true
    fi
fi
[[ -n "${SENDER_IP}" ]] || die "No sender IP given. Pass --sender-ip <IP>."
[[ "${SENDER_IP}" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "Invalid sender IP: ${SENDER_IP}"

if [[ -z "${LAN_CIDR}" ]]; then
    LAN_CIDR="$(python3 -c "import ipaddress,sys; print(ipaddress.ip_network(sys.argv[1] + '/24', strict=False))" "${GRAFANA_BIND_IP}")"
fi

secret_from_file() { # file key -> value or empty
    [[ -f "$1" ]] && grep -m1 "^$2=" "$1" | cut -d= -f2- || true
}

install -d -m 0700 "${STATE_DIR}"
ROLLUP_PW="$(secret_from_file "${STATE_DIR}/postgres.env" CUSTOS_ROLLUP_PASSWORD)"
GRAFANA_PG_PW="$(secret_from_file "${STATE_DIR}/postgres.env" CUSTOS_GRAFANA_PASSWORD)"
[[ -n "${ROLLUP_PW}" ]] || ROLLUP_PW="$(openssl rand -hex 24)"
[[ -n "${GRAFANA_PG_PW}" ]] || GRAFANA_PG_PW="$(openssl rand -hex 24)"

if [[ -z "${GRAFANA_ADMIN_PASSWORD}" ]]; then
    GRAFANA_ADMIN_PASSWORD="$(secret_from_file "${STATE_DIR}/grafana.env" GF_SECURITY_ADMIN_PASSWORD)"
fi
if [[ -z "${GRAFANA_ADMIN_PASSWORD}" ]]; then
    if is_tty; then
        read -r -s -p "Grafana admin password: " GRAFANA_ADMIN_PASSWORD || true
        echo
    else
        GRAFANA_ADMIN_PASSWORD="$(openssl rand -hex 16)"
        echo "Generated Grafana admin password (save it now): ${GRAFANA_ADMIN_PASSWORD}" >&2
    fi
fi
case "${GRAFANA_ADMIN_PASSWORD}" in
    *[[:space:]\"\'\\]*) die "Admin password must not contain whitespace or quotes." ;;
esac
[[ -n "${GRAFANA_ADMIN_PASSWORD}" ]] || die "Empty Grafana admin password."

case "$(uname -m)" in
    x86_64) BIN_ARCH="amd64" ;;
    aarch64|arm64) BIN_ARCH="arm64" ;;
    *) die "Unsupported architecture: $(uname -m)" ;;
esac

# --- Packages -----------------------------------------------------------------
log "Installing packages (rsyslog, PostgreSQL, Grafana repo)"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl gnupg unzip rsyslog postgresql \
    postgresql-client jq python3 openssl iproute2 ufw

install -d -m 0755 /usr/share/keyrings
curl -fsSL https://packages.grafana.com/gpg.key \
    | gpg --batch --yes --dearmor -o /usr/share/keyrings/grafana.gpg
echo "deb [signed-by=/usr/share/keyrings/grafana.gpg] https://packages.grafana.com/oss/deb stable main" \
    > /etc/apt/sources.list.d/grafana.list
apt-get update
apt-get install -y grafana

# --- Loki + Alloy binaries ------------------------------------------------------
log "Installing Loki ${LOKI_VERSION} and Alloy ${ALLOY_VERSION} (${BIN_ARCH})"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

curl -fsSL -o "${TMP_DIR}/loki.zip" \
    "https://github.com/grafana/loki/releases/download/v${LOKI_VERSION}/loki-linux-${BIN_ARCH}.zip"
unzip -qo "${TMP_DIR}/loki.zip" -d "${TMP_DIR}/loki"
LOKI_BIN="$(find "${TMP_DIR}/loki" -maxdepth 2 -name "loki-linux-${BIN_ARCH}" -type f | sort | head -n 1)"
[[ -n "${LOKI_BIN}" ]] || die "loki binary not found in downloaded archive."
install -m 0755 "${LOKI_BIN}" /usr/local/bin/loki
[[ -x /usr/local/bin/loki ]] || die "Loki installation failed."

curl -fsSL -o "${TMP_DIR}/alloy.zip" \
    "https://github.com/grafana/alloy/releases/download/v${ALLOY_VERSION}/alloy-linux-${BIN_ARCH}.zip"
unzip -qo "${TMP_DIR}/alloy.zip" -d "${TMP_DIR}/alloy"
ALLOY_BIN="$(find "${TMP_DIR}/alloy" -maxdepth 2 -name "alloy-linux-${BIN_ARCH}" -type f | sort | head -n 1)"
[[ -n "${ALLOY_BIN}" ]] || die "alloy binary not found in downloaded archive."
install -m 0755 "${ALLOY_BIN}" /usr/local/bin/alloy
[[ -x /usr/local/bin/alloy ]] || die "Alloy installation failed."

# --- Users and directories ------------------------------------------------------
id loki >/dev/null 2>&1 || useradd --system --home /var/lib/loki --shell /usr/sbin/nologin loki
id alloy >/dev/null 2>&1 || useradd --system --home /var/lib/alloy --shell /usr/sbin/nologin alloy
usermod -aG adm alloy

install -d -m 0755 -o loki -g loki /var/lib/loki/chunks /var/lib/loki/rules \
    /var/lib/loki/compactor /var/lib/loki/wal /var/lib/loki/tsdb-shipper-active \
    /var/lib/loki/tsdb-shipper-cache
install -d -m 0755 -o alloy -g alloy /var/lib/alloy
install -d -m 0750 -o root -g adm /var/log/remote
# Alloy loki.source.file only tails files that exist at startup - pre-create
# the per-source receiver files (rsyslog appends via Dynafile with same owner/mode).
for src in suricata firewall auth audit misc; do
    touch "/var/log/remote/${src}.log"
    chown syslog:adm "/var/log/remote/${src}.log"
    chmod 0640 "/var/log/remote/${src}.log"
done
install -d -m 0755 /var/lib/grafana/dashboards

# --- PostgreSQL archive -----------------------------------------------------------
log "Setting up PostgreSQL archive database"
systemctl enable --now postgresql || warn "Could not start postgresql.service (check: systemctl status postgresql)"

pg_admin() { runuser -u postgres -- psql -v ON_ERROR_STOP=1 "$@"; }

pg_admin -c "
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'custos_rollup') THEN
    CREATE ROLE custos_rollup LOGIN PASSWORD '${ROLLUP_PW}';
  ELSE
    ALTER ROLE custos_rollup LOGIN PASSWORD '${ROLLUP_PW}';
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'custos_grafana') THEN
    CREATE ROLE custos_grafana LOGIN PASSWORD '${GRAFANA_PG_PW}';
  ELSE
    ALTER ROLE custos_grafana LOGIN PASSWORD '${GRAFANA_PG_PW}';
  END IF;
END
\$\$;" >/dev/null

if [[ "$(pg_admin -tAc "SELECT 1 FROM pg_database WHERE datname = 'scutarius_custos'")" != "1" ]]; then
    pg_admin -c "CREATE DATABASE scutarius_custos" >/dev/null
fi

pg_admin -d scutarius_custos < "${SCRIPT_DIR}/configs/postgres/schema.sql" >/dev/null
pg_admin -d scutarius_custos -c "
GRANT USAGE ON SCHEMA public TO custos_rollup, custos_grafana;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO custos_rollup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO custos_grafana;" >/dev/null

printf 'CUSTOS_ROLLUP_PASSWORD=%s\nCUSTOS_GRAFANA_PASSWORD=%s\n' \
    "${ROLLUP_PW}" "${GRAFANA_PG_PW}" > "${STATE_DIR}/postgres.env"
chmod 0600 "${STATE_DIR}/postgres.env"

# --- Configs ----------------------------------------------------------------------
log "Installing configs (rsyslog, Loki, Alloy, Grafana, systemd)"
install -D -m 0644 "${SCRIPT_DIR}/configs/rsyslog/60-scutarius-custos-receiver.conf" \
    /etc/rsyslog.d/60-scutarius-custos-receiver.conf
install -D -m 0644 "${SCRIPT_DIR}/configs/rsyslog/logrotate-scutarius-custos-remote" \
    /etc/logrotate.d/scutarius-custos-remote
install -D -m 0644 "${SCRIPT_DIR}/configs/loki/loki.yaml" /etc/loki/loki.yaml
install -D -m 0644 "${SCRIPT_DIR}/configs/alloy/config.alloy" /etc/alloy/config.alloy
install -D -m 0755 "${SCRIPT_DIR}/scripts/scutarius-custos-rollup.py" \
    /usr/local/bin/scutarius-custos-rollup.py

install -d -m 0755 /etc/grafana/provisioning/datasources /etc/grafana/provisioning/dashboards
install -m 0644 "${SCRIPT_DIR}/configs/grafana/provisioning/datasources/datasources.yaml" \
    /etc/grafana/provisioning/datasources/datasources.yaml
install -m 0644 "${SCRIPT_DIR}/configs/grafana/provisioning/dashboards/dashboards.yaml" \
    /etc/grafana/provisioning/dashboards/dashboards.yaml
install -m 0644 "${SCRIPT_DIR}"/configs/grafana/dashboards/*.json \
    /var/lib/grafana/dashboards/

for unit in loki.service alloy.service scutarius-custos-rollup.service scutarius-custos-rollup.timer; do
    install -m 0644 "${SCRIPT_DIR}/configs/systemd/${unit}" "/etc/systemd/system/${unit}"
done

{
    echo "PGHOST=127.0.0.1"
    echo "PGPORT=5432"
    echo "PGDATABASE=scutarius_custos"
    echo "PGUSER=custos_rollup"
    echo "PGPASSWORD=${ROLLUP_PW}"
    echo "LOKI_URL=http://127.0.0.1:3100"
    echo "CUSTOS_TIMEZONE=${CUSTOS_TIMEZONE}"
} > "${STATE_DIR}/rollup.env"
chmod 0600 "${STATE_DIR}/rollup.env"

# IMPORTANT: /etc/default/grafana-server also carries the deb package's own
# CONF_FILE/DATA_DIR/LOG_DIR/... variables used by the systemd unit - never
# overwrite the file wholesale, only set our keys (add package defaults if missing).
grafana_env=/etc/default/grafana-server
touch "${grafana_env}"
for kv in \
    "CONF_FILE=/etc/grafana/grafana.ini" \
    "PID_FILE_DIR=/var/run/grafana" \
    "DATA_DIR=/var/lib/grafana" \
    "LOG_DIR=/var/log/grafana" \
    "PLUGINS_DIR=/var/lib/grafana/plugins" \
    "PROVISIONING_CFG_DIR=/etc/grafana/provisioning"; do
    grep -q "^${kv%%=*}=" "${grafana_env}" || echo "${kv}" >> "${grafana_env}"
done
set_grafana_env() {
    local key="$1" value="$2" tmp
    tmp="$(mktemp)"
    grep -v "^${key}=" "${grafana_env}" > "${tmp}" || true
    printf '%s=%s\n' "${key}" "${value}" >> "${tmp}"
    mv "${tmp}" "${grafana_env}"
}
set_grafana_env GF_SERVER_HTTP_ADDR "${GRAFANA_BIND_IP}"
set_grafana_env GF_SERVER_HTTP_PORT 3000
set_grafana_env GF_SECURITY_ADMIN_USER admin
set_grafana_env GF_SECURITY_ADMIN_PASSWORD "${GRAFANA_ADMIN_PASSWORD}"
set_grafana_env GF_AUTH_ANONYMOUS_ENABLED false
set_grafana_env GF_USERS_ALLOW_SIGN_UP false
set_grafana_env CUSTOS_ARCHIVE_GRAFANA_PASSWORD "${GRAFANA_PG_PW}"
chmod 0600 "${grafana_env}"
cp "${grafana_env}" "${STATE_DIR}/grafana.env"
chmod 0600 "${STATE_DIR}/grafana.env"

# --- Validation (best effort: warn, do not abort the whole install) ----------------
command -v rsyslogd >/dev/null && rsyslogd -N1 >/dev/null 2>&1 \
    || warn "rsyslogd -N1 reported config problems - check: rsyslogd -N1"
if command -v alloy >/dev/null; then
    alloy validate /etc/alloy/config.alloy >/dev/null 2>&1 \
        || warn "alloy validate failed - check: alloy validate /etc/alloy/config.alloy"
fi
if command -v loki >/dev/null; then
    loki -config.file=/etc/loki/loki.yaml -verify-config=true >/dev/null 2>&1 \
        || warn "loki -verify-config failed - check: loki -config.file=/etc/loki/loki.yaml -verify-config=true"
fi

# --- Firewall -----------------------------------------------------------------------
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
    log "Adding UFW rules (sender ${SENDER_IP} -> 514/tcp, ${LAN_CIDR} -> Grafana 3000/tcp)"
    ufw allow from "${SENDER_IP}" to any port 514 proto tcp \
        comment 'Scutarius Custos rsyslog receiver' || warn "ufw rule for 514 failed"
    ufw allow from "${LAN_CIDR}" to "${GRAFANA_BIND_IP}" port 3000 proto tcp \
        comment 'Scutarius Custos Grafana' || warn "ufw rule for 3000 failed"
else
    warn "UFW is not active. Restrict these ports in your firewall instead:"
    warn "  allow TCP/514 only from ${SENDER_IP}"
    warn "  allow TCP/3000 only from ${LAN_CIDR} (to ${GRAFANA_BIND_IP})"
fi

# --- Services -------------------------------------------------------------------------
log "Starting services"
systemctl daemon-reload
systemctl enable loki alloy grafana-server scutarius-custos-rollup.timer >/dev/null 2>&1 || true
systemctl restart rsyslog
systemctl restart loki
systemctl restart alloy
systemctl restart grafana-server
systemctl start scutarius-custos-rollup.timer
log "Waiting for Loki readiness"
for _ in $(seq 1 60); do
    curl -fsS http://127.0.0.1:3100/ready >/dev/null 2>&1 && break
    sleep 2
done
systemctl start scutarius-custos-rollup.service \
    || warn "Initial rollup run failed - retry: systemctl start scutarius-custos-rollup.service"

cat <<EOF

Scutarius Custos installed.

  Grafana:   http://${GRAFANA_BIND_IP}:3000   (user: admin)
  Loki:      localhost only (127.0.0.1:3100)
  Receiver:  TCP/514, allowed sender: ${SENDER_IP}
  Archive:   PostgreSQL scutarius_custos, rollup daily 00:15 (${CUSTOS_TIMEZONE})

Next step - activate the sender on the Scutarius host:
  sudo sed "s/CUSTOS_RECEIVER_IP/${GRAFANA_BIND_IP}/" \\
      ${SCRIPT_DIR}/configs/sender/60-scutarius-to-custos.conf \\
      | sudo tee /etc/rsyslog.d/60-scutarius-to-custos.conf
  sudo systemctl restart rsyslog        # on the SENDER

Then send a test: logger / generate a Suricata alert on the sender and
check Grafana > Scutarius Custos > Overview (or: curl -s
'http://127.0.0.1:3100/ready' on this host).
EOF

#!/usr/bin/env bash
# Scutarius Custos host updater — run this on the Docker host (not in a container):
#   ./update.sh                 interactive update to the newest release tag
#   ./update.sh --check         only report (exit 0 = current, exit 2 = update available)
#   ./update.sh --dry-run       show the plan and changelog, change nothing
#   ./update.sh --yes           no confirmation prompt
#   ./update.sh --tag v0.3.1    install a specific release tag
# It backs up the current images, checks out the target tag, rebuilds the
# stack and rolls back automatically if the healthcheck fails.
set -euo pipefail

REPO_DIR="${CUSTOS_REPO_DIR:-$(cd "$(dirname "$0")" && pwd)}"
cd "$REPO_DIR"

CHECK=0; DRY=0; YES=0; TAG=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) CHECK=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --yes) YES=1; shift ;;
    --tag) TAG="${2:?--tag needs a value}"; shift 2 ;;
    --tag=*) TAG="${1#--tag=}"; shift ;;
    -h|--help) grep -E '^#' "$0" | head -20; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 64 ;;
  esac
done

command -v git >/dev/null || { echo "ERROR: git not found" >&2; exit 1; }
command -v docker >/dev/null || { echo "ERROR: docker not found" >&2; exit 1; }
[ -f docker/docker-compose.yml ] || { echo "ERROR: not a Scutarius-Custos checkout (docker/docker-compose.yml missing)" >&2; exit 1; }

write_status() {
  # $1 latest, $2 true/false, $3 installed (may be empty), $4 status, $5 message (no single quotes!)
  local latest="$1" avail="$2" installed="$3" status="$4" msg="$5"
  local dbpw="" installed_sql="NULL"
  [ -n "$installed" ] && installed_sql="'$installed'"
  if [ -f docker/.env ]; then
    dbpw=$(grep -E '^CUSTOS_ROLLUP_PASSWORD=' docker/.env | tail -1 | cut -d= -f2- || true)
  fi
  docker inspect scutarius-custos-postgres-1 >/dev/null 2>&1 || return 0
  PGPASSWORD="$dbpw" docker exec -i scutarius-custos-postgres-1 \
    psql -U custos_rollup -d scutarius_custos -v ON_ERROR_STOP=1 -q <<SQL || echo "WARN: could not write update status to DB" >&2
CREATE TABLE IF NOT EXISTS app_update_status (
    id INTEGER PRIMARY KEY,
    current_version TEXT NOT NULL DEFAULT '',
    latest_version TEXT,
    update_available BOOLEAN NOT NULL DEFAULT FALSE,
    release_url TEXT NOT NULL DEFAULT '',
    published_at TIMESTAMPTZ,
    checked_at TIMESTAMPTZ,
    error TEXT NOT NULL DEFAULT '',
    installed_version TEXT,
    updater_last_run TIMESTAMPTZ,
    updater_status TEXT NOT NULL DEFAULT '',
    updater_message TEXT NOT NULL DEFAULT ''
);
INSERT INTO app_update_status
    (id, current_version, latest_version, update_available, checked_at, installed_version, updater_last_run, updater_status, updater_message)
VALUES (1, '$CURRENT_TAG', '$latest', $avail, now(), $installed_sql, now(), '$status', '$msg')
ON CONFLICT(id) DO UPDATE SET
    current_version = EXCLUDED.current_version,
    latest_version = EXCLUDED.latest_version,
    update_available = EXCLUDED.update_available,
    checked_at = now(),
    installed_version = COALESCE(EXCLUDED.installed_version, app_update_status.installed_version),
    updater_last_run = now(),
    updater_status = EXCLUDED.updater_status,
    updater_message = EXCLUDED.updater_message;
SQL
}

rollback() {
  echo "ROLLBACK: restoring images from rollback-${TS} and code at ${OLD_HEAD}..."
  for svc in app receiver rollup; do
    img="scutarius-custos-${svc}:latest"
    if docker image inspect "${img}:rollback-${TS}" >/dev/null 2>&1; then
      docker tag "${img}:rollback-${TS}" "$img" || true
    fi
  done
  git checkout "$OLD_HEAD" --quiet || true
  (cd docker && docker compose up -d) || true
}

git fetch --tags origin --quiet || { echo "ERROR: git fetch failed (network?)" >&2; exit 1; }

CURRENT_TAG=$(git describe --tags --abbrev=0 2>/dev/null || echo "v0.0.0")
OLD_HEAD=$(git rev-parse HEAD)
TARGET="$TAG"
if [ -z "$TARGET" ]; then
  TARGET=$(git tag -l 'v*.*.*' --sort=-v:refname | head -n 1)
fi
[[ "$TARGET" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "ERROR: invalid or missing target tag: $TARGET" >&2; exit 1; }
TARGET_COMMIT=$(git rev-parse "${TARGET}^{commit}" 2>/dev/null) || { echo "ERROR: tag $TARGET not found locally" >&2; exit 1; }

AVAILABLE=0
LOWEST=$(printf '%s\n%s\n' "$TARGET" "$CURRENT_TAG" | sort -V | head -n 1)
if [ "$TARGET" != "$LOWEST" ]; then AVAILABLE=1; fi
# An explicitly requested tag always counts as a target (allows downgrades).
[ -n "$TAG" ] && [ "$TARGET" != "$CURRENT_TAG" ] && AVAILABLE=1
[ "$TARGET_COMMIT" = "$OLD_HEAD" ] && AVAILABLE=0

echo "Scutarius Custos updater"
echo "  current: ${CURRENT_TAG} (${OLD_HEAD:0:8})"
echo "  target:  ${TARGET} (${TARGET_COMMIT:0:8})"

if [ "$CHECK" = "1" ]; then
  if [ "$AVAILABLE" = "1" ]; then
    echo "UPDATE AVAILABLE: $TARGET"
    write_status "$TARGET" true "" "check" "update available - run update.sh on the host" || true
    exit 2
  fi
  echo "UP TO DATE"
  write_status "$TARGET" false "$CURRENT_TAG" "check" "already current" || true
  exit 0
fi

# Changelog preview (commits that would be gained / lost)
CHANGES=$(git log --oneline "${OLD_HEAD}..${TARGET_COMMIT}" | head -60 || true)
if [ -n "$CHANGES" ]; then
  echo "Changelog ${CURRENT_TAG}..${TARGET}:"
  echo "$CHANGES" | sed 's/^/  /'
fi

if [ "$AVAILABLE" = "0" ]; then
  echo "No update needed: ${CURRENT_TAG} is the newest release (HEAD may be ahead of it on main)."
  write_status "$TARGET" false "$CURRENT_TAG" "ok" "already current" || true
  exit 0
fi

if [ "$DRY" = "1" ]; then
  echo "DRY RUN — would now:"
  echo "  1. tag current images as :rollback-<timestamp>"
  echo "  2. git checkout ${TARGET}"
  echo "  3. docker compose up -d --build (CUSTOS_VERSION=${TARGET#v})"
  echo "  4. healthcheck http://<APP_BIND_IP>:<APP_PORT>/healthz, rollback on failure"
  exit 0
fi

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "ERROR: working tree has local changes — commit or stash them first." >&2
  exit 1
fi

if [ "$YES" != "1" ]; then
  read -r -p "Install ${TARGET} on this host? [y/N] " ans
  case "$ans" in
    y|Y|yes|YES) ;;
    *) echo "Aborted."; exit 0 ;;
  esac
fi

TS=$(date +%Y%m%d%H%M%S)
echo "Backing up current images (rollback-${TS})..."
for svc in app receiver rollup; do
  img="scutarius-custos-${svc}:latest"
  if docker image inspect "$img" >/dev/null 2>&1; then
    docker tag "$img" "${img}:rollback-${TS}" || true
  fi
done

write_status "$TARGET" true "" "running" "update in progress" || true

echo "Updating code to ${TARGET}..."
git checkout "$TARGET" --quiet

export CUSTOS_VERSION="${TARGET#v}"
echo "Building and starting the stack (this can take a few minutes)..."
if ! (cd docker && docker compose up -d --build); then
  echo "ERROR: compose up failed — rolling back." >&2
  rollback
  write_status "$TARGET" true "" "error" "compose up failed - rolled back" || true
  exit 1
fi

BIND=$(grep -E '^APP_BIND_IP=' docker/.env 2>/dev/null | tail -1 | cut -d= -f2- || true)
PORT=$(grep -E '^APP_PORT=' docker/.env 2>/dev/null | tail -1 | cut -d= -f2- || true)
PORT="${PORT:-8080}"
case "$BIND" in ""|0.0.0.0) BIND=127.0.0.1 ;; esac

echo "Waiting for app health at http://${BIND}:${PORT}/healthz ..."
HEALTH_OK=0
for _ in $(seq 1 30); do
  if curl -fs "http://${BIND}:${PORT}/healthz" >/dev/null 2>&1; then HEALTH_OK=1; break; fi
  sleep 5
done

if [ "$HEALTH_OK" != "1" ]; then
  echo "ERROR: healthcheck failed — rolling back." >&2
  rollback
  write_status "$TARGET" true "" "error" "healthcheck failed - rolled back" || true
  exit 1
fi

write_status "$TARGET" false "$TARGET" "ok" "updated to ${TARGET}" || true
echo "UPDATE OK: Scutarius Custos ${TARGET} is running."
echo "Rollback images kept as :rollback-${TS} (remove anytime with: docker image rm scutarius-custos-app:rollback-${TS} ...)"

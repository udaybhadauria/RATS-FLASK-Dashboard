#!/usr/bin/env bash
set -Eeuo pipefail

REPO_URL="https://github.com/udaybhadauria/RATS-FLASK-Dashboard.git"
BRANCH="main"
SERVICE_NAME="rats-dashboard"
PORT="43201"

if [[ "${EUID}" -eq 0 ]]; then
    echo "Run this script as the dashboard user, not with sudo."
    exit 1
fi

APP_USER="$(id -un)"
APP_GROUP="$(id -gn)"
APP_HOME="$(getent passwd "${APP_USER}" | cut -d: -f6)"
APP_DIR="${APP_HOME}/rats-dashboard-flask"
ENV_SOURCE="${APP_HOME}/.env"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="${APP_HOME}/.rats-dashboard-backup-${STAMP}"
UNIT_BACKUP="${APP_HOME}/.rats-dashboard-service-${STAMP}.bak"
STAGE_DIR=""
HAD_APP=0
HAD_UNIT=0
SWAPPED=0
SUCCESS=0

cleanup() {
    local status=$?
    trap - EXIT

    if [[ "${SUCCESS}" -ne 1 && "${SWAPPED}" -eq 1 ]]; then
        echo "Deployment failed; restoring the previous local app and service..."
        sudo systemctl stop "${SERVICE_NAME}" >/dev/null 2>&1 || true
        sudo rm -rf -- "${APP_DIR}"
        if [[ "${HAD_APP}" -eq 1 && -d "${BACKUP_DIR}" ]]; then
            sudo mv -- "${BACKUP_DIR}" "${APP_DIR}" || true
        fi
        if [[ "${HAD_UNIT}" -eq 1 && -f "${UNIT_BACKUP}" ]]; then
            sudo install -o root -g root -m 644 "${UNIT_BACKUP}" "${SERVICE_FILE}" || true
        else
            sudo rm -f "${SERVICE_FILE}"
        fi
        sudo systemctl daemon-reload >/dev/null 2>&1 || true
        if [[ "${HAD_APP}" -eq 1 ]]; then
            sudo systemctl start "${SERVICE_NAME}" >/dev/null 2>&1 || true
        fi
    fi

    if [[ -n "${STAGE_DIR}" && -d "${STAGE_DIR}" ]]; then
        rm -rf -- "${STAGE_DIR}"
    fi
    exit "${status}"
}
trap cleanup EXIT

if [[ -z "${APP_HOME}" || "${APP_HOME}" != "/home/${APP_USER}" ]]; then
    echo "Expected a dashboard account with home /home/<user>; found '${APP_HOME}'."
    exit 1
fi
if [[ ! -f "${ENV_SOURCE}" ]]; then
    echo "Missing private environment file: ${ENV_SOURCE}"
    exit 1
fi

sudo -v

required_keys=(
    RATS_FLASK_ADMIN_USERNAME
    RATS_FLASK_ADMIN_PASSWORD
    RATS_FLASK_SECRET_KEY
    WEBDAV_URL
    WEBDAV_USERNAME
    WEBDAV_PASSWORD
    RATS_FLASK_SSL_CERT_SOURCE
    RATS_FLASK_SSL_KEY_SOURCE
)
for key in "${required_keys[@]}"; do
    if ! sudo grep -qE "^${key}=.+$" "${ENV_SOURCE}"; then
        echo "Missing or empty ${key} in ${ENV_SOURCE}; no services or project files were changed."
        exit 1
    fi
done

read_env_value() {
    sudo awk -F= -v key="$1" '$1 == key { sub(/^[^=]*=/, ""); value=$0 } END { print value }' "${ENV_SOURCE}"
}

CERT_SOURCE="$(read_env_value RATS_FLASK_SSL_CERT_SOURCE)"
KEY_SOURCE="$(read_env_value RATS_FLASK_SSL_KEY_SOURCE)"
if [[ "${CERT_SOURCE}" != /* || "${KEY_SOURCE}" != /* ]]; then
    echo "TLS source paths in ${ENV_SOURCE} must be absolute paths."
    exit 1
fi
if ! sudo test -f "${CERT_SOURCE}" || ! sudo test -f "${KEY_SOURCE}"; then
    echo "TLS certificate or private key source file is missing; no services were stopped."
    exit 1
fi

command -v git >/dev/null
command -v python3 >/dev/null
command -v openssl >/dev/null
command -v curl >/dev/null
command -v systemctl >/dev/null

echo "=== Stage a fresh ${BRANCH} checkout ==="
STAGE_DIR="$(mktemp -d "${APP_HOME}/.rats-dashboard-stage.XXXXXX")"
git clone --depth 1 --branch "${BRANCH}" "${REPO_URL}" "${STAGE_DIR}"
sudo install -o "${APP_USER}" -g "${APP_GROUP}" -m 600 "${ENV_SOURCE}" "${STAGE_DIR}/.env"
mkdir -p "${STAGE_DIR}/certs"
sudo install -o "${APP_USER}" -g "${APP_GROUP}" -m 644 "${CERT_SOURCE}" "${STAGE_DIR}/certs/server.crt"
sudo install -o "${APP_USER}" -g "${APP_GROUP}" -m 600 "${KEY_SOURCE}" "${STAGE_DIR}/certs/server.key"
printf '\nRATS_FLASK_SSL_CERT_FILE=%s/certs/server.crt\nRATS_FLASK_SSL_KEY_FILE=%s/certs/server.key\n' \
    "${STAGE_DIR}" "${STAGE_DIR}" >> "${STAGE_DIR}/.env"

cert_public_key="$(sudo openssl x509 -in "${CERT_SOURCE}" -pubkey -noout | openssl pkey -pubin -outform DER 2>/dev/null | sha256sum | awk '{print $1}')"
key_public_key="$(sudo openssl pkey -passin pass: -in "${KEY_SOURCE}" -pubout -outform DER 2>/dev/null | sha256sum | awk '{print $1}')"
if [[ -z "${cert_public_key}" || "${cert_public_key}" != "${key_public_key}" ]]; then
    echo "TLS certificate and private key do not match."
    exit 1
fi

echo "=== Install dependencies and validate read-only WebDAV access ==="
python3 -m venv "${STAGE_DIR}/venv"
"${STAGE_DIR}/venv/bin/python" -m pip install --upgrade pip
"${STAGE_DIR}/venv/bin/pip" install -r "${STAGE_DIR}/requirements.txt"
(cd "${STAGE_DIR}" && "${STAGE_DIR}/venv/bin/python" - <<'PY'
import contextlib
import io

from app import app
from utils.rats_file_manager import RatsFileManager

assert app.secret_key
manager = RatsFileManager()
with contextlib.redirect_stdout(io.StringIO()):
    files = manager.list_rats_results_files()
if not files:
    raise SystemExit('WebDAV listing returned no RATS result files')
print(f'HTTPS app configuration loaded; WebDAV GET listing found {len(files)} RATS files.')
PY
)
sed -i \
    -e '/^RATS_FLASK_SSL_CERT_FILE=/d' \
    -e '/^RATS_FLASK_SSL_KEY_FILE=/d' \
    "${STAGE_DIR}/.env"
printf '\nRATS_FLASK_SSL_CERT_FILE=%s/certs/server.crt\nRATS_FLASK_SSL_KEY_FILE=%s/certs/server.key\n' \
    "${APP_DIR}" "${APP_DIR}" >> "${STAGE_DIR}/.env"

echo "=== Replace local project and restart systemd service ==="
if sudo test -f "${SERVICE_FILE}"; then
    sudo cp -p "${SERVICE_FILE}" "${UNIT_BACKUP}"
    HAD_UNIT=1
fi
sudo systemctl stop "${SERVICE_NAME}" >/dev/null 2>&1 || true
if sudo systemctl is-active --quiet "${SERVICE_NAME}"; then
    echo "Could not stop ${SERVICE_NAME}; leaving the project directory untouched."
    exit 1
fi
if [[ -e "${APP_DIR}" ]]; then
    sudo mv -- "${APP_DIR}" "${BACKUP_DIR}"
    HAD_APP=1
fi
SWAPPED=1
mv "${STAGE_DIR}" "${APP_DIR}"
STAGE_DIR=""

unit_tmp="$(mktemp)"
cat > "${unit_tmp}" <<UNIT
[Unit]
Description=RATS Dashboard Flask Application
After=network.target

[Service]
Type=simple
User=${APP_USER}
Group=${APP_GROUP}
WorkingDirectory=${APP_DIR}
ExecStart=${APP_DIR}/venv/bin/python ${APP_DIR}/app.py
Environment=PORT=${PORT}
Environment=DEBUG=False
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=${SERVICE_NAME}

[Install]
WantedBy=multi-user.target
UNIT
sudo install -o root -g root -m 644 "${unit_tmp}" "${SERVICE_FILE}"
rm -f "${unit_tmp}"
sudo systemctl daemon-reload
sudo systemctl enable --now "${SERVICE_NAME}"

echo "=== Verify HTTPS dashboard ==="
for attempt in $(seq 1 300); do
    if sudo systemctl is-active --quiet "${SERVICE_NAME}" \
        && curl -kfsS "https://127.0.0.1:${PORT}/api/health" >/dev/null \
        && curl -kfsS "https://127.0.0.1:${PORT}/" >/dev/null; then
        break
    fi
    if [[ "${attempt}" -eq 300 ]]; then
        echo "Dashboard HTTPS smoke test failed."
        exit 1
    fi
    sleep 2
done

sudo systemctl is-active "${SERVICE_NAME}"
sudo systemctl status "${SERVICE_NAME}" --no-pager --lines=12
echo "Dashboard is serving HTTPS on port ${PORT}."
echo "WebDAV was only accessed with read-only GET requests; no remote files were modified or deleted."

SUCCESS=1
if [[ "${HAD_APP}" -eq 1 ]]; then
    sudo rm -rf -- "${BACKUP_DIR}"
fi
if [[ "${HAD_UNIT}" -eq 1 ]]; then
    sudo rm -f "${UNIT_BACKUP}"
fi
#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8009}"
FRONTEND_PORT="${FRONTEND_PORT:-8010}"

DEFAULT_HOST="main2.softline.co.kr"
FRONTEND_URL="${FRONTEND_URL:-http://${DEFAULT_HOST}:${FRONTEND_PORT}}"
API_BASE_URL="${VITE_API_BASE_URL:-/api}"
BACKEND_LOG="${BACKEND_LOG:-/tmp/startup_backend.log}"
FRONTEND_LOG="${FRONTEND_LOG:-/tmp/startup_frontend.log}"
PID_FILE="${PID_FILE:-/tmp/startup_run-dev.pid}"

usage() {
  cat <<EOF
Usage:
  ./scripts/run-dev.sh            # start backend/frontend in background
  ./scripts/run-dev.sh --stop     # stop both services
  ./scripts/run-dev.sh --status   # show current status
  ./scripts/run-dev.sh --restart  # stop then start
EOF
}

ensure_prereqs() {
  if [ ! -x "${ROOT_DIR}/.venv/bin/python" ]; then
    echo "Missing virtualenv: ${ROOT_DIR}/.venv/bin/python" >&2
    exit 1
  fi
  if [ ! -f "${ROOT_DIR}/frontend/node_modules/vite/bin/vite.js" ]; then
    echo "Missing frontend dependency: frontend/node_modules/vite/bin/vite.js" >&2
    exit 1
  fi
}

is_running() {
  if [ ! -f "${PID_FILE}" ]; then
    return 1
  fi
  local backend_pid frontend_pid
  backend_pid="$(awk -F= '/^BACKEND_PID=/{print $2}' "${PID_FILE}" 2>/dev/null || true)"
  frontend_pid="$(awk -F= '/^FRONTEND_PID=/{print $2}' "${PID_FILE}" 2>/dev/null || true)"
  [ -n "${backend_pid}" ] && kill -0 "${backend_pid}" 2>/dev/null && \
    [ -n "${frontend_pid}" ] && kill -0 "${frontend_pid}" 2>/dev/null
}

start_services() {
  ensure_prereqs
  if is_running; then
    echo "Services already running."
    show_status
    exit 0
  fi

  cd "${ROOT_DIR}"

  # 시작 전 기존 포트 점유 프로세스 정리 (포트 꼬임 방지)
  echo "Cleaning up existing ports ${BACKEND_PORT} and ${FRONTEND_PORT}..."
  fuser -k "${BACKEND_PORT}/tcp" "${FRONTEND_PORT}/tcp" 2>/dev/null || true
  sleep 1

  setsid env FRONTEND_URL="${FRONTEND_URL}" "${ROOT_DIR}/.venv/bin/python" -m uvicorn \
    app.main:app \
    --app-dir backend \
    --host 0.0.0.0 \
    --port "${BACKEND_PORT}" \
    --reload \
    >"${BACKEND_LOG}" 2>&1 </dev/null &
  BACKEND_PID=$!

  setsid sh -c 'cd "$1" && exec env VITE_API_BASE_URL="$2" node ./node_modules/vite/bin/vite.js --host 0.0.0.0 --port "$3"' \
    sh "${ROOT_DIR}/frontend" "${API_BASE_URL}" "${FRONTEND_PORT}" \
    >"${FRONTEND_LOG}" 2>&1 </dev/null &
  FRONTEND_PID=$!

  cat >"${PID_FILE}" <<EOF
BACKEND_PID=${BACKEND_PID}
FRONTEND_PID=${FRONTEND_PID}
BACKEND_PORT=${BACKEND_PORT}
FRONTEND_PORT=${FRONTEND_PORT}
BACKEND_LOG=${BACKEND_LOG}
FRONTEND_LOG=${FRONTEND_LOG}
EOF

  sleep 1
  if ! is_running; then
    echo "Failed to start services. Check logs:"
    echo "  ${BACKEND_LOG}"
    echo "  ${FRONTEND_LOG}"
    exit 1
  fi

  echo "Backend  PID: ${BACKEND_PID}"
  echo "Frontend PID: ${FRONTEND_PID}"
  echo "Backend  log: ${BACKEND_LOG}"
  echo "Frontend log: ${FRONTEND_LOG}"
  echo "Frontend URL: ${FRONTEND_URL}"
  echo "API URL:      ${API_BASE_URL}"
  echo "Status file:  ${PID_FILE}"
}

stop_services() {
  if [ ! -f "${PID_FILE}" ]; then
    echo "No running services found."
    exit 0
  fi

  local backend_pid frontend_pid
  backend_pid="$(awk -F= '/^BACKEND_PID=/{print $2}' "${PID_FILE}" 2>/dev/null || true)"
  frontend_pid="$(awk -F= '/^FRONTEND_PID=/{print $2}' "${PID_FILE}" 2>/dev/null || true)"

  if [ -n "${backend_pid}" ] && kill -0 "${backend_pid}" 2>/dev/null; then
    kill "${backend_pid}" 2>/dev/null || true
  fi
  if [ -n "${frontend_pid}" ] && kill -0 "${frontend_pid}" 2>/dev/null; then
    kill "${frontend_pid}" 2>/dev/null || true
  fi

  sleep 1
  if [ -n "${backend_pid}" ] && kill -0 "${backend_pid}" 2>/dev/null; then
    kill -9 "${backend_pid}" 2>/dev/null || true
  fi
  if [ -n "${frontend_pid}" ] && kill -0 "${frontend_pid}" 2>/dev/null; then
    kill -9 "${frontend_pid}" 2>/dev/null || true
  fi

  rm -f "${PID_FILE}"
  echo "Stopped backend/frontend services."
}

show_status() {
  if is_running; then
    local backend_pid frontend_pid backend_log frontend_log backend_port frontend_port
    backend_pid="$(awk -F= '/^BACKEND_PID=/{print $2}' "${PID_FILE}")"
    frontend_pid="$(awk -F= '/^FRONTEND_PID=/{print $2}' "${PID_FILE}")"
    backend_port="$(awk -F= '/^BACKEND_PORT=/{print $2}' "${PID_FILE}")"
    frontend_port="$(awk -F= '/^FRONTEND_PORT=/{print $2}' "${PID_FILE}")"
    backend_log="$(awk -F= '/^BACKEND_LOG=/{print $2}' "${PID_FILE}")"
    frontend_log="$(awk -F= '/^FRONTEND_LOG=/{print $2}' "${PID_FILE}")"
    echo "running"
    echo "BACKEND_PID=${backend_pid}"
    echo "FRONTEND_PID=${frontend_pid}"
    echo "BACKEND_PORT=${backend_port}"
    echo "FRONTEND_PORT=${frontend_port}"
    echo "BACKEND_LOG=${backend_log}"
    echo "FRONTEND_LOG=${frontend_log}"
  else
    echo "stopped"
  fi
}

case "${1:-}" in
  --stop)
    stop_services
    ;;
  --status)
    show_status
    ;;
  --restart)
    stop_services
    start_services
    ;;
  ""|--start)
    start_services
    ;;
  -h|--help)
    usage
    ;;
  *)
    echo "Unknown option: $1" >&2
    usage >&2
    exit 1
    ;;
esac


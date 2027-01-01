#!/usr/bin/env bash
set -euo pipefail

# Run the Streamable HTTP application. Values not supplied here remain in
# config.toml (or the file passed with --config).

CONFIG="${KRX_CONFIG:-config.toml}"
WORKERS="${KRX_WORKERS:-1}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --config) CONFIG="$2"; shift 2 ;;
        --api-key) export API_KEY="$2"; shift 2 ;;
        --server-name) export KRX_SERVER_NAME="$2"; shift 2 ;;
        --host) export KRX_HOST="$2"; shift 2 ;;
        --port) export KRX_PORT="$2"; shift 2 ;;
        --path) export KRX_PATH="$2"; shift 2 ;;
        --workers) WORKERS="$2"; shift 2 ;;
        --) shift; break ;;
        *) echo "Unknown option: $1" >&2; exit 2 ;;
    esac
done

export KRX_CONFIG="$CONFIG"

# Uvicorn needs host/port before importing app.py, so read those two values
# from the same TOML file when they were not supplied on the command line.
if [[ -z "${KRX_HOST:-}" || -z "${KRX_PORT:-}" ]] && [[ -f "$CONFIG" ]]; then
    read -r CONFIG_HOST CONFIG_PORT < <(python3 -c '
import sys, tomllib
with open(sys.argv[1], "rb") as f:
    server = tomllib.load(f).get("server", {})
print(server.get("host", "127.0.0.1"), server.get("port", 8000))
' "$CONFIG")
    export KRX_HOST="${KRX_HOST:-$CONFIG_HOST}"
    export KRX_PORT="${KRX_PORT:-$CONFIG_PORT}"
fi

exec uvicorn app:app \
    --host "${KRX_HOST:-127.0.0.1}" \
    --port "${KRX_PORT:-8000}" \
    --workers "$WORKERS" \
    "$@"

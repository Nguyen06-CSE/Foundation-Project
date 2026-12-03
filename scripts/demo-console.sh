#!/usr/bin/env bash
set -euo pipefail

clear
printf '\033[1;36m'
printf '╔══════════════════════════════════════════════════════════════╗\n'
printf '║              FOUNDATION PROJECT — DEMO CONSOLE              ║\n'
printf '╠══════════════════════════════════════════════════════════════╣\n'
printf '║ Trạng thái: Đang chờ thao tác trên giao diện                 ║\n'
printf '╚══════════════════════════════════════════════════════════════╝\n'
printf '\033[0m\n'

cd "$(dirname "$0")/../backend"
export DEMO_MODE=true

exec uvicorn app.main:app \
  --host 127.0.0.1 \
  --port "${PORT:-8000}" \
  --log-level warning \
  --no-access-log

#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

SCRIPT="application_mail_sender_new3yr.py"

usage() {
  cat <<'EOF'
Usage: ./run.sh <command> [args...]

Commands:
  status                    Show .env, SMTP, CSV, and resume attachment status
  dry-run [START] [COUNT]   Render without sending or editing CSV (optional extra flags)
  preview [N]               Write N rendered HTML files into ./preview (default: 3)
  test <EMAIL>              Send 1 test email (with resume attached) to EMAIL
  send [START] [COUNT]      Send emails via configured mode (.env / config.json)

Examples:
  ./run.sh status
  ./run.sh dry-run 1 10
  ./run.sh test kiranrkuyate2021@gmail.com
  ./run.sh send 1 60
  ./run.sh send 1 20 --attach ./data/resume/custom_resume.pdf
  ./run.sh send 1 20 --no-attach
EOF
}

if [[ $# -lt 1 ]]; then
  usage
  exit 1
fi

CMD="$1"
shift

case "$CMD" in
  status)
    exec python3 "$SCRIPT" --status "$@"
    ;;
  dry-run|dry)
    ARGS=(--dry-run)
    if [[ $# -ge 1 && "$1" =~ ^[0-9]+$ ]]; then
      ARGS+=(--start "$1")
      shift
    fi
    if [[ $# -ge 1 && "$1" =~ ^[0-9]+$ ]]; then
      ARGS+=(--count "$1")
      shift
    fi
    exec python3 "$SCRIPT" "${ARGS[@]}" "$@"
    ;;
  preview)
    N="3"
    if [[ $# -ge 1 && "$1" =~ ^[0-9]+$ ]]; then
      N="$1"
      shift
    fi
    exec python3 "$SCRIPT" --preview "$N" "$@"
    ;;
  test)
    if [[ $# -lt 1 ]]; then
      echo "ERROR: Please provide a target email: ./run.sh test you@gmail.com"
      exit 1
    fi
    EMAIL="$1"
    shift
    exec python3 "$SCRIPT" --test-to "$EMAIL" "$@"
    ;;
  send)
    ARGS=()
    if [[ $# -ge 1 && "$1" =~ ^[0-9]+$ ]]; then
      ARGS+=(--start "$1")
      shift
    fi
    if [[ $# -ge 1 && "$1" =~ ^[0-9]+$ ]]; then
      ARGS+=(--count "$1")
      shift
    fi
    exec python3 "$SCRIPT" "${ARGS[@]}" "$@"
    ;;
  help|-h|--help)
    usage
    ;;
  *)
    echo "Unknown command: $CMD"
    echo ""
    usage
    exit 1
    ;;
esac

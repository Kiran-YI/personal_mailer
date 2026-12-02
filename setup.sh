#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "==> Checking Python 3..."
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 not found. Please install Python 3.8+ and re-run ./setup.sh"
  exit 1
fi

python3 - <<'PY'
import sys
if sys.version_info < (3, 8):
    sys.exit(f"ERROR: Python 3.8+ required, found {sys.version.split()[0]}")
print(f"    Python {sys.version.split()[0]} OK (stdlib only for SMTP, zero pip deps needed)")
PY

echo "==> Ensuring directories and base files..."
mkdir -p data/resume templates

if [[ ! -f .env ]]; then
  cp .env.sample .env
  echo "    Created .env from .env.sample"
  CREATED_ENV=1
else
  echo "    .env already exists (kept unchanged)"
  CREATED_ENV=0
fi

if [[ ! -f suppression.txt ]]; then
  printf "# Add one email per line to permanently skip\n" > suppression.txt
  echo "    Created suppression.txt"
fi

echo "==> Initializing config and templates (existing files untouched)..."
python3 application_mail_sender_new3yr.py --init

echo ""
python3 application_mail_sender_new3yr.py --status

echo ""
if [[ -f data/dec_02_2026.csv ]] || grep -qE '^CSV_PATH=' .env 2>/dev/null; then
  echo "==> Running quick dry-run check (first 3 rows)..."
  python3 application_mail_sender_new3yr.py --dry-run --start 1 --count 3 || true
fi

echo ""
echo "==> Setup complete!"
if [[ "$CREATED_ENV" -eq 1 ]] || grep -q "your-gmail-app-password" .env 2>/dev/null; then
  echo "Next steps:"
  echo "  1. Edit .env and set your SMTP_USERNAME and 16-char Gmail App Password (SMTP_PASSWORD)."
  echo "  2. Put your resume PDF inside ./data/resume/ (or set RESUME_PATH in .env)."
  echo "  3. Send a test email:  ./run.sh test your_email@gmail.com"
  echo "  4. Preview dry run:    ./run.sh dry-run 1 10"
  echo "  5. Send a batch:       ./run.sh send 1 60"
else
  echo "Quick commands:"
  echo "  ./run.sh status"
  echo "  ./run.sh test your_email@gmail.com"
  echo "  ./run.sh dry-run 1 10"
  echo "  ./run.sh send 1 60"
fi

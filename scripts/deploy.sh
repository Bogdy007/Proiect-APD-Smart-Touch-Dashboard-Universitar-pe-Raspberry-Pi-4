#!/usr/bin/env bash
set -Eeuo pipefail

REPO_URL="$(printenv REPO_URL || true)"
if [[ -z "$REPO_URL" ]]; then
  REPO_URL="https://github.com/Bogdy007/Proiect-APD-Smart-Touch-Dashboard-Universitar-pe-Raspberry-Pi-4.git"
fi

APP_DIR="$(printenv APP_DIR || true)"
if [[ -z "$APP_DIR" ]]; then
  APP_DIR="$HOME/SmartTouchDashboard"
fi

if ! command -v git >/dev/null 2>&1; then
  echo "Eroare: instalează git înainte de deploy." >&2
  exit 1
fi

if [[ -d "$APP_DIR/.git" ]]; then
  echo "Folosesc repo-ul existent: $APP_DIR"
elif [[ -e "$APP_DIR" ]]; then
  echo "Eroare: $APP_DIR există, dar nu este un repo Git." >&2
  exit 1
else
  echo "Clonez proiectul în $APP_DIR"
  git clone --depth 1 --branch main "$REPO_URL" "$APP_DIR"
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Eroare: instalează Python 3.11+ și python3-venv." >&2
  exit 1
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || {
  echo "Eroare: proiectul cere Python 3.11 sau mai nou." >&2
  exit 1
}

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "Eroare: instalează Node.js 20.19+ sau 22.12+ și npm înainte de build." >&2
  exit 1
fi
node -e 'const [major, minor] = process.versions.node.split(".").map(Number); const ok = (major === 20 && minor >= 19) || (major >= 22 && (major > 22 || minor >= 12)); process.exit(ok ? 0 : 1)' || {
  echo "Eroare: frontendul cere Node.js 20.19+ sau 22.12+." >&2
  exit 1
}

if [[ ! -f "$APP_DIR/requirements.txt" || ! -f "$APP_DIR/src/backend/app.py" ]]; then
  echo "Eroare: repo-ul din $APP_DIR nu are structura dashboardului așteptată." >&2
  exit 1
fi

cd "$APP_DIR"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if [[ ! -f .env ]]; then
  cp .env.example .env
  chmod 600 .env
  echo "Am creat .env din .env.example; completează valorile necesare înainte de folosirea serviciilor reale."
fi

cd src/frontend
npm ci
npm run build

if [[ ! -f dist/index.html ]]; then
  echo "Eroare: buildul frontendului nu a generat dist/index.html." >&2
  exit 1
fi

echo "Deploy-ul de bază este gata."
echo "Pornește manual backendul cu:"
echo "  cd \"$APP_DIR\" && .venv/bin/uvicorn src.backend.app:app --host 127.0.0.1 --port 8000"
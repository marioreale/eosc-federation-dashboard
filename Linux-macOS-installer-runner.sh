#!/usr/bin/env bash
# Install the EOSC Federation Dashboard, run its test suite, build the
# dashboard and serve it locally, on Ubuntu 24.04 LTS or macOS.
#
#   ./Linux-macOS-installer-runner.sh            # install, test, build, serve
#   ./Linux-macOS-installer-runner.sh --no-serve # stop after the build
#
# Run it from inside a clone, or from the folder that should contain a new
# clone: outside a clone it clones the repository into ./eosc-federation-dashboard.
# Requirements: git, Python 3.11 or later with venv, and internet access (to
# install the dependencies and to read the published suite results).
#
# Environment variables:
#   PORT        port of the local web server (default 8000)
#   OUT         build folder (default dist)
#   REPO_URL    repository to clone (default: this copy's repository)
#   PYTHON      Python interpreter to use (default: the newest python3.x >= 3.11 found)
#   CATALOGUES  results.json of eosc-catalogues-test, URL or path (default: config/sources.yaml)
#   COMPLIANCE  results.json of eosc-basic-compliance, URL or path (default: config/sources.yaml)
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/marioreale/eosc-federation-dashboard.git}"
PORT="${PORT:-8000}"
OUT="${OUT:-dist}"
SERVE=1
for arg in "$@"; do
  case "$arg" in
    --no-serve) SERVE=0 ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done

case "$(uname -s)" in
  Linux)  HINT_PY="sudo apt update && sudo apt install -y git python3 python3-venv python3-pip" ;;
  Darwin) HINT_PY="xcode-select --install; then brew install git python@3.12 (https://brew.sh)" ;;
  *)      HINT_PY="install git and Python 3.11 or later" ;;
esac

command -v git >/dev/null 2>&1 || { echo "git not found. Install it with: $HINT_PY" >&2; exit 1; }

# Python 3.11 or later (Ubuntu 24.04 ships 3.12; the python3 of Apple's
# Command Line Tools is 3.9, too old, so on macOS use Homebrew's).
if [ -z "${PYTHON:-}" ]; then
  for c in python3.13 python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
      PYTHON="$c"; break
    fi
  done
fi
if [ -z "${PYTHON:-}" ]; then
  echo "Python 3.11 or later not found. Install it with: $HINT_PY" >&2
  exit 1
fi
echo "using $("$PYTHON" --version) ($(command -v "$PYTHON"))"

# Inside a clone, use it; otherwise clone (or reuse ./eosc-federation-dashboard).
if [ -f pyproject.toml ] && grep -q 'name = "eosc-federation-dashboard"' pyproject.toml; then
  echo "using the clone in $(pwd)"
elif [ -d eosc-federation-dashboard/.git ]; then
  echo "using the existing clone in $(pwd)/eosc-federation-dashboard"
  cd eosc-federation-dashboard
else
  echo "cloning $REPO_URL ..."
  git clone "$REPO_URL" eosc-federation-dashboard
  cd eosc-federation-dashboard
fi

echo
echo "creating the virtual environment .venv and installing the dependencies ..."
if ! "$PYTHON" -m venv .venv; then
  echo "could not create the virtual environment. On Ubuntu: sudo apt install -y python3-venv" >&2
  exit 1
fi
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -e ".[dev]"

echo
echo "running the test suite (no network access needed) ..."
.venv/bin/python -m pytest -q

echo
echo "building the dashboard into $OUT/ from the published suite results ..."
BUILD_ARGS=(--out "$OUT")
[ -n "${CATALOGUES:-}" ] && BUILD_ARGS+=(--catalogues "$CATALOGUES")
[ -n "${COMPLIANCE:-}" ] && BUILD_ARGS+=(--compliance "$COMPLIANCE")
.venv/bin/python -m federation_dashboard build "${BUILD_ARGS[@]}"

echo
echo "done. Single-file version, opens straight from disk: $(pwd)/$OUT/dashboard-standalone.html"
if [ "$SERVE" -eq 0 ]; then
  echo "to serve the site: .venv/bin/python -m http.server $PORT --bind 127.0.0.1 -d $OUT"
  exit 0
fi
echo "serving the dashboard at http://localhost:$PORT/ (press Ctrl+C to stop)"
exec .venv/bin/python -m http.server "$PORT" --bind 127.0.0.1 -d "$OUT"

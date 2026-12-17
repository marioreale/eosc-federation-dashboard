#!/usr/bin/env bash
# Install the EOSC Federation Dashboard with uv, run its test suite, build the
# dashboard and serve it locally, on Ubuntu 24.04 LTS or macOS.
#
#   ./Linux-macOS-installer-runner.sh            # install, test, build, serve
#   ./Linux-macOS-installer-runner.sh --no-serve # stop after the build
#
# Run it from inside a clone, or from the folder that should contain a new
# clone: outside a clone it clones the repository into ./eosc-federation-dashboard.
# Requires git and uv (https://docs.astral.sh/uv/); uv brings a suitable Python
# itself if the system has none. Internet access is needed to install the
# dependencies and to read the published suite results.
#
# Environment variables:
#   PORT        port of the local web server (default 8000)
#   OUT         build folder (default dist)
#   REPO_URL    repository to clone (default: this copy's repository)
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
    -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done

case "$(uname -s)" in
  Linux)  HINT_GIT="sudo apt update && sudo apt install -y git curl" ;;
  Darwin) HINT_GIT="xcode-select --install" ;;
  *)      HINT_GIT="install git" ;;
esac
command -v git >/dev/null 2>&1 || { echo "git not found. Install it with: $HINT_GIT" >&2; exit 1; }
if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found. Install it with:" >&2
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh    (or, on macOS: brew install uv)" >&2
  echo "then open a new terminal (or run: source \$HOME/.local/bin/env) and run this script again." >&2
  exit 1
fi
echo "using $(uv --version)"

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
echo "installing the dependencies from uv.lock into .venv ..."
uv sync --locked --extra dev

echo
echo "running the test suite (no network access needed) ..."
uv run --locked --extra dev pytest -q

echo
echo "building the dashboard into $OUT/ from the published suite results ..."
BUILD_ARGS=(--out "$OUT")
if [ -n "${CATALOGUES:-}" ]; then BUILD_ARGS+=(--catalogues "$CATALOGUES"); fi
if [ -n "${COMPLIANCE:-}" ]; then BUILD_ARGS+=(--compliance "$COMPLIANCE"); fi
uv run --locked federation-dashboard build "${BUILD_ARGS[@]}"

echo
echo "done. Single-file version, opens straight from disk: $(pwd)/$OUT/dashboard-standalone.html"
if [ "$SERVE" -eq 0 ]; then
  echo "to serve the site: uv run python -m http.server $PORT --bind 127.0.0.1 -d $OUT"
  exit 0
fi
echo "serving the dashboard at http://localhost:$PORT/ (press Ctrl+C to stop)"
exec uv run python -m http.server "$PORT" --bind 127.0.0.1 -d "$OUT"

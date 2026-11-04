#!/usr/bin/env bash
# Zero45 – setup on Mac/Linux (once; again after every update of the game folder)
set -e
cd "$(dirname "$0")"
UV_VERSION=0.13.6   # uv.lock and the Python version in .python-version need at least this uv version
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv $UV_VERSION ..."; curl -LsSf "https://astral.sh/uv/$UV_VERSION/install.sh" | sh
else
  current="$(uv --version | cut -d' ' -f2)"
  oldest="$(printf '%s\n%s\n' "$UV_VERSION" "$current" | sort -t. -k1,1n -k2,2n -k3,3n | head -n1)"
  if [ "$current" != "$UV_VERSION" ] && [ "$oldest" = "$current" ]; then
    echo "Updating uv $current -> $UV_VERSION ..."
    uv self update "$UV_VERSION" || {
      echo "uv could not update itself (installed with pip, Homebrew or similar?). Please install uv $UV_VERSION or newer:"
      echo "  curl -LsSf https://astral.sh/uv/$UV_VERSION/install.sh | sh"; exit 1; }
  fi
fi
echo "Installing Python and packages (1-3 minutes) ..."
uv sync --frozen   # exactly the versions from uv.lock (with checksums); Python from .python-version
uv run --frozen python -c "from ptz.game.runner import warmup; warmup(); print('OK')"
echo "Done. Start with:  bash start_spiel.sh   (single-player game: bash start_spiel.sh --solo)"

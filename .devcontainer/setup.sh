#!/usr/bin/env bash
set -Eeuo pipefail

QUARTO_VERSION="1.11.9"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NOTES_DIR="${NOTES_DIR:-$(dirname "$REPO_DIR")/notes}"

installed_quarto="$(quarto --version 2>/dev/null || true)"
if [[ "$installed_quarto" != "$QUARTO_VERSION" ]]; then
  case "$(uname -m)" in
    x86_64) quarto_arch="amd64" ;;
    aarch64|arm64) quarto_arch="arm64" ;;
    *) echo "Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
  esac

  package="$(mktemp --suffix=.deb)"
  trap 'rm -f "$package"' EXIT
  curl --fail --location --retry 3 \
    --output "$package" \
    "https://github.com/quarto-dev/quarto-cli/releases/download/v${QUARTO_VERSION}/quarto-${QUARTO_VERSION}-linux-${quarto_arch}.deb"
  sudo dpkg --install "$package"
fi

if ! command -v gs >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y ghostscript
fi

if [[ ! -d "$NOTES_DIR/.git" ]]; then
  git clone --branch main --single-branch \
    https://github.com/AlgorithmiKee/notes.git "$NOTES_DIR"
fi

npm ci --prefix "$REPO_DIR" --ignore-scripts
python3 "$REPO_DIR/build.py" --notes "$NOTES_DIR"
printf '\nCodespace ready. Notes: %s\n' "$NOTES_DIR"

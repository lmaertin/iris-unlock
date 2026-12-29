#!/bin/bash
# run.sh — download and run iris-unlock with all dependencies
#
# Usage:
#   curl -sL https://raw.githubusercontent.com/lmaertin/iris-unlock/main/run.sh | sudo bash
#   curl -sL https://raw.githubusercontent.com/lmaertin/iris-unlock/main/run.sh | sudo bash -s -- --unlock-bootloader
set -euo pipefail

REPO_URL="https://raw.githubusercontent.com/lmaertin/iris-unlock/main"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/iris-unlock.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
OS=$(uname -s)

echo "=== iris-unlock ==="
echo "    work dir: $WORK"
echo "    platform: $OS"

# Check root
if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: must run as root (sudo)."
    exit 1
fi

# Check platform
if [ "$OS" != "Linux" ] && [ "$OS" != "Darwin" ]; then
    echo "ERROR: Linux or macOS required."
    exit 1
fi

# macOS: ensure libusb is available for pyamlboot
if [ "$OS" = "Darwin" ] && command -v brew >/dev/null 2>&1; then
    if ! brew list libusb >/dev/null 2>&1; then
        echo "--- Installing libusb via Homebrew..."
        sudo -u "${SUDO_USER:-$(logname)}" brew install libusb 2>/dev/null || true
    fi
fi

# Find Python 3
PYTHON=""
for p in python3 python; do
    if command -v "$p" >/dev/null 2>&1 && "$p" -c "import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)" 2>/dev/null; then
        PYTHON="$p"
        break
    fi
done
if [ -z "$PYTHON" ]; then
    echo "ERROR: Python 3.6+ not found."
    exit 1
fi
echo "    python: $($PYTHON --version)"

# Set up venv with pyamlboot
echo "--- Setting up Python environment..."
"$PYTHON" -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install --quiet pyamlboot

# Download the unlock script and pre-built UBIFS image
echo "--- Downloading iris-unlock..."
curl -sL "$REPO_URL/iris_unlock.py" -o "$WORK/iris_unlock.py"
mkdir -p "$WORK/misc"
curl -sL "$REPO_URL/misc/overlay.ubifs.gz" -o "$WORK/misc/overlay.ubifs.gz"

# Run
echo "--- Starting unlock..."
echo ""
"$WORK/venv/bin/python" "$WORK/iris_unlock.py" "$@"

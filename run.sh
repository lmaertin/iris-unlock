#!/bin/bash
# run.sh — download and run iris-unlock with all dependencies
#
# Usage:
#   curl -sL https://raw.githubusercontent.com/lmaertin/iris-unlock/main/run.sh | sudo bash
#   curl -sL https://raw.githubusercontent.com/lmaertin/iris-unlock/main/run.sh | sudo bash -s -- --unlock-bootloader
set -euo pipefail

REPO_URL="https://raw.githubusercontent.com/lmaertin/iris-unlock/main"
WORK=$(mktemp -d /tmp/iris-unlock.XXXXXX)
trap 'rm -rf "$WORK"' EXIT

echo "=== iris-unlock ==="
echo "    work dir: $WORK"

# Check root
if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: must run as root (sudo)."
    exit 1
fi

# Check Linux
if [ "$(uname -s)" != "Linux" ]; then
    echo "ERROR: Linux required (Amlogic USB burn mode)."
    exit 1
fi

# Install mtd-utils (mkfs.ubifs)
if ! command -v mkfs.ubifs >/dev/null 2>&1; then
    echo "--- Installing mtd-utils..."
    if command -v apt-get >/dev/null 2>&1; then
        apt-get install -y mtd-utils
    elif command -v pacman >/dev/null 2>&1; then
        pacman -S --noconfirm mtd-utils
    elif command -v dnf >/dev/null 2>&1; then
        dnf install -y mtd-utils
    elif command -v apk >/dev/null 2>&1; then
        apk add mtd-utils
    else
        echo "ERROR: cannot install mtd-utils automatically."
        echo "       Install it manually: mkfs.ubifs is required."
        exit 1
    fi
fi

# Find or install Python 3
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

# Download the unlock script
echo "--- Downloading iris_unlock.py..."
curl -sL "$REPO_URL/iris_unlock.py" -o "$WORK/iris_unlock.py"

# Run
echo "--- Starting unlock..."
echo ""
"$WORK/venv/bin/python" "$WORK/iris_unlock.py" "$@"

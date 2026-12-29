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

# Read from terminal even when piped
ask_yn() {
    local prompt="$1"
    if [ -t 0 ]; then
        read -rp "$prompt [y/N] " yn
    elif [ -e /dev/tty ]; then
        printf "%s [y/N] " "$prompt" >/dev/tty
        read -r yn </dev/tty
    else
        yn="n"
    fi
    case "$yn" in [yY]*) return 0 ;; *) return 1 ;; esac
}

echo "=== iris-unlock ==="
echo "    work dir: $WORK"

# Check root
if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: must run as root (sudo)."
    exit 1
fi

# Check Linux
if [ "$(uname -s)" != "Linux" ]; then
    echo "ERROR: Linux required."
    echo "       The Amlogic USB burn-mode protocol does not work reliably on macOS."
    exit 1
fi

# Ensure mtd-utils is available
if ! command -v mkfs.ubifs >/dev/null 2>&1; then
    PKG_CMD=""
    if command -v apt-get >/dev/null 2>&1; then PKG_CMD="apt-get install -y mtd-utils"
    elif command -v pacman >/dev/null 2>&1; then PKG_CMD="pacman -S --noconfirm mtd-utils"
    elif command -v dnf >/dev/null 2>&1; then PKG_CMD="dnf install -y mtd-utils"
    elif command -v apk >/dev/null 2>&1; then PKG_CMD="apk add mtd-utils"
    fi

    if [ -n "$PKG_CMD" ]; then
        if ask_yn "Install mtd-utils? (required for building the UBIFS image)"; then
            $PKG_CMD
        else
            echo "ERROR: mtd-utils is required."
            exit 1
        fi
    else
        echo "ERROR: mkfs.ubifs not found. Install mtd-utils for your distro."
        exit 1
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

# Set up venv with pyamlboot (from git — PyPI release lacks bulkCmd)
echo "--- Setting up Python environment..."
"$PYTHON" -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install --quiet "git+https://github.com/superna9999/pyamlboot.git"

# Download the unlock script
echo "--- Downloading iris-unlock..."
curl -sL "$REPO_URL/iris_unlock.py" -o "$WORK/iris_unlock.py"

# Run
echo "--- Starting unlock..."
echo ""
"$WORK/venv/bin/python" "$WORK/iris_unlock.py" "$@"

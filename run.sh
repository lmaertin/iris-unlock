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

# --- Collect missing dependencies ---
NEED_LIBUSB=0
NEED_MTDUTILS=0

if [ "$OS" = "Darwin" ]; then
    BREW_USER="${SUDO_USER:-$(logname)}"
    if ! sudo -u "$BREW_USER" brew list libusb >/dev/null 2>&1; then
        NEED_LIBUSB=1
    else
        echo "    libusb: installed"
    fi
elif [ "$OS" = "Linux" ]; then
    if ! command -v mkfs.ubifs >/dev/null 2>&1; then
        NEED_MTDUTILS=1
        echo "    mkfs.ubifs: not found (will use pre-built image)"
    fi
fi

# --- Ask before installing anything ---
if [ "$NEED_LIBUSB" -eq 1 ]; then
    if command -v brew >/dev/null 2>&1 || sudo -u "$BREW_USER" command -v brew >/dev/null 2>&1; then
        if ask_yn "Install libusb via Homebrew? (required for USB access)"; then
            sudo -u "$BREW_USER" brew install libusb || echo "    WARNING: brew install failed — pyamlboot may not find libusb."
        else
            echo "    Skipping — pyamlboot may fail without libusb."
        fi
    else
        echo "    WARNING: Homebrew not found — install libusb manually if pyamlboot fails."
    fi
fi

if [ "$NEED_MTDUTILS" -eq 1 ]; then
    PKG_CMD=""
    if command -v apt-get >/dev/null 2>&1; then PKG_CMD="apt-get install -y mtd-utils"
    elif command -v pacman >/dev/null 2>&1; then PKG_CMD="pacman -S --noconfirm mtd-utils"
    elif command -v dnf >/dev/null 2>&1; then PKG_CMD="dnf install -y mtd-utils"
    elif command -v apk >/dev/null 2>&1; then PKG_CMD="apk add mtd-utils"
    fi

    if [ -n "$PKG_CMD" ]; then
        if ask_yn "Install mtd-utils? (optional — builds UBIFS from source instead of using pre-built image)"; then
            $PKG_CMD
        fi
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

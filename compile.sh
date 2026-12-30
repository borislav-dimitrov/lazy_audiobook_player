#!/usr/bin/env bash
set -euo pipefail

APP_NAME="M4BPlayer"
ENTRY_POINT="player.py"
MODE="--onedir"   # Change to "--onefile" if you prefer a single executable binary

# 1. Verify we are in the project directory
if [[ ! -f "$ENTRY_POINT" ]]; then
    echo "Error: $ENTRY_POINT not found in $(pwd)"
    exit 1
fi

# 2. Ensure PyInstaller is installed in the active Python environment
if ! python3 -m PyInstaller --version >/dev/null 2>&1; then
    echo "PyInstaller not found. Installing..."
    python3 -m pip install pyinstaller
fi

# 3. Clean previous builds
echo "Cleaning old build artifacts..."
rm -rf build dist "${APP_NAME}.spec"

# 4. Compile standalone app
echo "Building ${APP_NAME} (${MODE})..."
python3 -m PyInstaller \
    --noconfirm \
    --windowed \
    "$MODE" \
    --name "$APP_NAME" \
    --collect-all av \
    "$ENTRY_POINT"

echo ""
echo "Build complete! Output located in: dist/${APP_NAME}"

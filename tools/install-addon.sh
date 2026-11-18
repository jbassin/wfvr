#!/usr/bin/env bash
# Copy the ClaudeSnapshot addon into the WoW Forever AddOns folder.
# (Windows WoW can't follow WSL symlinks, so we copy.) Re-run after editing the addon.
set -euo pipefail
WOW_DIR="${WOW_DIR:-/mnt/c/blizzard_games/World of Warcraft/_forever_}"
SRC="$(cd "$(dirname "$0")/.." && pwd)/addon/ClaudeSnapshot"
DEST="$WOW_DIR/Interface/AddOns/ClaudeSnapshot"
mkdir -p "$DEST"
cp -v "$SRC"/* "$DEST"/
echo "Installed. In game: /reload (or /snap to capture + reload)."

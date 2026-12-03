#!/usr/bin/env bash
# Copy our local addons (addon/*) into the WoW Forever AddOns folder.
# (Windows WoW can't follow WSL symlinks, so we copy.) Re-run after editing an addon.
set -euo pipefail
if [ "$(uname)" = Darwin ]; then default="/Applications/World of Warcraft/_forever_"
else default="/mnt/c/blizzard_games/World of Warcraft/_forever_"; fi
WOW_DIR="${WOW_DIR:-$default}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)/addon"
for SRC in "$ROOT"/*; do
  [ -d "$SRC" ] || continue
  NAME="$(basename "$SRC")"
  DEST="$WOW_DIR/Interface/AddOns/$NAME"
  mkdir -p "$DEST"
  cp -v "$SRC"/* "$DEST"/
done
echo "Installed. In game: /reload (or /snap to capture + reload)."

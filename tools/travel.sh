#!/usr/bin/env bash
# Carry WoW Forever's addons and settings to another computer (the MacBook) and back.
#
#   tools/travel.sh pack [OUTDIR]        PC -> zip: Interface/AddOns + WTF, minus WTF/Config.wtf
#                                        (Config.wtf is this PC's graphics/hardware: D3D12, HDR,
#                                        ultra preset). Default OUTDIR: the Windows Desktop.
#   tools/travel.sh unpack ZIP [--all]   zip of the other machine's WTF -> this PC, after backing
#                                        up the PC's WTF to data/backups/. Skips Config.wtf and,
#                                        unless --all, UI layout files (EllesmereUI*, edit-mode,
#                                        layout-local) so laptop-screen tweaks don't come home.
#
# On the Mac (default install path; adjust if Battle.net put it elsewhere):
#   unpack:  unzip -o ~/Downloads/wowf-travel-*.zip -d "/Applications/World of Warcraft/_forever_"
#   pack:    cd "/Applications/World of Warcraft/_forever_" && zip -rq ~/Desktop/wowf-home.zip WTF -x '*.DS_Store'
#
# WoW writes SavedVariables only on /reload, logout or exit, so quit the game on both ends first.
# WOWF_DIR overrides the game folder (used for testing).
set -euo pipefail

GAME="${WOWF_DIR:-/mnt/c/blizzard_games/World of Warcraft/_forever_}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date +%Y%m%d-%H%M)"

die() { echo "travel.sh: $*" >&2; exit 1; }

wow_running() {
    command -v tasklist.exe >/dev/null || return 1
    tasklist.exe /FI "IMAGENAME eq Wow.exe" 2>/dev/null | tr -d '\r' | grep -qi '^Wow\.exe'
}

[ -d "$GAME/WTF/Account" ] || die "no WTF/Account under $GAME"
if [ -z "${WOWF_DIR:-}" ] && wow_running; then
    die "WoW is running. Quit it first (it rewrites SavedVariables on exit)."
fi

case "${1:-}" in
pack)
    outdir="${2:-/mnt/c/Users/jbassin/Desktop}"
    [ -d "$outdir" ] || die "no such folder: $outdir"
    out="$outdir/wowf-travel-$STAMP.zip"
    echo "Zipping AddOns + WTF (minus Config.wtf) to $out ..."
    (cd "$GAME" && zip -rq "$out" Interface/AddOns WTF -x 'WTF/Config.wtf')
    echo "Done: $(du -h "$out" | cut -f1)  $out"
    echo
    echo "On the Mac, with WoW closed:"
    echo "  unzip -o ~/Downloads/$(basename "$out") -d \"/Applications/World of Warcraft/_forever_\""
    ;;
unpack)
    zipf="${2:-}"
    [ -f "$zipf" ] || die "usage: travel.sh unpack ZIP [--all]"
    # grep without -q reads all input, so unzip doesn't die of SIGPIPE under pipefail
    unzip -Z1 "$zipf" | grep '^WTF/Account/' >/dev/null || die "$zipf has no WTF/Account/ at its top level"

    excludes=('WTF/Config.wtf' '*.DS_Store' '__MACOSX/*')
    if [ "${3:-}" != "--all" ]; then
        excludes+=('*EllesmereUI*' '*/edit-mode-cache-*' '*/layout-local.txt')
    fi

    mkdir -p "$REPO/data/backups"
    backup="$REPO/data/backups/WTF-before-unpack-$STAMP.zip"
    echo "Backing up this PC's WTF to $backup ..."
    (cd "$GAME" && zip -rq "$backup" WTF)

    echo "Extracting WTF from $zipf (skipping: ${excludes[*]}) ..."
    unzip -oq "$zipf" 'WTF/*' -x "${excludes[@]}" -d "$GAME" \
        2> >(grep -v 'excluded filename not matched' >&2)
    echo "Done. To undo: unzip -o \"$backup\" -d \"$GAME\""
    ;;
*)
    sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac

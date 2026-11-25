# Playing on the MacBook while travelling

`tools/travel.sh` moves addons + settings PC -> Mac (`pack`) and the Mac's WTF back (`unpack`).
Usage and the Mac-side commands are in the script's header.

- `pack` takes everything except `WTF/Config.wtf` (PC graphics: D3D12, HDR, ultra). That includes
  EllesmereUI and its settings, as a starting point on the Mac. ~411 MB zip, ~4.5 min (2026-11-25).
- `unpack` backs up the PC's WTF to `data/backups/`, then brings home the Mac's SavedVariables
  (AutoBiographer, ClaudeSnapshot, Auctionator, Questie...) but **not** EllesmereUI / edit-mode /
  layout-local, so laptop-screen layout tweaks don't overwrite the PC layout (`--all` overrides).
- Until `unpack` runs, `char.py` / `bio.py` here don't see anything played on the Mac.
- Don't play on the PC between `pack` and `unpack`: that session's addon data gets overwritten.
- Keybinds and macros are probably also synced via Blizzard's servers (the files are
  `*-cache.*`, unverified for Forever), so a rebind made on the Mac likely follows you home anyway.
- MacBook gotchas with the current binds: no numpad (Toggle Run/Walk, Exit Vehicle, Minimap Zoom
  Out are numpad-only), no Insert/PrintScreen (Pitch Up, Screenshot), mouse wheel and middle click
  are bound to Action Bar 3 buttons 10-12 (trackpad scrolling fires them), and the F-key row
  defaults to media keys in macOS.

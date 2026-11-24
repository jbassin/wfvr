# Boats & zeppelins

Computed by `tools/boats.py` from Forever client data (wago.tools DB2, build 1.60.1.70959, 2026-11-17).
Dock waits are exact (60s each). Sailing times are **estimates**: they assume Classic's ship speed
(30 yd/s), because the real speed is stored server-side. They also assume one ship per route.
If a timed cycle in game disagrees, write it down here.

## From Auberdine (worst-case wait = one full cycle)
| Route | Full cycle | Legs |
|---|---|---|
| Auberdine ↔ Stormwind Harbor (new) | ~4.6 min | 1.4 min to SW, 1.2 min back |
| Auberdine ↔ Rut'theran | ~5.5 min | ~1.7–1.8 min each way |
| Auberdine → Menethil → Southshore → Auberdine (one-way loop) | ~8.4 min | Auberdine→Menethil 1.5, Menethil→Southshore 2.4, Southshore→Auberdine 1.6 |

On the loop, Menethil → Auberdine passes through Southshore first (~6 min including the stop).
Path 295 (the old Menethil ↔ Auberdine shuttle) is still in the data, but per Method.gg the loop replaced it.

## Others
Menethil ↔ Theramore ~5.8 · Booty Bay ↔ Ratchet ~6.2 · Gadgetzan area ↔ Powderfuse Port (Riverglades) ~4.7 min.

## On foot: Menethil -> Ironforge, measured 2026-11-22 (level 24, no mount, Aspect of the Cheetah)
**18m20s by Jubal's count** (arrived ~15:15; the clock presumably started leaving Menethil ~14:56:40). That includes a detour north to Rethiel the Greenwarden (56.4, 40.4) for a turn-in, and a stop at Thelsamar for the flight path. My estimate beforehand was ~11.8 min, about 35% low.

Legs (AutoBiographer discovery timestamps, Forever map scale from geo.py):
| Leg | Actual | Estimated | Note |
|---|---|---|---|
| Menethil -> Rethiel (turn-in) -> Loch Modan border | 8m08s | 4m40s (no detour) | Dun Algaz pass is slow: 403 yd straight took 112s |
| Loch Modan border -> Thelsamar | 1m50s | 1m47s | straight road, estimate was right |
| Thelsamar -> tunnel exit (Dun Morogh) | 3m03s | 1m20s | flight-path stop; Valley of Kings -> South Gate Pass took 97s for 118 yd straight |
| Dun Morogh -> Gates of Ironforge | 4m37s | 3m31s | road winds ~1.5x the straight line |
| Gates -> Commons (AH) | ~0m45s | ~0m30s | |

Takeaways for future estimates:
- **Cheetah run speed is confirmed at ~9.3 yd/s** (7 yd/s + 33%) on straight stretches (Algaz Station leg 9.4, the tunnel 9.3).
- Straight-line waypoint sums are about right on open, straight roads (Loch Modan) but **multiply by ~1.5 through mountain passes and switchbacks** (Dun Algaz, Valley of Kings, the Dun Morogh road), and add ~30s per stop (flight master, turn-in).
- A direct Menethil -> Ironforge run with no stops should take about 15-16 min.

## Shortest Path Forever: navmesh walking data (checked 2026-11-24)
github.com/cjber/shortest-path-forever (GPL-3.0, CurseForge addon, updated daily). It bakes walking maps from Forever's own client terrain (TrinityCore extractor + Recast/Detour with the player's slope/step/fall limits, 8-yd HPA* grids), data build 1.60.1.71037. This supersedes the "no road graph" finding below.
- **`Data/Walks.lua`** (plain Lua table, no code needed): running yards between every pair of fixed places on a continent (flight masters `taxiN`, docks `dockN`, portal ends, class-teleport landings), 3,516 pairs. Key `"a b"` is sorted by key string; values `{a->b dry, a->b water-walking[, b->a dry, b->a water-walking]}`. Costs are **directional** because of one-way ledge drops (up to 14.57 yd, no fall damage): Ironforge FM -> Menethil FM 3,758 yd, but Menethil -> Ironforge 7,254 yd. Baked walks don't avoid hostile towns or prefer roads. **This table is stale against the shipped walking maps** (v1.45.7): the live search gives Ironforge FM -> Menethil FM 2,055 yd, not 3,758 (the forward direction agrees, 7,202 vs 7,254). Use `tools/walk.py`.
- `Data/Taxi.lua`: flight nodes (world coords) and directed flight durations in seconds (266/288 measured by InFlight, the rest estimated at 32 yd/s). `Data/Routes.lua`: boat/zeppelin docks and timetables. `Data/Portals.lua`, `Data/Teleports.lua`.
- **Check against our measured run:** Menethil dock -> Ironforge FM = 7,450 yd = **13.3 min at 9.3 yd/s** (Cheetah). Our 11-22 run was 18m20s including a turn-in detour and the Thelsamar stop, which works out to ~15-16 min direct. So SPF is ~15% under real time (it takes the exact shortest line). Our straight-line estimate was 35% under.
- **Point-to-point walking: `tools/walk.py`** (built 2026-11-24). `tools/walk.lua` loads the *installed* addon's `Nav/` maps plus `Routing/PathCeiling.lua`, `PathGrid.lua`, `Path.lua` (and `Data/RoadCells.lua`, `RoadEdges.lua`) under LuaJIT, with our own `C_EncodingUtil` shim (base64 in Lua, zlib via `ffi`; the repo's `tools/nav_encoding.lua` isn't in the CurseForge package). Entry points: `Path.FindManySync(map, from, targets[, waterWalking[, reverse]])` for costs, `Path.FindSync` for the line. `Routing/Band.lua` is skipped (needs the addon's startup; optional). About 1-2 s per call. Zones along the line come from the addon's `Data/ZoneCells.lua` (the client's C_Map answers per 64-yd square) and level ranges from `Data/Zones.lua` (mostly Classic's published ranges).
- Its in-game API (`ShortestPathForever.API.EstimateWalks/WalkPath`) gives the same costs, but results would only reach us through SavedVariables, so the offline run is better for us.

## Road data: what exists (checked 2026-11-22)
No source has roads as a graph (but see Shortest Path Forever above, which has a full navmesh).
- Forever's `Path`/`PathNode`/`PathEdge` DB2 tables exist but hold only 13 tiny local splines (99 nodes), none in the Eastern Kingdoms corridor. They aren't roads.
- Questie/warcraftdb/Wowhead: no roads. Questie's patrol points include no road-walking NPCs on the Wetlands -> Ironforge route.
- **Minimap tiles do show roads** (as pixels): `world/minimaps/azeroth/map{col}_{row}.blp`, 512x512 per 533.33 yd ADT tile; fileDataIDs come from wago `/api/files?search=minimaps/azeroth/map37_`, pixels from local `casc.py`, decoded by `icons.decode_blp` (Pillow handles the DXT ones). Tile col = 32 - worldY/533.33, row = 32 - worldX/533.33 (world coords from `geo.world`).
- Roads are painted terrain textures (ADT `_tex0`), e.g. `tileset/wetlands/wetlandsroad01.blp`, but the names are inconsistent (Elwynn uses cobblestone/dirt variants; Westfall, Loch Modan and Dun Morogh show no "road" texture by name), so auto-extracting a road graph would need per-zone hand-picking.

## Ratchet flight master (client TaxiPath data, build 71037)
For Alliance, Ratchet (Bragok, 63.1, 37.2) links only to **Theramore** and **Talrendis Point** (Azshara). Crossroads is Horde-only. Until you know one of those two, Ratchet has no routes. Theramore links to Auberdine, Ratchet, Talrendis Point, Nijel's Point, Thalanaar and Gadgetzan, so it's the one that joins Ratchet to the Night Elf network. The safe way to get it is the Menethil -> Theramore boat (~5.8 min cycle). Dustwallow by land is ~99% red at level 24. Jubal learned Ratchet on 2026-11-23.

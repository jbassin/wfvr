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

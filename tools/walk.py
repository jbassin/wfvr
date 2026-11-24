#!/usr/bin/env python3
"""Walking distance and time between places, along Forever's real terrain.

Uses the Shortest Path Forever addon installed in the game folder: its walking maps are baked from Forever's own
client terrain (slopes, cliffs, one-way ledge drops, water), and tools/walk.lua runs its route search under LuaJIT.
Costs are directional: dropping off a ledge is a one-way shortcut, so "there" and "back" can differ a lot.

  tools/walk.py PLACE [PLACE ...] [--from PLACE]

Each PLACE is one argument (quote it):
  me                       my snapshot position (the default --from; needs a /snap, logout captures have none)
  "wetlands 10.6 60.7"     zone name + map coords
  "Gryth Thurden" | 1573   an NPC by name or id (Questie spawns; the spawn nearest the start is used)

Prints yards, time at run speed (7 yd/s) and with Aspect of the Cheetah (9.3 yd/s, measured), the straight-line
distance, and the zones each route crosses with yards in each. A zone whose lowest level is 5+ above mine is
flagged, as the addon itself does when planning (its ranges are mostly the original Classic ones). The search takes the
exact shortest line and ignores mobs: one real run (Menethil -> Ironforge, notes/travel.md) took ~15% longer.
"""
import math
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402
import db  # noqa: E402
import geo  # noqa: E402

ADDON = os.path.join(build_db.ADDONS, "ShortestPathForever")
LUA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "walk.lua")
RUN, CHEETAH = 7.0, 9.3  # yd/s; Cheetah measured on the 11-22 Menethil -> Ironforge run
CONTINENT = {0: "Eastern Kingdoms", 1: "Kalimdor"}


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- addon data

def _read(rel):
    with open(os.path.join(ADDON, rel), encoding="utf-8", errors="replace") as f:
        return f.read()


_CELLS = None


def zone_at(cmap, x, y):
    """uiMapID at a world point, from the addon's ZoneCells (the client's own C_Map answers in 64-yd squares)."""
    global _CELLS
    if _CELLS is None:
        _CELLS = {}
        for m in re.finditer(r'\[(\d+)\] = \{ i0 = (-?\d+), j0 = (-?\d+), columns = \{(.*?)\}', _read("Data/ZoneCells.lua"), re.S):
            _CELLS[int(m[1])] = [int(m[2]), int(m[3]), re.findall(r'"([^"]*)"', m[4]), {}]
    c = _CELLS.get(cmap)
    if not c:
        return None
    i0, j0, cols, cache = c
    k = math.floor(x / 64) - i0
    if not 0 <= k < len(cols):
        return None
    if k not in cache:
        nums = [int(v) for v in cols[k].split()]
        cache[k] = list(zip(nums[0::2], nums[1::2]))
    row = math.floor(y / 64) - j0
    for zone, count in cache[k]:
        if row < count:
            return zone or None
        row -= count
    return None


_LEVELS = None


def zone_levels():
    """uiMapID -> (low, high) from the addon's Data/Zones.lua."""
    global _LEVELS
    if _LEVELS is None:
        _LEVELS = {int(m[1]): (int(m[2]), int(m[3]))
                   for m in re.finditer(r'\[(\d+)\] = \{ low = (\d+), high = (\d+)', _read("Data/Zones.lua"))}
    return _LEVELS


def versions():
    toc = re.search(r"## Version: (\S+)", _read("ShortestPathForever.toc"))
    nav = re.search(r"Source: local wowf (\S+?),", _read("Nav/Nav0.lua")[:2000])
    return (toc[1] if toc else "?"), (nav[1] if nav else "?")


# ---------------------------------------------------------------- places

def zone_label(con, uimap):
    if not uimap:
        return "?"
    r = con.execute("SELECT z.name FROM uimap u JOIN zones z ON z.id=u.area_id WHERE u.uimap_id=?", (uimap,)).fetchone()
    return r["name"] if r else f"map {uimap}"


def resolve(con, text, p, near=None):
    """{label, w: (continent, world x, world y)} for a PLACE argument. near picks the closest NPC spawn."""
    t = text.strip()
    if t.lower() == "me":
        w = geo.world(p.get("x"), p.get("y"), ui_map=p.get("mapID"))
        if not w:
            die("The snapshot has no map position (logout captures don't record one). Type /snap in game, or pass --from.")
        return {"label": f"me ({p.get('zone')} {p['x']:.1f}, {p['y']:.1f})", "w": w}
    m = re.match(r"^(.*?\S)\s+(\d+(?:\.\d+)?)[\s,]+(\d+(?:\.\d+)?)$", t)
    if m:
        zid = db.zone_id(con, m[1])
        if zid is None:
            die(f"Unknown zone {m[1]!r}")
        x, y = float(m[2]), float(m[3])
        w = geo.world(x, y, area=zid)
        if not w:
            die(f"No map rectangle for {db.zone_name(con, zid)}")
        return {"label": f"{db.zone_name(con, zid)} {x:.1f}, {y:.1f}", "w": w}
    rows = db.by_name_or_id(con, "npcs", t)
    if not rows:
        die(f"No NPC or 'zone x y' matching {t!r} (towns aren't places; use an NPC there or zone x y)")
    n, spawns = None, []
    for r in rows:  # exact name first, then shortest; skip NPCs Questie has no coordinates for
        for s in con.execute("SELECT zone_id, x, y FROM npc_spawns WHERE npc_id=?", (r["id"],)):
            w = geo.world(s["x"], s["y"], area=s["zone_id"])
            if w:
                spawns.append((w, s))
        if spawns:
            n = r
            break
    if not n:
        die(f"No NPC matching {t!r} has spawn coordinates")
    if n["name"].lower() != t.lower() and not t.isdigit():
        others = [r["name"] for r in rows if r["id"] != n["id"]][:5]
        print(f"({t!r} matched {n['name']}" + (f"; also: {', '.join(others)}" if others else "") + ")")
    if near:
        spawns.sort(key=lambda ws: geo.distance(near, ws[0]) if geo.distance(near, ws[0]) is not None else 1e12)
    w, s = spawns[0]
    title = f" <{n['subname']}>" if n["subname"] else ""
    note = f" (nearest of {len(spawns)} spawns)" if len(spawns) > 1 and near else ""
    return {"label": f"{n['name']}{title} ({db.zone_name(con, s['zone_id'])} {s['x']:.1f}, {s['y']:.1f}){note}", "w": w}


# ---------------------------------------------------------------- search

def search(cmap, start, targets):
    """[(there, back, points)] per target, yards or None."""
    if not os.path.isdir(ADDON):
        die(f"Shortest Path Forever isn't installed at {ADDON}")
    args = ["luajit", LUA, ADDON, str(cmap), f"{start[1]:.2f}", f"{start[2]:.2f}"]
    for t in targets:
        args += [f"{t[1]:.2f}", f"{t[2]:.2f}"]
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=600)
    except FileNotFoundError:
        die("luajit isn't installed")
    if r.returncode == 3:
        return [(None, None, None, "no walking map for this continent")] * len(targets)
    if r.returncode:
        die(f"walk.lua failed:\n{r.stderr.strip()}")
    out = [[None, None, None, None] for _ in targets]
    for line in r.stdout.splitlines():
        f = line.split("\t")
        if f[0] == "points":
            out[int(f[1]) - 1][2] = [tuple(map(float, xy.split(","))) for xy in f[2].split()]
        else:
            i = int(f[0]) - 1
            out[i][0] = None if f[1] == "false" else float(f[1])
            out[i][1] = None if f[2] == "false" else float(f[2])
    return [tuple(o) for o in out]


def via(cmap, points, keep=lambda z: False):
    """[(uiMapID, yards)] in route order, merging consecutive segments in the same zone. A short dip into another
    zone along a border (A -> B -> A, B under 300 yd) folds into A unless keep(B)."""
    legs = []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        d = math.hypot(bx - ax, by - ay)
        if not d:
            continue
        z = zone_at(cmap, (ax + bx) / 2, (ay + by) / 2)
        if legs and legs[-1][0] == z:
            legs[-1][1] += d
        else:
            legs.append([z, d])
    # Fold slivers (<40 yd, usually a border wobble) into the previous zone.
    merged = []
    for z, d in legs:
        if merged and (d < 40 or merged[-1][0] == z):
            merged[-1][1] += d
        else:
            merged.append([z, d])
    out = []
    for z, d in merged:
        if len(out) >= 2 and out[-2][0] == z and out[-1][1] < 300 and not keep(out[-1][0]):
            dip = out.pop()
            out[-1][1] += dip[1] + d
        elif out and out[-1][0] == z:
            out[-1][1] += d
        else:
            out.append([z, d])
    return out


def fmt_time(yards, cheetah):
    t = f"{yards / RUN / 60:.1f} min running"
    if cheetah:
        t += f", {yards / CHEETAH / 60:.1f} min with Cheetah"
    return t


def main(argv):
    frm, places = "me", []
    i = 0
    while i < len(argv):
        if argv[i] == "--from" and i + 1 < len(argv):
            frm = argv[i + 1]
            i += 2
        elif argv[i] in ("-h", "--help"):
            print(__doc__)
            return
        else:
            places.append(argv[i])
            i += 1
    if not places:
        print(__doc__)
        return
    con = db.connect()
    p = db.player()
    level = p.get("level")
    cheetah = any(s.startswith("Aspect of the Cheetah") for s in p.get("spellbook") or ())
    start = resolve(con, frm, p)
    targets = [resolve(con, t, p, near=start["w"]) for t in places]
    sw = start["w"]
    print(f"From {start['label']}")
    same = [t for t in targets if t["w"][0] == sw[0]]
    results = dict(zip(map(id, same), search(sw[0], sw, [t["w"] for t in same]))) if same else {}
    levels = zone_levels()
    for t in targets:
        print(f"\nTo {t['label']}")
        if t["w"][0] != sw[0]:
            print(f"- On another continent ({CONTINENT.get(t['w'][0], t['w'][0])}): no walk. See tools/boats.py.")
            continue
        there, back, points, err = results[id(t)]
        straight = geo.distance(sw, t["w"])
        if err:
            print(f"- {err}")
            continue
        if there is None and back is None:
            print("- No walking route: a point is off the walking map (inside a building, underwater) or unreachable.")
            continue
        if there is not None:
            print(f"- There: {there:,.0f} yd = {fmt_time(there, cheetah)} (straight line {straight:,.0f} yd, x{there / max(straight, 1):.1f})")
        else:
            print("- There: no walking route")
        if back is not None:
            print(f"- Back:  {back:,.0f} yd = {fmt_time(back, cheetah)}")
        else:
            print("- Back:  no walking route")
        if points:
            def high(z):
                return bool(level and levels.get(z) and levels[z][0] >= level + 5)
            parts = []
            for z, d in via(sw[0], points, keep=high):
                lo_hi = levels.get(z)
                tag = f" [{lo_hi[0]}-{lo_hi[1]}{', above your level' if high(z) else ''}]" if lo_hi else ""
                parts.append(f"{zone_label(con, z)}{tag} {geo.yards(d)}")
            print("- Via (there): " + " -> ".join(parts))
    addon_v, nav_v = versions()
    print(f"\nShortest Path Forever {addon_v}, walking maps baked from client {nav_v}. "
          "Exact shortest line, ignores mobs; real runs take ~15% longer (one measurement).")


if __name__ == "__main__":
    main(sys.argv[1:])

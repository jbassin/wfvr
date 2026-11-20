#!/usr/bin/env python3
"""Hunter pet research for WoW Forever.

Usage:
  tools/beasts.py abilities <family>                 # family's pet abilities + level each rank needs
  tools/beasts.py find <family|any> [min [max]] [--zone Z ...] [--all-zones]
                                                     # beasts of that family in a level range (default:
                                                     # within 3 levels below me .. my level) near my faction
  tools/beasts.py families                           # known family names/ids

How it works (nothing lists which abilities an individual NPC casts. Wowhead, warcraftdb and Questie all lack it):
  - Family -> abilities: forever.warcraftdb.com's pet-family "abilities" tab (unofficial JSON API).
  - Rank -> required level: Wowhead tooltip API (nether.wowhead.com/forever/tooltip/spell/<id>).
    A beast generally needs to be at least that level to know that rank, and you can only tame
    beasts at or below your own level.
  - Which NPCs are that family: candidates from the local QuestieDB (hostile, level range, zones),
    then each one's family read from Wowhead's NPC tooltip (cached in data/tooltips/).
"""
import concurrent.futures as cf
import json
import os
import sqlite3
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tooltip  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "tooltips")
WDB = "https://forever.warcraftdb.com/api/data/node/{}"

# Classic-era pet family IDs (CreatureFamily). Forever may add new ones; pass a number if missing.
FAMILIES = {"wolf": 1, "cat": 2, "spider": 3, "bear": 4, "boar": 5, "crocolisk": 6, "carrion bird": 7,
            "crab": 8, "gorilla": 9, "raptor": 11, "tallstrider": 12, "scorpid": 20, "turtle": 21,
            "bat": 24, "hyena": 25, "owl": 26, "bird of prey": 26, "wind serpent": 27}
IGNORE = ("Tamed Pet Passive", "Hunter Pet Scaling")

# zones an Alliance / Horde character can reasonably hunt in at low-mid levels
NEARBY = {
    "A": ["Teldrassil", "Darkshore", "Ashenvale", "Elwynn Forest", "Westfall", "Redridge Mountains", "Duskwood",
          "Dun Morogh", "Loch Modan", "Wetlands", "Stonetalon Mountains", "Zephras Isle", "Riverglades",
          "Silverpine Forest", "The Barrens", "Hillsbrad Foothills"],
    "H": ["Durotar", "Mulgore", "Tirisfal Glades", "Silverpine Forest", "The Barrens", "Stonetalon Mountains",
          "Ashenvale", "Hillsbrad Foothills", "Zephras Isle", "Riverglades", "Thousand Needles"],
}


def wdb(path):
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, "wdb-" + path.replace("/", "_").replace("?", "_").replace("=", "_") + ".json")
    if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 7 * 86400:
        with open(cache) as f:
            return json.load(f)
    req = urllib.request.Request(WDB.format(path), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    with open(cache, "w") as f:
        json.dump(data, f)
    return data


def family_id(name):
    if str(name).isdigit():
        return int(name)
    fid = FAMILIES.get(name.lower())
    if fid is None:
        sys.exit(f"Unknown family {name!r}; pass its numeric id (see `families`) ")
    return fid


def abilities(family):
    fid = family_id(family)
    rows = wdb(f"pet-family/{fid}/tab/abilities?page=1").get("rows", [])
    fam = wdb(f"pet-family/{fid}").get("data", {})
    by_name = {}
    for r in rows:
        if any(r["name"].startswith(x) for x in IGNORE):
            continue
        by_name.setdefault(r["name"], []).append(int(r["ID"]))
    out = {}
    for name, ids in by_name.items():
        ranks = []
        for sid in ids:
            sp = tooltip.spell(sid)
            desc = sp["text"].split("\n")[-1]
            ranks.append({"id": sid, "rank": sp["rank"], "req_level": sp["req_level"], "desc": desc})
        ranks.sort(key=lambda r: (r["req_level"] or 0))
        for i, r in enumerate(ranks, 1):  # some tooltips (e.g. Bite) omit the rank number
            r["rank"] = r["rank"] or i
        out[name] = ranks
    return fam, out


def cmd_abilities(family):
    fam, abil = abilities(family)
    print(f"## {fam.get('name', family)} pet abilities (type {fam.get('type')}, diet {fam.get('diet')})")
    for name, ranks in abil.items():
        print(f"- **{name}**")
        for r in ranks:
            print(f"  - Rank {r['rank']}: level {r['req_level']}: {r['desc']}  [spell {r['id']}]")
    print("\n(A beast generally needs to be at least a rank's level to know it; you can tame beasts up to your level.)")


def player():
    try:
        import db
        return db.player()
    except Exception:
        return {}


def cmd_find(args):
    fam = args[0]
    if fam.lower() == "any":
        want = None
    elif fam.isdigit():  # family id -> the name Wowhead's tooltip prints
        want = next((k for k, v in FAMILIES.items() if v == int(fam)), None)
        if want is None:
            sys.exit(f"Unknown family id {fam}; use `any` and read the family column")
    else:
        want = fam.lower()
    nums = [int(a) for a in args[1:] if a.isdigit()]
    zones = [args[i + 1] for i, a in enumerate(args) if a == "--zone" and i + 1 < len(args)]
    p = player()
    lvl = p.get("level") or 60
    lo, hi = (nums + [None, None])[:2]
    lo = lo if lo is not None else max(1, lvl - 3)
    hi = hi if hi is not None else (lo if nums else lvl)
    import db
    con = db.connect()
    if "--all-zones" in args:
        zids = None
    else:
        names = zones or NEARBY.get(p.get("faction") or "A")
        zids = [r["id"] for z in names for r in con.execute("SELECT id FROM zones WHERE name LIKE ?", (z,))]
    sql = """SELECT DISTINCT n.id, n.name, n.min_level, n.max_level FROM npcs n JOIN npc_spawns s ON s.npc_id=n.id
             WHERE n.faction IS NULL AND n.max_level >= ? AND n.min_level <= ?"""
    params = [lo, hi]
    if zids is not None:
        sql += f" AND s.zone_id IN ({','.join('?' * len(zids))})"
        params += zids
    rows = con.execute(sql, params).fetchall()
    if len(rows) > 600:
        print(f"({len(rows)} candidates; first run fetches each NPC's tooltip once, then it's cached)", file=sys.stderr)

    def check(r):
        try:
            return r, tooltip.npc(r["id"])
        except Exception:
            return r, None

    hits = []
    with cf.ThreadPoolExecutor(4) as ex:
        for r, t in ex.map(check, rows):
            # non-beasts repeat their type ("Demon", "Elemental") where a beast's family goes
            if t and t.get("type") == "Beast" and t.get("family") and (want is None or t["family"].lower() == want):
                hits.append((r, t))
    print(f"## {fam.title()} beasts, level {lo}-{hi}" + ("" if zids is None else f", in {len(zids)} zones") + f" ({len(hits)} found)")
    for r, t in sorted(hits, key=lambda h: (h[0]["max_level"], h[0]["name"])):
        where = db.spawn_str(con, "npc_spawns", "npc_id", r["id"], 2)
        tag = f" ({t['classification']})" if t.get("classification") and t["classification"] != "Normal" else ""
        fam_s = f" {t['family']}," if want is None else ""
        print(f"- {r['name']} [npc {r['id']}]{fam_s} lvl {r['min_level']}-{r['max_level']}{tag}: {where}")
    if hits:
        print("\nRun `tools/beasts.py abilities <family>` to see which ranks those levels can know.")


def main(argv):
    if not argv:
        sys.exit(__doc__)
    cmd, rest = argv[0], argv[1:]
    if cmd == "abilities" and rest:
        cmd_abilities(" ".join(rest))
    elif cmd == "find" and rest:
        cmd_find(rest)
    elif cmd == "families":
        for k, v in sorted(FAMILIES.items(), key=lambda kv: kv[1]):
            print(f"{v}: {k}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

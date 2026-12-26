#!/usr/bin/env python3
"""Query the local WoW Forever database (QuestieDB + Auctionator), rebuilt automatically.

Usage:
  tools/db.py npc <name|id>                  NPC info, spawn coords, quests it gives/ends
  tools/db.py find <service> [zone]          services: trainer[:<class/prof>] vendor[:<text>] repair
                                             innkeeper flight stable banker auctioneer
                                             or any text matched against NPC titles ("Fishing Supplies")
  tools/db.py near [zone x y]                services near me (default: my snapshot location)
  tools/db.py mobs [zone [x y]] [--radius R] [--level N]
                                             hostile mobs + levels, con colour for my level, spawn mix;
                                             nearest first with x y (radius 15), else whole zone by level
  tools/db.py quest <name|id>                quest details, givers w/ coords, chain, rewards, done?
  tools/db.py quests-in <zone> [min [max]]   quests starting in a zone that I can take (faction/class/
                                             level filtered; done ones marked). --all to show done too
  tools/db.py item <name|id>                 item sources (drops/vendors/quests) + AH price
  tools/db.py ah <name|id>                   auction price + history + Umbral Market / TSM sales reality check
  tools/db.py listings [--all]               your active AH listings (Syndicator + Auctionator prices) checked
                                             against Umbral Market PvE prices & TSM regional sales
  tools/db.py sales [days] [--all]           what I actually sold, what expired, what I bought (TSM ledger)
  tools/db.py train [class] [levels-ahead]   class spells to learn now/soon, costs, prereqs (WhatsTraining)
  tools/db.py weapons                        weapon skills for my class + which weapon master teaches each
  tools/db.py recipes <profession> [min [max]]  recipes near my skill: source, cost, vendors, quests
  tools/db.py trainer <name|id>              full training list recorded when I opened that trainer
  tools/db.py vendor <name|id>               full inventory recorded when I opened that vendor
  tools/db.py sells <item|id> [--all]        who sells an item, nearest first: your recorded shops (exact price),
                                             warcraftdb (Forever vendors + listed price), Questie, WhatsTraining
  tools/db.py sql "<SELECT ...>"             raw query (tables: npcs npc_spawns objects object_spawns
                                             quests quest_xp quest_givers items item_sources ah_prices zones)
Options: --faction A|H (default: from character data), --all
Character: the last one captured; set WOW_CHAR=Name to use another (also char.py, bio.py, upgrades.py, craftplan.py).
"""
import fcntl
import json
import math
import os
import sqlite3
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402
import geo  # noqa: E402
import ledger  # noqa: E402
import umbral  # noqa: E402
import wcdb  # noqa: E402

FLAGS = {"vendor": 4, "flight": 8, "trainer": 16, "innkeeper": 128, "banker": 256, "auctioneer": 4096,
         "stable": 8192, "repair": 16384}
FLAG_NAMES = {4: "vendor", 8: "flight master", 16: "trainer", 128: "innkeeper", 256: "banker",
              4096: "auctioneer", 8192: "stable master", 16384: "repair", 2: "quests"}
RACE_BITS = {"Human": 1, "Orc": 2, "Dwarf": 4, "NightElf": 8, "Night Elf": 8, "Scourge": 16, "Undead": 16,
             "Tauren": 32, "Gnome": 64, "Troll": 128}
CLASS_BITS = {"WARRIOR": 1, "PALADIN": 2, "HUNTER": 4, "ROGUE": 8, "PRIEST": 16, "SHAMAN": 64, "MAGE": 128,
              "WARLOCK": 256, "DRUID": 1024}
SCAN_DAY_0 = date(2020, 1, 1)


def money(c):
    if c is None:
        return "?"
    c = int(c)
    g, s, cc = c // 10000, c // 100 % 100, c % 100
    return " ".join(p for p in (f"{g}g" if g else "", f"{s}s" if s else "", f"{cc}c" if cc or not (g or s) else "") if p)


def connect():
    """The database, rebuilt first if its sources changed. The lock makes tools started at the same time take
    turns: the first rebuilds, the others find it current."""
    os.makedirs(os.path.dirname(build_db.DB_PATH), exist_ok=True)
    with open(build_db.DB_PATH + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _connect()


def _connect():
    db = build_db.DB_PATH
    if (not os.path.exists(db) or not build_db.schema_current(db)
            or any(os.path.getmtime(s) > os.path.getmtime(db) for s in build_db.sources())):
        build_db.build(quiet=True)
    elif any(os.path.getmtime(s) > os.path.getmtime(db) for s in build_db.snapshot_sources()):
        build_db.refresh_snapshot()
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    return con


# ---------------------------------------------------------------- player context

def player():
    """Best-effort player info from ClaudeSnapshot, falling back to AutoBiographer."""
    p = {}
    try:
        import char
        data, _ = char.load()
        key = char.pick(data)
        s = data.get(key) or {}
        b, loc = s.get("basics", {}), s.get("location", {})
        p = {"class": b.get("class"), "race": b.get("race"), "level": b.get("level"), "money": b.get("money"),
             "faction": (b.get("faction") or "")[:1] or None, "zone": loc.get("zone"), "mapID": loc.get("mapID"),
             "x": loc.get("x"), "y": loc.get("y"), "completed": set(s["completedQuests"]) if isinstance(s.get("completedQuests"), list) else set()}
        spells = s.get("spells") if isinstance(s.get("spells"), dict) else {}
        p["spellbook"] = {x for tab in spells.values() if isinstance(tab, list) for x in tab}
        # exact spell IDs: rank-safe where names lack a rank (most spell names resolved by another class do)
        p["spell_ids"] = {d["id"] for d in s.get("spellDetails") or [] if isinstance(d, dict) and d.get("id")}
        p["skills"] = {k["name"]: k.get("rank") for k in (s.get("skills") or []) if isinstance(k, dict) and k.get("name")}
        p["char"] = key
        p["broken"] = not b.get("hp")  # max HP 0: captured after the character was torn down
        p["questDetails"] = {q["id"]: q for q in s.get("questDetails") or [] if isinstance(q, dict) and q.get("id")}
    except SystemExit:
        pass
    except Exception:
        pass
    try:
        import bio
        d, _ = bio.load(p.get("char"))
        done = {e.get("QuestId") for e in d.get("AUTOBIOGRAPHER_EVENTS_CHAR") or [] if e.get("Type") == 12}
        p["completed"] = (p.get("completed") or set()) | done
        if p.get("broken"):  # torn-down capture: its level is stale; AutoBiographer's last ding isn't
            dings = [e.get("LevelNum") for e in d.get("AUTOBIOGRAPHER_EVENTS_CHAR") or [] if e.get("Type") == 2 and e.get("LevelNum")]
            if dings and max(dings) > (p.get("level") or 0):
                p["level"] = max(dings)
        if not p.get("class"):
            acct = os.path.join(build_db.WOW, "WTF", "Account")
            for a in os.listdir(acct):
                f = os.path.join(acct, a, "SavedVariables", "AutoBiographer.lua")
                if os.path.exists(f):
                    from char import Parser
                    ent = Parser(open(f, encoding="utf-8", errors="replace").read()).assignments()
                    chars = ent.get("AUTOBIOGRAPHER_CHARACTERS", {}).get("Entries", {})
                    c = max(chars.values(), key=lambda c: c.get("LastSeen", 0)) if chars else {}
                    p.update({"class": c.get("Class"), "race": c.get("Race"), "level": c.get("Level"),
                              "faction": (c.get("FactionName") or "")[:1], "zone": c.get("Zone")})
    except SystemExit:
        pass
    except Exception:
        pass
    return p


# ---------------------------------------------------------------- lookups

def zone_id(con, text):
    if text is None:
        return None
    if str(text).isdigit():
        return int(text)
    rows = con.execute("""SELECT z.id, z.name, (SELECT count(*) FROM npc_spawns s WHERE s.zone_id=z.id) n
                          FROM zones z WHERE z.name LIKE ? ORDER BY (lower(z.name)=lower(?)) DESC, n DESC""",
                       (f"%{text.replace(chr(39), '_')}%", text)).fetchall()
    return rows[0]["id"] if rows else None


def zone_name(con, zid):
    r = con.execute("SELECT name FROM zones WHERE id=?", (zid,)).fetchone()
    return r["name"] if r else f"zone {zid}"


def spawn_str(con, table, col, id_, limit=4):
    rows = con.execute(f"SELECT zone_id, x, y FROM {table} WHERE {col}=? ORDER BY zone_id", (id_,)).fetchall()
    if not rows:
        return "no known spawn"
    out = [f"{zone_name(con, r['zone_id'])} ({r['x']:.1f}, {r['y']:.1f})" if r["x"] >= 0 else f"{zone_name(con, r['zone_id'])} (instance)"
           for r in rows[:limit]]
    return "; ".join(out) + (f"; +{len(rows) - limit} more" if len(rows) > limit else "")


def flags_str(f):
    return ", ".join(n for b, n in FLAG_NAMES.items() if (f or 0) & b)


def faction_ok(row_faction, fac):
    return not fac or row_faction is None or fac in (row_faction or "")


def by_name_or_id(con, table, q, extra_order=""):
    if str(q).isdigit():
        return con.execute(f"SELECT * FROM {table} WHERE id=?", (int(q),)).fetchall()
    return con.execute(f"SELECT * FROM {table} WHERE name LIKE ? ORDER BY (lower(name)=lower(?)) DESC, length(name) {extra_order} LIMIT 15",
                       (f"%{q}%", q)).fetchall()


def giver_str(con, kind, gid):
    if kind == "npc":
        n = con.execute("SELECT name FROM npcs WHERE id=?", (gid,)).fetchone()
        return f"{n['name'] if n else '?'} [npc {gid}] @ {spawn_str(con, 'npc_spawns', 'npc_id', gid, 2)}"
    if kind == "object":
        n = con.execute("SELECT name FROM objects WHERE id=?", (gid,)).fetchone()
        return f"{n['name'] if n else '?'} [object {gid}] @ {spawn_str(con, 'object_spawns', 'object_id', gid, 2)}"
    n = con.execute("SELECT name FROM items WHERE id=?", (gid,)).fetchone()
    return f"item {n['name'] if n else '?'} [{gid}]"


# ---------------------------------------------------------------- commands

def cmd_npc(con, q, p):
    rows = by_name_or_id(con, "npcs", q)
    if not rows:
        return print(f"No NPC matching {q!r}")
    if len(rows) > 1 and not str(q).isdigit() and rows[0]["name"].lower() != q.lower():
        print("Multiple matches: " + "; ".join(f"{r['name']} [{r['id']}]" for r in rows) + "\n")
    for r in rows[:3]:
        lvl = r["min_level"] if r["min_level"] == r["max_level"] else f"{r['min_level']}-{r['max_level']}"
        print(f"## {r['name']}" + (f" <{r['subname']}>" if r["subname"] else "") + f" [npc {r['id']}]")
        print(f"- Level {lvl}, friendly to: {r['faction'] or 'hostile'}" + (f", functions: {flags_str(r['flags'])}" if flags_str(r['flags']) else ""))
        print(f"- Location: {spawn_str(con, 'npc_spawns', 'npc_id', r['id'], 8)}")
        for role in ("start", "end"):
            qs = con.execute("""SELECT q.id, q.name, q.level FROM quest_givers g JOIN quests q ON q.id=g.quest_id
                                WHERE g.kind='npc' AND g.giver_id=? AND g.role=?""", (r["id"], role)).fetchall()
            if qs:
                print(f"- {'Starts' if role == 'start' else 'Ends'}: " + "; ".join(
                    f"{x['name']} [{x['id']}, lvl {x['level']}]{' (done)' if x['id'] in p.get('completed', ()) else ''}" for x in qs))
        drops = con.execute("""SELECT i.id, i.name FROM item_sources s JOIN items i ON i.id=s.item_id
                               WHERE s.kind='npc_drop' AND s.source_id=? LIMIT 15""", (r["id"],)).fetchall()
        if drops:
            print("- Drops (quest/notable items Questie tracks): " + ", ".join(f"{d['name']} [{d['id']}]" for d in drops))
        sells = con.execute("""SELECT i.id, i.name FROM item_sources s JOIN items i ON i.id=s.item_id
                               WHERE s.kind='vendor' AND s.source_id=? LIMIT 30""", (r["id"],)).fetchall()
        if sells:
            print("- Sells (partial; Questie only tracks quest-relevant vendor items): " + ", ".join(f"{d['name']} [{d['id']}]" for d in sells))
        print()


def service_filter(service):
    kind, _, text = service.partition(":")
    kind = kind.lower()
    if kind in FLAGS:
        return FLAGS[kind], text or None
    return None, service


def cmd_find(con, service, zone, p, fac):
    flag, text = service_filter(service)
    sql = """SELECT n.id, n.name, n.subname, n.flags, n.faction, s.zone_id, s.x, s.y FROM npcs n
             JOIN npc_spawns s ON s.npc_id=n.id WHERE 1=1"""
    args = []
    if flag:
        sql += " AND (n.flags & ?)"
        args.append(flag)
    if text:
        sql += " AND n.subname LIKE ?"
        args.append(f"%{text}%")
    zid = zone_id(con, zone) if zone else None
    if zone and zid is None:
        return print(f"Unknown zone {zone!r}")
    if zid:
        sql += " AND s.zone_id=?"
        args.append(zid)
    rows = [r for r in con.execute(sql + " ORDER BY s.zone_id, n.name", args) if faction_ok(r["faction"], fac)]
    print(f"## {service}" + (f" in {zone_name(con, zid)}" if zid else "") + f" ({len(rows)} spawns, faction filter: {fac or 'none'})")
    seen = set()
    for r in rows[:80]:
        if (r["id"], r["zone_id"]) in seen:
            continue
        seen.add((r["id"], r["zone_id"]))
        print(f"- {zone_name(con, r['zone_id'])} ({r['x']:.1f}, {r['y']:.1f}): {r['name']}" + (f" <{r['subname']}>" if r["subname"] else "") + f" [npc {r['id']}]")


def where(con, args, p):
    """(zone id, x, y) from [zone [x y]] args, defaulting to my snapshot location. x/y are None for a whole zone."""
    if len(args) >= 3:
        try:
            return zone_id(con, " ".join(args[:-2])), float(args[-2]), float(args[-1])
        except ValueError:
            pass
    if args:
        return zone_id(con, " ".join(args)), None, None
    zid = None
    if p.get("mapID"):
        r = con.execute("SELECT area_id FROM uimap WHERE uimap_id=?", (p["mapID"],)).fetchone()
        zid = r["area_id"] if r else None
    if zid is None and p.get("zone"):
        zid = zone_id(con, p["zone"])
    return zid, p.get("x"), p.get("y")


def cmd_near(con, args, p, fac):
    zid, x, y = where(con, args, p)
    if zid is None:
        return print("Don't know where you are; pass a zone (and optionally x y)")
    rows = [r for r in con.execute("""SELECT n.id, n.name, n.subname, n.flags, n.faction, s.x, s.y FROM npcs n
                                      JOIN npc_spawns s ON s.npc_id=n.id WHERE s.zone_id=? AND (n.flags & ?)""",
                                   (zid, sum(FLAGS.values()))) if faction_ok(r["faction"], fac) and r["faction"]]
    if x is not None:
        rows.sort(key=lambda r: math.hypot(r["x"] - x, r["y"] - y))
    print(f"## Services in {zone_name(con, zid)}" + (f" nearest to ({x}, {y})" if x is not None else ""))
    for r in rows[:40]:
        d = f" [{math.hypot(r['x'] - x, r['y'] - y):.1f} away]" if x is not None else ""
        print(f"- ({r['x']:.1f}, {r['y']:.1f}){d} {r['name']}" + (f" <{r['subname']}>" if r["subname"] else "") + f": {flags_str(r['flags'] & ~2)}")


RANK_TAGS = {1: "elite", 2: "rare elite", 3: "boss", 4: "rare"}
CON_ORDER = ("red", "orange", "yellow", "green", "gray")
FOREVER_NPC_MIN_ID = 260000  # Forever's new NPCs; Questie has no faction data for them
# Questie's Forever spawns include patrol-path points: Nightveiled Rotheap, ONE roaming elite, has 1,145 in Wetlands.
PATROL_HINT = 300  # this many points in a zone gets a "may be a patrol path" tag
MIX_CAP = 25  # max points one NPC adds to the spawn mix, so a patroller can't swamp it


def gray_level(pl):
    """Highest mob level that gives no XP (Classic formula; unverified for Forever)."""
    if pl <= 5:
        return 0
    if pl <= 39:
        return pl - pl // 10 - 5
    if pl <= 59:
        return pl - pl // 5 - 1
    return pl - 9


def con_color(ml, pl):
    d = ml - pl
    if d >= 5:
        return "red"
    if d >= 3:
        return "orange"
    if d >= -2:
        return "yellow"
    return "green" if ml > gray_level(pl) else "gray"


def densest(spawns, cell=10):
    """Centre of the 10x10 map cell holding the most spawns (a centroid misleads for split camps)."""
    cells = {}
    for s in spawns:
        cells.setdefault((int(s[0] // cell), int(s[1] // cell)), []).append(s)
    best = max(cells.values(), key=len)
    return sum(s[0] for s in best) / len(best), sum(s[1] for s in best) / len(best)


def cmd_mobs(con, args, p, fac):
    radius, plevel, rest = 15.0, p.get("level"), []
    it = iter(args)
    for a in it:
        if a == "--radius":
            radius = float(next(it))
        elif a == "--level":
            plevel = int(next(it))
        else:
            rest.append(a)
    zid, x, y = where(con, rest, p)
    if zid is None:
        return print("Don't know where you are; pass a zone (and optionally x y)")
    quest_npcs = {r[0] for r in con.execute("SELECT DISTINCT giver_id FROM quest_givers WHERE kind='npc'")}
    rows = con.execute("""SELECT n.id, n.name, n.subname, n.min_level, n.max_level, n.rank, n.faction, n.flags, s.x, s.y
                          FROM npcs n JOIN npc_spawns s ON s.npc_id=n.id
                          WHERE s.zone_id=? AND s.x >= 0 AND n.min_level > 1""", (zid,)).fetchall()
    mobs, enemy = {}, []
    for r in rows:
        if r["faction"]:  # friendly to someone
            if fac and fac not in r["faction"]:
                enemy.append(r)
            continue
        if r["id"] in quest_npcs or (r["flags"] or 0) & sum(FLAGS.values()):
            continue  # unflagged friendlies (mostly Forever NPCs Questie lacks faction data for)
        m = mobs.setdefault(r["id"], {"row": r, "spawns": []})
        m["spawns"].append((r["x"], r["y"]))
    near = x is not None
    for m in mobs.values():
        sp = m["spawns"]
        if near:
            m["dist"], m["at"] = min((math.hypot(sx - x, sy - y), (sx, sy)) for sx, sy in sp)
            m["here"] = sum(math.hypot(sx - x, sy - y) <= radius for sx, sy in sp)
        else:
            m["at"] = densest(sp)
    shown = sorted((m for m in mobs.values() if not near or m["dist"] <= radius),
                   key=lambda m: m["dist"] if near else (m["row"]["min_level"], m["row"]["name"]))
    where_s = f"within {radius:g} of ({x:.1f}, {y:.1f})" if near else "(whole zone, by level)"
    print(f"## Mobs in {zone_name(con, zid)} {where_s}" + (f", coloured for level {plevel}" if plevel else ""))
    if not shown:
        return print("No hostile NPCs found" + (" in that radius; try --radius 30" if near else ""))
    if plevel:  # spawn-weighted colour mix, so "is this zone right for me" is one line
        mix = {}
        for m in shown:
            r = m["row"]
            n = min(m["here"] if near else len(m["spawns"]), MIX_CAP)
            mid = (r["min_level"] + (r["max_level"] or r["min_level"])) / 2
            mix[con_color(round(mid), plevel)] = mix.get(con_color(round(mid), plevel), 0) + n
        tot = sum(mix.values())
        print("Spawn mix: " + ", ".join(f"{c} {mix[c] * 100 // tot or '<1'}%" for c in CON_ORDER if c in mix) + f" (of {tot} spawns)")
    for m in shown[:40]:
        r = m["row"]
        lo, hi = r["min_level"], r["max_level"] or r["min_level"]
        lvl = f"{lo}" if lo == hi else f"{lo}-{hi}"
        col = ""
        if plevel:
            c1, c2 = con_color(lo, plevel), con_color(hi, plevel)
            col = f" {c1}" if c1 == c2 else f" {c1}/{c2}"
        tags = [t for t in (RANK_TAGS.get(r["rank"]), "new in Forever" if r["id"] >= FOREVER_NPC_MIN_ID else None,
                            f"{len(m['spawns'])} map points zone-wide, may be a patrol path"
                            if len(m["spawns"]) >= PATROL_HINT else None) if t]
        tag = f" ({', '.join(tags)})" if tags else ""
        sub = f" <{r['subname']}>" if r["subname"] else ""
        ax, ay = m["at"]
        if near:
            loc = f"{m['dist']:4.1f} away, nearest ({ax:.1f}, {ay:.1f}), {m['here']} spawn{'s' * (m['here'] != 1)} in range"
        else:
            n = len(m["spawns"])
            loc = f"{n} spawn{'s' * (n != 1)}, most around ({ax:.1f}, {ay:.1f})"
        print(f"- lvl {lvl}{col}: {r['name']}{sub}{tag} [npc {r['id']}]: {loc}")
    if len(shown) > 40:
        print(f"... {len(shown) - 40} more")
    if enemy and not near:
        pts = [(r["x"], r["y"]) for r in enemy]
        ex, ey = densest(pts)
        lv = [r["min_level"] for r in enemy] + [r["max_level"] or r["min_level"] for r in enemy]
        print(f"- Opposing-faction NPCs (towns/guards): {len({r['id'] for r in enemy})}, mostly around ({ex:.1f}, {ey:.1f}), levels {min(lv)}-{max(lv)}")
    elif enemy:
        close = [r for r in enemy if math.hypot(r["x"] - x, r["y"] - y) <= radius]
        if close:
            c = min(close, key=lambda r: math.hypot(r["x"] - x, r["y"] - y))
            print(f"- Opposing-faction NPCs in range: {len({r['id'] for r in close})}, nearest {c['name']} at ({c['x']:.1f}, {c['y']:.1f})")
    print("(Levels: QuestieDB's Forever build; spot-checks matched Wowhead Forever. Colours use Classic's con formula."
          " Questie lacks faction data for Forever-new NPCs; quest/service NPCs are filtered, but a friendly one could slip through."
          f" Spawn counts include patrol-path points, so the mix caps each NPC at {MIX_CAP}.)")


def quest_takeable(q, p, fac):
    races, classes = (q["races"] or 0) & 0xFFFF, (q["classes"] or 0)
    if races and p.get("race") and RACE_BITS.get(p["race"]) and not races & RACE_BITS[p["race"]]:
        return False
    if races and fac and not p.get("race"):
        if fac == "A" and not races & (1 | 4 | 8 | 64):
            return False
        if fac == "H" and not races & (2 | 16 | 32 | 128):
            return False
    if classes and p.get("class") in CLASS_BITS and not classes & CLASS_BITS[p["class"]]:
        return False
    return True


def quest_xp(base, qlevel, plevel):
    """XP for a quest at a given character level: Questie's formula (from cmangos, i.e. Classic rules).
    Full XP down to 5 levels below you, then 20% less per level (min 10%); nothing at the level cap."""
    if not base or not qlevel or qlevel <= 0 or base <= 0:
        return None
    if plevel and plevel >= 60:
        return 0
    mult = min(10, max(1, 2 * (qlevel - (plevel or qlevel)) + 20))
    xp = base * mult / 10  # rounded even at full XP: matches the quest log (980 -> 975, 365 -> 370)
    for cap, step in ((100, 5), (500, 10), (1000, 25), (float("inf"), 50)):
        if xp <= cap:
            return int(step * ((xp + step // 2) // step))


def xp_row(con, qid):
    return con.execute("SELECT * FROM quest_xp WHERE quest_id=?", (qid,)).fetchone()


def cmd_quest(con, q, p):
    rows = by_name_or_id(con, "quests", q)
    if not rows:
        return print(f"No quest matching {q!r}")
    if len(rows) > 1 and not str(q).isdigit():
        print("Matches: " + "; ".join(f"{r['name']} [{r['id']}, lvl {r['level']}]" for r in rows) + "\n")
    for r in rows[:2 if len(rows) > 1 and rows[0]["name"] == rows[1]["name"] else 1]:
        done = r["id"] in p.get("completed", ())
        print(f"## {r['name']} [quest {r['id']}]" + (" (DONE)" if done else ""))
        print(f"- Level {r['level']}, requires {r['req_level']}" + ("" if quest_takeable(r, p, p.get("faction")) else "  (NOT available to your race/class)"))
        xr, lvl = xp_row(con, r["id"]), p.get("level")
        if xr and quest_xp(xr["xp"], xr["level"], lvl) is not None:
            src = "Forever, from QuestieTrace" if xr["source"] == "trace" else "Classic Era data, may differ in Forever"
            at = f"{quest_xp(xr['xp'], xr['level'], lvl):,} at your level {lvl}" if lvl else f"{xr['xp']:,}"
            print(f"- XP: {at} (base {xr['xp']:,}; {src})")
        else:
            print("- XP: unknown (not in Questie's XP tables)")
        live = (p.get("questDetails") or {}).get(r["id"])
        if live and (live.get("xp") or live.get("money") or live.get("choices") or live.get("rewards")):
            bits = [f"{live['xp']:,} xp" if live.get("xp") else "", money(live["money"]) if live.get("money") else ""]
            if live.get("choices"):
                bits.append("choose one: " + ", ".join(c.get("name") or "?" for c in live["choices"]))
            if live.get("rewards"):
                bits.append("also: " + ", ".join(c.get("name") or "?" for c in live["rewards"]))
            when = f" (as read {live['carriedFrom']})" if live.get("carriedFrom") else ""
            print("- Your quest log says: " + "; ".join(b for b in bits if b) + when)
        if r["objectives_text"]:
            print(f"- Objective: {r['objectives_text']}")
        need = con.execute("""SELECT i.id, i.name FROM item_sources s JOIN items i ON i.id=s.item_id
                              WHERE s.kind='quest_objective' AND s.source_id=?""", (r["id"],)).fetchall()
        if need:
            print("- Collect: " + ", ".join(f"{x['name']} [{x['id']}]" for x in need))
        for role in ("start", "end"):
            for g in con.execute("SELECT kind, giver_id FROM quest_givers WHERE quest_id=? AND role=?", (r["id"], role)):
                print(f"- {'Start' if role == 'start' else 'Turn in'}: {giver_str(con, g['kind'], g['giver_id'])}")
        for label, col in (("Requires (one of)", "pre_single"), ("Requires all", "pre_group")):
            if r[col]:
                ids = json.loads(r[col])
                print(f"- {label}: " + "; ".join(
                    f"{(con.execute('SELECT name FROM quests WHERE id=?', (i,)).fetchone() or {'name': '?'})['name']} [{i}]"
                    + (" ✓" if i in p.get("completed", ()) else "") for i in ids))
        if r["next_quest"]:
            n = con.execute("SELECT name FROM quests WHERE id=?", (r["next_quest"],)).fetchone()
            print(f"- Next in chain: {n['name'] if n else '?'} [{r['next_quest']}]")
        prev = con.execute("SELECT id, name FROM quests WHERE next_quest=?", (r["id"],)).fetchall()
        if prev:
            print("- Previous in chain: " + "; ".join(f"{x['name']} [{x['id']}]" for x in prev))
        rewards = con.execute("""SELECT i.id, i.name FROM item_sources s JOIN items i ON i.id=s.item_id
                                 WHERE s.kind='quest_reward' AND s.source_id=?""", (r["id"],)).fetchall()
        if rewards:
            print("- Item rewards: " + ", ".join(f"{x['name']} [{x['id']}]" for x in rewards))
        print(f"- https://www.wowhead.com/forever/quest={r['id']}\n")


def cmd_quests_in(con, args, p, fac, show_all):
    nums = [int(a) for a in args if a.isdigit()]
    zone = " ".join(a for a in args if not a.isdigit())
    zid = zone_id(con, zone or p.get("zone"))
    if zid is None:
        return print(f"Unknown zone {zone!r}")
    lvl = p.get("level") or 60
    lo, hi = (nums + [None, None])[:2]
    lo = lo if lo is not None else max(1, lvl - 5)
    hi = hi if hi is not None else lvl + 3
    rows = con.execute("""SELECT DISTINCT q.*, g.kind gkind, g.giver_id FROM quests q JOIN quest_givers g ON g.quest_id=q.id AND g.role='start'
                          LEFT JOIN npc_spawns ns ON g.kind='npc' AND ns.npc_id=g.giver_id
                          LEFT JOIN object_spawns os ON g.kind='object' AND os.object_id=g.giver_id
                          WHERE (ns.zone_id=? OR os.zone_id=?) AND q.req_level <= ? AND q.level BETWEEN ? AND ?
                          ORDER BY q.level, q.name""", (zid, zid, hi, lo, hi)).fetchall()
    done_set = p.get("completed", set())
    out, seen = [], set()
    for r in rows:
        if r["id"] in seen or not quest_takeable(r, p, fac):
            continue
        seen.add(r["id"])
        done = r["id"] in done_set
        if done and not show_all:
            continue
        pre = json.loads(r["pre_single"]) if r["pre_single"] else []
        pre_all = json.loads(r["pre_group"]) if r["pre_group"] else []
        locked = (pre and not any(i in done_set for i in pre)) or (pre_all and not all(i in done_set for i in pre_all))
        tag = " (DONE)" if done else (" (needs prereq)" if locked else "")
        xr = xp_row(con, r["id"])
        xp = quest_xp(xr["xp"], xr["level"], lvl) if xr else None
        xp_s = f" {xp:,} xp" + ("" if xr["source"] == "trace" else "*") if xp is not None else " ? xp"
        out.append(f"- [{r['level']}] {r['name']} [{r['id']}]{xp_s}{tag}: from {giver_str(con, r['gkind'], r['giver_id'])}")
    print(f"## Quests starting in {zone_name(con, zid)}, level {lo}-{hi}" + ("" if show_all else ", not yet done") + f" ({len(out)})")
    print("\n".join(out))
    print(f"\nXP is for level {lvl} (Questie's tables; * = Classic Era value, not yet seen in Forever).")
    print("(Done-ness comes from AutoBiographer turn-ins and the snapshot's completed list; quests done before"
          " either tracked you may show as not done.)")


def suffix_prices(con, item_id=None):
    """{item id: {suffix name: its AH row}}. Auctionator prices each random suffix under "gr:<item>:<label>"."""
    import re
    path = os.path.join(build_db.ADDONS, "Auctionator", "Data_Forever", "Suffixes.lua")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8", errors="replace") as f:
        names = dict(re.findall(r"\] = (\d+), *--(of [^\r\n]+)", f.read()))
    out = {}
    for r in con.execute("SELECT item_key, item_id, min_price, available, last_day FROM ah_prices "
                         "WHERE item_key LIKE 'gr:%' AND item_id = coalesce(?, item_id)", (item_id,)):
        name = names.get(r["item_key"].split(":")[2], "").strip()
        rows = out.setdefault(r["item_id"], {})
        # two labels can share a name ("of Intellect"): keep the fresher, then the cheaper
        if name and r["min_price"] and (name not in rows or (-r["last_day"], r["min_price"])
                                        < (-rows[name]["last_day"], rows[name]["min_price"])):
            rows[name] = r
    return out


def ah_line(con, item_id, fac=None):
    parts = []
    rows = con.execute("SELECT * FROM ah_prices WHERE item_id=? AND item_key NOT LIKE 'gr:%'", (item_id,)).fetchall()
    if rows:
        r = rows[0]
        day = SCAN_DAY_0 + timedelta(days=r["last_day"]) if r["last_day"] is not None else "?"
        parts.append(f"local scan {money(r['min_price'])} ({day}, {r['available']} up)")
    u = umbral.item_price(item_id, faction=fac, fallback_item_api=False)
    if u:
        u_txt = f"PvE {u['faction'].capitalize()} min {money(u['minp'])} / mkt {money(u['mkt'])} ({u['qty']} up)" if u["in_house"] else "not listed"
        tsm = umbral.tsm_summary(u, money)
        parts.append(f"{u_txt}; {tsm} ({u['url']}; {umbral.ATTRIBUTION})")
    return " | ".join(parts) if parts else None


def resolve_item(con, q):
    """(id, name, [(id, name), ...] other matches) for an item name or ID. Looks in QuestieDB, the addon's
    name cache and recorded shops, so items Questie doesn't track still resolve."""
    if str(q).isdigit():
        iid = int(q)
        n = (con.execute("SELECT name FROM items WHERE id=?", (iid,)).fetchone()
             or con.execute("SELECT name FROM item_names WHERE id=?", (iid,)).fetchone()
             or con.execute("SELECT name FROM vendor_items WHERE item_id=?", (iid,)).fetchone())
        return iid, n["name"] if n else f"item {iid}", []
    cands = {}
    for sql in ("SELECT id, name FROM items WHERE name LIKE ?", "SELECT id, name FROM item_names WHERE name LIKE ?",
                "SELECT item_id id, name FROM vendor_items WHERE name LIKE ?"):
        for r in con.execute(sql, (f"%{q}%",)):
            cands.setdefault(r["id"], r["name"])
    if not cands:
        return None, None, []
    order = sorted(cands.items(), key=lambda kv: (kv[1].lower() != q.lower(), len(kv[1]), kv[0]))
    return order[0][0], order[0][1], order[1:]


def vendors_for(con, iid, p, fac, cached_only=False, pins=True):
    """Every vendor of an item, merged by NPC from: your recorded shops (exact in-game price and stack),
    warcraftdb (Forever data, listed price before reputation discount; only shops someone has recorded),
    Questie (Forever build, partial) and WhatsTraining (recipes).
    Faction-filtered and sorted nearest-first (straight line from the snapshot position).
    Returns (vendors, warcraftdb_answered, hidden_count)."""
    V = {}

    def get(npc_id, name):
        return V.setdefault(npc_id, {"npc_id": npc_id, "name": name, "src": set(), "price": None, "listed": None,
                                     "stack": None, "stock": None, "costs": None, "tokens": [], "seen_at": None,
                                     "reactions": {}, "ui_map": None, "zone": None})

    for r in con.execute("""SELECT vi.*, vs.name vname, vs.zone, vs.x, vs.y, vs.seen_at FROM vendor_items vi
                            JOIN vendors_seen vs ON vs.npc_id=vi.npc_id WHERE vi.item_id=?""", (iid,)):
        v = get(r["npc_id"], r["vname"])
        v["src"].add("seen")
        v.update(price=r["price"], stack=r["stack"], seen_at=r["seen_at"], costs=r["costs"], seen_pos=(r["zone"], r["x"], r["y"]))
        if r["available"] not in (None, -1):
            v["stock"] = r["available"]
    wc = wcdb.sold_by(iid, cached_only)
    for r in wc or []:
        v = get(r["npc_id"], r["name"])
        v["src"].add("warcraftdb")
        v.update(listed=r["price"], reactions=r["reactions"], ui_map=r["ui_map"], zone=r["zone"])
        if "seen" not in v["src"]:
            v.update(stock=r["stock"], tokens=r["tokens"])
    for s in con.execute("SELECT source_id FROM item_sources WHERE item_id=? AND kind='vendor'", (iid,)):
        n = con.execute("SELECT name FROM npcs WHERE id=?", (s["source_id"],)).fetchone()
        get(s["source_id"], n["name"] if n else "?")["src"].add("Questie")
    for rec in con.execute("SELECT vendors FROM recipes WHERE teach=? AND vendors IS NOT NULL", (iid,)):
        for w in json.loads(rec["vendors"]):
            n = con.execute("SELECT name FROM npcs WHERE id=?", (w["npc"],)).fetchone()
            v = get(w["npc"], n["name"] if n else "?")
            v["src"].add("WhatsTraining")
            v["wt_faction"] = w.get("faction")

    def allowed(v):
        if not fac:
            return True
        if v["reactions"].get(fac) == "Hostile":
            return False
        if v["reactions"].get(fac):
            return True
        if v.get("wt_faction"):
            return v["wt_faction"] == FACTION_FULL.get(fac)
        # warcraftdb often shows only one faction's badge for neutral goblin towns, so Questie's faction wins
        n = con.execute("SELECT faction FROM npcs WHERE id=?", (v["npc_id"],)).fetchone()
        if n and n["faction"]:
            return fac in n["faction"]
        return not v["reactions"]

    me = geo.world(p.get("x"), p.get("y"), ui_map=p.get("mapID"))
    out, hidden, pin_fetches = [], 0, 0
    for v in V.values():
        if not allowed(v):
            hidden += 1
            continue
        cands = [(zone_name(con, s["zone_id"]), s["x"], s["y"], geo.world(s["x"], s["y"], area=s["zone_id"]))
                 for s in con.execute("SELECT zone_id, x, y FROM npc_spawns WHERE npc_id=?", (v["npc_id"],))]
        if not cands and pins and "warcraftdb" in v["src"] and pin_fetches < 20:
            pin_fetches += 1
            for m, x, y in wcdb.npc_pins(v["npc_id"], cached_only):
                a = con.execute("SELECT area_id FROM uimap WHERE uimap_id=?", (m,)).fetchone()
                cands.append((zone_name(con, a["area_id"]) if a else v["zone"] or f"map {m}", x, y, geo.world(x, y, ui_map=m)))
        if not cands and v.get("seen_pos") and v["seen_pos"][0]:
            z, x, y = v["seen_pos"]
            cands.append((z, x, y, geo.world(x, y, area=zone_id(con, z))))
        dists = [(geo.distance(me, c[3]), c) for c in cands]
        best = min(dists, key=lambda dc: (dc[0] is None, dc[0] or 0), default=(None, None))
        v["dist"], c = best
        v["dist_txt"] = "" if me is None else geo.yards(v["dist"]) if c and c[3] else "?"
        if c:
            v["where"] = f"{c[0]} ({c[1]:.1f}, {c[2]:.1f})" if c[1] >= 0 else f"{c[0]} (instance)"
        else:
            v["where"] = f"{v['zone']} (no coordinates)" if v["zone"] else "location unknown"
        v["sort_zone"] = c[0] if c else v["zone"] or "~"
        out.append(v)
    out.sort(key=lambda v: (v["dist"] is None, v["dist"] or 0, "seen" not in v["src"], v["sort_zone"], v["name"] or ""))
    return out, wc is not None, hidden


def item_stack(con, iid):
    """How many come per purchase (e.g. 200 arrows), from any shop you've recorded selling it, else None."""
    r = con.execute("SELECT max(stack) s FROM vendor_items WHERE item_id=?", (iid,)).fetchone()
    return r["s"] if r and r["s"] else None


def vendor_price(v, stack=None):
    """'45c per 200 (in game 11-18)' / '50c per 200' / '?'"""
    stack = v["stack"] or stack
    per = f" per {stack}" if stack and stack > 1 else ""
    if v["price"] is not None:
        txt = f"{money(v['price'])}{per} (in game {(v['seen_at'] or '')[:10]})"
    elif v["listed"] is not None:
        txt = f"{money(v['listed'])}{per}"
    else:
        return "price unknown"
    if v["costs"]:
        txt += f" + {v['costs']}"
    elif v["tokens"]:
        txt += " + tokens"
    if v["stock"] not in (None, -1):
        txt += f", limited stock ({v['stock']})"
    return txt


def vendor_line(v, stack=None, wc_ok=True):
    dist = f"{v['dist_txt']:>15}  " if v["dist_txt"] else ""
    tag = ""
    if wc_ok and "warcraftdb" not in v["src"] and "seen" not in v["src"]:
        # warcraftdb only knows shops someone has recorded, so tell "no data" apart from "shop lacks it"
        n = wcdb.node("npc", v["npc_id"]) or {}
        if any(t.get("slug") == "sells" and t.get("count") for t in n.get("tabs") or []):
            tag = "  [Questie only; warcraftdb's record of this shop lacks it]"
        elif wcdb.missing("npc", v["npc_id"]):
            tag = "  [Questie only; warcraftdb has no record of this NPC at all]"
        else:
            tag = "  [Questie only; warcraftdb has no shop data for this NPC]"
    return f"- {dist}{v['name']} [npc {v['npc_id']}] @ {v['where']}: {vendor_price(v, stack)}{tag}"


def vendor_note(con, item_id, fac=None, p=None, cached_only=False):
    """Vendor alternative to the AH, so a vendor-sold item never gets quoted at AH price."""
    vendors, _, _ = vendors_for(con, item_id, p or {}, fac, cached_only=cached_only, pins=False)
    if not vendors:
        return None
    stack = item_stack(con, item_id)
    priced = [v for v in vendors if v["price"] is not None or v["listed"] is not None]
    near = (priced or vendors)[0]

    def at(v):
        return f"{v['name']} ({v['where']}" + (f", {v['dist_txt']}" if v["dist_txt"] not in ("", "?") else "") + ")"
    txt = f"VENDOR {vendor_price(near, stack)} at {at(near)}"
    if vendors[0] is not near and vendors[0]["dist_txt"]:
        txt += f"; nearer but unconfirmed in Forever: {at(vendors[0])}"
    if len(vendors) > 1:
        txt += f"; {len(vendors)} vendors in all"
    return txt + f"; `tools/db.py sells {item_id}`"


def cmd_item(con, q, p):
    rows = by_name_or_id(con, "items", q)
    if not rows:
        iid, name, _ = resolve_item(con, q)
        if iid is None:
            return print(f"No item matching {q!r} in local data (QuestieDB mostly tracks quest-related items); "
                         "pass the item ID from Wowhead Forever")
        print(f"## {name} [item {iid}]  https://www.wowhead.com/forever/item={iid}  (not in QuestieDB)")
        ah = ah_line(con, iid, p.get("faction"))
        if ah:
            print(f"- AH: {ah}")
        vn = vendor_note(con, iid, p.get("faction"), p)
        print(f"- {vn}" if vn else "- No vendor sells it (warcraftdb)")
        return
    if len(rows) > 1 and not str(q).isdigit():
        print("Matches: " + "; ".join(f"{r['name']} [{r['id']}]" for r in rows) + "\n")
    r = rows[0]
    print(f"## {r['name']} [item {r['id']}]  https://www.wowhead.com/forever/item={r['id']}")
    if r["ilvl"]:
        print(f"- ilvl {r['ilvl']}, requires level {r['req_level']}")
    ah = ah_line(con, r["id"], p.get("faction"))
    if ah:
        print(f"- AH: {ah}")
    vn = vendor_note(con, r["id"], p.get("faction"), p)
    if vn:
        print(f"- {vn}")
    if r["start_quest"]:
        print(f"- Starts quest [{r['start_quest']}]")
    # What the item is FOR. Check this before calling anything junk.
    for kind, label in (("quest_objective", "NEEDED FOR quest"), ("quest_source_item", "Used by quest")):
        for s in con.execute("""SELECT q.id, q.name, q.level, q.req_level FROM item_sources s JOIN quests q ON q.id=s.source_id
                                WHERE s.item_id=? AND s.kind=?""", (r["id"], kind)):
            done = " (DONE)" if s["id"] in p.get("completed", ()) else ""
            print(f"- {label}: {s['name']} [quest {s['id']}, lvl {s['level']}, req {s['req_level']}]{done}")
    cls = {0: "Consumable", 2: "Weapon", 4: "Armor", 5: "Reagent", 7: "Trade Goods", 9: "Recipe", 12: "Quest",
           15: "Miscellaneous"}.get(r["class"])
    if cls:
        print(f"- Questie item class: {cls} (the live game may differ; the snapshot's bag 'type' field is authoritative)")
    for kind, label in (("npc_drop", "Dropped by"), ("object_drop", "Found in"),
                        ("item_drop", "Contained in"), ("quest_reward", "Reward from")):
        src = con.execute("SELECT source_id FROM item_sources WHERE item_id=? AND kind=?", (r["id"], kind)).fetchall()
        if not src:
            continue
        print(f"- {label} ({len(src)}):")
        for s in src[:12]:
            sid = s["source_id"]
            if kind == "npc_drop":
                n = con.execute("SELECT name FROM npcs WHERE id=?", (sid,)).fetchone()
                print(f"  - {n['name'] if n else '?'} [npc {sid}] @ {spawn_str(con, 'npc_spawns', 'npc_id', sid, 2)}")
            elif kind == "object_drop":
                n = con.execute("SELECT name FROM objects WHERE id=?", (sid,)).fetchone()
                print(f"  - {n['name'] if n else '?'} [object {sid}] @ {spawn_str(con, 'object_spawns', 'object_id', sid, 2)}")
            elif kind == "quest_reward":
                n = con.execute("SELECT name, level FROM quests WHERE id=?", (sid,)).fetchone()
                print(f"  - {n['name'] if n else '?'} [quest {sid}, lvl {n['level'] if n else '?'}]")
            else:
                n = con.execute("SELECT name FROM items WHERE id=?", (sid,)).fetchone()
                print(f"  - {n['name'] if n else '?'} [item {sid}]")


def cmd_ah(con, q, p, fac=None):
    from datetime import datetime
    if str(q).isdigit():
        rows = con.execute("SELECT a.*, i.name FROM ah_prices a LEFT JOIN items i ON i.id=a.item_id WHERE a.item_id=? AND a.item_key NOT LIKE 'gr:%'", (int(q),)).fetchall()
        u_items = [umbral.item_price(int(q), faction=fac, fallback_item_api=True)]
        u_items = [x for x in u_items if x]
    else:
        rows = con.execute("""SELECT a.*, coalesce(i.name, n.name) name FROM ah_prices a
                              LEFT JOIN items i ON i.id=a.item_id LEFT JOIN item_names n ON n.id=a.item_id
                              WHERE coalesce(i.name, n.name) LIKE ? AND a.item_key NOT LIKE 'gr:%'
                              ORDER BY (lower(coalesce(i.name, n.name))=lower(?)) DESC, length(coalesce(i.name, n.name)) LIMIT 20""",
                           (f"%{q}%", q)).fetchall()
        u_items = umbral.search_items(q, faction=fac, limit=20)
    local_by_id = {r["item_id"]: r for r in rows if r["item_id"] is not None}
    u_by_id = {u["id"]: u for u in u_items}
    order = list(u_by_id.keys()) + [iid for iid in local_by_id if iid not in u_by_id]
    scan = con.execute("SELECT v FROM meta WHERE k='ah_last_full_scan'").fetchone()
    if u_items:
        upd = u_items[0].get("updated")
        ts = datetime.fromtimestamp(upd).strftime("%Y-%m-%d %H:%M") if upd else "?"
        u_fac = u_items[0].get("faction", "alliance").capitalize()
        u_lbl = u_items[0].get("label", "PvE")
        print(f"({umbral.ATTRIBUTION} | US {u_lbl} {u_fac}, snapshot {ts})")
    if scan:
        print(f"(Last local Auctionator full scan: {datetime.fromtimestamp(int(scan['v'])):%Y-%m-%d %H:%M})")
    if not order:
        return print(f"No AH data for {q!r} in Umbral Market or your Auctionator scans (try the item ID)")
    for i, iid in enumerate(order[:20]):
        r = local_by_id.get(iid)
        u = u_by_id.get(iid) or umbral.item_price(iid, faction=fac, fallback_item_api=i < 5)
        name = (u or {}).get("name") or (r["name"] if r else None) or item_label(con, iid) or f"item {iid}"
        if u:
            if u["in_house"]:
                u_s = f"min {money(u['minp'])}, mkt {money(u['mkt'])}, med {money(u['med'])}, {u['qty']} up"
            else:
                u_s = "not currently listed"
            tsm_s = umbral.tsm_summary(u, money)
            flags = umbral.assess_price(u["minp"], u) if u["in_house"] else []
            flag_s = f" [{'; '.join(flags)}]" if flags and flags != ["looks good"] else ""
            print(f"- {name} [{iid}] ({u['url']}): {u_s} | {tsm_s}{flag_s}")
            uh = umbral.item_history(iid, days=7, faction=fac) if i < 5 else []
            if uh:
                print("  PvE 7d: " + ", ".join(f"{d} {money(mn)}/{money(mk)} ({qt}up)" for d, mn, mk, _, qt in uh))
        else:
            print(f"- {name} [{iid}]: (not in Umbral Market)")
        if r:
            hist = json.loads(r["history"] or "{}")
            h = ", ".join(f"{SCAN_DAY_0 + timedelta(days=int(d)):%m-%d} {money(v['low'] or v['high'])}"
                          for d, v in sorted(hist.items(), key=lambda kv: int(kv[0]))[-7:])
            print(f"  local scan: {money(r['min_price'])}, {r['available']} up" + (f"; history: {h}" if h else ""))
            rolls = suffix_prices(con, iid).get(iid) or {}
            if rolls:
                print("  by suffix (last seen): " + ", ".join(
                    f"{n} {money(x['min_price'])} ({SCAN_DAY_0 + timedelta(days=x['last_day']):%m-%d}, {x['available']} up)"
                    for n, x in sorted(rolls.items(), key=lambda kv: -kv[1]["min_price"])))
        vn = iid and vendor_note(con, iid, p.get("faction"), p, cached_only=i >= 3)
        if vn:
            print(f"  ** {vn}")


def _posting_history(sv_dir):
    """Parse AUCTIONATOR_POSTING_HISTORY from Auctionator.lua without loading the 5 MB price DB."""
    import re
    import char
    p = os.path.join(sv_dir, "Auctionator.lua")
    if not os.path.exists(p):
        return {}
    text = open(p, encoding="utf-8", errors="replace").read()
    idx = text.find("AUCTIONATOR_POSTING_HISTORY =")
    if idx < 0:
        return {}
    m = re.search(r"\nAUCTIONATOR_[A-Z_]+ =", text[idx + 1:])
    chunk = text[idx : idx + 1 + m.start()] if m else text[idx:]
    try:
        return char.Parser(chunk).assignments().get("AUCTIONATOR_POSTING_HISTORY") or {}
    except Exception:
        return {}


def cmd_listings(con, p, fac=None, show_all=False):
    import re
    import time
    from datetime import datetime
    import char
    import tooltip
    sv_dir = os.path.dirname(char.find_sv())
    syn_path = os.path.join(sv_dir, "Syndicator.lua")
    if not os.path.exists(syn_path):
        return print("Syndicator SavedVariables not found; can't read active AH listings.")
    syn = char.Parser(open(syn_path, encoding="utf-8", errors="replace").read()).assignments()
    chars = (syn.get("SYNDICATOR_DATA") or {}).get("Characters") or {}
    me_name = (p.get("char") or "").split("-")[0].lower()
    picked = []
    for cname, cdata in chars.items():
        aucs = cdata.get("auctions")
        if not isinstance(aucs, list):
            aucs = []
        if show_all or (me_name and cname.lower().startswith(me_name)):
            picked.append((cname, aucs))
    if not picked:
        return print(f"No Syndicator character entry found for {p.get('char')!r}; pass --all to check all characters.")
    ph = _posting_history(sv_dir)
    events = ledger.load(sv_dir)
    now = time.time()
    qual = {0: "grey", 1: "white", 2: "green", 3: "blue", 4: "epic"}

    hi = umbral.house_items(faction=fac)
    if hi:
        upd = hi.get("updated")
        ts = datetime.fromtimestamp(upd).strftime("%Y-%m-%d %H:%M") if upd else "?"
        print(f"({umbral.ATTRIBUTION} | US {hi.get('label', 'PvE')} {hi.get('faction', 'alliance').capitalize()}, snapshot {ts})")
    print("(Active listings from Syndicator; posted prices matched from Auctionator posting history)\n")

    active_ids = set()
    for cname, aucs in picked:
        print(f"## Active AH listings — {cname} ({len(aucs)})")
        if not aucs:
            print("- None")
            continue
        for a in sorted(aucs, key=lambda x: x.get("expirationTime") or 0):
            iid = a.get("itemID")
            active_ids.add(iid)
            cnt = a.get("itemCount") or 1
            link = a.get("itemLink") or ""
            m_nm = re.search(r"\|h\[([^\]]+)\]\|h", link)
            full_name = m_nm.group(1) if m_nm else (item_label(con, iid) or f"item {iid}")
            q_lbl = qual.get(a.get("quality"), "")
            exp = a.get("expirationTime")
            left_h = (exp - now) / 3600 if exp else None
            left_s = f"{left_h:.1f}h left" if left_h is not None and left_h > 0 else ("expired?" if left_h is not None else "?")

            # Match posted price in Auctionator history (suffix key first, then plain item ID)
            base_name = item_label(con, iid) or ""
            sfx = full_name[len(base_name):].strip() if base_name and full_name.startswith(base_name) and len(full_name) > len(base_name) else ""
            cand_keys = ([f"gr:{iid}:{sfx}"] if sfx else []) + [str(iid)]
            post = None
            for k in cand_keys:
                entries = ph.get(k)
                if not isinstance(entries, list) or not entries:
                    continue
                valid = [e for e in entries if (e.get("time") or 0) <= (exp or now + 1e9)]
                post = max(valid or entries, key=lambda e: e.get("time") or 0)
                break
            # Syndicator only refreshes at the auction house, so the ledger may already know how it ended
            done = ledger.outcome(events, iid, cname.split("-")[0], post["time"]) if post and post.get("time") else {}
            if done and sum(q for q, _ in done.values()) >= cnt:
                left_s = "ended: " + ledger.describe(done, money)
            my_price = post.get("price") if post else None
            post_t = datetime.fromtimestamp(post["time"]).strftime("%m-%d %H:%M") if post and post.get("time") else None

            u = umbral.item_price(iid, suffix=sfx, faction=fac, fallback_item_api=True)
            uh = umbral.item_history(iid, days=7, faction=fac)
            try:
                vsell = tooltip.get(iid).get("sell_price") or 0
            except Exception:
                vsell = 0

            q_tag = f" ({q_lbl})" if q_lbl else ""
            qty_tag = f" x{cnt}" if cnt > 1 else ""
            url = u["url"] if u else umbral.ITEM_URL.format(iid)
            print(f"- **{full_name}**{q_tag}{qty_tag} [{iid}] — {left_s} ({url})")
            if my_price is not None:
                print(f"  Your price: {money(my_price)}" + (f" (posted {post_t})" if post_t else ""))
            else:
                print("  Your price: unknown (not in Auctionator posting history)")
            if u:
                if u["in_house"]:
                    h_s = f"min {money(u['minp'])}, mkt {money(u['mkt'])}, {u['qty']} up"
                else:
                    h_s = "none in last hourly snapshot"
                print(f"  PvE {u['faction'].capitalize()}: {h_s} | {umbral.tsm_summary(u, money)}")
            if uh:
                lo_m = min(x[2] for x in uh if x[2])
                hi_m = max(x[2] for x in uh if x[2])
                print(f"  PvE 7d mkt range: {money(lo_m)} – {money(hi_m)} ({len(uh)} days)")
            if vsell:
                print(f"  Vendor sell: {money(vsell)}")
            flags = umbral.assess_price(my_price, u, vendor_sell=vsell)
            print(f"  Check: {'; '.join(flags)}")

    # Mention very recent postings (last 24h) that are no longer active (likely sold or cancelled)
    recent_gone = []
    for k, entries in ph.items():
        if not str(k).isdigit() or int(k) in active_ids or not isinstance(entries, list):
            continue
        latest = max(entries, key=lambda e: e.get("time") or 0)
        if latest.get("time") and now - latest["time"] < 86400:
            recent_gone.append((latest["time"], int(k), latest))
    if recent_gone:
        recent_gone.sort(reverse=True)
        print("\n## Posted in last 24h, no longer active")
        for ts_p, iid, e in recent_gone[:10]:
            u = umbral.item_price(iid, faction=fac, fallback_item_api=False)
            nm = (u or {}).get("name") or item_label(con, iid) or f"item {iid}"
            dt = datetime.fromtimestamp(ts_p).strftime("%m-%d %H:%M")
            res = {}
            for cname, _ in picked:
                for k, (n, c) in ledger.outcome(events, iid, cname.split("-")[0], ts_p).items():
                    n0, c0 = res.get(k, (0, 0))
                    res[k] = (n0 + n, c0 + c)
            end = ledger.describe(res, money) or "sold, expired or cancelled: not in TSM's ledger"
            print(f"- {nm} [{iid}] x{e.get('quantity', 1)} @ {money(e.get('price'))} (posted {dt}) — {end}")


def cmd_sales(con, p, fac=None, days=30.0, show_all=False):
    import time
    from datetime import datetime
    import char
    events = ledger.load(os.path.dirname(char.find_sv()))
    if events is None:
        return print("No TradeSkillMaster data saved yet (log in with TSM on, collect auction mail, then /snap).")
    me = (p.get("char") or "").split("-")[0].lower()
    events = [e for e in events if e["time"] >= time.time() - days * 86400
              and (show_all or e["player"].lower().split()[0] == me)]
    print(f"(TSM ledger, last {days:g} days, {'all characters' if show_all else p.get('char')}; prices are after the "
          "5% cut; dates are approximate; nothing before 2026-12-23)")
    names = {}
    for title, kind, src in (("Sold at auction", "sale", "Auction"), ("Sold another way", "sale", None),
                             ("Bought", "buy", None), ("Expired", "expired", None), ("Cancelled", "cancelled", None)):
        rows = {}
        for e in events:
            if e["kind"] != kind or (kind == "sale" and (e["source"] == "Auction") != (src == "Auction")):
                continue
            r = rows.setdefault(e["id"], [0, 0, 0])
            r[0] += e["qty"]
            r[1] += e["qty"] * e["price"]
            r[2] = max(r[2], e["time"])
        if not rows:
            continue
        priced = kind in ("sale", "buy")
        print(f"\n## {title}" + (f": {money(sum(r[1] for r in rows.values()))}" if priced else ""))
        for iid, (n, c, t) in sorted(rows.items(), key=lambda kv: (-kv[1][1], -kv[1][2])):
            u = umbral.item_price(iid, faction=fac, fallback_item_api=True)
            if iid not in names:
                names[iid] = (u or {}).get("name") or item_label(con, iid) or f"item {iid}"
            val = f" — {money(c)}" + (f" ({money(round(c / n))} each)" if n > 1 else "") if priced else ""
            avg = f"; US avg sale {money(u['avg_sale'])}" if priced and u and u.get("avg_sale") else ""
            print(f"- {names[iid]} [{iid}] x{n}{val}{avg}; last {datetime.fromtimestamp(t):%m-%d %H:%M}")


# ---------------------------------------------------------------- training / recipes / vendors

FACTION_FULL = {"A": "Alliance", "H": "Horde"}
RACE_IDS = {"Human": 1, "Orc": 2, "Dwarf": 3, "NightElf": 4, "Night Elf": 4, "Scourge": 5, "Undead": 5,
            "Tauren": 6, "Gnome": 7, "Troll": 8}


def spell_label(con, sid):
    r = con.execute("SELECT name, subtext FROM spell_names WHERE id=?", (sid,)).fetchone()
    if not r:
        return None
    return f"{r['name']} ({r['subtext']})" if r["subtext"] else r["name"]


def item_label(con, iid):
    if not iid:
        return None
    r = con.execute("SELECT name FROM items WHERE id=? UNION ALL SELECT name FROM item_names WHERE id=?", (iid, iid)).fetchone()
    return r["name"] if r else None


def names_resolved(con):
    return con.execute("SELECT count(*) FROM spell_names").fetchone()[0] > 500


def _norm_spell(label):
    """'Hunter's Mark (Rank 1)' -> ("hunter's mark", 1); 'Parry (Passive)' -> ("parry", None)."""
    import re
    m = re.match(r"^(.*?)(?: \((.*)\))?$", label or "")
    name, sub = m.group(1).strip().lower(), m.group(2) or ""
    rank = re.search(r"Rank (\d+)", sub)
    return name, int(rank.group(1)) if rank else None


def is_known(label, book):
    """Is this spell (possibly missing its rank) in the spellbook?"""
    if not book or not label:
        return False
    if label in book:
        return True
    name, rank = _norm_spell(label)
    for entry in book:
        en, er = _norm_spell(entry)
        if en == name and (rank is None and er in (None, 1) or rank == er):
            return True
    return False


def race_ok(races_json, p):
    if not races_json or not p.get("race"):
        return True
    return RACE_IDS.get(p["race"]) in json.loads(races_json)


def cmd_train(con, args, p, fac):
    cls = (args[0].upper() if args and not args[0].isdigit() else None) or p.get("class")
    if not cls:
        return print("Don't know your class; pass one: tools/db.py train hunter")
    lvl = p.get("level") or 1
    ahead = next((int(a) for a in args if a.isdigit()), 4)
    resolved = names_resolved(con)
    book = p.get("spellbook") or set()
    pets = {r["spell_id"] for r in con.execute("SELECT spell_id FROM pet_abilities WHERE class=?", (cls,))}
    rows = con.execute("SELECT * FROM class_spells WHERE class=? AND level<=? ORDER BY level, cost", (cls, lvl + ahead)).fetchall()
    ids = p.get("spell_ids") if cls == p.get("class") else None
    if ids:
        # The catalog's spell names often lack "Rank N" (GetSpellSubtext only answers for some spells), so a
        # name match would call Lesser Heal rank 2 known because rank 1 is. Match by ID instead; a rank also
        # counts as known when a higher-level spell of the same name is in the spellbook.
        by_name = {}
        for r in con.execute("SELECT c.spell_id, c.level, s.name FROM class_spells c JOIN spell_names s ON s.id=c.spell_id"
                             " WHERE c.class=?", (cls,)):
            by_name.setdefault(r["name"], []).append((r["level"], r["spell_id"]))

        def known(sid, label=None):
            if sid in ids:
                return True
            nm = con.execute("SELECT name FROM spell_names WHERE id=?", (sid,)).fetchone()
            ranks = by_name.get(nm["name"], []) if nm else []
            mine = next((lv for lv, i in ranks if i == sid), None)
            return mine is not None and any(i in ids and lv > mine for lv, i in ranks)
    else:
        def known(sid, label=None):
            return is_known(label or spell_label(con, sid), book)
    print(f"## {cls.title()} training up to level {lvl + ahead} (you are {lvl})")
    if not resolved:
        print("(Many spell names aren't resolved yet; they fill in after one /reload with the updated addon. Unnamed spells can't be checked against your spellbook until then.)")
    now_cost, shown = 0, 0
    for r in rows:
        if r["faction"] and fac and r["faction"] != FACTION_FULL.get(fac):
            continue
        if not race_ok(r["races"], p):
            continue
        label = spell_label(con, r["spell_id"]) or f"spell {r['spell_id']}"
        if known(r["spell_id"], label):
            continue  # already known
        if resolved and r["level"] < lvl - 10:
            continue  # very old ranks you probably skipped on purpose; still listed in the trainer
        reqs = ""
        if r["required_ids"]:
            missing = [spell_label(con, i) or f"spell {i}" for i in json.loads(r["required_ids"]) if not known(i)]
            if missing and resolved:
                reqs = f" (needs {', '.join(missing)})"
        if r["required_talent"]:
            reqs += f" (needs talent {spell_label(con, r['required_talent']) or r['required_talent']})"
        tag = " [pet trainer]" if r["spell_id"] in pets else ""
        when = "NOW" if r["level"] <= lvl else f"lvl {r['level']}"
        if r["level"] <= lvl and not reqs:
            now_cost += r["cost"] or 0
        print(f"- {when}: {label}{tag}, {money(r['cost'])}{reqs}  [spell {r['spell_id']}]")
        shown += 1
    qs = con.execute("SELECT * FROM quest_spells WHERE class=? AND level<=?", (cls, lvl + ahead)).fetchall()
    qs = [q for q in qs if race_ok(q["races"], p)]
    if qs:
        print("- Learned from quests:")
        for q in qs:
            label = spell_label(con, q["spell_id"]) or f"spell {q['spell_id']}"
            if known(q["spell_id"], label):
                continue
            qids = json.loads(q["quests"] or "[]")
            qn = "; ".join(f"{(con.execute('SELECT name FROM quests WHERE id=?', (i,)).fetchone() or {'name': '?'})['name']} [{i}]"
                           + (" (done)" if i in p.get("completed", ()) else "") for i in qids)
            print(f"  - {label} (lvl {q['level']}, {zone_name(con, q['area'])}): quest {qn}")
    if shown == 0:
        print("- Nothing new in range.")
    print(f"\nCost of everything learnable right now: {money(now_cost)} (you have {money(p.get('money'))})" if now_cost else "")


def cmd_weapons(con, p, fac):
    cls = p.get("class")
    book = p.get("spellbook") or set()
    print(f"## Weapon skills{' for ' + cls.title() if cls else ''} (trainers for {FACTION_FULL.get(fac, 'both factions')})")
    for w in con.execute("SELECT * FROM weapon_skills ORDER BY name"):
        if cls and cls not in json.loads(w["classes"]):
            continue
        trainers = con.execute("SELECT * FROM weapon_trainers WHERE skill_id=? AND (? IS NULL OR faction=?)",
                               (w["skill_id"], FACTION_FULL.get(fac), FACTION_FULL.get(fac))).fetchall()
        where = "; ".join(f"{t['name']} ({zone_name(con, t['zone_id'])} {t['x']}, {t['y']})" for t in trainers) or "no trainer listed"
        known = " (known)" if w["name"] in book else ""
        extra = f", requires level {w['level']}" if w["level"] else ""
        cost = f", {money(w['cost'])}" if w["cost"] else ""
        print(f"- {w['name']}{known}{extra}{cost}: {where}")
    print("\n(Costs aren't in WhatsTraining's data except Polearms; open the trainer once and `tools/db.py trainer <name>` will show real prices.)")


def cmd_recipes(con, args, p, fac):
    nums = [int(a) for a in args if a.isdigit()]
    prof = " ".join(a for a in args if not a.isdigit())
    r = con.execute("SELECT profession_id, profession FROM recipes WHERE profession LIKE ? LIMIT 1", (f"%{prof}%",)).fetchone()
    if not r:
        return print(f"Unknown profession {prof!r}")
    rank = (p.get("skills") or {}).get(r["profession"])
    lo, hi = (nums + [None, None])[:2]
    if lo is None:
        lo, hi = (max(1, rank - 10), rank + 25) if rank is not None else (1, 300)
    elif hi is None:
        lo, hi = lo, lo + 25
    print(f"## {r['profession']} recipes, skill {lo}-{hi}" + (f" (you have {rank})" if rank is not None else ""))
    for x in con.execute("SELECT * FROM recipes WHERE profession_id=? AND skill BETWEEN ? AND ? ORDER BY skill", (r["profession_id"], lo, hi)):
        name = spell_label(con, x["spell_id"]) or item_label(con, x["creates"]) or f"spell {x['spell_id']}"
        src = x["sources"] or "trainer"
        bits = [f"[{x['skill']}] {name}", f"from {src}"]
        if x["cost"]:
            bits.append(money(x["cost"]))
        if x["teach"]:
            bits.append(f"recipe item {item_label(con, x['teach']) or x['teach']} [{x['teach']}]")
        if x["vendors"]:
            vs = [v for v in json.loads(x["vendors"]) if not v.get("faction") or not fac or v["faction"] == FACTION_FULL.get(fac)]
            if vs:
                bits.append("sold by " + "; ".join(
                    f"{(con.execute('SELECT name FROM npcs WHERE id=?', (v['npc'],)).fetchone() or {'name': '?'})['name']} ({spawn_str(con, 'npc_spawns', 'npc_id', v['npc'], 1)})" for v in vs))
        if x["quests"]:
            qs = [q for q in json.loads(x["quests"]) if not q.get("faction") or not fac or q["faction"] == FACTION_FULL.get(fac)]
            if qs:
                bits.append("quest " + "; ".join(f"{(con.execute('SELECT name FROM quests WHERE id=?', (q['id'],)).fetchone() or {'name': '?'})['name']} [{q['id']}]" for q in qs[:2]))
        if x["reputation"]:
            bits.append("needs reputation")
        print("- " + ", ".join(bits))


def find_seen(con, table, q):
    if str(q).isdigit():
        return con.execute(f"SELECT * FROM {table} WHERE npc_id=?", (int(q),)).fetchall()
    return con.execute(f"SELECT * FROM {table} WHERE name LIKE ? ORDER BY length(name)", (f"%{q}%",)).fetchall()


def cmd_vendor(con, q, p):
    rows = find_seen(con, "vendors_seen", q)
    if not rows:
        print(f"Haven't recorded {q!r}'s inventory yet (open their shop once with the updated addon). Questie's partial data:\n")
        return cmd_npc(con, q, p)
    for v in rows[:3]:
        print(f"## {v['name']} [npc {v['npc_id']}]: {v['zone']} / {v['subzone']} ({v['x']}, {v['y']}), recorded {v['seen_at']}")
        for it in con.execute("SELECT * FROM vendor_items WHERE npc_id=?", (v["npc_id"],)):
            stock = f", {it['available']} in stock" if it["available"] not in (None, -1) else ""
            stack = f" per {it['stack']}" if it["stack"] and it["stack"] > 1 else ""
            alt = f" + {it['costs']}" if it["costs"] else ""
            print(f"- {it['name']} [{it['item_id']}]: {money(it['price'])}{stack}{alt}{stock}")


def cmd_sells(con, q, p, fac, show_all=False, limit=15):
    iid, name, others = resolve_item(con, q)
    if iid is None:
        return print(f"No item matching {q!r} in local data; pass the item ID (from Wowhead Forever) to ask warcraftdb.")
    vendors, wc_ok, hidden = vendors_for(con, iid, p, fac)
    print(f"## Who sells {name} [item {iid}]")
    if others:
        print("(Other matches: " + "; ".join(f"{n} [{i}]" for i, n in others[:8]) + "; pass an ID to pick one)")
    if not wc_ok:
        print("(warcraftdb unreachable and not cached: local data only, which misses many vendors)")
    if not vendors:
        return print("- No vendor sells it" + (" (warcraftdb has none)" if wc_ok else "") +
                     "; probably a drop/quest/crafted item, see `tools/db.py item`.")
    if p.get("zone") and p.get("x") is not None:
        print(f"Nearest first, straight-line distance from your snapshot position ({p['zone']} {p['x']}, {p['y']}).")
    stack = item_stack(con, iid)
    print("Prices: 'in game' is what the shop charged you; others are warcraftdb's listed price, before reputation discount"
          + ("." if stack else ", per purchase (stack size is unknown until you open a shop that sells it)."))
    shown = vendors if show_all else vendors[:limit]
    for v in shown:
        print(vendor_line(v, stack, wc_ok))
    if len(vendors) > len(shown):
        print(f"(+{len(vendors) - len(shown)} farther away; --all lists them)")
    if hidden:
        print(f"({hidden} vendor(s) of the other faction hidden; --faction A|H to switch)")


def cmd_trainer(con, q, p):
    rows = find_seen(con, "trainers_seen", q)
    if not rows:
        print(f"Haven't recorded {q!r}'s training list yet (open their trainer window once with the updated addon).")
        wt = con.execute("SELECT ws.name FROM weapon_trainers wt JOIN weapon_skills ws ON ws.skill_id=wt.skill_id WHERE wt.name LIKE ? OR wt.npc_id=?",
                         (f"%{q}%", int(q) if str(q).isdigit() else -1)).fetchall()
        if wt:
            print("WhatsTraining says they teach: " + ", ".join(r["name"] for r in wt))
        return
    for t in rows[:2]:
        print(f"## {t['name']} [npc {t['npc_id']}]: {t['zone']} ({t['x']}, {t['y']}), recorded {t['seen_at']}")
        chars = [r["char"] for r in con.execute("SELECT DISTINCT char FROM trainer_services WHERE npc_id=?", (t["npc_id"],))]
        ch = p.get("char") if p.get("char") in chars else (chars[0] if chars else None)
        group = None
        for s in con.execute("SELECT * FROM trainer_services WHERE npc_id=? AND char=? ORDER BY rowid", (t["npc_id"], ch)):
            if s["grp"] != group:
                group = s["grp"]
                if group:
                    print(f"### {group}")
            status = {"available": "CAN LEARN", "unavailable": "not yet", "used": "known"}.get(s["status"], s["status"])
            req = f", lvl {s['level']}" if s["level"] else ""
            req += f", {s['skill']} {s['skill_rank']}" if s["skill"] else ""
            print(f"- {s['name']}{' (' + s['rank'] + ')' if s['rank'] else ''}: {money(s['cost'])}{req} [{status}]")
        print(f"(status as of {ch})")


def main(argv):
    fac = None
    show_all = "--all" in argv
    argv = [a for a in argv if a != "--all"]
    if "--faction" in argv:
        i = argv.index("--faction")
        fac = argv[i + 1][:1].upper()
        del argv[i : i + 2]
    if not argv:
        sys.exit(__doc__)
    con = connect()
    p = player()
    fac = fac or p.get("faction")
    cmd, rest = argv[0], argv[1:]
    q = " ".join(rest)
    if cmd == "npc":
        cmd_npc(con, q, p)
    elif cmd == "find":
        cmd_find(con, rest[0], " ".join(rest[1:]) or None, p, fac)
    elif cmd == "near":
        cmd_near(con, rest, p, fac)
    elif cmd == "mobs":
        cmd_mobs(con, rest, p, fac)
    elif cmd == "quest":
        cmd_quest(con, q, p)
    elif cmd == "quests-in":
        cmd_quests_in(con, rest, p, fac, show_all)
    elif cmd == "item":
        cmd_item(con, q, p)
    elif cmd == "ah":
        cmd_ah(con, q, p, fac)
    elif cmd == "listings":
        cmd_listings(con, p, fac, show_all)
    elif cmd == "sales":
        cmd_sales(con, p, fac, float(rest[0]) if rest else 30.0, show_all)
    elif cmd == "train":
        cmd_train(con, rest, p, fac)
    elif cmd == "weapons":
        cmd_weapons(con, p, fac)
    elif cmd == "recipes":
        cmd_recipes(con, rest, p, fac)
    elif cmd == "vendor":
        cmd_vendor(con, q, p)
    elif cmd == "sells":
        cmd_sells(con, q, p, fac, show_all)
    elif cmd == "trainer":
        cmd_trainer(con, q, p)
    elif cmd == "sql":
        for r in con.execute(q):
            print(dict(r))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

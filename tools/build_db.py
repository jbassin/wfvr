#!/usr/bin/env python3
"""Build data/wow.sqlite from the QuestieDB addon (NPCs, quests, items, objects, spawns)
and Auctionator's price database. tools/db.py calls this automatically when sources change.

QuestieDB stores its data as base64 CBOR in the TOC's `## X-...` metadata lines.
"""
import base64
import json
import os
import re
import sqlite3
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cbor  # noqa: E402
from char import LUA, WOW  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "wow.sqlite")
ADDONS = os.path.join(WOW, "Interface", "AddOns")
QDB = os.path.join(ADDONS, "QuestieDB")
QDB_TOC = os.path.join(QDB, "QuestieDB_Forever.toc")
ZONES_LUA = os.path.join(QDB, "src", "corrections", "enum", "zones.lua")
UIMAP_LUA = os.path.join(QDB, "support", "Forever", "Zones", "uiMapIdToAreaId.lua")
# Base quest XP, {questLevel, xp}, in .toc load order: the Classic table, then values observed by
# QuestieTrace in Forever itself, which override it (and cover most of Forever's new quests).
XP_DIR = os.path.join(QDB, "support", "Forever", "QuestXP")
XP_FILES = (("classic", os.path.join(XP_DIR, "xpDB-classic.lua")), ("trace", os.path.join(XP_DIR, "xpDB-traces.lua")))


def auctionator_path():
    acct = os.path.join(WOW, "WTF", "Account")
    for a in sorted(os.listdir(acct)):
        p = os.path.join(acct, a, "SavedVariables", "Auctionator.lua")
        if os.path.exists(p):
            return p
    return None


WT_DIR = os.path.join(ADDONS, "WhatsTraining")


def snapshot_path():
    acct = os.path.join(WOW, "WTF", "Account")
    for a in sorted(os.listdir(acct)):
        p = os.path.join(acct, a, "SavedVariables", "ClaudeSnapshot.lua")
        if os.path.exists(p):
            return p
    return None


def wt_files():
    out = []
    for sub in ("Classes/Camelot", "Crafting/Recipes/Camelot", "Classes"):
        d = os.path.join(WT_DIR, sub)
        if os.path.isdir(d):
            out += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".lua")]
    return out


def sources():
    """Inputs that need a full rebuild when they change."""
    return [p for p in [QDB_TOC, auctionator_path()] + [f for _, f in XP_FILES if os.path.exists(f)] + wt_files() if p]


def snapshot_sources():
    """Inputs refreshed cheaply (ClaudeSnapshot catalog, AutoBiographer spell names)."""
    return [p for p in (snapshot_path(),) if p]


# ---------------------------------------------------------------- helpers

def norm(v):
    """bytes -> str recursively; CBOR maps keyed 1..n -> lists."""
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        d = {norm(k): norm(x) for k, x in v.items()}
        if d and all(isinstance(k, int) for k in d) and sorted(d) == list(range(1, len(d) + 1)):
            return [d[k] for k in range(1, len(d) + 1)]
        return d
    return v


def as_items(v):
    """{zone: [...]} that might have come out as a list -> (key, value) pairs."""
    if isinstance(v, dict):
        return v.items()
    if isinstance(v, list):
        return ((i + 1, x) for i, x in enumerate(v))
    return ()


class Store:
    def __init__(self, toc):
        self.meta = {}
        with open(toc, encoding="utf-8") as f:
            for line in f:
                if line.startswith("## X-"):
                    k, _, v = line[3:].partition(":")
                    self.meta[k.strip()] = v.strip()

    def raw(self, key):
        v = self.meta.get(key)
        if v and v.startswith("~") and v.endswith("~"):
            v = "".join(self.meta[f"{key}-{i}"] for i in range(1, int(v[1:-1]) + 1))
        return v

    def ids(self, ent):
        raw = base64.b64decode(self.raw(f"X-{ent}-IDS"))
        return norm(cbor.loads(zlib.decompress(raw)))

    def field(self, ent, id_, f):
        s = self.raw(f"X-{ent}-{id_}-{f}")
        return norm(cbor.loads(base64.b64decode(s))) if s else None

    def row(self, ent, id_, table_fields):
        """Scalar row merged with any present table fields -> {fieldIndex: value}."""
        s = self.raw(f"X-{ent}-{id_}-S")
        if not s:
            return None
        row = cbor.loads(base64.b64decode(s))
        if isinstance(row, list):  # sequence-shaped Lua table serialised as a CBOR array
            row = {i + 1: v for i, v in enumerate(row)}
        presence = row.pop(b"p", 0) or 0
        row = {k: norm(v) for k, v in row.items() if isinstance(k, int)}
        for f in table_fields:
            if presence >> (f - 1) & 1:
                row[f] = self.field(ent, id_, f)
        return row


# ---------------------------------------------------------------- schema

# Bump when SCHEMA changes so tools/db.py rebuilds an existing database even if no source changed.
SCHEMA_VERSION = 2


def schema_current(db_path=None):
    try:
        con = sqlite3.connect(db_path or DB_PATH)
        row = con.execute("SELECT v FROM meta WHERE k='schema_version'").fetchone()
        con.close()
        return row is not None and row[0] == str(SCHEMA_VERSION)
    except sqlite3.Error:
        return False

SCHEMA = """
CREATE TABLE zones(id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE uimap(uimap_id INTEGER PRIMARY KEY, area_id INTEGER);
CREATE TABLE npcs(id INTEGER PRIMARY KEY, name TEXT, subname TEXT, min_level INT, max_level INT, rank INT,
                  zone_id INT, faction TEXT, flags INT, faction_template INT);
CREATE TABLE npc_spawns(npc_id INT, zone_id INT, x REAL, y REAL);
CREATE TABLE objects(id INTEGER PRIMARY KEY, name TEXT, zone_id INT);
CREATE TABLE object_spawns(object_id INT, zone_id INT, x REAL, y REAL);
CREATE TABLE quests(id INTEGER PRIMARY KEY, name TEXT, req_level INT, level INT, races INT, classes INT,
                    objectives_text TEXT, zone_or_sort INT, next_quest INT, pre_single TEXT, pre_group TEXT,
                    source_item INT, required_skill TEXT, breadcrumb_for INT, rep_reward TEXT, raw TEXT);
CREATE TABLE quest_xp(quest_id INTEGER PRIMARY KEY, level INT, xp INT, source TEXT); -- base XP; source classic|trace
CREATE TABLE quest_givers(quest_id INT, role TEXT, kind TEXT, giver_id INT); -- role start|end, kind npc|object|item
CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT, ilvl INT, req_level INT, class INT, subclass INT,
                   start_quest INT, teaches_spell INT);
CREATE TABLE item_sources(item_id INT, kind TEXT, source_id INT); -- kind npc_drop|object_drop|item_drop|vendor|quest_reward|quest_objective|quest_source_item
CREATE TABLE ah_prices(item_key TEXT PRIMARY KEY, item_id INT, min_price INT, last_day INT, available INT, history TEXT);
CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE class_spells(class TEXT, level INT, spell_id INT, cost INT, required_ids TEXT, required_talent INT,
                          faction TEXT, races TEXT, raw TEXT);
CREATE TABLE pet_abilities(class TEXT, spell_id INT);
CREATE TABLE quest_spells(class TEXT, spell_id INT, level INT, area INT, races TEXT, quests TEXT);
CREATE TABLE weapon_skills(skill_id INTEGER PRIMARY KEY, name TEXT, level INT, cost INT, classes TEXT);
CREATE TABLE weapon_trainers(skill_id INT, npc_id INT, name TEXT, faction TEXT, zone_id INT, x REAL, y REAL);
CREATE TABLE recipes(profession_id INT, profession TEXT, spell_id INT, skill INT, creates INT, teach INT,
                     sources TEXT, cost INT, bound INT, quests TEXT, vendors TEXT, reputation TEXT, raw TEXT);
"""

SNAPSHOT_SCHEMA = """
CREATE TABLE IF NOT EXISTS spell_names(id INTEGER PRIMARY KEY, name TEXT, subtext TEXT);
CREATE TABLE IF NOT EXISTS item_names(id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE IF NOT EXISTS vendors_seen(npc_id INTEGER PRIMARY KEY, name TEXT, zone TEXT, subzone TEXT, x REAL, y REAL,
                                        seen_at TEXT, seen_by TEXT);
CREATE TABLE IF NOT EXISTS vendor_items(npc_id INT, item_id INT, name TEXT, price INT, stack INT, available INT, costs TEXT);
CREATE TABLE IF NOT EXISTS trainers_seen(npc_id INTEGER PRIMARY KEY, name TEXT, zone TEXT, subzone TEXT, x REAL, y REAL,
                                         seen_at TEXT, title TEXT, tradeskill INT);
CREATE TABLE IF NOT EXISTS trainer_services(npc_id INT, char TEXT, char_level INT, seen_at TEXT, name TEXT, rank TEXT,
                                            status TEXT, cost INT, level INT, skill TEXT, skill_rank INT, spell_id INT, grp TEXT);
"""
SCHEMA += SNAPSHOT_SCHEMA

INDEXES = """
CREATE INDEX i_npc_name ON npcs(name COLLATE NOCASE);
CREATE INDEX i_npc_spawn ON npc_spawns(npc_id); CREATE INDEX i_npc_spawn_zone ON npc_spawns(zone_id);
CREATE INDEX i_obj_spawn ON object_spawns(object_id);
CREATE INDEX i_quest_name ON quests(name COLLATE NOCASE);
CREATE INDEX i_qg_q ON quest_givers(quest_id); CREATE INDEX i_qg_g ON quest_givers(kind, giver_id);
CREATE INDEX i_item_name ON items(name COLLATE NOCASE);
CREATE INDEX i_is_item ON item_sources(item_id); CREATE INDEX i_is_src ON item_sources(kind, source_id);
CREATE INDEX i_ah_item ON ah_prices(item_id);
"""


def zone_names():
    out = {}
    for name, zid in re.findall(r"^\s*([A-Z0-9_]+)\s*=\s*(\d+)\s*,", open(ZONES_LUA, encoding="utf-8").read(), re.M):
        out.setdefault(int(zid), name.replace("_", " ").title().replace("'S ", "'s "))
    return out


def spawns(v):
    for zone, pts in as_items(v):
        for p in pts or []:
            if isinstance(p, list) and len(p) >= 2 and p[0] is not None:
                yield int(zone), p[0], p[1]


def build_questie(con):
    st = Store(QDB_TOC)
    con.executemany("INSERT INTO zones VALUES (?,?)", zone_names().items())
    if os.path.exists(UIMAP_LUA):
        pairs = {int(a): int(b) for a, b in re.findall(r"\[(\d+)\]\s*=\s*(\d+)", open(UIMAP_LUA, encoding="utf-8").read())}
        con.executemany("INSERT OR REPLACE INTO uimap VALUES (?,?)", pairs.items())

    for nid in st.ids("Npc"):
        r = st.row("Npc", nid, (7, 8, 10, 11))
        if not r:
            continue
        con.execute("INSERT INTO npcs VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (nid, r.get(1), r.get(14), r.get(4), r.get(5), r.get(6), r.get(9), r.get(13), r.get(15), r.get(12)))
        con.executemany("INSERT INTO npc_spawns VALUES (?,?,?,?)", ((nid, z, x, y) for z, x, y in spawns(r.get(7))))
        for role, f in (("start", 10), ("end", 11)):
            con.executemany("INSERT INTO quest_givers VALUES (?,?,?,?)", ((q, role, "npc", nid) for q in r.get(f) or []))

    for oid in st.ids("Object"):
        r = st.row("Object", oid, (2, 3, 4, 7))
        if not r:
            continue
        con.execute("INSERT INTO objects VALUES (?,?,?)", (oid, r.get(1), r.get(5)))
        con.executemany("INSERT INTO object_spawns VALUES (?,?,?,?)", ((oid, z, x, y) for z, x, y in spawns(r.get(4))))
        for role, f in (("start", 2), ("end", 3)):
            con.executemany("INSERT INTO quest_givers VALUES (?,?,?,?)", ((q, role, "object", oid) for q in r.get(f) or []))

    quest_tables = (2, 3, 8, 9, 10, 12, 13, 14, 15, 16, 18, 19, 20, 21, 26, 28, 29, 35)
    for qid in st.ids("Quest"):
        r = st.row("Quest", qid, quest_tables)
        if not r:
            continue
        objectives_text = r.get(8)
        if isinstance(objectives_text, list):
            objectives_text = " ".join(str(x) for x in objectives_text if x)
        con.execute("INSERT INTO quests VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            qid, r.get(1), r.get(4), r.get(5), r.get(6), r.get(7), objectives_text, r.get(17), r.get(22),
            json.dumps(r.get(13)) if r.get(13) else None, json.dumps(r.get(12)) if r.get(12) else None,
            r.get(11), json.dumps(r.get(18)) if r.get(18) else None, r.get(27),
            json.dumps(r.get(26)) if r.get(26) else None, json.dumps({k: v for k, v in r.items()}, default=str)))
        # objectives: {1 creatures, 2 objects, 3 items: [[itemId, text], ...], ...}; also
        # requiredSourceItems (21). Indexed so `db.py item` can say which quests need an item.
        needed = set()
        obj = r.get(10)
        items_obj = (obj.get(3) or obj.get("3")) if isinstance(obj, dict) else (obj[2] if isinstance(obj, list) and len(obj) > 2 else None)
        for o in items_obj or []:
            iid = o[0] if isinstance(o, list) and o else o
            if isinstance(iid, int):
                needed.add(iid)
        con.executemany("INSERT INTO item_sources VALUES (?,?,?)", ((i, "quest_objective", qid) for i in needed))
        con.executemany("INSERT INTO item_sources VALUES (?,?,?)",
                        ((i, "quest_source_item", qid) for i in (r.get(21) or []) if isinstance(i, int) and i not in needed))
        # startedBy / finishedBy: [npcIds, objectIds, itemIds]; NPC/object givers are also
        # recorded from the NPC/object side, so only add item starters here.
        for role, f in (("start", 2), ("end", 3)):
            g = r.get(f) or []
            if len(g) > 2:
                con.executemany("INSERT INTO quest_givers VALUES (?,?,?,?)", ((qid, role, "item", i) for i in g[2] or []))

    for iid in st.ids("Item"):
        r = st.row("Item", iid, (2, 3, 4, 6, 14, 15))
        if not r:
            continue
        con.execute("INSERT INTO items VALUES (?,?,?,?,?,?,?,?)",
                    (iid, r.get(1), r.get(9), r.get(10), r.get(12), r.get(13), r.get(5), r.get(16)))
        for kind, f in (("npc_drop", 2), ("object_drop", 3), ("item_drop", 4), ("quest_reward", 6), ("vendor", 14)):
            con.executemany("INSERT INTO item_sources VALUES (?,?,?)", ((iid, kind, s) for s in r.get(f) or []))
    con.execute("INSERT INTO meta VALUES ('questiedb_version', ?)", (st.meta.get("X-BUILD-COMMIT", "?"),))
    build_quest_xp(con)
    con.execute("INSERT INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))


def build_quest_xp(con):
    xp = {}
    for source, path in XP_FILES:
        if not os.path.exists(path):
            continue
        # classic: "  [2] = {30, 2450}, -- ..."; traces: "QuestXP.db[2] = {30, 2450}"
        for qid, lvl, val in re.findall(r"^\s*(?:QuestXP\.db)?\[(\d+)\]\s*=\s*\{(-?\d+),\s*(-?\d+)\}",
                                        open(path, encoding="utf-8").read(), re.M):
            xp[int(qid)] = (int(lvl), int(val), source)
    con.executemany("INSERT INTO quest_xp VALUES (?,?,?,?)", ((q, *v) for q, v in xp.items()))


# ---------------------------------------------------------------- auctionator

def lua_string_bytes(b, j, with_end=False):
    """Read a Lua quoted string's raw bytes starting just after the opening quote.

    with_end=True also returns the index of the closing quote."""
    out = bytearray()
    while b[j] != 0x22:
        c = b[j]
        if c == 0x5C:
            n = b[j + 1]
            if 0x30 <= n <= 0x39:
                k = re.match(rb"\d{1,3}", b[j + 1 : j + 4]).group()
                out.append(int(k))
                j += 1 + len(k)
                continue
            out.append({0x6E: 10, 0x72: 13, 0x74: 9}.get(n, n))
            j += 2
            continue
        out.append(c)
        j += 1
    return (bytes(out), j) if with_end else bytes(out)


def auctionator_realms(b, start, end):
    """Yield (realm, {item key: price record}) from AUCTIONATOR_PRICE_DATABASE.

    Older Auctionator saved each realm as one CBOR string: ["Realm"] = "...".
    Newer versions (seen 2026-12-01) save a table of CBOR chunks of up to 10,000
    keys each: ["Realm"] = { "...", "...", ["serialized"] = true, }.
    """
    for m in re.finditer(rb'\n\["([^"]+)"\] = ([{"])', b[start:end]):
        realm = m.group(1).decode()
        j = start + m.end()
        if m.group(2) == b'"':
            yield realm, norm(cbor.loads(lua_string_bytes(b, j)))
            continue
        data = {}
        while True:
            while b[j] in b" \t\r\n,":
                j += 1
            if b[j] == 0x22:  # a chunk string
                s, j = lua_string_bytes(b, j + 1, with_end=True)
                data.update(norm(cbor.loads(s)))
                j += 1
            elif b[j] == 0x5B:  # ["serialized"] = true
                j = b.index(b"\n", j)
            else:  # closing brace
                break
        yield realm, data


def build_auctionator(con):
    p = auctionator_path()
    if not p:
        return
    b = open(p, "rb").read()
    start = b.find(b"AUCTIONATOR_PRICE_DATABASE = {")
    if start < 0:
        return
    end = b.find(b"\nAUCTIONATOR_", start + 10)
    seg_end = end if end > 0 else len(b)
    realms = []
    for realm, data in auctionator_realms(b, start, seg_end):
        realms.append(realm)
        for key, v in data.items():
            if not isinstance(v, dict):
                continue
            hist = {int(d): {"high": h, "low": as_dict(v.get("l")).get(d), "avail": as_dict(v.get("a")).get(d)}
                    for d, h in as_dict(v.get("h")).items()}
            last = max(hist) if hist else None
            item_id = int(key) if key.isdigit() else (int(re.search(r"(\d+)", key).group(1)) if re.search(r"\d", key) else None)
            con.execute("INSERT OR REPLACE INTO ah_prices VALUES (?,?,?,?,?,?)",
                        (key, item_id, v.get("m"), last, hist.get(last, {}).get("avail") if last else None, json.dumps(hist)))
    scan = re.search(rb'TimeOfLastBrowseScan"\] = (\d+)', b)
    con.execute("INSERT OR REPLACE INTO meta VALUES ('ah_realms', ?)", (",".join(realms),))
    if scan:
        con.execute("INSERT OR REPLACE INTO meta VALUES ('ah_last_full_scan', ?)", (scan.group(1).decode(),))


def as_dict(v):
    if isinstance(v, list):
        return {str(i + 1): x for i, x in enumerate(v)}
    return {str(k): x for k, x in (v or {}).items()}


# ---------------------------------------------------------------- WhatsTraining

WEAPON_NAMES = {196: "One-Handed Axes", 197: "Two-Handed Axes", 198: "One-Handed Maces", 199: "Two-Handed Maces",
                200: "Polearms", 201: "One-Handed Swords", 202: "Two-Handed Swords", 227: "Staves", 264: "Bows",
                266: "Guns", 1180: "Daggers", 2567: "Thrown", 5011: "Crossbows", 15590: "Fist Weapons"}
PROFESSIONS = {129: "First Aid", 164: "Blacksmithing", 165: "Leatherworking", 171: "Alchemy", 182: "Herbalism",
               185: "Cooking", 186: "Mining", 197: "Tailoring", 202: "Engineering", 333: "Enchanting",
               356: "Fishing", 393: "Skinning"}


def wt_export():
    import subprocess
    out = subprocess.run([LUA, os.path.join(ROOT, "tools", "wt_export.lua"), WT_DIR],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def build_whatstraining(con):
    if not os.path.isdir(WT_DIR):
        return
    d = wt_export()
    j = lambda v: json.dumps(v) if v not in (None, [], {}) else None  # noqa: E731
    for cls, c in d["classes"].items():
        for lvl, spells in (c.get("spellsByLevel") or {}).items():
            for sp in spells:
                con.execute("INSERT INTO class_spells VALUES (?,?,?,?,?,?,?,?,?)", (
                    cls, int(lvl), sp["id"], sp.get("cost"), j(sp.get("requiredIds")), sp.get("requiredTalentId"),
                    sp.get("faction"), j(sp.get("races") or ([sp["race"]] if sp.get("race") else None)), json.dumps(sp)))
        con.executemany("INSERT INTO pet_abilities VALUES (?,?)", ((cls, int(k)) for k in (c.get("petAbilityIds") or {})))
    for cls, spells in (d.get("questSpells") or {}).items():
        for sid, entries in spells.items():
            for e in entries:
                con.execute("INSERT INTO quest_spells VALUES (?,?,?,?,?,?)", (
                    cls, int(sid), e.get("level"), e.get("area") or (e.get("areas") or [None])[0], j(e.get("races")), j(e.get("quests"))))
    for sid, w in d["weapons"].items():
        sid = int(sid)
        con.execute("INSERT INTO weapon_skills VALUES (?,?,?,?,?)", (
            sid, WEAPON_NAMES.get(sid, str(sid)), w.get("level"), w.get("cost"), json.dumps(sorted((w.get("classes") or {}).keys()))))
        for fac, trainers in (w.get("trainers") or {}).items():
            for t in trainers:
                con.execute("INSERT INTO weapon_trainers VALUES (?,?,?,?,?,?,?)", (sid, t.get("npc"), t.get("name"), fac, t.get("zone"), t.get("x"), t.get("y")))
    for pid, recipes in d["recipes"].items():
        pid = int(pid)
        for r in recipes:
            con.execute("INSERT INTO recipes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                pid, PROFESSIONS.get(pid, str(pid)), r.get("spell"), r.get("skill"), r.get("creates"), r.get("teach"),
                ",".join(r.get("source") or []), r.get("cost"), 1 if r.get("bound") else 0,
                j(r.get("quests")), j(r.get("vendors")), j(r.get("reputation")), json.dumps(r)))
    con.execute("CREATE INDEX IF NOT EXISTS i_cs ON class_spells(class, level)")
    con.execute("CREATE INDEX IF NOT EXISTS i_rec ON recipes(profession_id, skill)")


# ---------------------------------------------------------------- ClaudeSnapshot catalog (fast refresh)

def build_snapshot(con):
    from char import Parser
    for t in ("spell_names", "item_names", "vendors_seen", "vendor_items", "trainers_seen", "trainer_services"):
        con.execute(f"DELETE FROM {t}")
    # AutoBiographer's spell catalog: a fallback source of spell names
    try:
        import bio
        d, _ = bio.load(None)
        for sid, sp in bio.as_dict(d.get("AUTOBIOGRAPHER_CATALOGS_CHAR", {}).get("SpellCatalog")).items():
            if sp.get("Name"):
                con.execute("INSERT OR REPLACE INTO spell_names VALUES (?,?,?)",
                            (int(sid), sp["Name"], f"Rank {sp['Rank']}" if sp.get("Rank") else None))
    except (SystemExit, Exception):
        pass
    p = snapshot_path()
    if not p:
        return
    with open(p, encoding="utf-8", errors="replace") as f:
        db = Parser(f.read()).assignments().get("ClaudeSnapshotDB", {})
    for sid, v in as_items(db.get("_spellNames")):
        v = v if isinstance(v, list) else [v.get(1), v.get(2)] if isinstance(v, dict) else [v]
        con.execute("INSERT OR REPLACE INTO spell_names VALUES (?,?,?)", (int(sid), v[0], v[1] if len(v) > 1 else None))
    for iid, name in as_items(db.get("_itemNames")):
        con.execute("INSERT OR REPLACE INTO item_names VALUES (?,?)", (int(iid), name))
    for npc, v in as_items(db.get("_vendors")):
        con.execute("INSERT OR REPLACE INTO vendors_seen VALUES (?,?,?,?,?,?,?,?)", (
            int(npc), v.get("name"), v.get("zone"), v.get("subzone"), v.get("x"), v.get("y"), v.get("seenAt"), v.get("seenBy")))
        for it in v.get("items") or []:
            con.execute("INSERT INTO vendor_items VALUES (?,?,?,?,?,?,?)", (
                int(npc), it.get("id"), it.get("name"), it.get("price"), it.get("stack"), it.get("available"),
                json.dumps(it["costs"]) if it.get("costs") else None))
    for npc, v in as_items(db.get("_trainers")):
        con.execute("INSERT OR REPLACE INTO trainers_seen VALUES (?,?,?,?,?,?,?,?,?)", (
            int(npc), v.get("name"), v.get("zone"), v.get("subzone"), v.get("x"), v.get("y"), v.get("seenAt"),
            v.get("title"), 1 if v.get("tradeskill") else 0))
        for ch, cv in as_items(v.get("byChar")):
            for sv in cv.get("services") or []:
                con.execute("INSERT INTO trainer_services VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                    int(npc), ch, cv.get("level"), cv.get("seenAt"), sv.get("name"), sv.get("rank"), sv.get("status"),
                    sv.get("cost"), sv.get("level"), sv.get("skill"), sv.get("skillRank"), sv.get("spellId"), sv.get("group")))


def refresh_snapshot():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SNAPSHOT_SCHEMA)
    build_snapshot(con)
    con.commit()
    con.close()
    os.utime(DB_PATH)


def build(quiet=False):
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    tmp = DB_PATH + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    if not quiet:
        print("Decoding QuestieDB...", file=sys.stderr)
    build_questie(con)
    if not quiet:
        print("Decoding Auctionator prices...", file=sys.stderr)
    build_auctionator(con)
    if not quiet:
        print("Exporting WhatsTraining...", file=sys.stderr)
    build_whatstraining(con)
    build_snapshot(con)
    con.executescript(INDEXES)
    con.commit()
    con.close()
    os.replace(tmp, DB_PATH)


if __name__ == "__main__":
    build()
    con = sqlite3.connect(DB_PATH)
    for t in ("npcs", "npc_spawns", "objects", "quests", "quest_xp", "quest_givers", "items", "item_sources", "ah_prices", "zones",
              "uimap", "class_spells", "quest_spells", "weapon_trainers", "recipes", "spell_names", "item_names",
              "vendors_seen", "vendor_items", "trainers_seen", "trainer_services"):
        print(t, con.execute(f"SELECT count(*) FROM {t}").fetchone()[0])

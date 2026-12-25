#!/usr/bin/env python3
"""Rank gear upgrades on the AH for my character, by slot.

Usage:
  tools/upgrades.py                    # every slot, items I can use now
  tools/upgrades.py ranged feet        # just these slots
  tools/upgrades.py --ahead 2          # also items up to 2 levels above mine (marked "at 18")
  tools/upgrades.py --budget 50s       # price cap (e.g. 50s, 1g20s, 3000 copper)
  tools/upgrades.py --spec marksmanship --top 8 --stale
  tools/upgrades.py --item 4576        # score one item against what I wear
  tools/upgrades.py --trainable        # also weapons whose skill my class can still learn (crossbows, guns...),
                                       #   tagged with the weapon master and cost

Slots: head neck shoulder chest waist legs feet wrist hands finger trinket back mainhand offhand ranged

Every usable candidate on the AH is scored, not a hand-picked subset. Data:
- Items, random-suffix tables and stat weights come from the ForeverLevelingBiS addon (a Forever item
  scrape plus model-derived weights per level bracket), exported by tools/flbis_export.lua and cached
  in data/flbis.json. The spec defaults to the one picked in ForeverLevelingBiS.
- Usability comes from the snapshot's proficiencies (Mail, Dual Wield, weapon types) and my level.
- Prices come from my Auctionator scans (tools/db.py). Auctionator keys items by ID only, so a
  random-suffix item's price is its cheapest listing of ANY suffix; the tool shows the score range.
- Current gear is scored from the snapshot (real stats incl. suffixes) over the item's base data.
"""
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402
import char  # noqa: E402
from db import connect, money, SCAN_DAY_0  # noqa: E402

FLBIS = os.path.join(build_db.ADDONS, "ForeverLevelingBiS")
CACHE = os.path.join(build_db.ROOT, "data", "flbis.json")

SLOTS = {  # name -> (snapshot equipment slots, inventory types that go there)
    "head": (["Head"], [1]), "neck": (["Neck"], [2]), "shoulder": (["Shoulder"], [3]),
    "chest": (["Chest"], [5, 20]), "waist": (["Waist"], [6]), "legs": (["Legs"], [7]),
    "feet": (["Feet"], [8]), "wrist": (["Wrist"], [9]), "hands": (["Hands"], [10]),
    "finger": (["Finger1", "Finger2"], [11]), "trinket": (["Trinket1", "Trinket2"], [12]),
    "back": (["Back"], [16]), "mainhand": (["MainHand"], [13, 21, 17]),
    "offhand": (["OffHand"], [13, 22, 23, 14]), "ranged": (["Ranged"], [15, 25, 26]),
}
RANGED_INV = {15, 25, 26}
ARMOR_PROF = {1: "Cloth", 2: "Leather", 3: "Mail", 4: "Plate", 6: "Shield"}
WEAPON_PROF = {0: "One-Handed Axes", 1: "Two-Handed Axes", 2: "Bows", 3: "Guns", 4: "One-Handed Maces",
               5: "Two-Handed Maces", 6: "Polearms", 7: "One-Handed Swords", 8: "Two-Handed Swords",
               10: "Staves", 13: "Fist Weapons", 15: "Daggers", 16: "Thrown", 18: "Crossbows", 19: "Wands"}
SPEED_REF = {"twoHand": 3.3, "ranged": 2.8, "other": 2.4}  # ForeverLevelingBiS ns.SPEED_REF
SNAP_STAT = {"Agility": "agi", "Stamina": "sta", "Strength": "str", "Intellect": "int", "Spirit": "spi",
             "Armor": "armor", "Spell Power": "splpwr", "Attack Power": "atkpwr",
             "Ranged Attack Power": "rgdatkpwr", "Spell Healing": "splheal", "Spell Damage": "spldmg",
             "Mana Regeneration per 5 sec": "manargn", "Health Per 5 Sec.": "healthrgn",
             **{f"{s} Damage": f"{s[:3].lower()}splpwr" for s in ("Arcane", "Fire", "Holy", "Nature", "Shadow")},
             **{f"{s} Resistance": f"{s[:3].lower()}res" for s in ("Arcane", "Fire", "Holy", "Nature", "Shadow")},
             "Frost Damage": "frosplpwr", "Frost Resistance": "frores"}
# Hit and Block come as ratings; ForeverLevelingBiS's flat % for the item is used instead.
SNAP_IGNORE = {"damage per second", "Hit", "Block"}
STAT_LABEL = {"agi": "Agi", "sta": "Sta", "str": "Str", "int": "Int", "spi": "Spi", "armor": "Armor",
              "splpwr": "SpellPwr", "atkpwr": "AP", "rgdatkpwr": "RAP", "critPct": "% crit", "hitPct": "% hit",
              "spldmg": "SpellDmg", "splheal": "Heal", "manargn": "Mp5", "defrtng": "Def", "dodgePct": "% dodge"}


# ---------------------------------------------------------------- data

def load_flbis():
    data_dir = os.path.join(FLBIS, "Data")
    if not os.path.isdir(data_dir):
        sys.exit(f"ForeverLevelingBiS not found at {FLBIS}")
    newest = max(os.path.getmtime(os.path.join(data_dir, f)) for f in os.listdir(data_dir))
    if not os.path.exists(CACHE) or os.path.getmtime(CACHE) < newest:
        out = subprocess.run([build_db.LUA, os.path.join(build_db.ROOT, "tools", "flbis_export.lua"), FLBIS],
                             capture_output=True, text=True, check=True)
        if out.stderr.strip():
            print(out.stderr.strip(), file=sys.stderr)
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            f.write(out.stdout)
    with open(CACHE) as f:
        return json.load(f)


def flbis_spec(name):
    """The spec picked in ForeverLevelingBiS for this character (its SavedVariables)."""
    acct = os.path.join(build_db.WOW, "WTF", "Account")
    for a in sorted(os.listdir(acct)):
        p = os.path.join(acct, a, "SavedVariables", "ForeverLevelingBiS.lua")
        if os.path.exists(p):
            sv = char.Parser(open(p, encoding="utf-8", errors="replace").read()).assignments()
            for key, c in ((sv.get("ForeverLevelingBiSDB") or {}).get("chars") or {}).items():
                if str(key).split(" ")[0].split("-")[0] == name and isinstance(c, dict) and c.get("spec"):
                    return c["spec"]
    return None


def weights_for(fl, cls, spec, level):
    specs = (fl["weights"].get(cls) or {})
    if spec not in specs:
        sys.exit(f"no weights for {cls} {spec}; have: {', '.join(specs)}")
    brackets = specs[spec]["brackets"]
    prev = 0
    for b in brackets:
        if b["upTo"] >= level:
            return b["stats"], b.get("speedRef") or {}, (prev + 1, b["upTo"])
        prev = b["upTo"]
    b = brackets[-1]
    return b["stats"], b.get("speedRef") or {}, (prev + 1, b["upTo"])


# ---------------------------------------------------------------- scoring (mirrors ForeverLevelingBiS Scoring.lua)

def stat_score(stats, w):
    return sum(v * w.get(k, 0) for k, v in (stats or {}).items() if isinstance(v, (int, float)))


def speed_score(item, w, ref, key):
    wt = w.get(key)
    speed = (item.get("weapon") or {}).get("speed")
    if not wt or not speed:
        return 0.0
    r = ref.get(key)
    if r is None:
        inv = item.get("slot")
        r = SPEED_REF["twoHand"] if inv == 17 else SPEED_REF["ranged"] if inv in RANGED_INV else SPEED_REF["other"]
    return (speed - r) * 10 * wt


def weapon_score(item, w, ref, offhand=False):
    wp = item.get("weapon") or {}
    dps = wp.get("dps")
    if not dps:
        return 0.0
    if item.get("slot") in RANGED_INV:
        dw, key = w.get("rangedDps", 0), "rangedSpeed"
    elif offhand:
        dw, key = w.get("ohDps", 0.5 * w.get("dps", 0)), "ohSpeed"
    else:
        dw, key = w.get("dps", 0), "speed"
    return max(0.0, dps * dw + speed_score(item, w, ref, key))


def score(item, w, ref, offhand=False):
    return stat_score(item.get("stats"), w) + weapon_score(item, w, ref, offhand)


FULL_SLOT, MINOR_SLOT = {1, 5, 7, 20}, {3, 6, 8, 10, 12}
TWO_HAND_SUB, RANGED_SUB = {1, 5, 6, 8, 10}, {2, 3, 16, 18, 19}


def suffixes(fl, item):
    """[(suffix name, stats, caster)] the item can roll (ForeverLevelingBiS ns.ItemSuffixes)."""
    tree = fl["suffixTrees"].get(str(item.get("rand")))
    if not tree:
        return []
    if item.get("class") == 2:
        st = 0 if item.get("subclass") in TWO_HAND_SUB else 4 if item.get("subclass") in RANGED_SUB else 3
    else:
        st = 0 if item.get("slot") in FULL_SLOT else 1 if item.get("slot") in MINOR_SLOT else 2
    budget = (fl["statBudget"].get(str(item.get("itemLevel"))) or {}).get(str(item.get("quality")))
    if not budget or st >= len(budget):
        return []
    budget = budget[st]
    out = []
    for sid in tree:
        s = fl["suffixes"].get(str(sid))
        if not s:
            continue
        stats = {k: math.floor(share * budget / 10000 + 0.5) for k, share in s["stats"].items()}
        stats = {k: v for k, v in stats.items() if v}
        out.append((fl["suffixNames"].get(str(s.get("name")), "of ?"), stats, bool(s.get("caster"))))
    return out


def with_suffix(item, stats, caster):
    out = dict(item)
    merged = dict(item.get("stats") or {})
    for k, v in stats.items():
        merged[k] = merged.get(k, 0) + v
    out["stats"] = merged
    if caster and (item.get("weapon") or {}).get("cdps"):
        out["weapon"] = {"speed": item["weapon"]["speed"], "dps": item["weapon"]["cdps"]}
    return out


def score_range(fl, item, w, ref, offhand=False):
    """(low, high, best suffix name) over the item's possible suffixes, or its fixed score."""
    sfx = suffixes(fl, item)
    if not sfx:
        s = score(item, w, ref, offhand)
        return s, s, None
    scored = sorted((score(with_suffix(item, st, c), w, ref, offhand), name) for name, st, c in sfx)
    return scored[0][0], scored[-1][0], scored[-1][1]


# ---------------------------------------------------------------- items ForeverLevelingBiS lacks (mostly whites)

SLOT_TEXT = {"Head": 1, "Neck": 2, "Shoulder": 3, "Shirt": 4, "Chest": 5, "Waist": 6, "Legs": 7, "Feet": 8,
             "Wrist": 9, "Hands": 10, "Finger": 11, "Trinket": 12, "One-Hand": 13, "Ranged": 15, "Back": 16,
             "Two-Hand": 17, "Robe": 20, "Main Hand": 21, "Off Hand": 22, "Held In Off-hand": 23, "Thrown": 25}
EFFECTS = [  # one tooltip line (matched from its start) -> stat key(s), one per captured number
    (r"Equip: \+(\d+) Ranged Attack Power\.", ["rgdatkpwr"]),
    (r"Equip: \+(\d+) Attack Power\.", ["atkpwr"]),  # not "... against Beasts"
    (r"\+(\d+) Ranged Attack Power$", ["rgdatkpwr"]),
    (r"Equip: Improves your chance to get a critical strike by ([\d.]+)%", ["critPct"]),
    (r"Equip: Improves your chance to hit by ([\d.]+)%", ["hitPct"]),
    (r"Equip: Increases your chance to Dodge an attack by ([\d.]+)%", ["dodgePct"]),
    (r"Equip: Increases your chance to Block attacks with a shield by ([\d.]+)%", ["blockPct"]),
    (r"Equip: Reduces chance to be Dodged or Parried by ([\d.]+)%", ["expPct"]),
    (r"Equip: Increased Defense \+(\d+)", ["defrtng"]),
    (r"Equip: Your spells pierce (\d+) Magical Resistance", ["splpen"]),
    (r"(?:Equip: )?Restores \+?(\d+) mana per 5 sec", ["manargn"]),
    (r"(?:Equip: )?Restores \+?(\d+) health per 5 sec", ["healthrgn"]),
    (r"Equip: Increases damage and healing done by magical spells and effects by up to (\d+)", ["splpwr"]),
    (r"Equip: Increases healing done by up to (\d+) and damage done by up to (\d+) for all magical", ["splheal", "spldmg"]),
    (r"Equip: Increases healing done by magical spells and effects by up to (\d+)", ["splheal"]),
    (r"Equip: Increases damage done by magical spells and effects by up to (\d+)", ["spldmg"]),
    (r"\+(\d+) Armor$", ["armorbonus"]),
    (r"(\d+) Block$", ["block"]),
] + [(rf"Equip: Increases damage done by {s} spells and effects by up to (\d+)", [SNAP_STAT[f"{s} Damage"]])
     for s in ("Arcane", "Fire", "Frost", "Holy", "Nature", "Shadow")
] + [(rf"\+(\d+) {s} Resistance$", [SNAP_STAT[f"{s} Resistance"]])
     for s in ("Arcane", "Fire", "Frost", "Holy", "Nature", "Shadow")]


def from_tooltip(iid):
    """A ForeverLevelingBiS-shaped record from Wowhead Forever's tooltip, or None if it isn't gear."""
    import re
    import tooltip
    try:
        raw = tooltip.fetch(iid)
    except Exception:
        return None
    h = raw.get("tooltip", "")
    m = re.search(r'<table width="100%"><tr><td>([^<]+)</td>(?:<th><!--scstart(\d+):(-?\d+)-->)?', h)
    if not m or m.group(1) not in SLOT_TEXT:
        return None
    t = tooltip.parse(raw)
    slot = SLOT_TEXT[m.group(1)]
    cls = int(m.group(2)) if m.group(2) else 4
    sub = int(m.group(3)) if m.group(3) else 0
    if cls == 4 and sub == 6:
        slot = 14  # shield
    stats = {}
    for line in (t.get("text") or "").split("\n"):
        line = line.strip()
        mm = re.match(r"(\d+) Armor$", line)
        if mm:  # "+40 Armor" is bonus armor, handled by EFFECTS
            stats["armor"] = int(mm.group(1))
        # whole lines only: "(3) Set : +10 Spirit." is a set bonus, not a stat on the item
        mm = re.match(r"([+-]\d+) (Agility|Strength|Stamina|Intellect|Spirit)$", line)
        if mm:
            key = SNAP_STAT[mm.group(2)]
            stats[key] = stats.get(key, 0) + int(mm.group(1))
        for pat, keys in EFFECTS:
            mm = re.match(pat, line)
            if mm:
                for key, v in zip(keys, mm.groups()):
                    stats[key] = stats.get(key, 0) + (float(v) if "." in v else int(v))
                break
    rec = {"name": t.get("name"), "slot": slot, "class": cls, "subclass": sub, "itemLevel": t.get("ilvl"),
           "reqLevel": t.get("req_level") or 0, "quality": {"poor": 0, "common": 1, "uncommon": 2, "rare": 3,
                                                             "epic": 4}.get(t.get("quality"), 1),
           "stats": stats, "src": "wowhead"}
    if t.get("dps"):
        rec["weapon"] = {"dps": t["dps"], "speed": t.get("speed"), "min": t.get("dmg_min"), "max": t.get("dmg_max")}
    rs = re.search(r"Requires ([A-Z][A-Za-z' -]+?) \((\d+)\)", t.get("text") or "")
    if rs:  # profession/skill requirement, e.g. "Requires Engineering (100)"
        rec["reqSkillName"], rec["reqSkillRank"] = rs.group(1), int(rs.group(2))
    if "Random enchantment" in h or "&lt;Random enchantment&gt;" in h:
        rec["randomUnknown"] = True
    return rec


def wowhead_candidates(con, fl, ids, level, ahead):
    """Tooltip records for AH gear ForeverLevelingBiS doesn't have, filtered by Questie's class/level first."""
    from concurrent.futures import ThreadPoolExecutor
    missing = [i for i in ids if str(i) not in fl["items"]]
    if not missing:
        return {}
    q = {r["id"]: r for r in con.execute(
        f"SELECT id, class, req_level FROM items WHERE id IN ({','.join(map(str, missing))})")}
    want = [i for i in missing
            if (i not in q or q[i]["class"] in (2, 4)) and (i not in q or (q[i]["req_level"] or 0) <= level + ahead)]
    with ThreadPoolExecutor(8) as ex:
        recs = dict(zip(want, ex.map(from_tooltip, want)))
    return {i: r for i, r in recs.items() if r}


# ---------------------------------------------------------------- current gear

def current_item(fl, entry):
    """Equipped item as a scoring record: base data + the snapshot's real stats (suffixes included)."""
    base = dict(fl["items"].get(str(entry.get("id"))) or {})
    base.setdefault("name", entry.get("name"))
    snap = entry.get("stats") or {}
    if snap:
        stats = {SNAP_STAT[k]: v for k, v in snap.items() if k in SNAP_STAT}
        # keep base-only keys the game's GetItemStats doesn't report (e.g. Forever's flat % crit/hit)
        for k, v in (base.get("stats") or {}).items():
            if k not in stats and k not in SNAP_STAT.values():
                stats[k] = v
        if stats.get("armor") and stats.get("armorbonus"):
            stats["armor"] -= stats["armorbonus"]  # the game's Armor already includes the bonus
        unknown = [k for k in snap if k not in SNAP_STAT and k not in SNAP_IGNORE and not k.startswith("ITEM_MOD_")]
        if unknown:
            print(f"warning: {base['name']}: stats not scored: {', '.join(unknown)} (add them to SNAP_STAT)",
                  file=sys.stderr)
        base["stats"] = stats
        if not base.get("weapon") and snap.get("damage per second"):
            base["weapon"] = {"dps": snap["damage per second"]}
    return base


# ---------------------------------------------------------------- candidates

def usable(item, known, level, ahead, dual_wield, skills=None):
    if (item.get("reqLevel") or 0) > level + ahead:
        return False
    if skills is not None and (item.get("reqSkill") or item.get("reqSkillName")):
        # profession requirement (engineering goggles etc.): need the skill at that rank
        have = skills.get(item.get("reqSkill")) if item.get("reqSkill") else skills.get(item.get("reqSkillName"))
        if (have or 0) < (item.get("reqSkillRank") or 0) or have is None:
            return False
    cls, sub = item.get("class"), item.get("subclass")
    if cls == 4 and sub in ARMOR_PROF:
        return known is None or ARMOR_PROF[sub] in known
    if cls == 2:
        if sub not in WEAPON_PROF:
            return False  # fishing poles, misc
        return known is None or WEAPON_PROF[sub] in known
    return cls == 4


def fmt_stats(item):
    bits = []
    wp = item.get("weapon")
    if wp and wp.get("dps"):
        bits.append(f"{wp['dps']:.2f} dps @{wp.get('speed', '?')}s")
    for k, v in sorted((item.get("stats") or {}).items(), key=lambda kv: kv[0] != "armor"):
        if isinstance(v, (int, float)) and v:
            bits.append(f"{v:+g} {STAT_LABEL.get(k, k)}" if k != "armor" else f"{v} armor")
    return ", ".join(bits)


def parse_money(s):
    s = s.lower().strip()
    if s.isdigit():
        return int(s)
    total, num = 0, ""
    for ch in s:
        if ch.isdigit():
            num += ch
        elif ch in "gsc" and num:
            total += int(num) * {"g": 10000, "s": 100, "c": 1}[ch]
            num = ""
    return total


def main(argv):
    def opt(name, default=None):
        if name in argv:
            i = argv.index(name)
            v = argv[i + 1]
            del argv[i:i + 2]
            return v
        return default

    def flag(name):
        if name in argv:
            argv.remove(name)
            return True
        return False

    ahead = int(opt("--ahead", 0))
    budget = opt("--budget")
    budget = parse_money(budget) if budget else None
    top = int(opt("--top", 5))
    spec = opt("--spec")
    one_item = opt("--item")
    stale = flag("--stale")
    trainable = flag("--trainable")
    slots = [a.lower() for a in argv] or list(SLOTS)
    for s in slots:
        if s not in SLOTS:
            sys.exit(f"unknown slot {s!r}; choose from {', '.join(SLOTS)}")

    data, _ = char.load()
    snap = data.get(char.pick(data)) or {}
    b = snap.get("basics", {})
    level, cls, name = b.get("level"), b.get("class"), b.get("name")
    prof = snap.get("proficiencies") or {}
    known = set(prof.get("known") or []) or None
    dual = known is not None and "Dual Wield" in known
    equip = snap.get("equipment") or {}
    skills = {}  # skill id and name -> rank, for items that require a profession
    for sk in snap.get("skills") or []:
        if isinstance(sk, dict) and sk.get("name"):
            skills[sk["name"]] = sk.get("rank") or 0
            if sk.get("id"):
                skills[sk["id"]] = sk.get("rank") or 0
    if not skills:
        skills = None
    learnable = {}  # weapon skill name -> "trainer (zone), cost" for skills my class can learn but hasn't
    if trainable and known is not None:
        con0 = connect()
        fac = (snap.get("basics") or {}).get("faction")  # "Alliance" / "Horde"
        for r in con0.execute("SELECT skill_id, name, cost, classes FROM weapon_skills"):
            if r["name"] in known or str(cls).upper() not in json.loads(r["classes"] or "[]"):
                continue
            ts = con0.execute("SELECT t.name, t.faction, z.name AS zone FROM weapon_trainers t "
                              "LEFT JOIN zones z ON z.id = t.zone_id WHERE t.skill_id = ?", (r["skill_id"],)).fetchall()
            ts = [t for t in ts if not fac or not t["faction"] or t["faction"] == fac] or ts
            where = "; ".join(f"{t['name']} ({t['zone']})" for t in ts) or "trainer unknown"
            learnable[r["name"]] = where + (f", {money(r['cost'])}" if r["cost"] else "")
        known_ext = known | set(learnable)
    else:
        known_ext = known

    fl = load_flbis()
    spec = spec or flbis_spec(name) or next(iter(fl["weights"].get(cls) or {}), None)
    w, ref, (lo, hi) = weights_for(fl, cls, spec, level)
    print(f"## Upgrades for {name}, level {level} {cls} — weights: ForeverLevelingBiS model, {spec}, "
          f"levels {lo}-{hi}; items scraped {fl['info'].get('generated')}")
    if known is None:
        print("(warning: snapshot has no proficiencies; not filtering by armor/weapon type. /snap with the updated addon)")
    top_w = sorted(((k, v) for k, v in w.items() if k in STAT_LABEL or k in ("rangedDps", "dps")), key=lambda kv: -kv[1])[:6]
    print("Weights (points per 1): " + ", ".join(f"{STAT_LABEL.get(k, k)} {v:g}" for k, v in top_w))

    con = connect()
    latest = con.execute("SELECT max(last_day) FROM ah_prices").fetchone()[0]
    ah = {r["item_id"]: r for r in con.execute("SELECT item_id, min_price, available, last_day FROM ah_prices")}
    print(f"AH data: your Auctionator scans, latest {SCAN_DAY_0.fromordinal(SCAN_DAY_0.toordinal() + latest)}"
          + ("" if stale else " (only items listed in that scan)"))

    listed = [i for i, r in ah.items() if i and r["min_price"] and (stale or r["last_day"] == latest)]
    extra = wowhead_candidates(con, fl, listed, level, ahead)
    pool = dict(fl["items"])
    pool.update({str(i): r for i, r in extra.items()})
    if extra:
        print(f"(+{len(extra)} AH items ForeverLevelingBiS lacks, read from Wowhead Forever tooltips)")

    cur_scores = {}
    for slot, entry in equip.items():
        it = current_item(fl, entry)
        cur_scores[slot] = (it, score(it, w, ref, offhand=(slot == "OffHand" and it.get("class") == 2)))
    mh_two_hand = (cur_scores.get("MainHand", ({}, 0))[0].get("slot") == 17)

    if one_item:
        it = fl["items"].get(str(int(one_item))) or from_tooltip(int(one_item))
        if not it:
            sys.exit(f"item {one_item}: not in ForeverLevelingBiS's data and no gear tooltip on Wowhead Forever")
        slot = next((s for s, (_, invs) in SLOTS.items() if it.get("slot") in invs), None)
        lo_s, hi_s, best = score_range(fl, it, w, ref)
        cur = [cur_scores.get(s, ({"name": "(empty)"}, 0)) for s in SLOTS[slot][0]] if slot else []
        c_it, c_sc = min(cur, key=lambda x: x[1]) if cur else ({"name": "?"}, 0)
        ok = usable(it, known, level, 99, dual, skills)
        print(f"\n{it['name']} [{one_item}]: score {lo_s:.1f}" + (f"-{hi_s:.1f} (best: {best})" if best else "")
              + f", req {it.get('reqLevel')}, {fmt_stats(it)}" + ("" if ok else "  **CAN'T USE (proficiency or profession skill)**"))
        print(f"vs worn {c_it.get('name')}: {c_sc:.1f} -> gain {hi_s - c_sc:+.1f}")
        return

    for slot in slots:
        snap_slots, invs = SLOTS[slot]
        worn = [(s, *cur_scores.get(s, ({"name": "(empty)"}, 0.0))) for s in snap_slots]
        worst_slot, worst_it, worst_sc = min(worn, key=lambda x: x[2])
        base_sc = worst_sc
        if slot == "mainhand":
            base_sc = worst_sc + (cur_scores.get("OffHand", ({}, 0.0))[1] if not mh_two_hand else 0)
        label = " / ".join(f"{it.get('name')} ({sc:.1f})" for _, it, sc in worn)
        print(f"\n### {slot} — now: {label}")
        if slot == "offhand" and mh_two_hand:
            print("- (two-hander equipped; off-hand items would need a one-hander too)")
            continue
        cands = []
        for iid, it in pool.items():
            if it.get("slot") not in invs:
                continue
            if slot == "offhand" and it.get("slot") in (13, 22) and not dual:
                continue
            if slot == "mainhand" and it.get("slot") == 22:
                continue
            if not usable(it, known_ext, level, ahead, dual, skills):
                continue
            row = ah.get(int(iid))
            if not row or not row["min_price"]:
                continue
            if not stale and row["last_day"] != latest:
                continue
            if budget is not None and row["min_price"] > budget:
                continue
            off = slot == "offhand" and it.get("class") == 2
            lo_s, hi_s, best = score_range(fl, it, w, ref, offhand=off)
            compare = base_sc if not (slot == "mainhand" and it.get("slot") != 17) else worst_sc
            gain_hi = hi_s - compare
            if gain_hi <= 0.05:
                continue
            cands.append((gain_hi, hi_s - lo_s, lo_s - compare, iid, it, row, best))
        if not cands:
            print("- nothing on the AH beats it" + (f" within {money(budget)}" if budget else ""))
            continue
        fixed = sorted((c for c in cands if not c[6] and not c[4].get("randomUnknown")), key=lambda c: -c[0])
        rand = sorted((c for c in cands if c[6] or c[4].get("randomUnknown")), key=lambda c: -c[0])
        shown = [("", c) for c in fixed[:top]]
        if rand:
            shown += [("  random suffix (gain depends on the roll; the price is the cheapest roll of any suffix):", None)]
            shown += [("", c) for c in rand[:max(2, top // 2)]]
        for header, c in shown:
            if c is None:
                print(header)
                continue
            gain_hi, spread, gain_lo, iid, it, row, best = c
            req = it.get("reqLevel") or 0
            when = f" **at {req}**" if req > level else ""
            two = " (two-hander: replaces off-hand too)" if it.get("slot") == 17 else ""
            if it.get("randomUnknown"):
                two += " (random suffix, stats not in data: check the listing)"
            if it.get("src") == "wowhead":
                two += " [wowhead]"
            need = WEAPON_PROF.get(it.get("subclass")) if it.get("class") == 2 else None
            if need in learnable:
                two += f" **needs {need} training: {learnable[need]}**"
            gain = f"+{gain_hi:.1f}" if not best else f"{gain_lo:+.1f} to +{gain_hi:.1f} (random suffix; best {best})"
            print(f"- {gain}  {it['name']} [{iid}]  {money(row['min_price'])} ({row['available']} up)  "
                  f"req {req}{when}: {fmt_stats(it)}{two}")
    print("\nScores are ForeverLevelingBiS weight points (relative, not DPS). Random-suffix prices are the cheapest "
          "listing of any suffix: check the actual suffix on the AH before buying.")


if __name__ == "__main__":
    main(sys.argv[1:])

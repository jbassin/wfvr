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
  tools/upgrades.py --enchants         # only the enchants: worn, best I can cast, best I could learn, per slot

Slots: head neck shoulder chest waist legs feet wrist hands finger trinket back mainhand offhand ranged

Every usable candidate on the AH is scored, not a hand-picked subset. Data:
- Items, random-suffix tables and stat weights come from the ForeverLevelingBiS addon (a Forever item
  scrape plus model-derived weights per level bracket), exported by tools/flbis_export.lua and cached
  in data/flbis.json. The spec defaults to the one picked in ForeverLevelingBiS.
- Usability comes from the snapshot's proficiencies (Mail, Dual Wield, weapon types) and my level.
- Prices come from my Auctionator scans (tools/db.py). A
  random-suffix item is listed once per suffix on the AH, at that suffix's price ("gr:" keys).
- Current gear is scored from the snapshot (real stats incl. suffixes) over the item's base data.
- Enchants: ForeverLevelingBiS's enchant list (procs at its wowsims-measured value for the spec, at 60).
  Gains assume both pieces get the best enchant I can put on now: one I know, or a kit or scope for at
  most 1g on the AH. So an enchant I can redo costs nothing to replace, and one I can't is lost with the
  old item. Learnable enchants are listed per slot
  (trainer/vendor from ForeverRecipes, formulas from my AH scans) but never counted in a gain.
"""
import json
import math
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402
import char  # noqa: E402
import frdata  # noqa: E402
from db import connect, money, SCAN_DAY_0, suffix_prices  # noqa: E402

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
    exporter = os.path.join(build_db.ROOT, "tools", "flbis_export.lua")
    newest = max([os.path.getmtime(os.path.join(data_dir, f)) for f in os.listdir(data_dir)]
                 + [os.path.getmtime(exporter), os.path.getmtime(os.path.join(FLBIS, "Racials.lua"))])
    if not os.path.exists(CACHE) or os.path.getmtime(CACHE) < newest:
        out = subprocess.run([build_db.LUA, exporter, FLBIS],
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


RACE_ID = {"Human": 1, "Gnome": 7}  # the races whose racial multiplies an item stat (ForeverLevelingBiS Racials.lua)


def with_racials(fl, race, w):
    """Weights with the race's stat bonus counted (Human +10% Spirit, Gnome +5% Intellect), as the addon does."""
    mult = ((fl.get("racials") or {}).get(f"r{RACE_ID.get(race)}") or {}).get("statMult") or {}
    return {k: v * mult.get(k, 1) for k, v in w.items()}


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


# ---------------------------------------------------------------- enchants (mirrors ForeverLevelingBiS Enchants.lua)

def enchant_kind(slot, item):
    """What a hand or ranged slot holds, for the enchants that go by it; "" for other slots, None if none fit."""
    if slot in ("mainhand", "offhand"):
        inv = item.get("slot")
        return {17: "twohand", 14: "shield", 23: "held"}.get(inv) or ("onehand" if item.get("class") == 2 else None)
    if slot == "ranged":
        return "scoped" if item.get("class") == 2 and item.get("subclass") in (2, 3, 18) else None
    return ""


def enchant_fits(e, slot, item, cls):
    kind = enchant_kind(slot, item)
    if kind is None or (e.get("classes") and cls not in e["classes"]):
        return False
    if (("weapon" if slot in ("mainhand", "offhand") else slot)) not in e["slots"]:
        return False
    if e["effect"] == 34 and item.get("subclass") == 10:
        return False  # a Weapon Counterweight doesn't go on staves
    if slot in ("mainhand", "offhand"):
        return e["hand"] == kind if e.get("hand") else kind in ("onehand", "twohand")
    return True


FAVOR = "Merchant's Favor"
KIT_MAX = 10000  # copper: an armor kit or scope at most this dear on the AH counts as one I can put on again
STANDINGS = {5: "Friendly", 6: "Honored", 7: "Revered", 8: "Exalted"}


class Enchants:
    """Scores enchants for one character and says which they can cast or learn."""

    def __init__(self, fl, snap, w, ref, spec, ah, latest, con):
        self.w, self.ref, self.spec, self.ah, self.latest = w, ref, spec, ah, latest
        b = snap.get("basics") or {}
        self.cls, self.level = str(b.get("class")).upper(), b.get("level") or 0
        self.list = {int(i): e for i, e in (fl.get("enchants") or {}).items()}
        self.effects = {int(i): e for i, e in (fl.get("enchantEffects") or {}).items()}
        self.by_effect = {}
        for e in self.list.values():
            self.by_effect.setdefault(e["effect"], e)
        self.skill = next((s.get("rank") or 0 for s in snap.get("skills") or []
                           if isinstance(s, dict) and s.get("name") == "Enchanting"), 0)
        self.known = {r.get("id") for t in (snap.get("tradeskills") or {}).values() for r in t.get("recipes") or []}
        self.no_capture = self.skill > 0 and not any(i in self.known for i in self.list)
        self.fr = frdata.load() if self.skill else None
        self.faction = frdata.faction_letter(snap)
        self.stand = frdata.standings(snap)
        self.bartering = frdata.talents(snap)["bartering"]
        self._min_ilvl = {}
        self.wallet = {c.get("name"): c.get("quantity") or 0 for c in snap.get("currencies") or []}
        self.reps = {r["spell_id"]: json.loads(r["reputation"]) for r in con.execute(
            "SELECT spell_id, reputation FROM recipes WHERE profession='Enchanting' AND reputation IS NOT NULL")}

    def _stats(self, stats, slot, item):
        """Weight points of an enchant's stats, including those that aren't item stats."""
        w, total = self.w, 0.0
        caster = not w.get("atkpwr") and not w.get("rgdatkpwr")
        for k, v in stats.items():
            if not isinstance(v, (int, float)):
                continue
            if k == "wpndmg":
                if self.cls == "DRUID" and self.spec in ("feral", "bear"):
                    continue  # forms don't swing the weapon
                key, spd = {"ranged": ("rangedDps", "rangedSpeed"), "offhand": ("ohDps", "ohSpeed")}.get(slot, ("dps", "speed"))
                dw = w.get(key, 0.5 * w.get("dps", 0) if slot == "offhand" else 0)
                default = SPEED_REF["twoHand" if item.get("slot") == 17 else "ranged" if slot == "ranged" else "other"]
                total += v * dw / ((item.get("weapon") or {}).get("speed") or self.ref.get(spd) or default)
            elif k == "rcritPct":
                total += v * w.get("critPct", 0) if w.get("rgdatkpwr") else 0
            elif k == "health":
                total += v * w.get("sta", 0) / (16.5 if self.level >= 60 else 15)
            elif k in ("atkSpeedPct", "meleeSpeedPct"):
                share = 0 if caster else 1
                if k == "meleeSpeedPct" and self.cls == "HUNTER" and w.get("atkpwr"):
                    share = max(0, w["atkpwr"] - w.get("rgdatkpwr", 0)) / w["atkpwr"]
                total += v * w.get("hastePct", 0) * share
            else:
                total += v * w.get(k, 0)
        return total

    def score(self, e, slot, item):
        """Points, or None for an effect nobody has priced (run speed, gathering gloves)."""
        if e.get("stats"):
            return self._stats(e["stats"], slot, item)
        t = self.effects.get(e["effect"])
        if t is None or e["effect"] in (911, 8737):  # run speed: only priced for builds that move in the sim
            return None
        if "all" in t:
            return 0.0  # slaying enchants: only against their own creature type
        specs = t.get(self.cls) or {}
        row = (specs.get(self.spec + ":twohand") if item.get("slot") == 17 else None) or specs.get(self.spec)
        if not row:
            return 0.0
        if row.get("below60") and self.level < 60:
            bands = {int(k): v for k, v in row["below60"].items()}
            row = bands[max([k for k in bands if k <= self.level] or [min(bands)])]
        elif slot == "offhand" and row.get("offHand"):
            row = row["offHand"]
        val = self._stats(row, slot, item)
        cap = t.get("cap")
        if cap and ((self.effects.get(cap["effect"]) or {}).get(self.cls) or {}).get(self.spec):
            val = min(val, self.score({"effect": cap["effect"]}, slot, item) * cap["share"])
        return val

    def worn(self, entry, slot, item):
        """(text, points or None) of the enchant on a snapshot item, or (None, 0)."""
        eid = entry.get("enchantId")
        if not eid:
            return None, 0.0
        e = self.by_effect.get(eid)
        text = (entry.get("enchant") or (e or {}).get("text") or f"enchant {eid}").replace("Enchanted: ", "")
        return text, self.score(e, slot, item) if e else None

    def options(self, slot, item):
        """[(points, spell id, entry)] worth something here, best first: enchanters' enchants (if I have
        Enchanting) and kits, scopes and the like that were on the AH in the last scan."""
        if not item.get("slot"):
            return []
        out = [(self.score(e, slot, item) or 0, i, e) for i, e in self.list.items()
               if (self.skill if e.get("skill") else self.kit_price(e)) and enchant_fits(e, slot, item, self.cls)]
        out = [o for o in out if o[0] > 0.05 and (item.get("itemLevel") or 99) >= self.min_ilvl(o[2])]
        return sorted(out, key=lambda o: (-o[0], o[2].get("skill", 0), o[1]))

    def kit_price(self, e):
        """AH price of an applied item I'm high enough to use, or None."""
        r = self.ah.get(e.get("item"))
        need = e.get("reqLevel") or max(0, (e.get("itemLevel") or 0) - 10)  # the addon's rule when none is given
        return r["min_price"] if r and r["min_price"] and r["last_day"] == self.latest and need <= self.level else None

    def min_ilvl(self, e):
        """The lowest item level a kit goes on ("Only usable on items level 35 and above"), from its tooltip."""
        if not e.get("item"):
            return 0
        if e["item"] not in self._min_ilvl:
            import tooltip
            try:
                m = re.search(r"items level (\d+) and above", tooltip.get(e["item"])["text"])
            except Exception:
                m = None
            self._min_ilvl[e["item"]] = int(m.group(1)) if m else 0
        return self._min_ilvl[e["item"]]

    def can_apply(self, sid, e):
        return sid in self.known if e.get("skill") else (self.kit_price(e) or KIT_MAX + 1) <= KIT_MAX

    def castable(self, slot, item):
        """(points, spell id, entry) of the best enchant I can put on this item now: one I know, or a cheap kit."""
        return next((o for o in self.options(slot, item) if self.can_apply(*o[1:])), (0.0, None, None))

    def unit(self, iid):
        """Cheapest known price each: my last AH scan or an unlimited-stock vendor."""
        r = self.ah.get(iid)
        opts = [r["min_price"]] if r and r["min_price"] else []
        v = frdata.vendor_unit(self.fr, iid, self.faction, self.stand, self.bartering)[0]
        return min(opts + ([v] if v is not None else []), default=None)

    def mats(self, sid):
        rs = (self.fr["recipes"].get(sid) or {}).get("reagents") or []
        if not rs:
            return "mats unknown"
        costs = [(self.unit(i), q) for i, q in rs]
        names = ", ".join(f"{q} {self.fr['itemNames'].get(i, i)}" for i, q in rs)
        if any(c is None for c, _ in costs):
            return f"mats {names} (no price)"
        return f"mats {money(int(sum(c * q for c, q in costs)))}: {names}"

    def rep_gap(self, sid):
        """The reputation a vendor formula wants and I don't have yet, or None. Any one of them will do."""
        req = self.reps.get(sid) or []
        names, out = frdata.faction_names(), []
        for fid, standing in zip(req[::3], req[1::3]):
            name = names.get(fid) or f"faction {fid}"
            if name == {"A": "Durotar Supply and Logistics", "H": "Azeroth Commerce Authority"}.get(self.faction):
                continue  # the other side's trade company
            if (self.stand.get(name) or 0) >= standing:
                return None
            out.append(f"{STANDINGS.get(standing, standing)} with {name}")
        return " or ".join(out) or None

    def source(self, sid, e):
        """How to learn it: (text, reputation still missing), or (None, None) when no trainer, vendor or AH
        listing is known."""
        opts, gap = [], self.rep_gap(sid)
        for o in frdata.learn_options(self.fr, sid, self.faction):
            if o["kind"] == "automatic":
                continue
            cur = o["currency"]
            cost = " + ".join(filter(None, [money(o["cost"]) if o["cost"] else None, cur])) or "cost unknown"
            amount = int(cur.split(" ")[0]) if cur and cur.split(" ")[0].isdigit() else 0
            if cur and cur.endswith(FAVOR):
                cost += f", you have {self.wallet.get(FAVOR, 0)}"
            tag = ", limited stock" if o["limited"] else ""
            need = gap if o["kind"] == "vendor" else None
            opts.append((need is not None, cur is not None, amount or o["cost"] or 0,
                         f"{o['kind']} {o['name'] or '?'}, {o['zone'] or '?'} ({cost}{tag})", need))
        r = self.ah.get(e.get("formula"))
        if r and r["min_price"] and r["last_day"] == self.latest:
            opts.append((False, False, r["min_price"],
                         f"formula [{e['formula']}] on the AH ({money(r['min_price'])})", None))
        if not opts:
            return ("trainer" if e.get("trainer") else None), None
        return min(opts, key=lambda o: o[:4])[3:]

    def report(self, slot, item, entry):
        """Lines about the enchant on this piece: worn, best castable, best learnable now and later."""
        text, pts = self.worn(entry, slot, item)
        opts = self.options(slot, item)
        now = "none" if not text else f"{text} ({'not priced' if pts is None else f'{pts:.1f}'})"
        if not opts:
            return [f"- enchant: {now}"] if text else []
        best = pts or 0.0
        lines = [f"- enchant: {now}"]
        p, sid, e = self.castable(slot, item)
        if e and p > best + 0.05:
            how = f"**you can cast** {e['name']}" if e.get("skill") else f"**buy** {e['name']} [{e['item']}]"
            cost = self.mats(sid) if e.get("skill") else f"{money(self.kit_price(e))} on the AH"
            lines[0] += f"; {how}, {e['text']} ({p:.1f}, +{p - best:.1f}); {cost}"
            best = p
        elif e:
            lines[0] += "; nothing you can put on now beats it"
        found = {False: [], True: []}  # later than my skill? -> lines, best first
        for p, sid, e in opts:  # best first
            if self.can_apply(sid, e) or p <= best + 0.05:
                continue
            if not e.get("skill"):
                found[False].append(f"  - on the AH: {e['name']} [{e['item']}], {e['text']} ({p:.1f}, +{p - best:.1f}); "
                                    f"{money(self.kit_price(e))}")
                continue
            src, gap = self.source(sid, e)
            if not src:
                continue
            later = e["skill"] > self.skill or gap is not None
            if len(found[later]) >= 2:
                continue
            wants = ([f"at Enchanting {e['skill']}"] if e["skill"] > self.skill else []) + ([gap] if gap else [])
            when = "later, " + " and ".join(wants) if later else "learnable now"
            found[later].append(f"  - {when}: {e['name']}, {e['text']} ({p:.1f}, +{p - best:.1f}); {src}; {self.mats(sid)}")
        return lines + found[False] + found[True]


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


ENCHANT_FOOTER = ("\nEnchant points use the same weights as gear. Procs (Insight, Revelation, Crusader...) are "
                  "ForeverLevelingBiS's wowsims estimates at level 60; learn costs are ForeverRecipes data.")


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
    only_enchants = flag("--enchants")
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
    w = with_racials(fl, (snap.get("basics") or {}).get("race"), w)
    print(f"## Upgrades for {name}, level {level} {cls} — weights: ForeverLevelingBiS model, {spec}, "
          f"levels {lo}-{hi}; items scraped {fl['info'].get('generated')}")
    if known is None:
        print("(warning: snapshot has no proficiencies; not filtering by armor/weapon type. /snap with the updated addon)")
    top_w = sorted(((k, v) for k, v in w.items() if k in STAT_LABEL or k in ("rangedDps", "dps")), key=lambda kv: -kv[1])[:6]
    print("Weights (points per 1): " + ", ".join(f"{STAT_LABEL.get(k, k)} {v:.4g}" for k, v in top_w))

    con = connect()
    latest = con.execute("SELECT max(last_day) FROM ah_prices").fetchone()[0]
    ah = {r["item_id"]: r for r in con.execute(
        "SELECT item_id, min_price, available, last_day FROM ah_prices WHERE item_key NOT LIKE 'gr:%'")}
    ah_suffix = suffix_prices(con)
    print(f"AH data: your Auctionator scans, latest {SCAN_DAY_0.fromordinal(SCAN_DAY_0.toordinal() + latest)}"
          + ("" if stale else " (only items listed in that scan)"))

    ench = Enchants(fl, snap, w, ref, spec, ah, latest, con)
    if ench.no_capture:
        print("(no Enchanting recipes captured: open the Enchanting window and /snap)")

    cur_scores = {}  # equipment slot -> (item, points with the best enchant it has or I can give it)
    enchant_tags, reports = {}, {}
    slot_of = {e: s for s, (eqs, _) in SLOTS.items() for e in eqs}
    for slot, entry in equip.items():
        it = current_item(fl, entry)
        base = score(it, w, ref, offhand=(slot == "OffHand" and it.get("class") == 2))
        key = slot_of.get(slot)
        bonus = 0.0
        if key:
            text, pts = ench.worn(entry, key, it)
            bonus = max(pts or 0.0, ench.castable(key, it)[0])
            reports[slot] = ench.report(key, it, entry)
        enchant_tags[slot] = f"{base:.1f}" + (f" + {bonus:.1f} enchant" if bonus > 0.05 else "")
        cur_scores[slot] = (it, base + bonus)
    mh_two_hand = (cur_scores.get("MainHand", ({}, 0))[0].get("slot") == 17)

    if only_enchants:
        for slot in slots:
            for eq in SLOTS[slot][0]:
                if reports.get(eq):
                    print(f"\n### {eq} — {cur_scores[eq][0].get('name')}")
                    print("\n".join(reports[eq]))
        if not ench.skill:
            print("\n(no Enchanting skill: worn enchants, and kits from the AH)")
        print(ENCHANT_FOOTER)
        return

    listed = [i for i, r in ah.items() if i and r["min_price"] and (stale or r["last_day"] == latest)]
    extra = {} if one_item else wowhead_candidates(con, fl, listed, level, ahead)
    pool = dict(fl["items"])
    pool.update({str(i): r for i, r in extra.items()})
    if extra:
        print(f"(+{len(extra)} AH items ForeverLevelingBiS lacks, read from Wowhead Forever tooltips)")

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
        mine = ench.castable(slot, it)[0] if slot else 0.0
        print(f"vs worn {c_it.get('name')}: {c_sc:.1f} -> gain {hi_s + mine - c_sc:+.1f}"
              + (f" (new one with your best enchant, +{mine:.1f}; worn one with its best too)" if mine else
                 " (worn one counted with its enchant)" if c_it.get("name") != "(empty)" else ""))
        return

    for slot in slots:
        snap_slots, invs = SLOTS[slot]
        worn = [(s, *cur_scores.get(s, ({"name": "(empty)"}, 0.0))) for s in snap_slots]
        worst_slot, worst_it, worst_sc = min(worn, key=lambda x: x[2])
        base_sc = worst_sc
        if slot == "mainhand":
            base_sc = worst_sc + (cur_scores.get("OffHand", ({}, 0.0))[1] if not mh_two_hand else 0)
        label = " / ".join(f"{it.get('name')} ({enchant_tags.get(s, '0.0')})" for s, it, _ in worn)
        print(f"\n### {slot} — now: {label}")
        for s in snap_slots:
            for line in reports.get(s) or []:
                print(line)
        if slot == "offhand" and mh_two_hand:
            print("- (two-hander equipped; off-hand items would need a one-hander too)")
            continue
        cands = []
        listed = []  # (item id, item, AH row); a random-suffix item once per suffix it's listed with
        for iid, it in pool.items():
            rolls = ah_suffix.get(int(iid)) and suffixes(fl, it)
            if not rolls:
                listed.append((iid, it, ah.get(int(iid))))
                continue
            for name, st, caster in rolls:
                listed.append((iid, dict(with_suffix(it, st, caster), name=f"{it['name']} {name}", rand=None),
                               ah_suffix[int(iid)].get(name)))
        for iid, it, row in listed:
            if it.get("slot") not in invs:
                continue
            if slot == "offhand" and it.get("slot") in (13, 22) and not dual:
                continue
            if slot == "mainhand" and it.get("slot") == 22:
                continue
            if not usable(it, known_ext, level, ahead, dual, skills):
                continue
            if not row or not row["min_price"]:
                continue
            if not stale and row["last_day"] != latest:
                continue
            if budget is not None and row["min_price"] > budget:
                continue
            off = slot == "offhand" and it.get("class") == 2
            lo_s, hi_s, best = score_range(fl, it, w, ref, offhand=off)
            compare = base_sc if not (slot == "mainhand" and it.get("slot") != 17) else worst_sc
            mine = ench.castable(slot, it)[0]
            lo_s, hi_s = lo_s + mine, hi_s + mine  # the new piece gets my best enchant too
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
    print("\nScores are ForeverLevelingBiS weight points (relative, not DPS). Random-suffix items are listed "
          "once per suffix at that suffix's own price.")
    print(ENCHANT_FOOTER.strip())


if __name__ == "__main__":
    main(sys.argv[1:])

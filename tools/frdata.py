#!/usr/bin/env python3
"""ForeverRecipes addon data, and the crafting maths it does with it, for craftplan.py and friends.

Data: tools/fr_export.lua runs the addon's generated Data/*.lua files. The JSON is cached in
data/foreverrecipes.json and rebuilt when the addon's files change. The author says the tables come from
the Forever client (build 1.60.1.70938) plus their own observations, with CMaNGOS Classic data for
locations and disenchant yields. What's in them:
- recipes: Forever's colour thresholds (orange/yellow/green/grey), reagents, product and quantity,
  the recipe item that teaches it, character-level and specialization requirements, faction variants
- trainers: every trainer of each recipe with its cost and required skill
- recipe vendors (`sellers`, `recipeVendorCosts`): copper or a currency such as Merchant's Favor,
  and which vendors have limited stock (`limitedStock`)
- reagent vendors (`vendorSellers`): base price, stack size and the reputation faction of
  unlimited-stock sellers (only ~100 reagents)
- disenchant profiles per item (Classic reconstructions; the README calls them provisional)
- item binding (none / onEquip / onPickup / onUse)

The calculations below are ported from ForeverRecipes 2.2.0 (Pricing/Crafting.lua, Pricing/Disenchanting.lua):
- skill-up chance: 1 below yellow, then (grey - skill) / (grey - yellow), times (1 + Working Overtime), max 1
- reagent vendor price: 10% off at Honored or above with the vendor's faction (Forever gives no Friendly
  discount), then Bartering; rounded per purchase like the addon
- disenchant value: sum of chance x average count x AH price over the item's profile
- an AH sale loses the 5% cut; bind-on-pickup products can't be sold there

Profession talent values (per rank) are the addon's table. The talent text in the snapshot
doesn't match them (Working Overtime's says 10%), so treat them as unverified.

  tools/frdata.py recipe <spell id|name>   # one recipe as ForeverRecipes stores it
  tools/frdata.py de <item id>             # disenchant materials and expected value at AH prices
"""
import csv
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402

FR_DIR = os.path.join(build_db.ADDONS, "ForeverRecipes")
CACHE = os.path.join(build_db.ROOT, "data", "foreverrecipes.json")

LINES = {**build_db.PROFESSIONS, 40: "Poisons"}
LINE_BY_NAME = {v.lower(): k for k, v in LINES.items()}

# ForeverRecipes' TALENTS table: Legacy profession tree (1187) spell -> {rank: bonus}
BARTERING, OVERTIME, MASTER_CHEF = 1225459, 1225451, 1225457
TALENTS = {
    BARTERING: {1: 0.05, 2: 0.10},
    OVERTIME: {1: 0.04, 2: 0.08, 3: 0.12, 4: 0.16, 5: 0.20},
    MASTER_CHEF: {1: 0.10, 2: 0.20, 3: 0.30, 4: 0.40, 5: 0.50},
}
AH_CUT = 0.05
HONORED = 6  # snapshot reputation `standing`: 5 Friendly, 6 Honored, 7 Revered, 8 Exalted


def _intkeys(d):
    return {int(k): v for k, v in (d or {}).items()}


def load():
    """The exported tables, with numeric keys turned back into ints."""
    data_dir = os.path.join(FR_DIR, "Data")
    if not os.path.isdir(data_dir):
        sys.exit(f"ForeverRecipes not found at {FR_DIR}")
    newest = max(os.path.getmtime(p) for p in glob.glob(os.path.join(data_dir, "*.lua")))
    if not os.path.exists(CACHE) or os.path.getmtime(CACHE) < newest:
        out = subprocess.run([build_db.LUA, os.path.join(build_db.ROOT, "tools", "fr_export.lua"), FR_DIR],
                             capture_output=True, text=True, check=True)
        if out.stderr.strip():
            print(out.stderr.strip(), file=sys.stderr)
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            f.write(out.stdout)
    with open(CACHE) as f:
        d = json.load(f)
    for k in ("recipes", "itemNames", "trainers", "sellers", "limitedStock", "vendorSellers", "binding", "npcs",
              "vendorBuy"):
        d[k] = _intkeys(d.get(k))
    d["recipeVendorCosts"] = {int(t): _intkeys(v) for t, v in (d.get("recipeVendorCosts") or {}).items()}
    d["limitedStock"] = {s: {int(t): _intkeys(n) for t, n in v.items()} for s, v in d["limitedStock"].items()}
    de = d["de"]
    de["profiles"] = _intkeys(de.get("profiles"))
    de["items"] = _intkeys(de.get("items"))
    de["excluded"] = set(de.get("excluded") or [])
    de["eligible"] = set(de.get("eligible") or [])
    d["automatic"] = set(d.get("automatic") or [])
    return d


# ---------------------------------------------------------------- character state from the snapshot

def talents(snap):
    """{'bartering', 'overtime', 'master_chef'} as fractions, plus 'found' (False if the snapshot
    has no Legacy profession tree, in which case all three are 0)."""
    ranks, found = {}, False
    for cfg in snap.get("otherTraits") or []:
        for nodes in (cfg.get("trees") or {}).values():
            for n in nodes or []:
                for e in n.get("entries") or []:
                    if e.get("spellId") in TALENTS:
                        ranks[e["spellId"]] = n.get("rank") or 0
                        found = True
    val = lambda sid: TALENTS[sid].get(ranks.get(sid, 0), 0.0)  # noqa: E731
    return {"bartering": val(BARTERING), "overtime": val(OVERTIME), "master_chef": val(MASTER_CHEF),
            "ranks": ranks, "found": found}


def standings(snap):
    """{faction name: standing} from the snapshot's reputation list."""
    return {r.get("name"): r.get("standing") or 0 for r in snap.get("reputation") or [] if r.get("name")}


def faction_letter(snap):
    f = ((snap.get("basics") or {}).get("faction") or "").lower()
    return "H" if f.startswith("horde") else "A" if f.startswith("alliance") else None


def known_spell_ids(snap):
    return {s.get("id") for s in snap.get("spellDetails") or [] if s.get("id")}


_faction_names = None


def faction_names():
    """{faction id: name} from Forever's Faction DB2 (wago.tools CSV, cached in data/wago/<build>/)."""
    global _faction_names
    if _faction_names is None:
        _faction_names = {}
        paths = sorted(glob.glob(os.path.join(build_db.ROOT, "data", "wago", "*", "Faction.csv")))
        try:
            if paths:
                rows = list(csv.DictReader(open(paths[-1], encoding="utf-8")))
            else:
                import boats
                rows = boats.table(boats.latest_build(), "Faction")
            _faction_names = {int(r["ID"]): r["Name_lang"] for r in rows}
        except Exception as e:  # offline: no reputation discounts
            print(f"(Faction names unavailable, so no reputation discounts: {e})", file=sys.stderr)
    return _faction_names


# ---------------------------------------------------------------- calculations

def chance(th, skill, overtime=0.0):
    """Chance of a skill point (ForeverRecipes' RecipeChance). th = (orange, yellow, green, grey)."""
    _, yellow, _, grey = th
    if grey <= yellow:
        base = 1.0 if skill < grey else 0.0
    else:
        base = max(0.0, min(1.0, (grey - skill) / (grey - yellow)))
    return min(1.0, base * (1 + overtime))


def vendor_unit(fr, iid, faction, stand, bartering):
    """Cheapest unlimited-stock vendor price per item for my faction, after reputation and Bartering
    discounts: (copper, {'npc', 'name', 'zone', 'base', 'stack', 'rep'}) or (None, None)."""
    names = faction_names()
    group = 4 if faction == "H" else 2
    best = (None, None)
    for s in fr["vendorSellers"].get(iid) or []:
        bundle, stack = s.get("price"), max(1, s.get("stack") or 1)
        if not bundle:
            continue
        if s.get("faction") in ("A", "H") and s["faction"] != faction:
            continue
        if s.get("factionGroup") in (2, 4) and s["factionGroup"] != group:
            continue
        if (s.get("enemyGroup") or 0) & group:
            continue
        rep = 0.10 if (stand.get(names.get(s.get("repFactionID"))) or 0) >= HONORED else 0.0
        after_rep = int(bundle * (1 - rep) + 0.5)
        final = int(after_rep * (1 - bartering) + 0.5)
        unit = final / stack
        if best[0] is None or unit < best[0]:
            npc = fr["npcs"].get(s.get("npc")) or {}
            best = (unit, {"npc": s.get("npc"), "name": npc.get("name") or f"NPC {s.get('npc')}",
                           "zone": npc.get("zone"), "base": bundle, "stack": stack, "rep": rep})
    return best


def de_value(fr, iid, ah):
    """Expected AH value of disenchanting one `iid`, before the AH cut.
    ah(item id) -> copper or None. Returns (value, materials, state); value is None unless every
    material has a price. state: None, 'excluded', 'unsupported', 'unknown' or 'auction' (prices missing)."""
    de = fr["de"]
    if iid in de["excluded"]:
        return None, [], "excluded"
    entry = de["items"].get(iid)
    if not entry:
        return None, [], "unknown"  # the addon falls back to live item data here; we don't have it
    profile = entry[0] if entry else None
    rows = de["profiles"].get(profile) if profile else None
    if not rows:
        return None, [], "unsupported"
    mats, total, missing = [], 0.0, False
    for mat, ch, lo, hi in rows:
        p = ah(mat)
        exp_qty = ch * (lo + hi) / 2
        mats.append({"item": mat, "name": fr["itemNames"].get(mat), "chance": ch, "min": lo, "max": hi,
                     "expected": exp_qty, "price": p})
        if p is None:
            missing = True
        else:
            total += exp_qty * p
    return (None if missing else total), mats, ("auction" if missing else None)


def parse_cost(val):
    """Parse a recipeVendorCosts entry into (copper_or_None, other_currency_str_or_None).
    Handles both legacy strings ('200 copper', "30 Merchant's Favor") and ForeverRecipes'
    structured list ([{'kind': 'money', 'amount': 100000}], [{'kind': 'currency'|'item', 'name': ..., 'amount': 30}])."""
    if not val:
        return None, None
    if isinstance(val, str):
        num, _, unit = val.partition(" ")
        if unit == "copper" and num.isdigit():
            return int(num), None
        return None, val
    if isinstance(val, list):
        copper = None
        other = []
        for entry in val:
            if not isinstance(entry, dict):
                continue
            kind = entry.get("kind")
            amt = entry.get("amount")
            if kind == "money" and isinstance(amt, (int, float)):
                copper = (copper or 0) + int(amt)
            else:
                name = entry.get("name") or f"{kind}:{entry.get('id')}"
                other.append(f"{amt} {name}" if amt is not None else str(name))
        return copper, (", ".join(other) if other else None)
    return None, str(val)


def learn_options(fr, sid, faction):
    """How a recipe can be learned by my faction: a list of
    {'kind': 'automatic'|'trainer'|'vendor', 'cost': copper or None, 'currency': str or None,
     'skill': required skill or None, 'npc', 'name', 'zone', 'limited': bool}."""
    out = []
    r = fr["recipes"].get(sid) or {}
    if sid in fr["automatic"]:
        out.append({"kind": "automatic", "cost": 0, "currency": None, "skill": None, "npc": None,
                    "name": None, "zone": None, "limited": False})

    def ok(npc):
        f = (fr["npcs"].get(npc) or {}).get("faction")
        return faction is None or f in (None, faction)

    for t in fr["trainers"].get(sid) or []:
        if ok(t["npc"]):
            n = fr["npcs"].get(t["npc"]) or {}
            out.append({"kind": "trainer", "cost": t.get("cost"), "currency": None, "skill": t.get("skill"),
                        "npc": t["npc"], "name": n.get("name"), "zone": n.get("zone"), "limited": False})
    teach = r.get("teach")
    if teach:
        limited = (fr["limitedStock"].get(sid) or {}).get(teach) or {}
        costs = fr["recipeVendorCosts"].get(teach) or {}
        for npc in fr["sellers"].get(teach) or []:
            if ok(npc):
                n = fr["npcs"].get(npc) or {}
                cost, currency = parse_cost(costs.get(npc))
                out.append({"kind": "vendor", "cost": cost, "currency": currency, "skill": (r.get("th") or [None])[0],
                            "npc": npc, "name": n.get("name"), "zone": n.get("zone"), "limited": bool(limited.get(npc))})
    return out


def resale(fr, product, qty, ah_price, sell_price, ah, de=True):
    """What one craft's output is worth by each route, in copper: {'AH': .., 'Vendor': .., 'DE': ..}
    (None where impossible or unknown), plus 'best' = (route, value) or (None, 0).
    qty may be fractional (Master Chef). AH and DE values are after the 5% cut; de=False skips DE."""
    bind = fr["binding"].get(product)
    out = {"AH": None, "Vendor": None, "DE": None, "bind": bind}
    if ah_price and bind != "onPickup":
        gross = ah_price * qty
        out["AH"] = gross - int(gross * AH_CUT)
    if sell_price:
        out["Vendor"] = sell_price * qty
    v = de_value(fr, product, ah)[0] if de else None
    if v:
        gross = v * qty
        out["DE"] = gross - int(gross * AH_CUT)
    routes = [(k, out[k]) for k in ("Vendor", "AH", "DE") if out[k]]  # the addon's tie order
    out["best"] = max(routes, key=lambda kv: kv[1]) if routes else (None, 0)
    return out


# ---------------------------------------------------------------- CLI

def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    fr = load()
    cmd, arg = argv[0], " ".join(argv[1:])
    if cmd == "recipe":
        if arg.isdigit():
            hits = [int(arg)] if int(arg) in fr["recipes"] else []
        else:
            hits = [s for s, r in fr["recipes"].items() if arg.lower() in (r.get("name") or "").lower()]
        for s in hits:
            r = dict(fr["recipes"][s])
            r["reagents"] = [(i, fr["itemNames"].get(i), q) for i, q in r["reagents"]]
            r["line"] = LINES.get(r["line"], r["line"])
            print(s, json.dumps(r))
            for o in learn_options(fr, s, None):  # every faction
                print("   learn:", json.dumps(o))
        if not hits:
            print("no match")
    elif cmd == "de":
        from db import connect, money
        con = connect()

        def ah(i):
            row = con.execute("SELECT min_price FROM ah_prices WHERE item_id=? AND item_key NOT LIKE 'gr:%'", (i,)).fetchone()
            return row[0] if row and row[0] else None
        iid = int(arg)
        v, mats, state = de_value(fr, iid, ah)
        print(f"{fr['itemNames'].get(iid) or iid}: expected {money(v) if v else '?'} per disenchant"
              + (f" ({state})" if state else "") + ", before the 5% AH cut")
        for m in mats:
            print(f"  {m['name'] or m['item']}: {m['chance']:.0%} x {m['min']}-{m['max']}"
                  f" @ {money(m['price']) if m['price'] else 'no AH price'}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

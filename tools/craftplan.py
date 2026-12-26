#!/usr/bin/env python3
"""Cheapest skill-up plan for a profession, counting what the products are worth.

Usage:
  tools/craftplan.py leatherworking            # from current skill to the current cap
  tools/craftplan.py leatherworking 100        # to a target skill
  tools/craftplan.py leatherworking --vendor   # also consider patterns bought from vendors with gold
  tools/craftplan.py leatherworking --known    # only recipes I already know
  tools/craftplan.py leatherworking --gross    # ignore what the products are worth (material cost only)
  tools/craftplan.py leatherworking --de       # count disenchanting as a way to cash in products
                                               # (on by default when this character has Enchanting)
  tools/craftplan.py tailoring --no-make       # buy intermediates (bolts, thread) instead of crafting them
  tools/craftplan.py tailoring 225 --uncap     # plan past your current rank cap (assuming you train the next rank)
  tools/craftplan.py tailoring enchanting      # plan both together: one feeds the other (see below)
  tools/craftplan.py tailoring 120 enchanting  # each profession takes its own optional target
  tools/craftplan.py leatherworking --floor 0.2  # minimum cost of a craft for ranking, as a share of its
                                               # materials (default 0.1; see below)

How it works:
- Recipes: the ones I know (exact reagents from the snapshot's tradeskill capture, recorded when the
  profession window opens) plus everything ForeverRecipes and WhatsTraining list for the profession.
  Colour thresholds, reagents, how many one craft makes, trainer costs, vendor pattern prices and the
  character-level/specialization requirements come from ForeverRecipes (tools/frdata.py), which matched
  warcraftdb's yellow/green/grey on all 166 recipes compared (2026-11-24). For recipes it lacks,
  forever.warcraftdb.com's thresholds and Wowhead's spell tooltip are the fallbacks.
- Chance of a point: 100% below yellow, then (grey - skill)/(grey - yellow), the Classic formula
  (ForeverRecipes uses it too; Forever may differ slightly), times (1 + Working Overtime) from the
  snapshot's profession talents.
- Reagent prices: a vendor price this character recorded (exact, unlimited stock only) wins, then one
  another character recorded. Otherwise the cheapest of: ForeverRecipes' vendor
  price (stack size, 10% at Honored, Bartering), warcraftdb's listed vendor price (per purchase, so it can
  overstate the unit price) and the AH. An intermediate I can craft costs the cheaper of buying it or
  making it (what one craft costs divided by how many it makes); --no-make always buys them.
- What a craft is worth (unless --gross): the best of the AH price minus the 5% cut (not for
  bind-on-pickup products; the lower of the last scan's minimum buyout and the median of the last 7 scan
  days, so one day's spike doesn't count), the vendor sell price (Wowhead tooltip), and with --de the disenchant value
  at AH prices minus the cut (ForeverRecipes' disenchant tables, which it calls provisional). Master Chef's
  extra output counts for Cooking. AH resale assumes the market takes what you post at the minimum buyout.
- At each skill point it picks the recipe with the lowest expected net cost per point: (cost - worth) /
  chance, except that a craft never counts as cheaper than --floor (default 10%) of its materials. That
  floor stands for time, undercuts and unsold stock. Without it a profitable recipe would win at any
  chance, so the plan would take 114 green crafts over 22 orange ones (seen 2026-11-24). It's a leveling
  plan, so it favours fewer crafts over squeezing out more profit. A recipe I'd have to learn has its cost
  spread over the points it can cover.
- The shopping list subtracts what's in my bags and bank.
- Products feed later crafts (any number of professions in one run): a product goes first to a later craft
  that uses it as is (silk bolts made for skill, then sewn into hoods), then, with Enchanting, into the
  disenchanter for materials a later craft needs (Reinforced Linen Capes -> Strange Dust for cloak enchants;
  a greater essence splits into three lesser and three lesser combine into one), and only then to its sale
  route. "Later" is a later segment of the same profession; across professions the Order section
  sequences the steps. Quantities are expected values.
- Joint recipe choice: pass 1 plans each profession on its own. Later passes re-plan each one knowing what
  the last pass's crafts still bought and had left over: a product (or its disenchant) that covers a need
  counts at the buy price until that need is covered, and another profession's leftover costs what it
  would have sold for until it runs out. It repeats until the recipes stop changing (or, if they cycle,
  takes the cheapest pass). On Calliope (2026-11-25) it swapped Enchant Boots - Minor Stamina (4 bought
  Strange Dust) for Enchant Bracer - Lesser Stamina (1 Soul Dust from disenchanting her Azure Silk
  Hoods). The floor still prefers fewer crafts, so the joint plan can spend less up front yet net a
  little more; it prints the per-profession figures to compare.
"""
import json
import math
import os
import statistics
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402
import char  # noqa: E402
import frdata  # noqa: E402
import umbral  # noqa: E402
from db import connect, money, player, vendors_for  # noqa: E402

WCDB_CACHE = os.path.join(build_db.ROOT, "data", "warcraftdb")
WCDB_URL = "https://forever.warcraftdb.com/api/data/node/spell/{}"
MAX_AGE = 14 * 86400
COOKING = 185
ROUTE_TEXT = {"AH": "sells on the AH for", "Vendor": "vendors for", "DE": "disenchants into",
              "Keep": "kept for a later craft, worth"}
# greater essence -> lesser: one splits into three, three combine into one (Wowhead Forever tooltips, 2026-11-25)
ESSENCES = {10939: 10938, 11082: 10998, 11135: 11134, 11175: 11174, 16203: 16202}
GREATER = {v: k for k, v in ESSENCES.items()}


def thresholds(spell_id):
    """(orange, yellow, green, grey) for a recipe spell from warcraftdb, or None."""
    os.makedirs(WCDB_CACHE, exist_ok=True)
    path = os.path.join(WCDB_CACHE, f"spell-{int(spell_id)}.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < MAX_AGE:
        data = json.load(open(path))
    else:
        try:
            req = urllib.request.Request(WCDB_URL.format(int(spell_id)), headers={"User-Agent": "Mozilla/5.0"})
            data = json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            return None
        json.dump(data, open(path, "w"))
    bands = dict(re.findall(r'band-(\w+)">(\d+)', (data.get("data") or {}).get("difficulty") or ""))
    try:
        return tuple(int(bands[k]) for k in ("orange", "yellow", "green", "grey"))
    except KeyError:
        return None


def reagents_from_tooltip(spell_id):
    """[(item id, name, count)] from the Wowhead Forever spell tooltip."""
    import tooltip
    try:
        h = tooltip.fetch(spell_id, "spell").get("tooltip", "")
    except Exception:
        return []
    m = re.search(r"Reagents:<br />(.*?)</div>", h, re.S)
    if not m:
        return []
    out = []
    for iid, name, cnt in re.findall(r'item=(\d+)/[^"]*">([^<]+)</a>(?:&nbsp;\((\d+)\))?', m.group(1)):
        out.append((int(iid), name, int(cnt) if cnt else 1))
    return out


def sell_price(iid):
    """Vendor sell price from the Wowhead Forever tooltip (cached), or 0."""
    try:
        import tooltip
        return tooltip.get(int(iid)).get("sell_price") or 0
    except Exception:
        return 0


def need_ids_crafted(need, by_output):
    """Recipe IDs of intermediates the shopping list will craft."""
    return {by_output[i]["id"] for i in need if i in by_output}


def learn_tag(rc):
    lr = rc["learn"]
    if not lr:
        return "known"
    if lr["kind"] == "automatic":
        return "learned with the profession"
    if lr["kind"] == "vendor":
        return (f"BUY pattern from {lr['name']} ({lr['zone'] or '?'}) {money(lr['cost'])}, needs {rc['skill']}"
                + (", LIMITED STOCK" if lr.get("limited") else ""))
    who = f" {lr['name']} ({lr['zone'] or '?'})" if lr.get("name") else ""
    return f"LEARN at trainer{who} {money(lr['cost'])}, needs {rc['skill']}"


def main(argv):
    def flag(n):
        if n in argv:
            argv.remove(n)
            return True
        return False

    vendor_ok, known_only, gross, de_flag = flag("--vendor"), flag("--known"), flag("--gross"), flag("--de")
    no_make, uncap = flag("--no-make"), flag("--uncap")
    flag("--net")  # resale is the default now; still accepted so old notes keep working
    floor = 0.10
    if "--floor" in argv:
        i = argv.index("--floor")
        floor = float(argv[i + 1])
        del argv[i:i + 2]
    if not argv:
        sys.exit(__doc__)
    wanted = []  # [profession, target skill or None], in the order given
    for a in argv:
        if a.isdigit():
            if not wanted:
                sys.exit("a target skill goes after its profession, e.g. `tailoring 100`")
            wanted[-1][1] = int(a)
        else:
            wanted.append([a.lower(), None])

    data, _ = char.load()
    me_key = char.pick(data)
    snap = data.get(me_key) or {}
    bags = {}
    for b in (snap.get("bags") or {}).values():
        for it in b.get("items") or []:
            if it.get("id"):
                bags[it["id"]] = bags.get(it["id"], 0) + (it.get("count") or 1)

    bank = {}
    for b in (snap.get("bank") or {}).values():
        for it in b.get("items") or []:
            if it.get("id"):
                bank[it["id"]] = bank.get(it["id"], 0) + (it.get("count") or 1)

    fr = frdata.load()
    tal = frdata.talents(snap)
    stand = frdata.standings(snap)
    fac = frdata.faction_letter(snap)
    level = (snap.get("basics") or {}).get("level") or 0
    my_spells = frdata.known_spell_ids(snap)
    use_de = de_flag or any((s.get("name") or "").lower() == "enchanting" for s in snap.get("skills") or [])
    my_zone = (snap.get("location") or {}).get("zone")

    con = connect()
    latest = con.execute("SELECT max(last_day) FROM ah_prices").fetchone()[0]
    me = player()
    umbral_hi = umbral.house_items(faction=me.get("faction"))

    def ah(iid):
        row = con.execute("SELECT min_price FROM ah_prices WHERE item_id=? AND item_key NOT LIKE 'gr:%'", (iid,)).fetchone()
        if row and row[0]:
            return row[0]
        if umbral_hi:
            u = umbral.item_price(iid, faction=me.get("faction"), cached_only=True)
            if u and u.get("minp"):
                return u["minp"]
        return None

    def ah_sell(iid):
        """AH price to value a product at: lower of last scan, 7-day median, and TSM US avg_sale;
        returns None for illiquid items (<5% sale rate or <0.5/day) so plans fall back to Vendor/DE."""
        row = con.execute("SELECT min_price, history FROM ah_prices WHERE item_id=? AND item_key NOT LIKE 'gr:%'", (iid,)).fetchone()
        base = None
        if row and row["min_price"]:
            hist = json.loads(row["history"] or "{}")
            days = [v.get("low") or v.get("high") for _, v in sorted(hist.items(), key=lambda kv: int(kv[0]))[-7:]]
            days = [d for d in days if d]
            base = min(row["min_price"], statistics.median(days)) if days else row["min_price"]
        if umbral_hi:
            u = umbral.item_price(iid, faction=me.get("faction"), cached_only=True)
            if u:
                if base is None and u.get("mkt"):
                    base = u["mkt"]
                avg, rate, spd = u.get("avg_sale"), u.get("sale_rate"), u.get("sold_per_day")
                if avg is not None or rate is not None or spd is not None:
                    if (avg == 0 and (rate or 0) == 0 and (spd or 0) == 0) or (rate is not None and rate < 0.05) or (spd is not None and spd < 0.5):
                        return None
                    if avg:
                        base = min(base, avg) if base is not None else avg
        return base

    def item_name(iid):
        n = con.execute("SELECT name FROM item_names WHERE id=?", (iid,)).fetchone() or \
            con.execute("SELECT name FROM items WHERE id=?", (iid,)).fetchone()
        return n[0] if n else fr["itemNames"].get(iid) or f"item {iid}"

    def price(iid):
        """(copper each, where): a recorded vendor price wins, else the cheapest of the other sources."""
        # Unlimited stock only (Jessara Cordell's 4 Strange Dust at 8s once beat the 1s AH price), and this
        # character's own records first: another character's price carries their reputation discount.
        v = con.execute("""SELECT vi.price, vi.stack, vs.name, vs.seen_by FROM vendor_items vi
                           JOIN vendors_seen vs ON vs.npc_id=vi.npc_id
                           WHERE vi.item_id=? AND coalesce(vi.available, -1) < 0
                           ORDER BY (vs.seen_by = ?) DESC, vi.price * 1.0 / max(coalesce(vi.stack, 1), 1) LIMIT 1""",
                        (iid, me_key)).fetchone()
        if v:
            each = v["price"] / (v["stack"] or 1) if (v["stack"] or 1) > 1 else v["price"]
            other = v["seen_by"] and v["seen_by"] != me_key
            return each, f"vendor {v['name']}" + (f" (price {v['seen_by'].split('-')[0]} paid)" if other else "")
        opts = []
        fv, info = frdata.vendor_unit(fr, iid, fac, stand, tal["bartering"])
        if fv is not None:
            disc = [f"{int(info['rep'] * 100)}% rep"] if info["rep"] else []
            disc += [f"{int(tal['bartering'] * 100)}% Bartering"] if tal["bartering"] else []
            opts.append((fv, f"vendor {info['name']}, {info['zone'] or '?'} (ForeverRecipes price"
                             + (f", {' + '.join(disc)}" if disc else "") + ")"))
        # Unvisited vendors: warcraftdb's listed price (cheapest, nearest on ties); no stack size, so per purchase
        wv = [x for x in vendors_for(con, iid, me, me.get("faction"), pins=False)[0]
              if x["listed"] is not None and not x["tokens"]]
        if wv:
            best = min(wv, key=lambda x: x["listed"])
            opts.append((best["listed"], f"vendor {best['name']}, {best['where']} (warcraftdb price, not visited)"))
        a = con.execute("SELECT min_price, last_day FROM ah_prices WHERE item_id=? AND item_key NOT LIKE 'gr:%'", (iid,)).fetchone()
        if a and a["min_price"]:
            opts.append((a["min_price"], "AH" + ("" if a["last_day"] == latest else " (old scan)")))
        if opts:
            return min(opts, key=lambda o: o[0])
        if con.execute("SELECT 1 FROM item_sources WHERE item_id=? AND kind='vendor' LIMIT 1", (iid,)).fetchone():
            return None, "vendor (price not recorded: check `tools/db.py sells`)"
        return None, "no price"

    def plan_profession(prof, target, want, spare):
        """The cheapest skill-up route for one profession: segments of the same recipe, plus what the
        shopping list needs to price and expand reagents (unit, by_output, intermediates)."""
        ts = next((v for k, v in (snap.get("tradeskills") or {}).items() if k.lower() == prof), None)
        skill_row = next((s for s in snap.get("skills") or [] if (s.get("name") or "").lower() == prof), None)
        if not skill_row:
            sys.exit(f"snapshot has no {prof} skill")
        cur, cap = skill_row["rank"], skill_row["max"]
        known = {r["id"]: r for r in (ts or {}).get("recipes") or [] if r.get("id")}
        line = frdata.LINE_BY_NAME.get(prof)
        master_chef = tal["master_chef"] if line == COOKING else 0.0
        pname = con.execute("SELECT profession FROM recipes WHERE lower(profession)=? LIMIT 1", (prof,)).fetchone()
        pname = pname[0] if pname else frdata.LINES.get(line)
        if not pname:
            sys.exit(f"no recipes for {prof!r} in ForeverRecipes or WhatsTraining data")
        ranks = [(r["skill"], r["cost"]) for r in con.execute(
            "SELECT r.skill, r.cost FROM recipes r JOIN spell_names s ON s.id=r.spell_id "
            "WHERE r.profession=? AND s.name=? ORDER BY r.skill", (pname, pname))]
        goal = target or cap
        stop = goal if uncap else min(goal, cap)

        # ------------------------------------------------------------ candidate recipes
        wt_rows = {r["spell_id"]: r for r in con.execute("SELECT * FROM recipes WHERE profession=?", (pname,))
                   if r["creates"] or r["spell_id"] in fr["recipes"]}
        fr_ids = {sid for sid, r in fr["recipes"].items() if r["line"] == line} if line else set()
        known_creates = {k.get("creates") for k in known.values() if k.get("creates")}
        known_names = {(k.get("name") or "").lower() for k in known.values()}
        recipes, grey, skipped, currency_only = {}, {}, {}, {}
        for sid in sorted(set(wt_rows) | fr_ids | set(known)):
            fr_r = fr["recipes"].get(sid) or {}
            wt = wt_rows.get(sid)
            k = known.get(sid)
            meta = fr_r.get("meta") or {}
            if not fr_r and not k and not (wt and wt["creates"]):
                continue
            name = (k or {}).get("name") or fr_r.get("name")
            if not name:
                n = con.execute("SELECT name FROM spell_names WHERE id=?", (sid,)).fetchone()
                name = n[0] if n else f"spell {sid}"
            product = fr_r.get("product") or [(k or {}).get("creates") or (wt["creates"] if wt else None), 1]
            skill_req, learn = 0, None
            if not k:
                if known_only:
                    continue
                if (product[0] and product[0] in known_creates) or name.lower() in known_names:
                    continue  # already known under another spell ID
                if (meta.get("levelRequired") or meta.get("minCharacterLevel") or 0) > level:
                    continue
                if meta.get("requiredSpecialization") and meta["requiredSpecialization"] not in my_spells:
                    continue
                if meta.get("variantFaction") and meta["variantFaction"] != fac:
                    continue
                skill_req = (fr_r.get("th") or [None])[0] or (wt["skill"] if wt else 0) or 0
                opts = frdata.learn_options(fr, sid, fac) if fr_r else []
                trainers = [o for o in opts if o["kind"] == "trainer" and o["cost"] is not None]
                vendors = [o for o in opts if o["kind"] == "vendor" and o["cost"] is not None]
                if any(o["kind"] == "automatic" for o in opts):
                    learn = {"kind": "automatic", "cost": 0}
                elif trainers:
                    # Lowest learnable skill first (some trainers like Meilosh have stale higher Classic reqs
                    # at a 10% discount), then my zone, then a capital city, then cost.
                    capitals = {"Stormwind City", "Ironforge", "Darnassus"} if fac == "A" else {"Orgrimmar", "Undercity", "Thunder Bluff"}
                    learn = min(trainers, key=lambda o: (max(skill_req, o["skill"] or 0), o["zone"] != my_zone, o["zone"] not in capitals, o["cost"]))
                    skill_req = max(skill_req, learn["skill"] or 0)
                elif wt and "trainer" in (wt["sources"] or "").split(","):
                    learn = {"kind": "trainer", "cost": wt["cost"] or 0, "skill": wt["skill"]}
                    skill_req = max(skill_req, wt["skill"] or 0)
                elif vendor_ok and vendors and not (wt and wt["reputation"]):
                    learn = min(vendors, key=lambda o: (o["limited"], o["cost"]))
                else:
                    cur_opts = [o["currency"] for o in opts if o["kind"] == "vendor" and o["currency"]]
                    if vendor_ok and cur_opts:
                        currency_only[name] = cur_opts[0]
                    continue
                if skill_req > stop:
                    continue
            th = tuple(fr_r["th"]) if fr_r.get("th") and meta.get("thresholdsKnown", True) else thresholds(sid)
            if not th:
                continue
            if k and k.get("reagents"):
                reagents = [(x["id"], x["name"], x["count"]) for x in k["reagents"]]
            elif fr_r.get("reagents"):
                reagents = [(i, fr["itemNames"].get(i) or item_name(i), q) for i, q in fr_r["reagents"]]
            else:
                reagents = reagents_from_tooltip(sid)
            if not reagents:
                continue
            rc = {"id": sid, "name": name, "known": bool(k), "skill": skill_req, "learn": learn,
                  "th": th, "reagents": reagents, "creates": product[0],
                  "qty": (product[1] or 1) * (1 + master_chef)}
            # a grey recipe gives no skill, but can still make an intermediate (Bolt of Linen Cloth at 75)
            (recipes if th[3] > cur else grey)[sid] = rc

        # unit cost of each reagent (buy, or craft an intermediate from a known/learnable recipe)
        by_output = {rc["creates"]: rc for rc in list(grey.values()) + list(recipes.values()) if rc["creates"]}
        memo = {}
        intermediates = {}

        def unit(iid, depth=0):
            if iid in memo:
                return memo[iid]
            buy, where = price(iid)
            best = (buy, where)
            rc = by_output.get(iid)
            if rc and depth < 2 and not no_make:
                parts = [unit(r[0], depth + 1)[0] for r in rc["reagents"]]
                if all(p is not None for p in parts):
                    craft = sum(p * r[2] for p, r in zip(parts, rc["reagents"])) / rc["qty"]
                    if buy is None or craft < buy:
                        best = (craft, f"craft ({rc['name']}" + (f", makes {rc['qty']:g}" if rc["qty"] != 1 else "") + ")"
                                + ("" if rc["known"] else f"; {learn_tag(rc)}"))
                        if not rc["known"]:
                            intermediates[rc["id"]] = rc
            memo[iid] = best
            return best

        for sid, rc in list(recipes.items()):
            total, units = 0, []
            for iid, name, cnt in rc["reagents"]:
                u, where = unit(iid)
                if u is None and spare.get(iid, 0) <= 1e-9:
                    skipped[rc["name"]] = f"no price for {name} ({where})"
                    total = None
                    break
                units.append((iid, cnt, u))
                total += (u if u is not None else sale_value(iid)) * cnt
            if total is None:
                del recipes[sid]
                continue
            rc["units"], rc["de_mats"] = units, []
            rc["cost"], rc["route"], rc["value"], rc["sale_route"], rc["sale"] = total, None, 0, None, 0
            if not gross and rc["creates"]:
                c, q = rc["creates"], rc["qty"]
                rs = frdata.resale(fr, c, q, ah_sell(c), sell_price(c), ah_sell, de=use_de)
                rc["route"], rc["value"] = rc["sale_route"], rc["sale"] = rs["best"]
                if use_de:
                    rc["de_mats"] = [(m["item"], m["expected"]) for m in frdata.de_value(fr, c, ah_sell)[1] if m["expected"]]
            rc["eff"] = total - rc["value"]  # negative: a craft makes money

        # ------------------------------------------------------------ joint pricing, used up as the plan goes
        # want: what crafts (any profession) still need of an item; a product or disenchant that covers it counts
        # at the buy price until it's covered. spare: what other professions' crafts have left over; using it
        # costs what it would have sold for until it runs out.
        w, sp = dict(want), dict(spare)

        def wanted(iid):
            """What one `iid` is worth to a craft that still needs it (its buy price), or None."""
            if w.get(iid, 0) > 1e-9:
                return price(iid)[0]
            lesser, greater = ESSENCES.get(iid), GREATER.get(iid)
            if lesser and w.get(lesser, 0) > 1e-9 and price(lesser)[0]:
                return 3 * price(lesser)[0]
            if greater and w.get(greater, 0) > 1e-9 and price(greater)[0]:
                return price(greater)[0] / 3
            return None

        def use_want(iid, q):
            take = min(q, w.get(iid, 0))
            if take > 0:
                w[iid] -= take
                q -= take
            lesser, greater = ESSENCES.get(iid), GREATER.get(iid)
            if q > 0 and lesser and w.get(lesser, 0) > 0:
                take = min(q, w[lesser] / 3)
                w[lesser] -= take * 3
                q -= take
            if q > 0 and greater and w.get(greater, 0) > 0:
                take = min(q, w[greater] * 3)
                w[greater] -= take / 3

        def now(rc):
            """(cost, value, route) of one craft at this point of the plan, or None if a reagent has no price."""
            if not w and not sp:
                return rc["cost"], rc["value"], rc["route"]
            cost = 0
            for iid, cnt, u in rc["units"]:
                if sp.get(iid, 0) > 1e-9:
                    cost += min(sale_value(iid), u if u is not None else sale_value(iid)) * cnt
                elif u is None:
                    return None
                else:
                    cost += u * cnt
            route, value = rc["sale_route"], rc["sale"]
            if not gross and rc["creates"]:
                q = rc["qty"]
                k = wanted(rc["creates"])
                if k and k * q > value:
                    route, value = "Keep", k * q
                if any(wanted(m) for m, _ in rc["de_mats"]):
                    v = q * sum(e * (wanted(m) or (ah_sell(m) or 0) * (1 - frdata.AH_CUT)) for m, e in rc["de_mats"])
                    if v > value:
                        route, value = "DE", v
            return cost, value, route

        # ------------------------------------------------------------ greedy plan
        plan, learned = [], set(sid for sid, rc in recipes.items() if rc["known"])
        s = cur
        while s < stop:
            best = None
            for sid, rc in recipes.items():
                if rc["skill"] > s:
                    continue
                p = frdata.chance(rc["th"], s, tal["overtime"])
                if p <= 0:
                    continue
                cv = now(rc)
                if cv is None:
                    continue
                cost, value, route = cv
                eff = cost - value
                per_point = max(eff, floor * cost) / p
                if sid not in learned:
                    covers = max(1, min(rc["th"][3], stop) - s)
                    per_point += (rc["learn"]["cost"] or 0) / covers
                key = (round(per_point), -p, eff / p)
                if best is None or key < best[0]:
                    best = (key, sid, p, cost, value, route)
            if not best:
                plan.append((s, None, 0, 0, 0, None))
                break
            _, sid, p, cost, value, route = best
            learned.add(sid)
            plan.append((s, sid, p, cost, value, route))
            rc, n = recipes[sid], 1 / p
            if route == "Keep":
                use_want(rc["creates"], rc["qty"] * n)
            elif route == "DE":
                for m, e in rc["de_mats"]:
                    use_want(m, e * rc["qty"] * n)
            for iid, cnt, _ in rc["units"]:
                if sp.get(iid, 0) > 0:
                    sp[iid] = max(0.0, sp[iid] - cnt * n)
            s += 1

        # compress into segments; cost and worth are averages over the segment's crafts
        segs = []
        for s, sid, p, cost, value, route in plan:
            if sid is None:
                segs.append({"from": s, "to": s, "sid": None})
                break
            if not (segs and segs[-1]["sid"] == sid):
                segs.append({"from": s, "to": s, "sid": sid, "crafts": 0.0, "cost": 0.0, "value": 0.0, "routes": {}})
            g = segs[-1]
            g["to"] = s + 1
            g["crafts"] += 1 / p
            g["cost"] += cost / p
            g["value"] += value / p
            g["routes"][route] = g["routes"].get(route, 0) + 1 / p
        for g in segs:
            if g["sid"] is not None:
                g["cost"] /= g["crafts"]
                g["value"] /= g["crafts"]
                g["route"] = max(g["routes"], key=g["routes"].get)
                g["eff"] = g["cost"] - g["value"]

        for g in segs:
            if g["sid"] is not None:
                g["rc"] = recipes[g["sid"]]
                g["n"] = round(g["crafts"] + 0.49)
        return {"pname": pname, "ts": ts, "cur": cur, "cap": cap, "goal": goal, "stop": stop, "ranks": ranks,
                "segs": segs, "unit": unit, "by_output": by_output, "intermediates": intermediates,
                "skipped": skipped, "currency_only": currency_only, "master_chef": master_chef}

    # ------------------------------------------------------------ pool what the crafts make
    def evaluate(plans):
        """Pool the plans' products into their later crafts, then build the shopping list.
        Every segment's reagents are demands; every segment's products are supply. A product goes, in order of
        preference, to a later craft that uses it as is (silk bolts made for skill, then sewn into hoods),
        into the disenchanter for materials a later craft uses (capes -> Strange Dust for cloak enchants),
        or to its sale route. "Later" means a later segment of the same profession; another profession's
        crafts can use it at any point, and the Order section sequences them."""
        stock = dict(bags)
        for iid, c in bank.items():
            stock[iid] = stock.get(iid, 0) + c
        demands, producers, flows = [], [], []
        for pi, P in enumerate(plans):
            for si, g in enumerate(P["segs"]):
                if g["sid"] is None:
                    continue
                g["key"], g["plan"], rc = (pi, si), P, g["rc"]
                for iid, n, c in rc["reagents"]:
                    q = c * g["n"]
                    take = min(q, stock.get(iid, 0))
                    stock[iid] = stock.get(iid, 0) - take
                    demands.append({"key": (pi, si), "seg": g, "iid": iid, "name": n, "qty": q, "stock": take,
                                    "left": q - take})
                if rc["creates"]:
                    units = g["n"] * rc["qty"]
                    g["prod"] = {"key": (pi, si), "seg": g, "iid": rc["creates"], "units": units, "left": units,
                                 "each": rc["sale"] / rc["qty"], "de_units": 0, "de_got": {}, "de_left": {},
                                 "route": rc["sale_route"]}
                    producers.append(g["prod"])

        def eligible(src, dst):
            return src[0] != dst[0] or src[1] < dst[1]

        def open_demand(src, iid):
            """How much of `iid` (in its own units) crafts after `src` could still use."""
            return sum(d["left"] / ratio(iid, d["iid"]) for d in demands
                       if d["left"] > 1e-9 and ratio(iid, d["iid"]) and eligible(src["key"], d["key"]))

        def feed(src, iid, qty, kind):
            """Hand up to qty of iid from producer src to crafts that can use it; returns how much went."""
            used = 0.0
            for exact in (True, False):
                for d in demands:
                    r = ratio(iid, d["iid"])
                    if not r or (r == 1) != exact or d["left"] <= 1e-9 or not eligible(src["key"], d["key"]):
                        continue
                    take = min(qty - used, d["left"] / r)
                    if take * r < 0.5:  # crumbs would only tie the order together
                        continue
                    d["left"] -= take * r
                    used += take
                    flows.append({"src": src, "dst": d, "iid": iid, "qty": take, "gives": take * r, "kind": kind})
            return used

        for p in producers:
            p["left"] -= feed(p, p["iid"], p["left"], "keep")
        if use_de:
            for p in producers:
                if p["left"] <= 1e-9:
                    continue
                mats = [(m["item"], m["expected"]) for m in frdata.de_value(fr, p["iid"], ah_sell)[1] if m["expected"]]
                if not mats:
                    continue  # not disenchantable, or ForeverRecipes has no table for it
                if p["route"] == "DE":
                    units = p["left"]
                else:
                    # disenchant only as many as later crafts can use, and only when the materials (at what I'd
                    # pay for them) are worth more than the planned sale
                    if sum(e * (price(m)[0] or 0) for m, e in mats) <= p["each"]:
                        continue
                    units = min(p["left"], max(open_demand(p, m) / e for m, e in mats))
                if units < 0.5:
                    continue
                p["de_units"] = units
                p["left"] -= units
                for m, e in mats:
                    got = e * units
                    p["de_got"][m] = got
                    p["de_left"][m] = got - feed(p, m, got, "de")

        total_back = 0.0
        if not gross:
            for p in producers:
                total_back += p["left"] * p["each"]
                for m, q in p["de_left"].items():
                    total_back += q * (ah_sell(m) or 0) * (1 - frdata.AH_CUT)

        # ---- shopping list: what's still missing is bought, or crafted when that's cheaper (bolts of cloth)
        lines, made, learn_list = {}, {}, []
        for P in plans:
            for g in P["segs"]:
                rc = g.get("rc")
                if rc and not rc["known"] and rc["id"] not in [lr[0] for lr in learn_list]:
                    learn_list.append((rc["id"], rc["name"], rc["learn"], rc["skill"]))

        def line_for(iid, name):
            return lines.setdefault(iid, {"name": name, "need": 0, "stock": 0, "inside": 0.0, "src": {},
                                          "buy": 0.0, "unit": None})

        for d in demands:
            L = line_for(d["iid"], d["name"])
            L["need"] += d["qty"]
            L["stock"] += d["stock"]
        inside_value = 0
        for f in flows:
            L = lines[f["dst"]["iid"]]
            L["inside"] += f["gives"]
            how = (f"disenchanting {item_name(f['src']['iid'])}" if f["kind"] == "de"
                   else f"your {seg_label(f['src']['seg'])} crafts")
            if f["iid"] != f["dst"]["iid"]:
                how += f" ({item_name(f['iid'])}, {'split' if ratio(f['iid'], f['dst']['iid']) > 1 else 'combined'})"
            L["src"][how] = L["src"].get(how, 0) + f["gives"]
            inside_value += f["gives"] * (price(f["dst"]["iid"])[0] or 0)

        for P in plans:
            unit, by_output = P["unit"], P["by_output"]
            rem = {}
            for d in demands:
                if d["seg"]["plan"] is P and d["left"] > 1e-9:
                    rem[d["iid"]] = rem.get(d["iid"], 0) + d["left"]
            frontier = list(rem)
            for _ in range(2):
                nxt = []
                for iid in frontier:
                    q = rem.get(iid, 0)
                    if q <= 1e-9 or not unit(iid)[1].startswith("craft"):
                        continue
                    rc = by_output[iid]
                    to_make = math.ceil(q - 1e-6)
                    crafts = math.ceil(to_make / rc["qty"])
                    m = made.setdefault(iid, [0, 0, rc])
                    m[0] += to_make
                    m[1] += crafts
                    rem[iid] = 0
                    if rc["id"] in P["intermediates"] and rc["id"] not in [lr[0] for lr in learn_list]:
                        learn_list.append((rc["id"], rc["name"], rc["learn"], rc["skill"]))
                    for sub, sn, sc in rc["reagents"]:
                        q2 = sc * crafts
                        take = min(q2, stock.get(sub, 0))
                        stock[sub] = stock.get(sub, 0) - take
                        L = line_for(sub, sn)
                        L["need"] += q2
                        L["stock"] += take
                        rem[sub] = rem.get(sub, 0) + q2 - take
                        nxt.append(sub)
                frontier = nxt
            for iid, q in rem.items():
                if q > 1e-9 and iid not in made:
                    L = lines[iid]
                    L["buy"] += q
                    L["unit"] = unit(iid)

        shop_total = sum(math.ceil(L["buy"] - 1e-6) * (L["unit"][0] or 0) for L in lines.values() if L["unit"])
        shop_total += sum(lr["cost"] or 0 for _, _, lr, _ in learn_list)
        return {"demands": demands, "producers": producers, "flows": flows, "lines": lines, "made": made,
                "learn_list": learn_list, "shop_total": shop_total, "total_back": total_back,
                "inside_value": inside_value, "net": shop_total - total_back}

    def ratio(have, want):
        """How many `want` one `have` turns into, or None."""
        if have == want:
            return 1
        if ESSENCES.get(have) == want:
            return 3  # split a greater essence into three lesser
        if ESSENCES.get(want) == have:
            return 1 / 3  # combine three lesser essences into a greater
        return None

    def seg_label(g):
        return f"{g['plan']['pname']} {g['from']}->{g['to']}"

    def sale_value(iid):
        """What one `iid` would fetch: the AH after the cut, else the vendor."""
        a = ah_sell(iid)
        return a * (1 - frdata.AH_CUT) if a else sell_price(iid)

    def joint_inputs(ev, pi):
        """What re-planning plan `pi` should know from the last pass: how much of each item crafts still
        want (what was bought, plus what plan pi itself supplied, since it's being re-decided), and what the
        other plans have spare (sold leftovers, plus what they handed to plan pi)."""
        want, spare = {}, {}
        for f in ev["flows"]:
            if f["src"]["key"][0] == pi:
                want[f["dst"]["iid"]] = want.get(f["dst"]["iid"], 0) + f["gives"]
            elif f["dst"]["key"][0] == pi:
                spare[f["iid"]] = spare.get(f["iid"], 0) + f["qty"]
        for d in ev["demands"]:
            if d["left"] > 1e-9:
                want[d["iid"]] = want.get(d["iid"], 0) + d["left"]
        for p in ev["producers"]:
            if p["key"][0] == pi:
                continue
            if p["left"] > 1e-9:
                spare[p["iid"]] = spare.get(p["iid"], 0) + p["left"]
            for m, q in p["de_left"].items():
                spare[m] = spare.get(m, 0) + q
        return want, spare

    # ------------------------------------------------------------ plan, pool, re-plan with joint prices
    # Pass 1 plans each profession on its own. Each later pass re-plans every profession knowing what the
    # last pass's crafts still needed and had left over, until the recipes stop changing.
    passes, inputs, seen = [], [({}, {}) for _ in wanted], {}
    for _ in range(5):
        plans = [plan_profession(p, t, *inputs[i]) for i, (p, t) in enumerate(wanted)]
        ev = evaluate(plans)
        sig = tuple(tuple((g.get("sid"), g["from"], g["to"]) for g in P["segs"]) for P in plans)
        passes.append((ev["net"], plans, ev, sig))
        if gross or sig in seen:
            break
        seen[sig] = len(passes) - 1
        inputs = [joint_inputs(ev, i) for i in range(len(wanted))]
    settled = gross or len(passes) == 1 or passes[-1][3] == passes[-2][3]
    if settled:
        pick = passes[-1]
    else:  # a cycle, or no fixed point in time: the cheapest pass of the ones tried after the first
        pick = min(passes[seen.get(sig, 1):], key=lambda x: x[0])
    _, plans, ev, sig = pick
    first = passes[0]
    demands, producers, flows = ev["demands"], ev["producers"], ev["flows"]
    lines, made, learn_list = ev["lines"], ev["made"], ev["learn_list"]
    for P in plans:
        if not P["ts"]:
            print(f"(no recipe capture for {P['pname']}: open its window in game, then /snap; planning from trainer data only)")

    def flow_lines(p):
        out = []
        kept = [f for f in flows if f["src"] is p and f["kind"] == "keep"]
        if kept:
            out.append(f"-> keep ~{sum(f['qty'] for f in kept):.0f} for "
                       + ", ".join(dict.fromkeys(f"{seg_label(f['dst']['seg'])} ({f['dst']['seg']['rc']['name']})"
                                                 for f in kept)))
        if p["de_units"]:
            parts = []
            for m, got in p["de_got"].items():
                if got < 0.5:
                    continue
                to = []
                for f in flows:
                    if f["src"] is p and f["kind"] == "de" and f["iid"] == m:
                        d = f["dst"]
                        to.append(seg_label(d["seg"]) + (f" as ~{f['gives']:.0f} {d['name']}" if d["iid"] != m else ""))
                left = p["de_left"].get(m, 0)
                where = (("for " + ", ".join(dict.fromkeys(to))) if to else "") \
                    + ("; " if to and left >= 0.5 else "") + (f"sell ~{left:.0f}" if left >= 0.5 and to else "sell" if not to else "")
                parts.append(f"~{got:.0f} {item_name(m)} ({where})")
            out.append(f"-> disenchant ~{p['de_units']:.0f}: " + ", ".join(parts))
        return out

    # ------------------------------------------------------------ print each plan
    for P in plans:
        pname, ts, cur, stop, cap, goal, ranks = (P[k] for k in ("pname", "ts", "cur", "stop", "cap", "goal", "ranks"))
        master_chef = P["master_chef"]
        if P is not plans[0]:
            print()
        print(f"## {pname} plan: {cur} -> {stop}" + (f" (cap {cap}; target {goal})" if goal > cap else "")
              + (f"; recipes recorded {ts.get('capturedAt')}" if ts else ""))
        if not tal["found"]:
            print("(profession talents aren't in this snapshot, so none are assumed: /snap to capture them)")
        elif tal["overtime"] or tal["bartering"] or master_chef:
            bits = [f"Working Overtime +{tal['overtime']:.0%} chance"] if tal["overtime"] else []
            bits += [f"Bartering -{tal['bartering']:.0%} vendor prices"] if tal["bartering"] else []
            bits += [f"Master Chef +{master_chef:.0%} output"] if master_chef else []
            print("(talents: " + ", ".join(bits) + ")")
        if gross:
            print("(--gross: what the products are worth is ignored)")
        elif not use_de:
            print("(disenchanting not counted: no Enchanting on this character; --de to count it)")
        for g in P["segs"]:
            if g["sid"] is None:
                print(f"- {g['from']}: no recipe gives points here with the current options (try --vendor)")
                continue
            rc, crafts = g["rc"], g["n"]
            o, y, gr, x = rc["th"]
            colour = "orange" if g["to"] <= y else "orange/yellow" if g["from"] < y else "yellow"
            mats = ", ".join(f"{c}x {n}" for _, n, c in rc["reagents"])
            worth = ""
            if g["route"]:
                net = crafts * g["eff"]
                tsm_note = ""
                if g["route"] == "AH" and umbral_hi and rc.get("creates"):
                    u = umbral.item_price(rc["creates"], faction=me.get("faction"), cached_only=True)
                    if u and (u.get("sale_rate") is not None or u.get("sold_per_day") is not None):
                        bits = []
                        if u.get("sale_rate") is not None:
                            bits.append(f"{u['sale_rate'] * 100:.0f}% sale rate")
                        if u.get("sold_per_day") is not None:
                            spd = u["sold_per_day"]
                            bits.append(f"~{spd:.1f}/day" if spd < 10 else f"~{spd:.0f}/day")
                        tsm_note = f" (TSM US: {', '.join(bits)})"
                worth = (f"; {ROUTE_TEXT[g['route']]} {money(round(g['value']))} each{tsm_note}, so "
                         + (f"~{money(round(-net))} PROFIT ({-g['eff'] / g['cost']:.1%} margin)" if net < 0
                            else f"~{money(round(net))} net"))
            made_ = f" (makes {rc['qty']:g} each)" if rc["qty"] != 1 else ""
            print(f"- {g['from']}->{g['to']}: {rc['name']} x~{crafts}{made_} ({colour}; {o}/{y}/{gr}/{x}) [{learn_tag(rc)}]  "
                  f"{mats} = {money(round(g['cost']))} each, ~{money(round(crafts * g['cost']))}{worth}")
            for t in flow_lines(g["prod"]) if g.get("prod") else []:
                print(f"    {t}")
        if stop < goal:
            print(f"- cap {cap}: train the next {pname} rank at a trainer to go past it"
                  + (f" (rank spells at skill {', '.join(str(r[0]) for r in ranks)})" if ranks else ""))
        elif stop > cap:
            need_ranks = [(sk, c) for sk, c in ranks if sk >= cap - 25 and sk < stop]
            if need_ranks:
                bits = ", ".join(f"skill {sk} ({money(c)})" for sk, c in need_ranks)
                print(f"- note: crosses current cap {cap}; train next {pname} rank(s) at: {bits}")

    if not gross and first[3] != sig:
        print(f"\n(joint pricing changed the recipes: a product a later craft needs counts at what buying it would cost,"
              f" until that need is covered. Choosing recipes per profession instead would spend"
              f" ~{money(round(first[2]['shop_total']))} up front, net ~{money(round(first[0]))}"
              + ("" if settled else "; the passes didn't settle, so this is the cheapest of them") + ")")

    # ------------------------------------------------------------ order across professions
    if len(plans) > 1:
        nodes = [g for P in plans for g in P["segs"] if g["sid"] is not None]
        deps = {id(g): set() for g in nodes}
        for P in plans:
            prev_g = None
            for g in P["segs"]:
                if g["sid"] is None:
                    continue
                if prev_g is not None:
                    deps[id(g)].add(id(prev_g))
                prev_g = g
        for f in flows:
            if f["src"]["seg"] is not f["dst"]["seg"]:
                deps[id(f["dst"]["seg"])].add(id(f["src"]["seg"]))
        done, order, loop = set(), [], False
        while len(order) < len(nodes):
            ready = [g for g in nodes if id(g) not in done and deps[id(g)] <= done]
            if not ready:
                loop = True
                ready = [g for g in nodes if id(g) not in done]
            g = min(ready, key=lambda g: (g["key"][1], g["key"][0]))
            done.add(id(g))
            order.append(g)
        print("\n## Order (each step comes after the ones that make its materials)")
        for k, g in enumerate(order, 1):
            p = g.get("prod")
            tail = f", then disenchant ~{p['de_units']:.0f}" if p and p["de_units"] >= 0.5 else ""
            print(f"{k}. {seg_label(g)}: {g['rc']['name']} x~{g['n']}{tail}")
        if loop:
            print("(some steps feed each other both ways: do them side by side)")

    # ------------------------------------------------------------ shopping list
    print(f"\n## Shopping list (minus what's in your bags and bank; bank as of {snap.get('bankCapturedAt') or 'never'})")
    for iid, L in sorted(lines.items(), key=lambda kv: (kv[0] not in made, kv[1]["name"])):
        have_b, have_k = bags.get(iid, 0), bank.get(iid, 0)
        line_ = f"- {L['name']} [{iid}]: need {L['need']}, have {have_b}" + (f" + {have_k} in bank" if have_k else "")
        if L["inside"] >= 0.5:
            line_ += ", ~" + ", ~".join(f"{q:.0f} from {how}" for how, q in L["src"].items())
        if iid in made:
            to_make, crafts, rc = made[iid]
            if to_make:
                line_ += (f" -> MAKE {to_make}" + (f" ({crafts} crafts)" if crafts != to_make else "")
                          + f" with {rc['name']}, cheaper than buying at {money(price(iid)[0])}; reagents below")
        buy = math.ceil(L["buy"] - 1e-6)
        if buy:
            u, where = L["unit"]
            line_ += f" -> buy {buy} @ {money(u)} ({where}) = {money((u or 0) * buy)}"
        print(line_)
    for _, n, lr, sk in learn_list:
        if lr["kind"] == "vendor":
            print(f"- buy the {n} pattern from {lr['name']} ({lr['zone'] or '?'}): {money(lr['cost'])}, needs skill {sk}"
                  + (" (limited stock)" if lr.get("limited") else ""))
        elif lr["kind"] == "trainer":
            who = f" {lr['name']} ({lr['zone'] or '?'})" if lr.get("name") else ""
            print(f"- learn {n}: {money(lr['cost'])} (trainer{who}, needs skill {sk})")
    print(f"Total to spend: ~{money(round(ev['shop_total']))} (materials at the prices above; expected crafts, so +/- a few)")
    if ev["inside_value"]:
        print(f"Your own crafts supply ~{money(round(ev['inside_value']))} of the materials (at what buying them would cost;"
              " disenchant yields are expected values from ForeverRecipes' provisional tables)")
    if ev["total_back"]:
        net = ev["net"]
        print(f"Selling {'the rest of ' if flows else ''}the products as suggested brings back ~{money(round(ev['total_back']))}, so "
              + (f"the whole run nets ~{money(round(-net))} profit" if net < 0 else f"the net cost is ~{money(round(net))}")
              + (" (AH sales capped by TSM US avg_sale via Umbral Market, illiquid items ignored, after 5% cut)"
                 if umbral_hi else " (AH sales at the lower of the last scan and the 7-day median, after the 5% cut)"))
    if umbral_hi:
        print(f"({umbral.ATTRIBUTION})")
    skipped = {k: v for P in plans for k, v in P["skipped"].items()}
    currency_only = {k: v for P in plans for k, v in P["currency_only"].items()}
    if skipped:
        print("\nSkipped (no price): " + "; ".join(f"{k}: {v}" for k, v in sorted(skipped.items())))
    if currency_only:
        print("Patterns sold only for a currency (not planned): "
              + "; ".join(f"{k} ({v})" for k, v in sorted(currency_only.items())))


if __name__ == "__main__":
    main(sys.argv[1:])

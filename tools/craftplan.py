#!/usr/bin/env python3
"""Cheapest skill-up plan for a profession, counting what the products are worth.

Usage:
  tools/craftplan.py leatherworking            # from current skill to the current cap
  tools/craftplan.py leatherworking 100        # to a target skill
  tools/craftplan.py leatherworking --vendor   # also consider patterns bought from vendors with gold
  tools/craftplan.py leatherworking --known    # only recipes I already know
  tools/craftplan.py leatherworking --gross    # ignore what the products are worth (material cost only)
  tools/craftplan.py leatherworking --de       # count disenchanting as a way to cash in products
  tools/craftplan.py tailoring --no-make       # buy intermediates (bolts, thread) instead of crafting them
                                               # (on by default when this character has Enchanting)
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
from db import connect, money, player, vendors_for  # noqa: E402

WCDB_CACHE = os.path.join(build_db.ROOT, "data", "warcraftdb")
WCDB_URL = "https://forever.warcraftdb.com/api/data/node/spell/{}"
MAX_AGE = 14 * 86400
COOKING = 185
ROUTE_TEXT = {"AH": "sells on the AH for", "Vendor": "vendors for", "DE": "disenchants into"}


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
    no_make = flag("--no-make")
    flag("--net")  # resale is the default now; still accepted so old notes keep working
    floor = 0.10
    if "--floor" in argv:
        i = argv.index("--floor")
        floor = float(argv[i + 1])
        del argv[i:i + 2]
    if not argv:
        sys.exit(__doc__)
    prof = argv[0].lower()
    target = int(argv[1]) if len(argv) > 1 else None

    data, _ = char.load()
    me_key = char.pick(data)
    snap = data.get(me_key) or {}
    ts = next((v for k, v in (snap.get("tradeskills") or {}).items() if k.lower() == prof), None)
    skill_row = next((s for s in snap.get("skills") or [] if (s.get("name") or "").lower() == prof), None)
    if not skill_row:
        sys.exit(f"snapshot has no {prof} skill")
    cur, cap = skill_row["rank"], skill_row["max"]
    if not ts:
        print(f"(no recipe capture for {prof}: open its window in game, then /snap; planning from trainer data only)")
    known = {r["id"]: r for r in (ts or {}).get("recipes") or [] if r.get("id")}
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
    line = frdata.LINE_BY_NAME.get(prof)
    tal = frdata.talents(snap)
    stand = frdata.standings(snap)
    fac = frdata.faction_letter(snap)
    level = (snap.get("basics") or {}).get("level") or 0
    my_spells = frdata.known_spell_ids(snap)
    use_de = de_flag or any((s.get("name") or "").lower() == "enchanting" for s in snap.get("skills") or [])
    master_chef = tal["master_chef"] if line == COOKING else 0.0
    my_zone = (snap.get("location") or {}).get("zone")

    con = connect()
    pname = con.execute("SELECT profession FROM recipes WHERE lower(profession)=? LIMIT 1", (prof,)).fetchone()
    pname = pname[0] if pname else frdata.LINES.get(line)
    if not pname:
        sys.exit(f"no recipes for {prof!r} in ForeverRecipes or WhatsTraining data")
    ranks = [(r["skill"], r["cost"]) for r in con.execute(
        "SELECT r.skill, r.cost FROM recipes r JOIN spell_names s ON s.id=r.spell_id "
        "WHERE r.profession=? AND s.name=? ORDER BY r.skill", (pname, pname))]
    goal = target or cap
    stop = min(goal, cap)

    latest = con.execute("SELECT max(last_day) FROM ah_prices").fetchone()[0]
    me = player()

    def ah(iid):
        row = con.execute("SELECT min_price FROM ah_prices WHERE item_id=?", (iid,)).fetchone()
        return row[0] if row and row[0] else None

    def ah_sell(iid):
        """AH price to value a product at: the lower of the last scan and the median of the last 7 scan days."""
        row = con.execute("SELECT min_price, history FROM ah_prices WHERE item_id=?", (iid,)).fetchone()
        if not row or not row["min_price"]:
            return None
        hist = json.loads(row["history"] or "{}")
        days = [v.get("low") or v.get("high") for _, v in sorted(hist.items(), key=lambda kv: int(kv[0]))[-7:]]
        days = [d for d in days if d]
        return min(row["min_price"], statistics.median(days)) if days else row["min_price"]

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
        a = con.execute("SELECT min_price, last_day FROM ah_prices WHERE item_id=?", (iid,)).fetchone()
        if a and a["min_price"]:
            opts.append((a["min_price"], "AH" + ("" if a["last_day"] == latest else " (old scan)")))
        if opts:
            return min(opts, key=lambda o: o[0])
        if con.execute("SELECT 1 FROM item_sources WHERE item_id=? AND kind='vendor' LIMIT 1", (iid,)).fetchone():
            return None, "vendor (price not recorded: check `tools/db.py sells`)"
        return None, "no price"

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
                # a trainer in the zone I'm in beats a few copper saved across the world
                learn = min(trainers, key=lambda o: (o["zone"] != my_zone, o["cost"], o["skill"] or 0))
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
        total = 0
        for iid, name, cnt in rc["reagents"]:
            u, where = unit(iid)
            if u is None:
                skipped[rc["name"]] = f"no price for {name} ({where})"
                total = None
                break
            total += u * cnt
        if total is None:
            del recipes[sid]
            continue
        rc["cost"], rc["route"], rc["value"] = total, None, 0
        if not gross and rc["creates"]:
            rs = frdata.resale(fr, rc["creates"], rc["qty"], ah_sell(rc["creates"]), sell_price(rc["creates"]), ah, de=use_de)
            rc["route"], rc["value"] = rs["best"]
        rc["eff"] = total - rc["value"]  # negative: a craft makes money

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
            per_point = max(rc["eff"], floor * rc["cost"]) / p
            if sid not in learned:
                covers = max(1, min(rc["th"][3], stop) - s)
                per_point += (rc["learn"]["cost"] or 0) / covers
            key = (round(per_point), -p, rc["eff"] / p)
            if best is None or key < best[0]:
                best = (key, sid, p)
        if not best:
            plan.append((s, None, 0))
            break
        _, sid, p = best
        learned.add(sid)
        plan.append((s, sid, p))
        s += 1

    # compress into segments
    segs = []
    for s, sid, p in plan:
        if sid is None:
            segs.append({"from": s, "to": s, "sid": None})
            break
        if segs and segs[-1]["sid"] == sid:
            segs[-1]["to"] = s + 1
            segs[-1]["crafts"] += 1 / p
        else:
            segs.append({"from": s, "to": s + 1, "sid": sid, "crafts": 1 / p})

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
    need, total_cost, total_back, learn_list = {}, 0, 0, []
    for g in segs:
        if g["sid"] is None:
            print(f"- {g['from']}: no recipe gives points here with the current options (try --vendor)")
            continue
        rc = recipes[g["sid"]]
        crafts = round(g["crafts"] + 0.49)
        o, y, gr, x = rc["th"]
        colour = "orange" if g["to"] <= y else "orange/yellow" if g["from"] < y else "yellow"
        if not rc["known"] and rc["id"] not in [lr[0] for lr in learn_list]:
            learn_list.append((rc["id"], rc["name"], rc["learn"], rc["skill"]))
        mats = ", ".join(f"{c}x {n}" for _, n, c in rc["reagents"])
        cost = crafts * rc["cost"]
        total_cost += cost
        worth = ""
        if rc["route"]:
            back = crafts * rc["value"]
            total_back += back
            net = crafts * rc["eff"]
            worth = (f"; {ROUTE_TEXT[rc['route']]} {money(rc['value'])} each, so "
                     + (f"~{money(-net)} PROFIT ({-rc['eff'] / rc['cost']:.1%} margin)" if net < 0
                        else f"~{money(net)} net"))
        made = f" (makes {rc['qty']:g} each)" if rc["qty"] != 1 else ""
        print(f"- {g['from']}->{g['to']}: {rc['name']} x~{crafts}{made} ({colour}; {o}/{y}/{gr}/{x}) [{learn_tag(rc)}]  "
              f"{mats} = {money(rc['cost'])} each, ~{money(cost)}{worth}")
        for iid, n, c in rc["reagents"]:
            need[iid] = (n, need.get(iid, (n, 0))[1] + c * crafts)
    if stop < goal:
        print(f"- cap {cap}: train the next {pname} rank at a trainer to go past it"
              + (f" (rank spells at skill {', '.join(str(r[0]) for r in ranks)})" if ranks else ""))

    # intermediates I'll craft (e.g. bolts of cloth) are replaced by their own reagents, two levels deep
    made = {}
    frontier = [iid for iid in need if unit(iid)[1].startswith("craft")]
    for _ in range(2):
        nxt = []
        for iid in frontier:
            if iid in made:
                continue
            rc = by_output[iid]
            to_make = max(0, need[iid][1] - bags.get(iid, 0) - bank.get(iid, 0))
            crafts = math.ceil(to_make / rc["qty"]) if to_make else 0
            made[iid] = (to_make, crafts, rc)
            for sub, sn, sc in rc["reagents"]:
                need[sub] = (sn, need.get(sub, (sn, 0))[1] + sc * crafts)
                if unit(sub)[1].startswith("craft") and sub not in made:
                    nxt.append(sub)
        frontier = nxt

    print(f"\n## Shopping list (minus what's in your bags and bank; bank as of {snap.get('bankCapturedAt') or 'never'})")
    shop_total = 0
    for iid, (n, cnt) in sorted(need.items(), key=lambda kv: (kv[0] not in made, kv[1][0])):
        have_b, have_k = bags.get(iid, 0), bank.get(iid, 0)
        line_ = f"- {n} [{iid}]: need {cnt}, have {have_b}" + (f" + {have_k} in bank" if have_k else "")
        if iid in made:
            to_make, crafts, rc = made[iid]
            if to_make:
                line_ += (f" -> MAKE {to_make}" + (f" ({crafts} crafts)" if crafts != to_make else "")
                          + f" with {rc['name']}, cheaper than buying at {money(price(iid)[0])}; reagents below")
            print(line_)
            continue
        buy = max(0, cnt - have_b - have_k)
        u, where = unit(iid)
        if buy:
            c = (u or 0) * buy
            shop_total += c
            line_ += f" -> buy {buy} @ {money(u)} ({where}) = {money(c)}"
        print(line_)
    for sid, rc in intermediates.items():
        if sid in need_ids_crafted(need, by_output) and sid not in [lr[0] for lr in learn_list]:
            learn_list.append((sid, rc["name"], rc["learn"], rc["skill"]))
    for _, n, lr, sk in learn_list:
        shop_total += lr["cost"] or 0
        if lr["kind"] == "vendor":
            print(f"- buy the {n} pattern from {lr['name']} ({lr['zone'] or '?'}): {money(lr['cost'])}, needs skill {sk}"
                  + (" (limited stock)" if lr.get("limited") else ""))
        elif lr["kind"] == "trainer":
            who = f" {lr['name']} ({lr['zone'] or '?'})" if lr.get("name") else ""
            print(f"- learn {n}: {money(lr['cost'])} (trainer{who}, needs skill {sk})")
    print(f"Total to spend: ~{money(shop_total)} (materials at the prices above; expected crafts, so +/- a few)")
    if total_back:
        net = shop_total - total_back
        print(f"Selling the products as suggested brings back ~{money(total_back)}, so "
              + (f"the whole run nets ~{money(-net)} profit" if net < 0 else f"the net cost is ~{money(net)}")
              + " (AH sales at the lower of the last scan and the 7-day median, after the 5% cut)")
    if skipped:
        print("\nSkipped (no price): " + "; ".join(f"{k}: {v}" for k, v in sorted(skipped.items())))
    if currency_only:
        print("Patterns sold only for a currency (not planned): "
              + "; ".join(f"{k} ({v})" for k, v in sorted(currency_only.items())))


if __name__ == "__main__":
    main(sys.argv[1:])

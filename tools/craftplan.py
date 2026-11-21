#!/usr/bin/env python3
"""Cheapest skill-up plan for a profession, from my real recipes, Forever's colour thresholds and my prices.

Usage:
  tools/craftplan.py leatherworking            # from current skill to the current cap
  tools/craftplan.py leatherworking 100        # to a target skill
  tools/craftplan.py leatherworking 100 --vendor   # also consider patterns sold by vendors (no rep needed)
  tools/craftplan.py leatherworking --known    # only recipes I already know
  tools/craftplan.py leatherworking --net      # rank by cost minus what the product vendors for (Wowhead sell price)

How it works:
- Recipes I know (and their exact reagents) come from the snapshot's tradeskill capture, recorded when the
  profession window opens. Learnable recipes come from WhatsTraining (trainer cost, skill needed).
- Skill-up colour thresholds (orange/yellow/green/grey) come from forever.warcraftdb.com's spell API
  (cached in data/warcraftdb/). Chance of a point: 100% below yellow, then (grey - skill)/(grey - yellow),
  which is the Classic formula; Forever may differ slightly.
- Reagent prices: a recorded vendor price beats the AH (tools/db.py's data), then warcraftdb's listed vendor price
  (per purchase, before reputation discount) if it's below the AH; reagents I carry are free.
  An intermediate I can craft (e.g. Cured Light Hide) costs the cheaper of buying it or making it.
- At each skill point it picks the recipe with the lowest expected cost per point; a recipe I'd have to
  learn has its trainer cost spread over the points it can cover.
"""
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db  # noqa: E402
import char  # noqa: E402
from db import connect, money, player, vendors_for  # noqa: E402

WCDB_CACHE = os.path.join(build_db.ROOT, "data", "warcraftdb")
WCDB_URL = "https://forever.warcraftdb.com/api/data/node/spell/{}"
MAX_AGE = 14 * 86400


def thresholds(spell_id):
    """(orange, yellow, green, grey) for a recipe spell, or None."""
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


def need_ids_crafted(need, by_output):
    """Recipe IDs of intermediates the shopping list will craft."""
    return {by_output[i]["id"] for i in need if i in by_output}


def chance(th, skill):
    orange, yellow, green, grey = th
    if skill < orange:
        return 0.0  # can't learn/craft yet: shouldn't happen (filtered by required skill)
    if skill < yellow:
        return 1.0
    if skill >= grey:
        return 0.0
    return (grey - skill) / (grey - yellow)


def main(argv):
    def flag(n):
        if n in argv:
            argv.remove(n)
            return True
        return False

    vendor_ok, known_only, net = flag("--vendor"), flag("--known"), flag("--net")
    if not argv:
        sys.exit(__doc__)
    prof = argv[0].lower()
    target = int(argv[1]) if len(argv) > 1 else None

    data, _ = char.load()
    snap = data.get(data.get("_last")) or {}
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

    con = connect()
    pname = con.execute("SELECT profession FROM recipes WHERE lower(profession)=? LIMIT 1", (prof,)).fetchone()
    if not pname:
        sys.exit(f"no recipes for {prof!r} in WhatsTraining data")
    pname = pname[0]
    ranks = [(r["skill"], r["cost"]) for r in con.execute(
        "SELECT r.skill, r.cost FROM recipes r JOIN spell_names s ON s.id=r.spell_id "
        "WHERE r.profession=? AND s.name=? ORDER BY r.skill", (pname, pname))]
    goal = target or cap
    stop = min(goal, cap)

    latest = con.execute("SELECT max(last_day) FROM ah_prices").fetchone()[0]
    me = player()

    def price(iid):
        """(copper each, where) — vendor beats AH."""
        v = con.execute("""SELECT vi.price, vi.stack, vs.name FROM vendor_items vi JOIN vendors_seen vs ON vs.npc_id=vi.npc_id
                           WHERE vi.item_id=? ORDER BY vi.price LIMIT 1""", (iid,)).fetchone()
        if v:
            each = v["price"] / (v["stack"] or 1) if (v["stack"] or 1) > 1 else v["price"]
            return each, f"vendor {v['name']}"
        a = con.execute("SELECT min_price, last_day FROM ah_prices WHERE item_id=?", (iid,)).fetchone()
        qv = con.execute("SELECT 1 FROM item_sources WHERE item_id=? AND kind='vendor' LIMIT 1", (iid,)).fetchone()
        # Unvisited vendors: warcraftdb's listed price (cheapest, nearest on ties); no stack size, so per purchase
        wv = [x for x in vendors_for(con, iid, me, me.get("faction"), pins=False)[0]
              if x["listed"] is not None and not x["tokens"]]
        if wv:
            best = min(wv, key=lambda x: x["listed"])
            if not (a and a["min_price"] and a["min_price"] < best["listed"]):
                return best["listed"], f"vendor {best['name']}, {best['where']} (warcraftdb price, not visited)"
        if a and a["min_price"]:
            where = "AH" + ("" if a["last_day"] == latest else " (old scan)")
            if wv:
                where += f"; cheaper than {best['name']}'s {money(best['listed'])} (warcraftdb)"
            elif qv:
                where += "; a vendor also sells it (price not recorded: check `tools/db.py sells`)"
            return a["min_price"], where
        if qv:
            return None, "vendor (price not recorded)"
        return None, "no price"

    # candidate recipes
    rows = con.execute("SELECT * FROM recipes WHERE profession=? AND creates IS NOT NULL", (pname,)).fetchall()
    recipes = {}
    for r in rows:
        sid = r["spell_id"]
        is_known = sid in known
        if (r["skill"] or 0) > stop and not is_known:
            continue
        srcs = set((r["sources"] or "").split(","))
        learn_cost = None
        if not is_known:
            if known_only:
                continue
            if "trainer" in srcs:
                learn_cost = r["cost"] or 0
            elif vendor_ok and "vendor" in srcs and not r["reputation"]:
                learn_cost = None  # vendor pattern: price unknown here
            else:
                continue
        recipes[sid] = {"id": sid, "skill": r["skill"], "creates": r["creates"], "known": is_known,
                        "learn": learn_cost, "vendor_pattern": (not is_known and learn_cost is None),
                        "name": (known.get(sid) or {}).get("name")}
    for sid, k in known.items():  # known recipes WhatsTraining lacks
        if sid not in recipes:
            recipes[sid] = {"id": sid, "skill": 0, "creates": k.get("creates"), "known": True, "learn": None,
                            "vendor_pattern": False, "name": k.get("name")}

    # thresholds + reagents
    for sid, rc in list(recipes.items()):
        th = thresholds(sid)
        if not th or th[3] <= cur:
            del recipes[sid]
            continue
        rc["th"] = th
        if rc["known"]:
            rc["reagents"] = [(x["id"], x["name"], x["count"]) for x in known[sid]["reagents"]]
        else:
            rc["reagents"] = reagents_from_tooltip(sid)
        if not rc["name"]:
            n = con.execute("SELECT name FROM spell_names WHERE id=?", (sid,)).fetchone()
            rc["name"] = n[0] if n else f"spell {sid}"
        if not rc["reagents"]:
            del recipes[sid]

    # unit cost of each reagent (buy, or craft an intermediate from a known/trainer recipe)
    by_output = {rc["creates"]: rc for rc in recipes.values()}
    memo = {}
    intermediates = {}

    def unit(iid, depth=0):
        if iid in memo:
            return memo[iid]
        buy, where = price(iid)
        best = (buy, where)
        rc = by_output.get(iid)
        if rc and depth < 2:
            parts = [unit(r[0], depth + 1)[0] for r in rc["reagents"]]
            if all(p is not None for p in parts):
                craft = sum(p * r[2] for p, r in zip(parts, rc["reagents"]))
                if buy is None or craft < buy:
                    best = (craft, f"craft ({rc['name']})" + ("" if rc["known"] else
                            f"; LEARN it at trainer {money(rc['learn'])}, needs {rc['skill']}"))
                    if not rc["known"] and rc["learn"] is not None:
                        intermediates[rc["id"]] = rc
        memo[iid] = best
        return best

    skipped = {}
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
        else:
            rc["cost"] = total
            rc["sell"] = 0
            if net and rc.get("creates"):
                try:
                    import tooltip
                    rc["sell"] = tooltip.get(int(rc["creates"])).get("sell_price") or 0
                except Exception:
                    rc["sell"] = 0
            rc["eff"] = max(0, total - rc["sell"])  # what a craft really costs if the product is vendored

    # greedy plan
    plan, learned = [], set(sid for sid, rc in recipes.items() if rc["known"])
    s = cur
    while s < stop:
        best = None
        for sid, rc in recipes.items():
            if rc["skill"] > s or rc["vendor_pattern"]:
                continue
            p = chance(rc["th"], s)
            if p <= 0:
                continue
            per_point = rc["eff"] / p
            if sid not in learned:
                covers = max(1, min(rc["th"][3], stop) - s)
                per_point += (rc["learn"] or 0) / covers
            if best is None or per_point < best[0]:
                best = (per_point, sid, p)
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
    need, total_cost, learn_list = {}, 0, []
    for g in segs:
        if g["sid"] is None:
            print(f"- {g['from']}: no recipe gives points here with the current options (try --vendor)")
            continue
        rc = recipes[g["sid"]]
        crafts = round(g["crafts"] + 0.49)
        o, y, gr, x = rc["th"]
        colour = "orange" if g["to"] <= y else "orange/yellow" if g["from"] < y else "yellow"
        tag = "known" if rc["known"] else f"LEARN at trainer {money(rc['learn'])}, needs {rc['skill']}"
        if not rc["known"] and rc["id"] not in [l[0] for l in learn_list]:
            learn_list.append((rc["id"], rc["name"], rc["learn"], rc["skill"]))
        mats = ", ".join(f"{c}x {n}" for _, n, c in rc["reagents"])
        cost = crafts * rc["cost"]
        total_cost += cost
        vend = (f"; vendors for {money(rc['sell'])}, so ~{money(crafts * rc['eff'])} net" if rc.get("sell") else "")
        print(f"- {g['from']}->{g['to']}: {rc['name']} x~{crafts} ({colour}; {o}/{y}/{gr}/{x}) [{tag}]  "
              f"{mats} = {money(rc['cost'])} each, ~{money(cost)}{vend}")
        for iid, n, c in rc["reagents"]:
            need[iid] = (n, need.get(iid, (n, 0))[1] + c * crafts)
    if stop < goal:
        nxt = next(((sk, c) for sk, c in ranks if sk <= stop and sk > 0), None)
        print(f"- cap {cap}: train the next {pname} rank at a trainer to go past it"
              + (f" (rank spells at skill {', '.join(str(r[0]) for r in ranks)})" if ranks else ""))

    print(f"\n## Shopping list (minus what's in your bags and bank; bank as of {snap.get('bankCapturedAt') or 'never'})")
    shop_total = 0
    for iid, (n, cnt) in sorted(need.items(), key=lambda kv: kv[1][0]):
        have_b, have_k = bags.get(iid, 0), bank.get(iid, 0)
        buy = max(0, cnt - have_b - have_k)
        u, where = unit(iid)
        line = f"- {n} [{iid}]: need {cnt}, have {have_b}" + (f" + {have_k} in bank" if have_k else "")
        if buy:
            c = (u or 0) * buy
            shop_total += c
            verb = "make" if where.startswith("craft") else "buy"
            line += f" -> {verb} {buy} @ {money(u)} ({where}) = {money(c)}"
        print(line)
    for sid, rc in intermediates.items():
        if sid in need_ids_crafted(need, by_output) and sid not in [l[0] for l in learn_list]:
            learn_list.append((sid, rc["name"], rc["learn"], rc["skill"]))
    for _, n, c, sk in learn_list:
        shop_total += c or 0
        print(f"- learn {n}: {money(c)} (trainer, needs skill {sk})")
    print(f"Total to spend: ~{money(shop_total)} (materials at the prices above; expected crafts, so +/- a few)")
    if skipped:
        print("\nSkipped (no price): " + "; ".join(f"{k}: {v}" for k, v in sorted(skipped.items())))


if __name__ == "__main__":
    main(sys.argv[1:])

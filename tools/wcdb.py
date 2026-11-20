#!/usr/bin/env python3
"""forever.warcraftdb.com's JSON API (unofficial; the user OK'd scripting against it), cached in data/warcraftdb/.

  node(kind, id)           the node's JSON ({data, extra, tabs, ...}), or None
  tab(kind, id, slug)      every row of a tab, all pages joined, or None
  sold_by(item_id)         every vendor of an item: [{npc_id, name, price, tokens, stock, ui_map, zone, reactions}]
  npc_pins(npc_id)         an NPC's map pins: [(ui_map_id, x, y)] in 0-100 zone-map coordinates

warcraftdb has Forever-specific data. Its vendor lists are much fuller than Questie's (62 Sharp Arrow vendors), but it
only knows shops someone has recorded: some NPCs (e.g. Bhaldaran Ravenshade, Landria) have just a name and title,
with no level, spawn pins or shop. Prices are the listed price before any reputation discount.
A cache older than MAX_AGE is refetched; if the site is unreachable the stale cache is used. cached_only=True never touches the network (for bulk callers).

  tools/wcdb.py sold-by <item id>    print the raw vendor list (debugging)
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CACHE = os.path.join(ROOT, "data", "warcraftdb")
BASE = "https://forever.warcraftdb.com/api/data/node/"
MAX_AGE = 7 * 86400


def _get(path, cache_name, cached_only=False):
    p = os.path.join(CACHE, cache_name)
    have = os.path.exists(p)
    if not cached_only and not (have and time.time() - os.path.getmtime(p) < MAX_AGE):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.load(r)
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                data = {"_missing": True}  # warcraftdb has no such node; cache that too
            os.makedirs(CACHE, exist_ok=True)
            with open(p, "w") as f:
                json.dump(data, f)
            return None if data.get("_missing") else data
        except Exception:
            pass
    if not have:
        return None
    with open(p) as f:
        data = json.load(f)
    return None if isinstance(data, dict) and data.get("_missing") else data


def missing(kind, id_):
    """True if warcraftdb answered 404 for this node (it has no record of it at all)."""
    p = os.path.join(CACHE, f"{kind}-{int(id_)}.json")
    try:
        with open(p) as f:
            return bool(json.load(f).get("_missing"))
    except Exception:
        return False


def node(kind, id_, cached_only=False):
    # Same file names craftplan.py has always used (spell-<id>.json), so existing caches stay valid.
    return _get(f"{kind}/{int(id_)}", f"{kind}-{int(id_)}.json", cached_only)


def tab(kind, id_, slug, cached_only=False):
    rows, page, pages = [], 1, 1
    while page <= pages:
        d = _get(f"{kind}/{int(id_)}/tab/{slug}?page={page}", f"{kind}-{int(id_)}-{slug}-p{page}.json", cached_only)
        if not isinstance(d, dict):
            return None
        rows += d.get("rows") or []
        pages = d.get("pages") or 1
        page += 1
    return rows


def reactions(html):
    """{'A': 'Friendly', 'H': 'Hostile'} from warcraftdb's reaction badge HTML."""
    return {fac[0].upper(): r.capitalize()
            for r, fac in re.findall(r'npc-reaction-(\w+)"><img[^>]*faction-(alliance|horde)', html or "")}


def sold_by(item_id, cached_only=False):
    rows = tab("item", item_id, "sold-by", cached_only)
    if rows is None:
        return None
    out = []
    for r in rows:
        loc = r.get("location") or ""
        m = re.search(r"/data/zone/(\d+)", loc)
        cost = r.get("cost") or {}
        stock = r.get("stock")
        out.append({
            "npc_id": r["npc_id"], "name": r.get("name"),
            "price": cost.get("money", r.get("buy_price")), "tokens": cost.get("tokens") or [],
            "stock": None if stock in (None, "∞") else stock,
            "ui_map": int(m.group(1)) if m else None, "zone": re.sub(r"<[^>]+>", "", loc).strip() or None,
            "reactions": reactions(r.get("reaction")),
        })
    return out


def npc_pins(npc_id, cached_only=False):
    d = node("npc", npc_id, cached_only)
    pins = (((d or {}).get("extra") or {}).get("npc_map") or {}).get("pins") or []
    return [(p["ui_map_id"], p["u"] * 100, p["v"] * 100) for p in pins if p.get("ui_map_id") and p.get("u") is not None]


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "sold-by":
        for v in sold_by(int(sys.argv[2])) or []:
            print(v)
    else:
        sys.exit(__doc__)

#!/usr/bin/env python3
"""Umbral Market WoW Forever AH API client, cached locally in data/umbral/.

Free, no-key API (https://umbralmarket.com/forever/developers):
- Whole-house snapshot (/items) and daily history (/history) are fetched at most once
  per hour per house, gzipped, with a descriptive User-Agent.
- Every output showing prices must include "Data by Umbral Market" linking to
  https://umbralmarket.com/forever and link items to https://umbralmarket.com/forever/item/{id}.

Defaults to US PvE (set B, houses 111/114/117 — verified 2026-12-02 against live postings)
and Alliance.

Usage:
  tools/umbral.py <item name|id> [--history [days]] [--set A|B|D|E] [--faction alliance|horde|neutral]
"""
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CACHE = os.path.join(ROOT, "data", "umbral")
BASE = "https://umbralmarket.com/api/forever/v1"
HOME = "https://umbralmarket.com/forever"
ITEM_URL = "https://umbralmarket.com/forever/item/{}"
ATTRIBUTION = f"Data by Umbral Market ({HOME})"
UA = "wow-forever-playthrough-tools/1.0"
MAX_AGE = 3600  # Blizzard publishes each house ~hourly; fetch at most once per hour

DEFAULT_REGION = os.environ.get("WOW_REGION", "us").lower()
DEFAULT_SET = os.environ.get("WOW_RULESET", "B").upper()
DEFAULT_FACTION = "alliance"

SET_LABELS = {"A": "PvP", "B": "PvE", "D": "Roleplay", "E": "Roleplay PvP"}
SET_HOUSES = {
    "A": {"alliance": 110, "horde": 113, "neutral": 116},
    "B": {"alliance": 111, "horde": 114, "neutral": 117},
    "D": {"alliance": 119, "horde": 120, "neutral": 121},
    "E": {"alliance": 123, "horde": 124, "neutral": 125},
}
FACTION_MAP = {"A": "alliance", "H": "horde", "N": "neutral",
               "alliance": "alliance", "horde": "horde", "neutral": "neutral"}

_MEM_ITEMS = {}
_MEM_HIST = {}


def norm_faction(fac):
    if not fac:
        return DEFAULT_FACTION
    return FACTION_MAP.get(fac, FACTION_MAP.get(str(fac).lower(), DEFAULT_FACTION))


def norm_set(ruleset):
    if not ruleset:
        return DEFAULT_SET
    r = str(ruleset).strip().upper()
    if r in SET_HOUSES:
        return r
    aliases = {"PVP": "A", "PVE": "B", "NORMAL": "B", "RP": "D", "ROLEPLAY": "D", "RPPVP": "E", "RP-PVP": "E"}
    return aliases.get(r, DEFAULT_SET)


def house_id(ruleset=None, faction=None):
    s = norm_set(ruleset)
    f = norm_faction(faction)
    return SET_HOUSES[s][f]


def _get(path, cache_name, cached_only=False, max_age=MAX_AGE):
    p = os.path.join(CACHE, cache_name)
    have = os.path.exists(p)
    if not cached_only and not (have and time.time() - os.path.getmtime(p) < max_age):
        try:
            req = urllib.request.Request(
                BASE + path,
                headers={"User-Agent": UA, "Accept-Encoding": "gzip"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                data = json.loads(raw.decode("utf-8"))
            os.makedirs(CACHE, exist_ok=True)
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, p)
            return data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                os.makedirs(CACHE, exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump({"_missing": True}, f)
                return None
        except Exception:
            pass
    if not have:
        return None
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
    return None if isinstance(data, dict) and data.get("_missing") else data


def house_items(region=None, ruleset=None, faction=None, cached_only=False):
    """Load the cached whole-house /items snapshot and index it by item ID and name."""
    reg = (region or DEFAULT_REGION).lower()
    st = norm_set(ruleset)
    fac = norm_faction(faction)
    key = (reg, st, fac)
    if key in _MEM_ITEMS:
        return _MEM_ITEMS[key]
    data = _get(
        f"/items?region={reg}&set={st}&faction={fac}",
        f"items-{reg}-{st}-{fac}.json",
        cached_only=cached_only,
    )
    if not isinstance(data, dict) or not data.get("rows"):
        return None
    fields = data["fields"]
    idx = {name: i for i, name in enumerate(fields)}
    by_id = {}
    by_name = {}
    for raw in data["rows"]:
        row = {f: raw[i] for f, i in idx.items() if i < len(raw)}
        iid = row.get("id")
        if iid is None:
            continue
        by_id.setdefault(iid, []).append(row)
        nm = (row.get("name") or "").lower()
        if nm:
            by_name.setdefault(nm, set()).add(iid)
    # Plain (empty suffix) variant first for every item ID
    for rows in by_id.values():
        rows.sort(key=lambda r: (bool(r.get("sfx")), r.get("minp") or 0))
    parsed = {
        "region": reg,
        "set": st,
        "label": SET_LABELS.get(st, st),
        "faction": fac,
        "house": data.get("house") or house_id(st, fac),
        "updated": data.get("ts") or data.get("updated"),
        "scanned": data.get("scanned"),
        "by_id": by_id,
        "by_name": by_name,
    }
    _MEM_ITEMS[key] = parsed
    return parsed


def house_history(region=None, ruleset=None, faction=None, cached_only=False):
    """Load the cached whole-house daily /history snapshot (up to 90 days)."""
    reg = (region or DEFAULT_REGION).lower()
    st = norm_set(ruleset)
    fac = norm_faction(faction)
    hid = house_id(st, fac)
    key = (reg, hid)
    if key in _MEM_HIST:
        return _MEM_HIST[key]
    data = _get(
        f"/history?region={reg}&house={hid}",
        f"history-{reg}-{hid}.json",
        cached_only=cached_only,
    )
    if not isinstance(data, dict) or not data.get("items"):
        return None
    _MEM_HIST[key] = data
    return data


def item_price(item_id, suffix="", region=None, ruleset=None, faction=None,
               cached_only=False, fallback_item_api=False):
    """Return Umbral Market pricing + TSM regional sales data for one item, or None.

    Uses the cached whole-house snapshot first (zero extra network calls).
    If the item has no active listings in that house and fallback_item_api=True,
    queries /item/{id} (cached 1h) so TSM avg_sale/sale_rate/sold_per_day still resolve.
    """
    iid = int(item_id)
    reg = (region or DEFAULT_REGION).lower()
    st = norm_set(ruleset)
    fac = norm_faction(faction)
    hi = house_items(reg, st, fac, cached_only=cached_only)
    if hi and iid in hi["by_id"]:
        rows = hi["by_id"][iid]
        pick = None
        if suffix:
            sl = suffix.lower()
            pick = next((r for r in rows if (r.get("sfx") or "").lower() == sl), None)
        if pick is None:
            pick = rows[0]
        return {
            "id": iid,
            "name": pick.get("name"),
            "q": pick.get("q"),
            "sfx": pick.get("sfx") or "",
            "variants": len(rows),
            "in_house": True,
            "minp": pick.get("minp"),
            "mkt": pick.get("mkt"),
            "med": pick.get("med"),
            "qty": pick.get("qty"),
            "n": pick.get("n"),
            "chg24": pick.get("chg24"),
            "avg_sale": pick.get("avg_sale"),
            "sale_rate": pick.get("sale_rate"),
            "sold_per_day": pick.get("sold_per_day"),
            "updated": hi.get("updated"),
            "set": st,
            "label": hi.get("label"),
            "faction": fac,
            "url": ITEM_URL.format(iid),
        }
    if not fallback_item_api:
        return None
    d = _get(f"/item/{iid}?region={reg}", f"item-{reg}-{iid}.json", cached_only=cached_only)
    if not isinstance(d, dict) or not d.get("item"):
        return None
    it = d["item"]
    tsm = d.get("tsm") or {}
    prices = [p for p in (d.get("prices") or []) if p.get("set") == st and p.get("faction") == fac]
    pick = None
    if prices:
        if suffix:
            sl = suffix.lower()
            pick = next((p for p in prices if (p.get("sfx") or "").lower() == sl), None)
        if pick is None:
            prices.sort(key=lambda p: (bool(p.get("sfx")), p.get("minp") or 0))
            pick = prices[0]
    return {
        "id": iid,
        "name": it.get("name"),
        "q": it.get("q"),
        "sfx": (pick or {}).get("sfx") or "",
        "variants": len(prices),
        "in_house": pick is not None,
        "minp": (pick or {}).get("minp"),
        "mkt": (pick or {}).get("mkt"),
        "med": (pick or {}).get("med"),
        "qty": (pick or {}).get("qty"),
        "n": (pick or {}).get("n"),
        "chg24": None,
        "avg_sale": tsm.get("avg_sale"),
        "sale_rate": tsm.get("sale_rate"),
        "sold_per_day": tsm.get("sold_per_day"),
        "tsm_market": tsm.get("market"),
        "tsm_historical": tsm.get("historical"),
        "updated": (pick or {}).get("ts") or tsm.get("ts"),
        "set": st,
        "label": SET_LABELS.get(st, st),
        "faction": fac,
        "url": ITEM_URL.format(iid),
    }


def item_history(item_id, days=7, region=None, ruleset=None, faction=None, cached_only=False):
    """Recent daily [(YYYY-MM-DD, minp, mkt, med, qty), ...] for item_id in the house."""
    h = house_history(region, ruleset, faction, cached_only=cached_only)
    if not h:
        return []
    arr = (h.get("items") or {}).get(str(int(item_id)))
    if not arr:
        return []
    ts_days = h.get("days") or []
    out = []
    for ts, row in zip(ts_days, arr):
        if row is None:
            continue
        dt = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%m-%d")
        out.append((dt, row[0], row[1], row[2], row[3]))
    return out[-days:] if days else out


def search_items(query, region=None, ruleset=None, faction=None, limit=20, cached_only=False):
    """Search items currently listed in the cached house snapshot by name substring."""
    hi = house_items(region, ruleset, faction, cached_only=cached_only)
    if not hi:
        return []
    ql = query.strip().lower()
    hits = []
    for nm, iids in hi["by_name"].items():
        if ql in nm:
            for iid in iids:
                r = hi["by_id"][iid][0]
                hits.append((nm != ql, not nm.startswith(ql), -(r.get("sold_per_day") or 0), len(nm), iid))
    hits.sort()
    return [item_price(iid, region=region, ruleset=ruleset, faction=faction, cached_only=True)
            for *_, iid in hits[:limit]]


def tsm_summary(info, money_fn):
    """Compact human summary of TSM regional sales metrics."""
    if not info:
        return None
    avg, rate, spd = info.get("avg_sale"), info.get("sale_rate"), info.get("sold_per_day")
    if avg is None and rate is None and spd is None:
        return "no TSM sales data"
    if not avg and (rate or 0) == 0 and (spd or 0) == 0:
        return "TSM US: 0 sales (0% sale rate, 0/day)"
    parts = []
    if avg:
        parts.append(f"avg sale {money_fn(avg)}")
    if rate is not None:
        parts.append(f"{rate * 100:.1f}% sale rate")
    if spd is not None:
        parts.append(f"{spd:.1f}/day" if spd < 100 else f"{spd:,.0f}/day")
    return "TSM US: " + ", ".join(parts)


def assess_price(price, info, vendor_sell=0):
    """Return a list of short diagnostic flags for a listing price against market + TSM sales."""
    flags = []
    if not info:
        return ["no Umbral Market data"]
    avg = info.get("avg_sale")
    rate = info.get("sale_rate")
    spd = info.get("sold_per_day")
    minp = info.get("minp")
    if avg is not None and avg == 0 and (rate or 0) == 0 and (spd or 0) == 0:
        flags.append("NO RECORDED SALES (0% rate, 0/day — likely won't sell)")
    else:
        if avg and price is not None:
            ratio = price / avg
            if ratio >= 2.5:
                flags.append(f"INFLATED ({ratio:.1f}x US avg sale)")
            elif ratio >= 1.5:
                flags.append(f"above US avg sale ({ratio:.1f}x)")
            elif ratio <= 0.65:
                flags.append(f"underpriced ({ratio:.0%} of US avg sale)")
        if rate is not None and rate < 0.05:
            flags.append(f"VERY LOW sale rate ({rate * 100:.1f}%)")
        elif rate is not None and rate < 0.15:
            flags.append(f"slow mover ({rate * 100:.1f}% sale rate)")
        if spd is not None and spd < 1.0:
            flags.append(f"low volume ({spd:.2f}/day)")
    if minp and price is not None:
        if price > minp:
            flags.append(f"undercut on house (min {_money(minp)})")
    if vendor_sell and price is not None:
        net = price * 0.95
        if net <= vendor_sell:
            flags.append("net after 5% AH cut <= vendor sell (just vendor it)")
        elif net - vendor_sell < vendor_sell * 0.15:
            flags.append(f"thin margin over vendor (net +{_money(net - vendor_sell)}; one expiration deposit eats the profit)")
    if not flags:
        flags.append("looks good")
    return flags


def _money(c):
    if c is None:
        return "?"
    c = int(round(c))
    g, s, cc = c // 10000, c // 100 % 100, c % 100
    return " ".join(p for p in (f"{g}g" if g else "", f"{s}s" if s else "", f"{cc}c" if cc or not (g or s) else "") if p)


def main(argv):
    ruleset = DEFAULT_SET
    faction = DEFAULT_FACTION
    hist_days = 0
    args = []
    i = 0
    while i < len(argv):
        if argv[i] == "--set" and i + 1 < len(argv):
            ruleset = norm_set(argv[i + 1])
            i += 2
        elif argv[i] == "--faction" and i + 1 < len(argv):
            faction = norm_faction(argv[i + 1])
            i += 2
        elif argv[i] == "--history":
            if i + 1 < len(argv) and argv[i + 1].isdigit():
                hist_days = int(argv[i + 1])
                i += 2
            else:
                hist_days = 7
                i += 1
        else:
            args.append(argv[i])
            i += 1
    if not args:
        sys.exit(__doc__)
    q = " ".join(args)
    if q.isdigit():
        items = [item_price(int(q), ruleset=ruleset, faction=faction, fallback_item_api=True)]
        items = [x for x in items if x]
    else:
        items = search_items(q, ruleset=ruleset, faction=faction, limit=15)
    if not items:
        sys.exit(f"No Umbral Market data for {q!r}")
    upd = items[0].get("updated")
    ts = datetime.fromtimestamp(upd).strftime("%Y-%m-%d %H:%M") if upd else "?"
    print(f"({ATTRIBUTION} | US {SET_LABELS.get(ruleset, ruleset)} {faction.capitalize()}, snapshot {ts})")
    for it in items:
        if it["in_house"]:
            house_s = f"min {_money(it['minp'])}, mkt {_money(it['mkt'])}, med {_money(it['med'])}, {it['qty']} up ({it['n']} auctions)"
        else:
            house_s = "not currently listed in house"
        tsm_s = tsm_summary(it, _money)
        print(f"- {it['name']} [{it['id']}] ({it['url']}): {house_s} | {tsm_s}")
        if hist_days:
            h = item_history(it["id"], days=hist_days, ruleset=ruleset, faction=faction)
            if h:
                print("  history: " + ", ".join(f"{d} min {_money(mn)} / mkt {_money(mk)} ({q} up)" for d, mn, mk, _, q in h))


if __name__ == "__main__":
    main(sys.argv[1:])

#!/usr/bin/env python3
"""Fetch WoW Forever item tooltips from Wowhead's tooltip API (cached in data/tooltips/).

Usage:
  tools/tooltip.py <item id> [<item id> ...]     # readable tooltip text
  tools/tooltip.py --json <item id> ...          # parsed fields as JSON
  tools/tooltip.py --npc <id> ... | --spell <id> ...

Also: tooltip.npc(id) (level/type/family), tooltip.spell(id) (rank, required level, text).

Importable: tooltip.get(item_id) -> dict(name, quality, slot, type, dmg_min, dmg_max, speed, dps,
                                          stats{...}, armor, req_level, ilvl, sell_price, text)
Wowhead's normal item pages render tooltips with JavaScript (WebFetch sees nothing); this endpoint
returns the tooltip HTML directly.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "tooltips")
URL = "https://nether.wowhead.com/forever/tooltip/{}/{}"  # kind (item|npc|spell), id
MAX_AGE = 7 * 86400
QUALITY = {0: "poor", 1: "common", 2: "uncommon", 3: "rare", 4: "epic", 5: "legendary"}


def fetch(item_id, kind="item"):
    """Raw tooltip JSON for an item, npc or spell (cached)."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{int(item_id)}.json" if kind == "item" else f"{kind}-{int(item_id)}.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < MAX_AGE:
        with open(path) as f:
            return json.load(f)
    req = urllib.request.Request(URL.format(kind, int(item_id)), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    with open(path, "w") as f:
        json.dump(data, f)
    return data


def html_to_text(h):
    h = re.sub(r"<!--.*?-->", "", h, flags=re.S)
    h = re.sub(r"<br\s*/?>|</tr>|</div>", "\n", h)
    h = re.sub(r"</t[dh]>", "  ", h)
    h = re.sub(r"<[^>]+>", "", h)
    lines = [re.sub(r"\s+", " ", html.unescape(x)).strip() for x in h.split("\n")]
    return "\n".join(x for x in lines if x)


def money_from_html(h):
    m = re.search(r'whtt-sellprice">Sell Price:(.*?)</div>', h, re.S)
    if not m:
        return None
    total = 0
    for unit, amt in re.findall(r'money(gold|silver|copper)">(\d+)<', m.group(1)):
        total += int(amt) * {"gold": 10000, "silver": 100, "copper": 1}[unit]
    return total


def parse(data):
    h = data.get("tooltip", "")
    text = html_to_text(h)
    out = {"name": data.get("name"), "quality": QUALITY.get(data.get("quality"), data.get("quality")), "text": text}
    m = re.search(r"<!--ilvl-->(\d+)", h)
    out["ilvl"] = int(m.group(1)) if m else None
    m = re.search(r"<!--rlvl-->(\d+)", h)
    out["req_level"] = int(m.group(1)) if m else None
    m = re.search(r"<!--dmg-->(\d+) - (\d+)", h)
    if m:
        out["dmg_min"], out["dmg_max"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"<!--spd-->([\d.]+)", h)
    out["speed"] = float(m.group(1)) if m else None
    m = re.search(r"<!--dps-->\(([\d.]+) damage per second", h)
    out["dps"] = float(m.group(1)) if m else None
    m = re.search(r"<td>([^<]+)</td><th>(?:<!--[^>]*-->)?<span[^>]*>([^<]+)</span>", h)
    if m:
        out["slot"], out["type"] = m.group(1), m.group(2)
    m = re.search(r"(\d+) Armor", text)
    out["armor"] = int(m.group(1)) if m else None
    out["stats"] = {name: int(v) for v, name in re.findall(r"\+(\d+) (Agility|Strength|Stamina|Intellect|Spirit)", text)}
    out["effects"] = [l for l in text.split("\n") if l.startswith(("Equip:", "Use:", "Chance on hit:"))]
    out["sell_price"] = money_from_html(h)
    return out


def get(item_id):
    return parse(fetch(item_id))


def npc(npc_id):
    """-> {name, level, type, family, classification, text} from the NPC tooltip."""
    d = fetch(npc_id, "npc")
    cells = [html.unescape(c) for c in re.findall(r"<td>([^<]+)</td>", d.get("tooltip", ""))]
    out = {"name": d.get("name"), "text": " | ".join(cells), "family": None, "level": None, "type": None}
    for c in cells:
        m = re.match(r"Level ([\d?]+(?: - \d+)?) (\w+)(?: \((\w+)\))?", c)
        if m:
            out["level"], out["type"], out["classification"] = m.group(1), m.group(2), m.group(3)
    # the creature family (e.g. "Spider") is the cell after the "Level N Type" line, when present
    lvl_idx = next((i for i, c in enumerate(cells) if c.startswith("Level ")), None)
    if lvl_idx is not None and lvl_idx + 1 < len(cells):
        out["family"] = cells[lvl_idx + 1]
    return out


def spell(spell_id):
    """-> {name, rank, req_level, text} from the spell tooltip."""
    d = fetch(spell_id, "spell")
    text = html_to_text(d.get("tooltip", ""))
    m = re.search(r"Requires level (\d+)", text)
    r = re.search(r"Rank (\d+)", text)
    return {"name": d.get("name"), "rank": int(r.group(1)) if r else None,
            "req_level": int(m.group(1)) if m else None, "text": text}


def main(argv):
    as_json = "--json" in argv
    ids = [a for a in argv if a.isdigit()]
    if not ids:
        sys.exit(__doc__)
    if "--npc" in argv or "--spell" in argv:
        fn = npc if "--npc" in argv else spell
        for i in ids:
            r = fn(i)
            print(json.dumps(r) if as_json else f"--- [{i}] {r['name']}\n{r['text']}\n")
        return
    for i in ids:
        try:
            t = get(i)
        except Exception as e:  # network or parse failure for one item shouldn't stop the rest
            print(f"[{i}] failed: {e}")
            continue
        if as_json:
            print(json.dumps({k: v for k, v in t.items() if k != "text"}))
        else:
            print(f"--- [{i}] https://www.wowhead.com/forever/item={i}\n{t['text']}\n")


if __name__ == "__main__":
    main(sys.argv[1:])

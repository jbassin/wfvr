#!/usr/bin/env python3
"""New and popular WoW Forever addons, ranked by downloads per day since first upload.

  tools/addons.py                # addons first uploaded in the last 30 days
  tools/addons.py 14             # ... last 14 days
  tools/addons.py 90 --min-age 30   # ... between 30 and 90 days ago
  options: -n ROWS, --all (include libraries), --refresh (ignore the 12h cache)

Source: api.curse.tools, a public CurseForge API mirror (curseforge.com itself refuses scripts).
`*` = already installed. Downloads count updates and dependency installs too, so libraries, data
packs and addons that update daily look bigger than they are.
"""
import argparse
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import char

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "curseforge-forever.json")
URL = ("https://api.curse.tools/v1/cf/mods/search?gameId=1&classId=1&gameVersionTypeId=88568"
       "&pageSize=50&index={}&sortField=6&sortOrder=desc")  # 88568 = WoW Forever, 6 = total downloads
DEPTH = 4000   # how many addons to pull, most-downloaded first
WORKERS = 4    # be polite to a free mirror


def page(index):
    for attempt in range(3):
        try:
            req = urllib.request.Request(URL.format(index), headers={"User-Agent": "addon-lookup"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["data"]
        except (OSError, ValueError) as e:
            err = e
            time.sleep(2 * (attempt + 1))
    raise SystemExit(f"CurseForge mirror failed at index {index}: {err}")


def load(refresh):
    if not refresh and os.path.exists(CACHE) and time.time() - os.path.getmtime(CACHE) < 12 * 3600:
        return json.load(open(CACHE))
    with ThreadPoolExecutor(WORKERS) as ex:
        pages = list(ex.map(page, range(0, DEPTH, 50)))
    mods = {}
    for m in (m for p in pages for m in p):
        mods[m["id"]] = {
            "name": m["name"], "slug": m["slug"], "summary": m["summary"], "created": m["dateCreated"],
            "updated": m["dateModified"], "downloads": m["downloadCount"],
            "categories": [c["name"] for c in m["categories"]],
            "folders": sorted({x["name"] for f in m["latestFiles"] for x in f.get("modules") or []})}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(list(mods.values()), open(CACHE, "w"))
    return list(mods.values())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("days", nargs="?", type=float, default=30)
    ap.add_argument("--min-age", type=float, default=0)
    ap.add_argument("-n", type=int, default=30)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    mods = load(a.refresh)
    d = os.path.join(char.WOW, "Interface", "AddOns")
    installed = set(os.listdir(d)) if os.path.isdir(d) else set()
    now = datetime.now(timezone.utc)
    rows = []
    for m in mods:
        age = (now - datetime.fromisoformat(m["created"][:19] + "+00:00")).total_seconds() / 86400
        if a.min_age <= age <= a.days and (a.all or "Libraries" not in m["categories"]):
            rows.append((m["downloads"] / max(age, 1), age, m))
    rows.sort(key=lambda r: -r[0])
    print(f"{len(rows)} addons first uploaded {a.min_age:g}-{a.days:g} days ago "
          f"(of the {len(mods)} most downloaded; cutoff {min(m['downloads'] for m in mods):,} downloads)")
    for per_day, age, m in rows[:a.n]:
        mark = "*" if installed & set(m["folders"]) else " "
        print(f"{mark}{m['name'][:48]:48} {age:3.0f}d old {per_day:8,.0f}/day {m['downloads']:10,} total"
              f"  updated {m['updated'][:10]}\n     {m['summary'][:170]}\n     curseforge.com/wow/addons/{m['slug']}")


if __name__ == "__main__":
    main()

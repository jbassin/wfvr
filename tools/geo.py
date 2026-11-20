#!/usr/bin/env python3
"""Straight-line distances between zone-map positions, even across zones.

Each zone map is a rectangle in world space; Forever's UiMapAssignment DB2 table gives those rectangles
(wago.tools CSV, cached in data/wago/<build>/ alongside boats.py's tables). Zone-map x runs east and y runs
south; world X runs north and world Y runs west. Distances are in yards, as the crow flies: they ignore
mountains, water and flight paths, so treat them as a ranking, not a travel time.

  world(x, y, ui_map=None, area=None)   (continent map id, world X, world Y) for 0-100 map coords, or None
  distance(a, b)                        yards between two world() results; None if on different continents
  yards(d)                              "1.9k yd" / "350 yd" / "other continent"
"""
import csv
import glob
import math
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
_IDX = None


def _index():
    global _IDX
    if _IDX is None:
        paths = glob.glob(os.path.join(ROOT, "data", "wago", "*", "UiMapAssignment.csv"))
        paths.sort(key=lambda p: [int(x) for x in os.path.basename(os.path.dirname(p)).split(".") if x.isdigit()])
        rows = []
        if paths:
            rows = list(csv.DictReader(open(paths[-1], encoding="utf-8")))
        else:
            try:
                import boats
                rows = boats.table(boats.latest_build(), "UiMapAssignment")
            except Exception:
                pass
        by_ui, by_area = {}, {}
        for r in rows:
            if r["OrderIndex"] != "0" or float(r["UiMin_0"]) != 0 or float(r["UiMax_0"]) != 1:
                continue  # only whole-map rectangles (skips the world map's per-continent slices)
            by_ui.setdefault(int(r["UiMapID"]), r)
            if r["AreaID"] != "0":
                by_area.setdefault(int(r["AreaID"]), r)
        _IDX = (by_ui, by_area)
    return _IDX


def world(x, y, ui_map=None, area=None):
    if x is None or y is None or x < 0 or y < 0:
        return None
    by_ui, by_area = _index()
    r = (by_ui.get(int(ui_map)) if ui_map else None) or (by_area.get(int(area)) if area is not None else None)
    if not r:
        return None
    u0, v0, u1, v1 = (float(r[k]) for k in ("UiMin_0", "UiMin_1", "UiMax_0", "UiMax_1"))
    x0, y0, x1, y1 = (float(r[k]) for k in ("Region_0", "Region_1", "Region_3", "Region_4"))
    fu, fv = (x / 100 - u0) / (u1 - u0), (y / 100 - v0) / (v1 - v0)
    return int(r["MapID"]), x1 - fv * (x1 - x0), y1 - fu * (y1 - y0)


def distance(a, b):
    if not a or not b or a[0] != b[0]:
        return None
    return math.hypot(a[1] - b[1], a[2] - b[2])


def yards(d):
    if d is None:
        return "other continent"
    return f"{d / 1000:.1f}k yd" if d >= 1000 else f"{d:.0f} yd"

#!/usr/bin/env python3
"""Boat/zeppelin cycle times for WoW Forever, computed from client DB2 data.

Source: wago.tools DB2 CSV export for the latest `wowf` build (TaxiNodes,
TaxiPath, TaxiPathNode), cached in data/wago/<build>/.

Ships run along taxi paths: nodes with Delay>0 are docks (wait = Delay seconds).
Travel time between docks is ESTIMATED: speed and acceleration live in server-side
gameobject data, so we assume Classic's 30 yd/s with 1 yd/s^2 acceleration. Path
length is the straight line between nodes (the real spline is slightly longer),
and the map-change jump mid-ocean counts as zero distance. The number of ships per
route is also server-side; Classic ran one ship per route.

    tools/boats.py            # all routes with docks
    tools/boats.py auberdine  # only routes whose dock names match
"""
import csv, json, os, sys, urllib.request
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
V, A = 30.0, 1.0
UA = {'User-Agent': 'Mozilla/5.0 (wow-forever-notes)'}


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


def latest_build():
    return json.loads(fetch('https://wago.tools/api/builds'))['wowf'][0]['version']


def table(build, name):
    d = os.path.join(ROOT, 'data', 'wago', build)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name + '.csv')
    if not os.path.exists(p):
        open(p, 'wb').write(fetch(f'https://wago.tools/db2/{name}/csv?build={build}'))
    return list(csv.DictReader(open(p, encoding='utf-8')))


def legtime(d):
    ad = V * V / (2 * A)
    return 2 * V / A + (d - 2 * ad) / V if d > 2 * ad else 2 * (d / A) ** .5


def main():
    filt = ' '.join(sys.argv[1:]).lower()
    build = latest_build()
    nodes = [r for r in table(build, 'TaxiNodes') if r['Name_lang'] and not r['Name_lang'].startswith('Quest Path') and float(r['Pos_0'] or 0)]
    pn = defaultdict(list)
    for r in table(build, 'TaxiPathNode'):
        pn[r['PathID']].append(r)

    def dockname(r):
        c = r['ContinentID']
        x, y = float(r['Loc_0']), float(r['Loc_1'])
        best = min((n for n in nodes if n['ContinentID'] == c),
                   key=lambda n: (float(n['Pos_0']) - x) ** 2 + (float(n['Pos_1']) - y) ** 2, default=None)
        if not best:
            return f'({x:.0f},{y:.0f})'
        dist = ((float(best['Pos_0']) - x) ** 2 + (float(best['Pos_1']) - y) ** 2) ** .5
        nm = best['Name_lang'].replace('Transport, ', '')
        return nm if dist < 600 else f'{nm}? ({dist:.0f}yd away)'

    print(f'build {build}; travel times assume {V:.0f} yd/s (Classic default, unverified for Forever)\n')
    for pid, ns in sorted(pn.items(), key=lambda kv: int(kv[0])):
        ns = sorted(ns, key=lambda r: int(r['NodeIndex']))
        docks = [i for i, r in enumerate(ns) if int(r['Delay']) > 0]
        if len(docks) < 2:
            continue
        ns = ns[docks[0]:] + ns[:docks[0]]
        seq = ns + ns[:1]
        legs, d = [], 0.0
        for a, b in zip(seq, seq[1:]):
            if a['ContinentID'] == b['ContinentID']:
                d += sum((float(a[f'Loc_{i}']) - float(b[f'Loc_{i}'])) ** 2 for i in range(3)) ** .5
            if int(b['Delay']) > 0:
                legs.append((dockname(b), legtime(d), int(b['Delay'])))
                d = 0.0
        names = ' > '.join(l[0] for l in [legs[-1]] + legs[:-1])
        if filt and filt not in names.lower():
            continue
        total = sum(t + w for _, t, w in legs)
        print(f'path {pid}: {names}  —  full cycle ~{total / 60:.1f} min')
        for nm, t, w in legs:
            print(f'    sail {t / 60:.1f} min -> {nm} (docks {w}s)')


if __name__ == '__main__':
    main()

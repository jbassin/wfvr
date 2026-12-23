#!/usr/bin/env python3
"""Sim a low-level Feral druid (levels 15-30) with our fork of WoWSims Forever.

  tools/lowsim.py LEVEL TALENTS [TALENTS ...]    # compare builds at a level (see --help text below)
  tools/lowsim.py LEVEL --next TALENTS           # try every legal next point on top of a build
  tools/lowsim.py LEVEL --plan                   # check the talent plan's build at that level

TALENTS is the 20-digit feral part, or balance-feral-restoration. Options: --iters N (default 4000),
--weapon ITEM_ID, --scene NAME. Gear is Sylvie's from the snapshot. No raid or world buffs, only Mark of the Wild.
Rough: solo numbers are a comparison between builds, not a prediction of your DPS meter. See notes/tools-and-sources.md.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "data", "wowsims", "wowsimcli-low")
NAMES = ["Ferocity", "Furor", "Feral Swiftness", "Feral Instinct", "Brutal Impact", "Thick Hide", "Shredding Attacks",
         "Savage Fury", "Feral Charge", "Sharpened Claws", "Predatory Strikes", "Lacerate", "Predatory Discipline",
         "Blood Frenzy", "Leader of the Pack", "Natural Instinct", "Rend and Tear", "Natural Reaction", "Primal Bite",
         "Shifting Power"]
MAXR = [5, 5, 2, 3, 2, 3, 3, 2, 1, 2, 3, 1, 1, 2, 1, 2, 5, 5, 1, 1]
ROW = [1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 6, 6, 7, 7]
NEEDS = {11: 7, 13: 9, 16: 10, 18: 14, 19: 12}  # talent index -> talent that must be maxed
PLAN = [0] * 5 + [5] * 3 + [2] * 2 + [9] * 2 + [7] * 2 + [8] + [11] + [10] * 3 + [13] * 2 + [14] + [15] * 2 + [12] + [16] * 5
SLOTS = ["Head", "Neck", "Shoulder", "Back", "Chest", "Wrist", "Hands", "Waist", "Legs", "Feet", "Finger1", "Finger2",
         "Trinket1", "Trinket2", "MainHand", "OffHand", "Ranged"]
CREATURE = {}  # level -> (health, armor, dps), read from the sim source


def creatures():
    if not CREATURE:
        src = open(os.path.join(ROOT, "data/wowsims/src-v1.0.131/sim/core/base_stats_auto_gen.go")).read()
        for m in re.finditer(r"(\d+):\s+\{Health: ([\d.]+), Armor: ([\d.]+), AutoAttackDps: ([\d.]+)", src):
            CREATURE[int(m[1])] = tuple(float(m[i]) for i in (2, 3, 4))
    return CREATURE


def gear(weapon=None):
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools/char.py"), "json", "gear"], capture_output=True,
                         text=True, env={**os.environ, "WOW_CHAR": "Sylvie"}).stdout
    worn = {}
    data = json.loads(out)
    for it in (data.values() if isinstance(data, dict) else data):
        parts = re.search(r"Hitem:([\d:-]*)", it["link"])[1].split(":")
        worn[it["slot"]] = {"id": it["id"], **({"enchant": int(parts[1])} if parts[1] else {}),
                            **({"randomSuffix": int(parts[6])} if len(parts) > 6 and parts[6] else {})}
    if weapon:
        worn["MainHand"] = {"id": int(weapon)}
    return {"items": [worn.get(s, {}) for s in SLOTS]}


BEAR = """
  cast enrage if spell(enrage).can_cast and current_rage < 40
  cast lacerate if spell(lacerate).can_cast and number_targets == 1
  cast swipe if spell(swipe).can_cast and (number_targets >= 2 or current_rage >= 60)
  cast maul
"""
CAT = """
  cast rip if spell(rip).can_cast and current_combo_points >= 4 and target.aura(rip).is_inactive and target.time_until_target_dies > 8s
  cast ferocious_bite if spell(ferocious_bite).can_cast and current_combo_points >= 4
  cast rake if spell(rake).can_cast and target.aura(rake).is_inactive and target.time_until_target_dies > 6s
  cast claw if spell(claw).can_cast
"""


def scenes(level):
    """name -> (form, enemies, enemy level, enemy health, armor, dps, seconds or None = until it dies)"""
    c = creatures()
    out = {"bear solo": ("bear", 1, level, *c[level], None),
           "bear dungeon": ("bear", 3, level + 1, 0, c[level + 1][1], c[level + 1][2] * 2, 30),
           "bear boss": ("bear", 1, level + 2, 0, c[level + 2][1], c[level + 2][2] * 4, 50)}
    if level >= 20:
        out["cat solo"] = ("cat", 1, level, *c[level], None)
    return out


def cli(args, level):
    env = {**os.environ, "WOWSIM_LEVEL": str(level), "DO_NOT_TRACK": "1"}
    return subprocess.run([CLI, *args], capture_output=True, text=True, env=env)


TMP = tempfile.mkdtemp(prefix="lowsim")
_apl = {}


def rotation(kind):
    if kind not in _apl:
        path = os.path.join(TMP, kind + ".siml")
        with open(path, "w") as f:
            f.write("siml 1\nspec feral_%s_druid\n\napl:\n\npriority:%s" % (kind, BEAR if kind == "bear" else CAT))
        r = cli(["siml", "parse", "-json", path], 60)
        if r.returncode:
            sys.exit("rotation: " + r.stderr + r.stdout)
        _apl[kind] = json.loads(r.stdout)["player"]["rotation"]
    return _apl[kind]


def sim(level, talents, scene, gearset, iters, seconds, tag, seed=11):
    kind, n, mlvl, _, armor, dps, _ = scene
    stats = [0.0] * 45
    motw = 3 if level < 20 else 5  # Mark of the Wild ranks 2 and 3, from her sheet
    for k in (0, 1, 2, 3, 13):
        stats[k] = motw
    stats[28] = 88 if level < 20 else 150  # its armor
    tstats = [0.0] * 45
    tstats[27] = armor
    full = talents if "-" in talents else "-" + talents + "-"
    options = {"classOptions": {}}
    if kind == "cat":
        options["cannotShredTarget"] = True
    player = {"name": "S", "race": "RaceHighOrderSkyborne", "class": "ClassDruid", "equipment": gearset,
              "bonusStats": {"stats": stats}, "talentsString": full, "rotation": rotation(kind),
              "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "inFrontOfTarget": True, "distanceFromTarget": 5,
              "consumables": {}, "buffs": {}, "feral%sDruid" % kind.capitalize(): {"options": options},
              "healingModel": {"hps": 200, "cadenceSeconds": 1}}
    target = {"name": "mob", "level": mlvl, "mobType": "MobTypeBeast", "stats": tstats, "swingSpeed": 2,
              "minBaseDamage": dps * 2 * 0.9, "damageSpread": 0.2, "parryHaste": True, "tankIndex": 0}
    req = {"raid": {"parties": [{"players": [player], "buffs": {}}], "buffs": {}, "debuffs": {},
                    "tanks": [{"type": "Player", "index": 0}]},
           "encounter": {"duration": seconds, "durationVariation": seconds * 0.15, "targets": [target] * n},
           "simOptions": {"iterations": iters, "randomSeed": str(seed)}}
    path = os.path.join(TMP, re.sub(r"\W", "_", tag))
    with open(path + ".json", "w") as f:
        json.dump(req, f)
    r = cli(["sim", "--infile", path + ".json", "--outfile", path + ".out"], level)
    if r.returncode or not os.path.exists(path + ".out"):
        sys.exit("sim failed: " + (r.stderr + r.stdout)[-1500:])
    out = json.load(open(path + ".out"))
    if out.get("error"):
        sys.exit("sim error: " + json.dumps(out["error"])[:1500])
    return out["raidMetrics"]["parties"][0]["players"][0]


def run(level, talents, name, gearset, iters):
    scene = scenes(level)[name]
    seconds = scene[6]
    if seconds is None:  # find how long the kill takes, then sim that length
        seconds = 20
        for k in range(3):
            p = sim(level, talents, scene, gearset, max(500, iters // 8), seconds, f"{name}{talents}{k}")
            seconds = max(4, scene[3] / p["dps"]["avg"])
    p = sim(level, talents, scene, gearset, iters, seconds, name + talents)
    dps, n = p["dps"]["avg"], iters ** 0.5
    return {"dps": dps, "err": p["dps"].get("stdev", 0) / n, "tps": p["threat"]["avg"], "dtps": p["dtps"]["avg"],
            "seconds": seconds, "lost": p["dtps"]["avg"] * seconds, "raw": p}


def points(t):
    return sum(map(int, t))


def legal(t):
    d = list(map(int, t))
    for i, v in enumerate(d):
        if v > MAXR[i] or (v and sum(x for x, r in zip(d, ROW) if r < ROW[i]) < 5 * (ROW[i] - 1)):
            return False
        if v and i in NEEDS and d[NEEDS[i]] < MAXR[NEEDS[i]]:
            return False
    return True


def plan(level):
    d = [0] * 20
    for i in PLAN[:level - 9]:
        d[i] += 1
    return "".join(map(str, d))


def show(talents):
    f = talents.split("-")[1] if "-" in talents else talents
    return ", ".join(f"{n} {v}/{m}" for n, v, m in zip(NAMES, map(int, f), MAXR) if v) or "none"


def main(argv):
    def opt(flag, default=None):
        if flag in argv:
            i = argv.index(flag)
            v = argv[i + 1]
            del argv[i:i + 2]
            return v
        return default
    iters, weapon, only = int(opt("--iters", 4000)), opt("--weapon"), opt("--scene")
    raw = "--raw" in argv
    argv = [a for a in argv if a != "--raw"]
    if not argv or argv[0].startswith("-h"):
        return print(__doc__)
    level = int(argv[0])
    if not 10 <= level <= 39:
        sys.exit("levels 10-39 only (Dire Bear and other level 40 changes are untested)")
    builds = [a for a in argv[1:] if not a.startswith("--")]
    if "--plan" in argv or not builds:
        builds.insert(0, plan(level))
    if "--next" in argv:
        base = builds[0]
        builds = [base] + [t for i in range(20) for t in [base[:i] + str(int(base[i]) + 1) + base[i + 1:]]
                           if int(base[i]) < MAXR[i] and legal(t)]
    g = gear(weapon)
    names = [n for n in scenes(level) if not only or only in n]
    with ThreadPoolExecutor(4) as ex:
        res = dict(zip([(b, n) for b in builds for n in names],
                       ex.map(lambda a: run(level, a[0], a[1], g, iters), [(b, n) for b in builds for n in names])))
    print(f"Level {level}, {iters} fights per number")
    for n in names:
        print(f"## {n}")
        for b in builds:
            r = res[b, n]
            line = f"  dps {r['dps']:6.1f} +-{r['err']:.1f}"
            if "solo" in n:
                line += f"  kill {r['seconds']:5.1f}s  health lost per kill {r['lost']:5.1f}"
            else:
                line += f"  threat/s {r['tps']:6.1f}  damage taken/s {r['dtps']:5.1f}"
            print(line + f"   {b}  {show(b)}")
            if raw:
                for a in r["raw"]["actions"]:
                    t = {}
                    for x in a["targets"]:
                        for k, v in x.items():
                            if isinstance(v, (int, float)):
                                t[k] = t.get(k, 0) + v
                    if t.get("damage"):
                        hits = t.get("hits", 0) + t.get("crits", 0) + t.get("glances", 0)
                        print("      ", a["id"].get("rawId", a["id"]), {k: round(v / iters, 2) for k, v in t.items()
                              if k in ("casts", "hits", "crits", "misses", "dodges", "damage")}, "avg", round(t["damage"] / max(1, hits), 1))


if __name__ == "__main__":
    main(sys.argv[1:])

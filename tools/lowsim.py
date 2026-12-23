#!/usr/bin/env python3
"""Sim Sylvie (Feral, below 40) or Calliope (Shadow, 48-60) with our fork of WoWSims Forever.

  tools/lowsim.py LEVEL TALENTS [TALENTS ...]    # compare builds at a level (see --help text below)
  tools/lowsim.py LEVEL --next TALENTS           # try every legal next point on top of a build
  tools/lowsim.py LEVEL --plan                   # check the talent plan's build at that level

  tools/lowsim.py --spec shadow LEVEL now       # "now" = the talents in the snapshot

TALENTS is one digit per talent, tree-tree-tree (or just the 20 feral digits). Options: --iters N (default 4000),
--weapon ITEM_ID, --scene NAME, --sheet (add the buffs on her sheet, to compare with it). Gear is from the snapshot.
No raid or world buffs, only the character's own (Mark of the Wild, Divine Spirit, Inner Fire).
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
SPEC = {"name": "feral", "char": "Sylvie", "class": "Druid", "race": "RaceHighOrderSkyborne"}
SPECS = {"feral": SPEC, "shadow": {"name": "shadow", "char": "Calliope", "class": "Priest", "race": "RaceHuman"}}
TAL = []  # talents in the sim's order: name, tree (0-2), max, row, need (index or None), rank in the snapshot


def load_talents():
    """The sim's talent order comes from its proto file, rows, maximums and prerequisites from the snapshot's tree."""
    src = open(os.path.join(ROOT, "data/wowsims/src-v1.0.131/proto/%s.proto" % SPEC["class"].lower())).read()
    body = src[src.index("message %sTalents" % SPEC["class"]):]
    ids = [int(x) for x in re.findall(r"talent_spell_id\) = (\d+)", body[:body.index("\n}")])]
    nodes = {}
    for tree in snap("talentTree")["trees"].values():
        for n in tree:
            for e in n["entries"]:
                nodes[e["spellId"]] = (n, e)
    first = min(nodes[i][0]["y"] for i in ids if i in nodes)
    where = {}
    for k, i in enumerate(ids):
        n, e = nodes[i]
        where[n["id"]] = k
        TAL.append({"name": e["name"], "tree": 0 if n["x"] < 4500 else 1 if n["x"] < 8500 else 2, "max": n["max"],
                    "row": (n["y"] - first) // 600 + 1, "need": None, "rank": n.get("rank") or 0, "node": n})
    for k, t in enumerate(TAL):
        for u in t["node"]["unlocks"] or []:
            if u in where:
                TAL[where[u]]["need"] = k


def snap(section):
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools/char.py"), "json", section], capture_output=True,
                         text=True, env={**os.environ, "WOW_CHAR": SPEC["char"]}).stdout
    return json.loads(out)


def ranks(talents):
    """Talent string -> one rank per talent, in the sim's order."""
    parts = talents.split("-") if "-" in talents else ["", talents, ""]
    out = []
    for tree in range(3):
        n = sum(t["tree"] == tree for t in TAL)
        out += [int(c) for c in parts[tree].ljust(n, "0")]
    return out


def text(rank):
    return "-".join("".join(str(v) for v, t in zip(rank, TAL) if t["tree"] == k).rstrip("0") for k in range(3))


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
    worn = {}
    data = snap("equipment")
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
SHADOW = """
  cast shadow_word_pain if not dot(shadow_word_pain).is_active and remaining_time > 9s
  cast devouring_plague if not dot(devouring_plague).is_active and remaining_time > 9s
  multidot(shadow_word_pain, max_dots=3, max_overlap=0ms)
  cast shadow_word_death if remaining_time < 2.5s
  cast mind_blast
  strict_sequence(cast inner_focus, cast mind_flay)
  channel mind_flay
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
    if SPEC["name"] == "shadow":
        return {"solo": ("shadow", 1, level, *c[level], None),
                "dungeon": ("shadow", 3, level + 1, 0, c[level + 1][1], c[level + 1][2] * 2, 25),
                "boss": ("shadow", 1, level + 2, 0, c[level + 2][1], c[level + 2][2] * 4, 90)}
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
            f.write("siml 1\nspec %s\n\napl:\n\npriority:%s" % ("dps_priest" if kind == "shadow" else "feral_%s_druid" % kind,
                                                               {"bear": BEAR, "cat": CAT, "shadow": SHADOW}[kind]))
        r = cli(["siml", "parse", "-json", path], 60)
        if r.returncode:
            sys.exit("rotation: " + r.stderr + r.stdout)
        _apl[kind] = json.loads(r.stdout)["player"]["rotation"]
    return _apl[kind]


EXTRA = {}  # stat index -> amount added on top, for --sheet


def sim(level, talents, scene, gearset, iters, seconds, tag, seed=11):
    kind, n, mlvl, _, armor, dps, _ = scene
    stats = [0.0] * 45
    if kind == "shadow":
        stats[13] = 23 if level < 50 else 33  # Divine Spirit ranks 2 and 3
    else:
        motw = 3 if level < 20 else 5  # Mark of the Wild ranks 2 and 3, from her sheet
        for k in (0, 1, 2, 3, 13):
            stats[k] = motw
        stats[28] = 88 if level < 20 else 150  # its armor
    for k, v in EXTRA.items():
        stats[k] += v
    tstats = [0.0] * 45
    tstats[27] = armor
    full = talents if "-" in talents else "-" + talents + "-"
    options = {"classOptions": {}}
    if kind == "cat":
        options["cannotShredTarget"] = True
    if kind == "shadow":
        options = {"classOptions": {"armor": "InnerFire", "preShadowform": True}}
    player = {"name": "S", "race": SPEC["race"], "class": "Class" + SPEC["class"], "equipment": gearset,
              "bonusStats": {"stats": stats}, "talentsString": full, "rotation": rotation(kind),
              "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "inFrontOfTarget": True, "distanceFromTarget": 20 if kind == "shadow" else 5,
              "channelClipDelayMs": 100, "channelClipDelayMaxMs": 250,
              "consumables": {}, "buffs": {}, "dpsPriest" if kind == "shadow" else "feral%sDruid" % kind.capitalize(): {"options": options},
              "healingModel": {"hps": 200, "cadenceSeconds": 1}}
    target = {"name": "mob", "level": mlvl, "mobType": "MobTypeBeast", "stats": tstats, "swingSpeed": 2,
              "minBaseDamage": dps * 2 * 0.9, "damageSpread": 0.2, "parryHaste": True, "tankIndex": -1 if kind == "shadow" else 0}
    req = {"raid": {"parties": [{"players": [player], "buffs": {}}], "buffs": {}, "debuffs": {},
                    "tanks": [] if kind == "shadow" else [{"type": "Player", "index": 0}]},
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
    return sum(ranks(t))


def legal(t):
    d = ranks(t)
    for v, x in zip(d, TAL):
        below = sum(w for w, y in zip(d, TAL) if y["tree"] == x["tree"] and y["row"] < x["row"])
        if v > x["max"] or (v and below < 5 * (x["row"] - 1)):
            return False
        if v and x["need"] is not None and d[x["need"]] < TAL[x["need"]]["max"]:
            return False
    return True


def nexts(base):
    d = ranks(base)
    out = [text(d[:i] + [d[i] + 1] + d[i + 1:]) for i in range(len(d)) if d[i] < TAL[i]["max"]]
    return [t for t in out if legal(t)]


def plan(level):
    d = [0] * 20
    for i in PLAN[:level - 9]:
        d[i] += 1
    return "".join(map(str, d))


def show(talents, base=None):
    d, b = ranks(talents), ranks(base) if base else [0] * len(TAL)
    diff = [f"{t['name']} {v}/{t['max']}" for v, w, t in zip(d, b, TAL) if v != w]
    return ("" if not base else "changed: ") + (", ".join(diff) or "same")


def actions(raw, iters):
    for a in raw["actions"]:
        t = {}
        for x in a["targets"]:
            for k, v in x.items():
                if isinstance(v, (int, float)):
                    t[k] = t.get(k, 0) + v
        if t.get("damage"):
            print("      ", a["id"].get("spellId") or a["id"], {k: round(v / iters, 2) for k, v in t.items() if k in (
                "casts", "hits", "crits", "ticks", "critTicks", "misses", "dodges")},
                "per cast", round(t["damage"] / max(1, t.get("casts", 0)), 1))


def main(argv):
    def opt(flag, default=None):
        if flag in argv:
            i = argv.index(flag)
            v = argv[i + 1]
            del argv[i:i + 2]
            return v
        return default
    spec = opt("--spec", "feral")
    iters, weapon, only = int(opt("--iters", 4000)), opt("--weapon"), opt("--scene")
    raw = "--raw" in argv
    argv = [a for a in argv if a != "--raw"]
    if not argv or argv[0].startswith("-h"):
        return print(__doc__)
    SPEC.update(SPECS[spec])
    load_talents()
    level = int(argv[0])
    lo, hi = (10, 39) if spec == "feral" else (48, 60)
    if not lo <= level <= hi:
        sys.exit(f"{spec}: levels {lo}-{hi} only (outside that the stats and spells are unchecked)")
    now = text([t["rank"] for t in TAL])
    builds = [now if a == "now" else a for a in argv[1:] if not a.startswith("--")]
    if spec == "feral" and ("--plan" in argv or not builds):
        builds.insert(0, plan(level))
    builds = builds or [now]
    for b in builds:
        if not legal(b):
            print("note: not a legal build:", b)
        if points(b) != level - 9:
            print(f"note: {b} spends {points(b)} points; level {level} has {level - 9}")
    if "--sheet" in argv:  # Rallying Cry, Might of Stormwind (no haste) and the camp's +8% to Calliope's level 48 stats
        EXTRA.update({4: 80, 5: 80, 18: 0, 3: 10, 13: 15})
    if "--next" in argv:
        builds = [builds[0]] + nexts(builds[0])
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
            if n == "solo" or n == "boss" or n == "dungeon":
                m = [x for x in r["raw"]["resources"] if x.get("type") == "ResourceTypeMana"]
                used = -sum(x.get("actualGain", 0) for x in m if x.get("actualGain", 0) < 0) / iters
                print(f"  dps {r['dps']:6.1f} +-{r['err']:.1f}  {r['seconds']:5.1f}s  mana used {used:6.0f}  out of mana {r['raw'].get('secondsOomAvg', 0):4.1f}s   {b}  {show(b, builds[0] if b != builds[0] else None)}")
                if raw:
                    actions(r["raw"], iters)
                continue
            line = f"  dps {r['dps']:6.1f} +-{r['err']:.1f}"
            if "solo" in n:
                line += f"  kill {r['seconds']:5.1f}s  health lost per kill {r['lost']:5.1f}"
            else:
                line += f"  threat/s {r['tps']:6.1f}  damage taken/s {r['dtps']:5.1f}"
            print(line + f"   {b}  {show(b)}")
            if raw:
                actions(r["raw"], iters)


if __name__ == "__main__":
    main(sys.argv[1:])

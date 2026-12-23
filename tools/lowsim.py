#!/usr/bin/env python3
"""Sim Sylvie (Feral, below 40) or Calliope (Shadow or Holy, 48-60) with our fork of WoWSims Forever.

  tools/lowsim.py LEVEL TALENTS [TALENTS ...]    # compare builds at a level (see --help text below)
  tools/lowsim.py LEVEL --next TALENTS           # try every legal next point on top of a build
  tools/lowsim.py LEVEL --plan                   # check the talent plan's build at that level

  tools/lowsim.py --spec shadow LEVEL now       # "now" = the talents in the snapshot

  tools/lowsim.py --spec holy LEVEL now --spells   # each heal: size, mana, healing per mana and per second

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
SPECS = {"feral": SPEC, "shadow": {"name": "shadow", "char": "Calliope", "class": "Priest", "race": "RaceHuman"},
         "holy": {"name": "holy", "char": "Calliope", "class": "Priest", "race": "RaceHuman", "set": "Holy"}}
TAL = []  # talents in the sim's order: name, tree (0-2), max, row, need (index or None), rank in the snapshot


def load_talents():
    """The sim's talent order comes from its proto file, rows, maximums and prerequisites from the snapshot's tree."""
    src = open(os.path.join(ROOT, "data/wowsims/src-v1.0.131/proto/%s.proto" % SPEC["class"].lower())).read()
    body = src[src.index("message %sTalents" % SPEC["class"]):]
    ids = [int(x) for x in re.findall(r"talent_spell_id\) = (\d+)", body[:body.index("\n}")])]
    # With dual spec the snapshot holds one copy of the tree per spec, the active one first. Take the copy with the
    # most points in this spec's own tree.
    copies = [snap("talentTree")] + [t for t in snap("otherTraits") or [] if t.get("type") == 4]
    home = {"feral": (4500, 8500), "shadow": (8500, 1e9), "holy": (4500, 8500)}[SPEC["name"]]

    def spent(copy):
        return sum(n.get("rank") or 0 for tree in copy["trees"].values() for n in tree if home[0] <= n["x"] < home[1])
    nodes = {}
    for tree in max(copies, key=spent)["trees"].values():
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


_suffixes = set()


def suffixes():
    if not _suffixes:
        with open(os.path.join(ROOT, "data/wowsims/src-v1.0.131/assets/database/db.json")) as f:
            _suffixes.update(x["id"] for x in json.load(f)["randomSuffixes"])
    return _suffixes


def gear(weapon=None):
    worn = {}
    data = snap("equipment")
    data = list(data.values() if isinstance(data, dict) else data)
    if SPEC.get("set"):  # a saved gear set: its items are worn or in the bags
        slots = {1: "Head", 2: "Neck", 3: "Shoulder", 5: "Chest", 6: "Waist", 7: "Legs", 8: "Feet", 9: "Wrist", 10: "Hands",
                 11: "Finger1", 12: "Finger2", 13: "Trinket1", 14: "Trinket2", 15: "Back", 16: "MainHand", 17: "OffHand", 18: "Ranged"}
        have = {it["id"]: it for bag in snap("bags").values() for it in bag["items"] if it.get("link")}
        have.update({it["id"]: it for it in data})
        want = next(g for g in snap("gearSets") if g["name"] == SPEC["set"])["items"]
        lost = [i["name"] for i in want if i["slot"] in slots and i["id"] not in have]
        if lost:
            print("note: not found worn or in bags, left out:", ", ".join(lost))
        data = [{**have[i["id"]], "slot": slots[i["slot"]]} for i in want if i["slot"] in slots and i["id"] in have]
    for it in data:
        parts = re.search(r"Hitem:([\d:-]*)", it["link"])[1].split(":")
        # Forever keeps the random suffix among the link's bonus ids, not in the old suffix field.
        suffix = [int(x) for x in parts[7:] if x.isdigit() and int(x) in suffixes()]
        worn[it["slot"]] = {"id": it["id"], **({"enchant": int(parts[1])} if parts[1] else {}),
                            **({"randomSuffix": suffix[0]} if suffix else {})}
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
# Holy rotations as (spell id, target, condition). Any rank's id means the best rank for the level.
HEALS = {"Renew": 139, "Prayer of Mending": 401859, "Flash Heal": 2061, "Heal": 2054, "Greater Heal": 2060,
         "Prayer of Healing": 596, "Power Word: Shield": 17}
TOP = {"Renew": 10929, "Prayer of Mending": 1240827, "Flash Heal": 10917, "Heal": 6064, "Greater Heal": 10965,
       "Prayer of Healing": 10961, "Power Word: Shield": 10901}
LEVEL = [48]
TANK = {"type": "Player", "index": 1}
ANYONE = {"type": "RandomFriendlyTarget"}


def heal_id(name):
    """At 60 the sim is unpatched and wants the rank itself: the best one trainers teach."""
    return TOP[name] if LEVEL[0] >= 60 else HEALS[name]


def cast(name, target, condition=None):
    act = {"castSpell": {"spellId": {"spellId": heal_id(name)}, "target": target}}
    return {"action": {**({"condition": condition} if condition else {}), **act}}


def missing(name, target):
    return {"auraIsInactive": {"sourceUnit": target, "auraId": {"spellId": heal_id(name)}, "includeReactionTime": True}}


def cycle(*steps):
    # The reset has to be its own row: inside the sequence it would skip the first step from the second round on.
    acts = [s["action"] if "action" in s else s for s in steps]
    return [{"action": {"sequence": {"name": "c", "actions": acts}}},
            {"action": {"condition": {"sequenceIsComplete": {"sequenceName": "c"}}, "resetSequence": {"sequenceName": "c"}}}]


def pause(seconds):
    return {"wait": {"duration": {"const": {"val": f"{seconds}s"}}}}


def holy_rotation(kind, has_focus=False):
    renew, pom = cast("Renew", TANK, missing("Renew", TANK)), cast("Prayer of Mending", TANK)
    # Inner Focus on a Greater Heal. Left out without the talent: the sim would drop only the unknown half of the row.
    focus = [] if not has_focus else [{"action": {"strictSequence": {"actions": [{"castSpell": {"spellId": {"spellId": 14751}}},
                                                       cast("Greater Heal", TANK)["action"]]}}}]
    if kind == "only Renew":
        return [renew]
    if kind.startswith("only "):
        return [cast(kind[5:], TANK)]
    if kind == "steady":  # Renew and Prayer of Mending on the tank, plus one Greater Heal every ~8 seconds
        return [renew, pom, *focus, *cycle(cast("Greater Heal", TANK), pause(5.5))]
    if kind == "burst":  # as much as possible on the tank
        return [renew, pom, *focus, cast("Greater Heal", TANK)]
    if kind == "party":  # damage on everyone
        return [pom, cast("Renew", ANYONE, missing("Renew", ANYONE)), *cycle(cast("Flash Heal", ANYONE), cast("Heal", ANYONE))]
    return [renew, pom, *focus, *cycle(cast("Greater Heal", TANK), cast("Heal", TANK))]  # long


CAT = """
  cast rip if spell(rip).can_cast and current_combo_points >= 4 and target.aura(rip).is_inactive and target.time_until_target_dies > 8s
  cast ferocious_bite if spell(ferocious_bite).can_cast and current_combo_points >= 4
  cast rake if spell(rake).can_cast and target.aura(rake).is_inactive and target.time_until_target_dies > 6s
  cast claw if spell(claw).can_cast
"""


def scenes(level):
    """name -> (form, enemies, enemy level, enemy health, armor, dps, seconds or None = until it dies)"""
    c = creatures()
    if SPEC["name"] == "holy":
        foe = (level + 2, 0, c[level + 2][1], 0)
        return {"burst": ("burst", 1, *foe, 20), "party": ("party", 1, *foe, 40), "steady": ("steady", 1, *foe, 90),
                "long": ("long", 1, *foe, 90)}  # tank burst, whole party, paced healing, non-stop healing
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


def rotation(kind, talents=None):
    if SPEC["name"] == "holy":
        return {"type": "TypeAPL", "priorityList": holy_rotation(kind, bool(talents) and dict(
            zip((t["name"] for t in TAL), ranks(talents)))["Inner Focus"] > 0)}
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
    LEVEL[0] = level
    stats = [0.0] * 45
    caster = SPEC["class"] == "Priest"
    if caster:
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
    if caster:
        options = {"classOptions": {"armor": "InnerFire", "preShadowform": kind == "shadow"}}
        if kind != "shadow":
            # Her real casts at 48 gave about one heal's worth each, so only a party taking damage gets more bounces.
            options["prayerOfMendingJumps"] = 4 if kind == "party" else 2
    player = {"name": "S", "race": SPEC["race"], "class": "Class" + SPEC["class"], "equipment": gearset,
              "bonusStats": {"stats": stats}, "talentsString": full, "rotation": rotation(kind, talents),
              "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "inFrontOfTarget": True, "distanceFromTarget": 20 if caster else 5,
              "channelClipDelayMs": 100, "channelClipDelayMaxMs": 250,
              "consumables": {}, "buffs": {}, "dpsPriest" if kind == "shadow" else "healerPriest" if caster else "feral%sDruid" % kind.capitalize(): {"options": options},
              "healingModel": {"hps": 200, "cadenceSeconds": 1}}
    target = {"name": "mob", "level": mlvl, "mobType": "MobTypeBeast", "stats": tstats, "swingSpeed": 2,
              "minBaseDamage": dps * 2 * 0.9, "damageSpread": 0.2, "parryHaste": True, "tankIndex": -1 if caster else 0}
    req = {"raid": {"parties": [{"players": [player], "buffs": {}}], "buffs": {}, "debuffs": {},
                    "targetDummies": 4 if caster and kind != "shadow" else 0,
                    "tanks": [] if caster else [{"type": "Player", "index": 0}]},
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


def spells(level, builds, gearset, iters):
    """Holy: each heal on its own, per cast."""
    armor = creatures()[level + 2][1]
    for b in builds:
        print(f"Level {level}  {b}  {show(b)}\n  {'spell':18} {'heal':>6} {'mana':>5} {'cast':>5} {'per mana':>8} {'per sec':>8}")
        for name in HEALS:
            p = sim(level, b, ("only " + name, 1, level + 2, 0, armor, 0, 60), gearset, iters, 60, "only" + name + b)
            casts = heal = ms = 0
            for a in p["actions"]:
                for t in a["targets"]:
                    if a["id"].get("spellId") != 1328570:  # Holy Binding's heal on the priest is left out
                        heal += t.get("healing", 0) + t.get("shielding", 0)
                        casts += t.get("casts", 0)
                        ms += t.get("castTimeMs", 0)
            mana = -sum(x["actualGain"] for x in p["resources"] if x["type"] == "ResourceTypeMana" and x["actualGain"] < 0)
            h, m, c = heal / casts, mana / casts, ms / casts / 1000
            if name == "Power Word: Shield":
                h = None  # nobody takes damage here, so the shield's size can't be read
            print(f"  {name:18} " + (f"{h:6.0f} {m:5.0f} {c:5.2f} {h / m:8.2f} {h / c:8.0f}" if h else f"     - {m:5.0f} {c:5.2f}"))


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
    if "--spells" in argv:
        return spells(level, builds, g, iters)
    names = [n for n in scenes(level) if not only or only in n]
    with ThreadPoolExecutor(4) as ex:
        res = dict(zip([(b, n) for b in builds for n in names],
                       ex.map(lambda a: run(level, a[0], a[1], g, iters), [(b, n) for b in builds for n in names])))
    print(f"Level {level}, {iters} fights per number")
    for n in names:
        print(f"## {n}")
        for b in builds:
            r = res[b, n]
            if SPEC["name"] == "holy":
                p = r["raw"]
                used = -sum(x["actualGain"] for x in p["resources"] if x["type"] == "ResourceTypeMana" and x["actualGain"] < 0)
                print(f"  heal/s {p['hps']['avg']:6.1f}  {r['seconds']:4.0f}s  mana used {used / iters:6.0f}  "
                      f"out of mana {p.get('secondsOomAvg', 0):5.1f}s   {b}  {show(b, builds[0] if b != builds[0] else None)}")
                if raw:
                    actions(p, iters)
                continue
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

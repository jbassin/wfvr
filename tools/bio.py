#!/usr/bin/env python3
"""Read AutoBiographer's per-character history (events, levels, quests, deaths, kills).

Usage:
  tools/bio.py                      # summary + per-level breakdown
  tools/bio.py levels               # time/XP/kills/quests per level
  tools/bio.py timeline [N] [type]  # last N events (default 40); type filter:
                                    #   quest level death kill item equip spell zone skill rep
  tools/bio.py quests [search]      # every quest turned in (optionally filter by title)
  tools/bio.py done <text|id>       # have I turned in a quest matching this?
  tools/bio.py deaths
  tools/bio.py kills [N]            # most-killed units
  tools/bio.py gear                 # gear change log
  tools/bio.py zones                # zones/subzones visited
  tools/bio.py --char Name ...  (or set WOW_CHAR=Name; default: most recently played)
"""
import glob
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from char import WOW, Parser  # noqa: E402

EVENT = {  # (Type, SubType) -> label
    (6, 1): "item", (6, 22): "equip", (12, 8): "quest", (7, 2): "kill", (7, 0): "boss",
    (8, 11): "subzone", (8, 12): "zone", (14, 10): "spell", (2, 6): "level", (1, 7): "death",
    (13, 9): "skill", (18, 13): "rep", (4, 3): "guild", (4, 4): "guild", (4, 5): "guild",
    (20, 20): "custom", (21, 21): "stat",
}
FILTER_ALIASES = {"zone": ("zone", "subzone"), "kill": ("kill", "boss")}
XP_TYPES = {0: "discovery", 1: "kills", 2: "group bonus", 3: "raid penalty", 4: "rested bonus", 5: "quests"}
KILL_TAGGED = (0, 1, 2)  # KillTrackingType keys for tagged kills (counted for XP/loot)


def find_file(char):
    """AutoBiographer file for `char` or $WOW_CHAR (a name, any case, realm optional), else the
    most recently played character."""
    want = (char or os.environ.get("WOW_CHAR") or "").split("-")[0].lower()
    pattern = os.path.join(WOW, "WTF", "Account", "*", "*", "*", "SavedVariables", "AutoBiographer.lua")
    files = [f for f in glob.glob(pattern)
             if not want or os.path.basename(os.path.dirname(os.path.dirname(f))).split("-")[0].lower() == want]
    files.sort(key=os.path.getmtime)
    if not files:
        sys.exit(f"No AutoBiographer data found for {char or 'any character'}")
    return files[-1]  # most recently played


def load(char):
    path = find_file(char)
    with open(path, encoding="utf-8", errors="replace") as f:
        d = Parser(f.read()).assignments()
    return d, path


def ts(t):
    return datetime.fromtimestamp(t).strftime("%m-%d %H:%M")


def hms(sec):
    sec = int(sec or 0)
    return f"{sec // 3600}h{sec // 60 % 60:02d}m"


def as_dict(x):
    """Lua tables with 1..n keys come out as lists; normalise to {key: value}."""
    if isinstance(x, list):
        return {i + 1: v for i, v in enumerate(x) if v is not None}
    return x or {}


def lookup(cat, key):
    c = as_dict(cat)
    return c.get(key) or c.get(str(key)) or (c.get(int(key)) if str(key).isdigit() else None) or {}


class Bio:
    def __init__(self, d):
        self.d = d
        self.cat = d.get("AUTOBIOGRAPHER_CATALOGS_CHAR", {})
        self.events = d.get("AUTOBIOGRAPHER_EVENTS_CHAR") or []
        # infer mapID -> zone name from zone/subzone visit events
        subzone_zone = {k: v.get("ZoneName") for k, v in as_dict(self.cat.get("SubZoneCatalog")).items()}
        self.maps = {}
        for e in self.events:
            mid = (e.get("Coordinates") or {}).get("MapId")
            if not mid:
                continue
            if e.get("ZoneName"):
                self.maps[mid] = e["ZoneName"]
            elif e.get("SubZoneName") and subzone_zone.get(e["SubZoneName"]):
                self.maps.setdefault(mid, subzone_zone[e["SubZoneName"]])

    def where(self, e):
        c = e.get("Coordinates") or {}
        if not c:
            return ""
        return f" @ {self.maps.get(c.get('MapId'), 'map ' + str(c.get('MapId')))} ({c.get('X')}, {c.get('Y')})"

    def unit(self, uid):
        return lookup(self.cat.get("UnitCatalog"), uid).get("Name", f"unit {uid}")

    def item(self, iid):
        i = lookup(self.cat.get("ItemCatalog"), iid)
        return f"{i.get('Name', 'item')} [{iid}]"

    def spell(self, sid):
        s = lookup(self.cat.get("SpellCatalog"), sid)
        return s.get("Name", f"spell {sid}") + (f" (Rank {s['Rank']})" if s.get("Rank") else "")

    def describe(self, e):
        kind = EVENT.get((e.get("Type"), e.get("SubType")), f"type{e.get('Type')}/{e.get('SubType')}")
        if kind == "quest":
            txt = f"Turned in \"{e.get('QuestTitle')}\" (id {e.get('QuestId')}, +{e.get('XpGained')} xp"
            txt += f", +{e['MoneyGained']}c)" if e.get("MoneyGained") else ")"
        elif kind == "level":
            txt = f"Reached level {e.get('LevelNum')}"
        elif kind == "death":
            txt = f"Died to {self.unit(e.get('KillerCuid'))} (lvl {e.get('KillerLevel')})" if e.get("KillerCuid") else "Died"
        elif kind in ("kill", "boss"):
            txt = f"First kill: {self.unit(e.get('CatalogUnitId'))}" if kind == "kill" else f"Boss kill: {self.unit(e.get('CatalogUnitId') or e.get('BossId'))}"
        elif kind == "item":
            txt = f"First acquired {self.item(e.get('CatalogItemId'))}"
        elif kind == "equip":
            txt = f"First equipped {self.item(e.get('CatalogItemId'))}"
        elif kind == "spell":
            txt = f"Learned {self.spell(e.get('SpellId'))}"
        elif kind == "zone":
            txt = f"Entered zone {e.get('ZoneName')}"
        elif kind == "subzone":
            txt = f"Discovered {e.get('SubZoneName')}"
        elif kind == "skill":
            txt = f"{e.get('SkillName')} reached {e.get('SkillLevel')}"
        elif kind == "rep":
            txt = f"{e.get('Faction')} -> {e.get('ReputationLevel')}"
        else:
            txt = str({k: v for k, v in e.items() if k not in ("Coordinates", "Timestamp", "Type", "SubType")})
        return kind, txt

    # ------------------------------------------------------------ views

    def timeline(self, n=40, kind=None):
        kinds = FILTER_ALIASES.get(kind, (kind,)) if kind else None
        rows = []
        for e in self.events:
            k, txt = self.describe(e)
            if kinds and k not in kinds:
                continue
            rows.append(f"- {ts(e['Timestamp'])} [{k}] {txt}{self.where(e)}")
        print(f"## Timeline ({'all' if not kind else kind}, last {min(n, len(rows))} of {len(rows)})")
        print("\n".join(rows[-n:]))

    def quests(self, search=None):
        qs = [e for e in self.events if (e.get("Type"), e.get("SubType")) == (12, 8)]
        if search:
            qs = [e for e in qs if search.lower() in str(e.get("QuestTitle", "")).lower() or str(e.get("QuestId")) == search]
        print(f"## Quests turned in ({len(qs)})")
        for e in qs:
            print(f"- {ts(e['Timestamp'])} \"{e.get('QuestTitle')}\" id {e.get('QuestId')} (+{e.get('XpGained')} xp){self.where(e)}")

    def done(self, q):
        hits = [e for e in self.events if (e.get("Type"), e.get("SubType")) == (12, 8)
                and (q.lower() in str(e.get("QuestTitle", "")).lower() or str(e.get("QuestId")) == q)]
        if not hits:
            print(f"No turned-in quest matches {q!r} (AutoBiographer only knows quests completed while it was installed).")
        for e in hits:
            print(f"Yes: \"{e.get('QuestTitle')}\" (id {e.get('QuestId')}) turned in {ts(e['Timestamp'])}{self.where(e)}")

    def deaths(self):
        ds = [e for e in self.events if e.get("Type") == 1]
        print(f"## Deaths ({len(ds)})")
        for e in ds:
            print(f"- {ts(e['Timestamp'])} {self.describe(e)[1]}{self.where(e)}")

    def levels(self):
        lv = [x for x in (self.d.get("AUTOBIOGRAPHER_LEVELS_CHAR") or []) if isinstance(x, dict)]
        lv.sort(key=lambda x: x.get("LevelNum", 0))
        info = self.d.get("AUTOBIOGRAPHER_INFO_CHAR", {})
        print("## Levels")
        print("| Lvl | Time on level | /played at ding | Quests | Tagged kills | Deaths | XP: quests / kills / rested / other |")
        print("|---|---|---|---|---|---|---|")
        for i, L in enumerate(lv):
            nxt = lv[i + 1].get("TotalTimePlayedAtDing") if i + 1 < len(lv) else info.get("LastTotalTimePlayed")
            dur = (nxt or 0) - (L.get("TotalTimePlayedAtDing") or 0)
            quests = sum(sum(as_dict(v).values()) for v in as_dict(L.get("QuestStatisticsByQuest")).values())
            kills = sum(sum(c or 0 for k, c in as_dict(v).items() if k in KILL_TAGGED)
                        for v in as_dict(L.get("KillStatisticsByUnit")).values())
            deaths = sum(v or 0 for v in as_dict(L.get("DeathStatistics")).values())
            xp = {XP_TYPES.get(k, k): v for k, v in as_dict(L.get("ExperienceStatistics")).items()}
            other = sum(v or 0 for k, v in xp.items() if k not in ("quests", "kills", "rested bonus"))
            cur = " (current)" if i == len(lv) - 1 else ""
            print(f"| {L.get('LevelNum')}{cur} | {hms(dur)} | {hms(L.get('TotalTimePlayedAtDing'))} | {quests} | {kills} | {deaths} | "
                  f"{xp.get('quests', 0)} / {xp.get('kills', 0)} / {xp.get('rested bonus', 0)} / {other} |")

    def kills(self, n=25):
        tot = Counter()
        for L in self.d.get("AUTOBIOGRAPHER_LEVELS_CHAR") or []:
            if isinstance(L, dict):
                for uid, v in as_dict(L.get("KillStatisticsByUnit")).items():
                    tot[uid] += sum(as_dict(v).values())
        print(f"## Kills (top {n}, all kill types)")
        for uid, c in tot.most_common(n):
            print(f"- {self.unit(uid)}: {c}")

    def gear(self):
        g = self.d.get("AUTOBIOGRAPHER_GEAR_CHAR", {})
        print("## Gear changes")
        for c in g.get("Changes") or []:
            print(f"- {ts(c['Timestamp'])} slot {c.get('SlotId')}: {self.item(c.get('ItemId')) if c.get('ItemId') else '(removed)'}")

    def zones(self):
        sub = defaultdict(list)
        for k, v in as_dict(self.cat.get("SubZoneCatalog")).items():
            sub[v.get("ZoneName")].append(v.get("Name"))
        print("## Zones visited")
        for z in as_dict(self.cat.get("ZoneCatalog")):
            print(f"- {z}: " + ", ".join(sorted(s for s in sub.get(z, []) if s != z)))

    def summary(self):
        info = self.d.get("AUTOBIOGRAPHER_INFO_CHAR", {})
        c = Counter(EVENT.get((e.get("Type"), e.get("SubType")), "?") for e in self.events)
        first = self.events[0]["Timestamp"] if self.events else None
        print("## AutoBiographer summary")
        print(f"- /played {hms(info.get('LastTotalTimePlayed'))}; last in {info.get('CurrentZone')} / {info.get('CurrentSubZone')}")
        if first:
            print(f"- Tracking since {datetime.fromtimestamp(first):%Y-%m-%d}")
        print(f"- {c['quest']} quests turned in, {c['death']} deaths, {c['kill']} unique mob types killed, "
              f"{c['subzone']} subzones discovered, {c['spell']} spells learned")
        print()
        self.levels()


def main(argv):
    char = None
    if "--char" in argv:
        i = argv.index("--char")
        char = argv[i + 1]
        del argv[i : i + 2]
    d, _ = load(char)
    b = Bio(d)
    cmd, rest = (argv[0], argv[1:]) if argv else ("summary", [])
    if cmd == "timeline":
        n = next((int(a) for a in rest if a.isdigit()), 40)
        kind = next((a for a in rest if not a.isdigit()), None)
        b.timeline(n, kind)
    elif cmd == "quests":
        b.quests(" ".join(rest) or None)
    elif cmd == "done":
        b.done(" ".join(rest))
    elif cmd == "kills":
        b.kills(int(rest[0]) if rest else 25)
    elif cmd in ("summary", "levels", "deaths", "gear", "zones"):
        getattr(b, cmd)()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

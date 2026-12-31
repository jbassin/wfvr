#!/usr/bin/env python3
"""Read the ClaudeSnapshot addon's SavedVariables and print character info.

Usage:
  tools/char.py                  # summary (basics, location, stats, gear)
  tools/char.py binds [search]   # key bindings (defaults included), e.g. `binds pet`
  tools/char.py <section> ...    # gear, stats, bags, bank, talents, skills,
                                 # rep, quests, spells, pet, buffs, location, cvars, sets, all,
                                 # meter (damage/healing per player, last dungeon)
  tools/char.py json [section]   # raw JSON
  tools/char.py --char Name ...  # pick a character (default: last captured; or set WOW_CHAR=Name)
  tools/char.py chars            # list captured characters
"""
import json
import os
import re
import shutil
import sys
import time

# The _forever_ folder: WSL path to the Windows PC's install, or the Mac default. $WOW_DIR overrides.
WOW = os.environ.get("WOW_DIR", "/Applications/World of Warcraft/_forever_" if sys.platform == "darwin"
                     else "/mnt/c/blizzard_games/World of Warcraft/_forever_")
# Lua for the tools/*_export.lua scripts. Homebrew has no Lua 5.3, so the Mac uses LuaJIT (5.1, like WoW).
LUA = shutil.which("lua5.3") or shutil.which("luajit") or "lua5.3"
ACCOUNT_GLOB = os.path.join(WOW, "WTF", "Account")


def pick(data, want=None):
    """Snapshot key to use: `want` or $WOW_CHAR (a name, any case, realm optional), else the last
    captured character. Several keys can share a name (an old realm spelling): take the newest."""
    want = want or os.environ.get("WOW_CHAR")
    if not want:
        return data.get("_last")
    if want in data:
        return want
    name = want.split("-")[0].lower()
    keys = [k for k, v in data.items() if not str(k).startswith("_") and isinstance(v, dict)
            and str(k).split("-")[0].lower() == name]
    if not keys:
        sys.exit(f"no snapshot for {want!r}; have: {[k for k in data if not str(k).startswith('_')]}")
    return max(keys, key=lambda k: (data[k].get("basics") or {}).get("capturedEpoch") or 0)


def find_sv():
    for acct in sorted(os.listdir(ACCOUNT_GLOB)):
        p = os.path.join(ACCOUNT_GLOB, acct, "SavedVariables", "ClaudeSnapshot.lua")
        if os.path.exists(p):
            return p
    sys.exit("ClaudeSnapshot.lua not found. Is the addon installed, and have you /reload'ed or logged out since?")


# ---------------------------------------------------------------- Lua literal parser

TOKEN = re.compile(
    r"""\s*(?:
      (?P<comment>--[^\n]*)
    | (?P<str>"(?:\\.|[^"\\])*")
    | (?P<num>-?(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+))
    | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
    | (?P<punct>[{}\[\]=,;])
    )""",
    re.X,
)
ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "\n": "\n"}


def unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n.isdigit():
                m = re.match(r"\d{1,3}", s[i + 1 :]).group()
                out.append(chr(int(m)))
                i += 1 + len(m)
                continue
            out.append(ESC.get(n, n))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def tokenize(text):
    pos = 0
    for m in TOKEN.finditer(text):
        if m.start() != pos and text[pos : m.start()].strip():
            raise ValueError(f"unexpected text at {pos}: {text[pos:pos+40]!r}")
        pos = m.end()
        kind = m.lastgroup
        if kind == "comment":
            continue
        yield kind, m.group(kind)


class Parser:
    def __init__(self, text):
        self.toks = list(tokenize(text))
        self.i = 0

    def peek(self, k=0):
        return self.toks[self.i + k] if self.i + k < len(self.toks) else (None, None)

    def next(self):
        t = self.toks[self.i]
        self.i += 1
        return t

    def expect(self, v):
        t = self.next()
        if t[1] != v:
            raise ValueError(f"expected {v!r}, got {t!r}")

    def value(self):
        kind, v = self.next()
        if kind == "str":
            return unescape(v[1:-1])
        if kind == "num":
            return int(v, 16) if v.lower().startswith(("0x", "-0x")) else (float(v) if any(c in v for c in ".eE") else int(v))
        if kind == "name":
            return {"true": True, "false": False, "nil": None}[v]
        if v == "{":
            return self.table()
        raise ValueError(f"unexpected token {v!r}")

    def table(self):
        arr, d, idx = [], {}, 1
        while self.peek()[1] != "}":
            if self.peek()[1] == "[":
                self.next()
                k = self.value()
                self.expect("]")
                self.expect("=")
                d[k] = self.value()
            elif self.peek()[0] == "name" and self.peek(1)[1] == "=":
                k = self.next()[1]
                self.next()
                d[k] = self.value()
            else:
                d[idx] = self.value()
                idx += 1
            if self.peek()[1] in (",", ";"):
                self.next()
        self.next()
        # pure 1..n integer keys -> list
        if d and all(isinstance(k, int) for k in d) and sorted(d) == list(range(1, len(d) + 1)):
            return [d[k] for k in range(1, len(d) + 1)]
        return d

    def assignments(self):
        out = {}
        while self.i < len(self.toks):
            name = self.next()[1]
            self.expect("=")
            out[name] = self.value()
        return out


def load():
    path = find_sv()
    with open(path, encoding="utf-8", errors="replace") as f:
        data = Parser(f.read()).assignments().get("ClaudeSnapshotDB", {})
    return data, path


# ---------------------------------------------------------------- formatting

QUALITY = {0: "poor", 1: "common", 2: "uncommon", 3: "rare", 4: "epic", 5: "legendary"}
SLOT_ORDER = ["Head", "Neck", "Shoulder", "Back", "Chest", "Shirt", "Tabard", "Wrist", "Hands", "Waist",
              "Legs", "Feet", "Finger1", "Finger2", "Trinket1", "Trinket2", "MainHand", "OffHand", "Ranged", "Ammo"]


def money(c):
    c = int(c or 0)
    return f"{c // 10000}g {c // 100 % 100}s {c % 100}c"


def item(e):
    q = QUALITY.get(e.get("quality"), "?")
    bits = [f"{e.get('name')} [id {e.get('id')}]", q]
    if e.get("ilvl"):
        bits.append(f"ilvl {e['ilvl']}")
    if e.get("count") and e["count"] > 1:
        bits.append(f"x{e['count']}")
    if e.get("durability"):
        bits.append(f"dur {e['durability']}")
    if e.get("stats"):
        bits.append(" ".join(f"+{v} {k}" for k, v in sorted(e["stats"].items())))
    if e.get("enchant"):
        bits.append(f"enchant: {e['enchant']}")
    else:
        eid = e.get("enchantId")
        if not eid and isinstance(e.get("link"), str):
            m = re.search(r"item:\d+:(\d+)", e["link"])
            if m and int(m.group(1)):
                eid = int(m.group(1))
        if eid:
            bits.append(f"enchant #{eid}")
    sp = e.get("sellPrice")
    if sp == 0:
        bits.append("no vendor price")
    elif sp:
        each = " ".join(f"{n}{u}" for n, u in ((sp // 10000, "g"), (sp // 100 % 100, "s"), (sp % 100, "c")) if n) or "0c"
        bits.append(f"vendor {each} each" if (e.get("count") or 1) > 1 else f"vendor {each}")
    if e.get("blocked"):
        bits.append("**CAN'T USE: " + "; ".join(e["blocked"]) + "**")
    if e.get("bound"):
        bits.append("soulbound (can't sell on AH/trade)")
    return ", ".join(bits)


def pct(v):
    return f"{v:.2f}%" if isinstance(v, (int, float)) else "?"


def show_basics(s):
    b = s.get("basics", {})
    age = time.time() - b.get("capturedEpoch", 0)
    print(f"## {b.get('name')}-{b.get('realm')}: level {b.get('level')} {b.get('raceLocalized')} {b.get('classLocalized')} ({b.get('faction')})")
    print(f"- XP {b.get('xp')}/{b.get('xpMax')}" + (f", rested {b['rested']}" if b.get("rested") else ""))
    print(f"- Money {money(b.get('money'))}" + (f", guild <{b['guild']}> ({b.get('guildRank')})" if b.get("guild") else ""))
    hp = f"{b['hpCurrent']}/{b.get('hp')}" if b.get("hpCurrent") is not None else f"{b.get('hp')} max"
    print(f"- HP {hp}, {b.get('powerType')} {b.get('power')} max")
    print(f"- Captured {b.get('capturedAt')} ({age/3600:.1f}h ago, via {s.get('reason')}); client {b.get('clientVersion')}.{b.get('clientBuild')}")
    if not b.get("hp"):
        print("- **BROKEN CAPTURE** (max HP 0: the game had already torn the character down); don't trust level/XP/money/location. Ask for a /snap.")
    sk = s.get("skippedCapture")
    if isinstance(sk, dict):
        print(f"- (a {sk.get('reason')} capture at {sk.get('at')} was skipped: the character was already torn down, so this older capture was kept)")


def show_location(s):
    l = s.get("location", {})
    coords = f" ({l['x']}, {l['y']})" if "x" in l else ""
    sub = f" / {l['subzone']}" if l.get("subzone") else ""
    print(f"## Location\n- {l.get('zone')}{sub}{coords}, mapID {l.get('mapID')}\n- Hearth: {l.get('hearth')}{hearth_status(l)}")


def hearth_status(l):
    """' (ready)' / ' (cooldown, ready at 22:41, 14m after capture)'; '' if not captured."""
    bits = []
    left, ready_at = l.get("hearthCooldown"), l.get("hearthReadyAt")
    if left is not None:
        if not left:
            bits.append("ready")
        elif ready_at and ready_at <= time.time():
            bits.append(f"ready now, cooldown ended {time.strftime('%H:%M', time.localtime(ready_at))}")
        else:
            after = f"{left // 3600}h {left % 3600 // 60}m" if left >= 3600 else f"{max(1, round(left / 60))}m"
            at = time.strftime("%H:%M", time.localtime(ready_at)) if ready_at else "?"
            bits.append(f"cooldown, ready at {at}, {after} after capture")
    if l.get("hasHearthstone") is False:
        bits.append("no Hearthstone in bags")
    return f" ({', '.join(bits)})" if bits else ""


def show_stats(s):
    st = s.get("stats", {})
    print("## Stats")
    prim = st.get("primary", {})
    print("- " + ", ".join(f"{k} {v.get('effective')}" for k, v in prim.items()))
    print(f"- Armor {st.get('armor')}, AP {st.get('attackPower')}, RAP {st.get('rangedAttackPower')}")
    print(f"- Crit melee {pct(st.get('meleeCrit'))}, ranged {pct(st.get('rangedCrit'))}; hit +{st.get('meleeHit')}% melee / +{st.get('spellHit')}% spell")
    print(f"- Dodge {pct(st.get('dodge'))}, parry {pct(st.get('parry'))}, block {pct(st.get('block'))}")
    md, rd = st.get("meleeDamage") or {}, st.get("rangedDamage") or {}
    if md:
        print(f"- Melee {md.get('min', 0):.0f}-{md.get('max', 0):.0f} @ {st.get('mainhandSpeed') or 0:.2f}s")
    if rd and rd.get("speed"):
        print(f"- Ranged {rd.get('min', 0):.0f}-{rd.get('max', 0):.0f} @ {rd.get('speed'):.2f}s")
    sd = st.get("spellDamage") or {}
    if any(sd.values()) or st.get("healing"):
        print(f"- Spell power: " + ", ".join(f"{k} {v}" for k, v in sd.items()) + f"; healing {st.get('healing')}")
    res = {k: v for k, v in (st.get("resist") or {}).items() if k != "Armor" and v}
    if res:
        print("- Resists: " + ", ".join(f"{k} {v}" for k, v in res.items()))


def show_gear(s):
    eq = s.get("equipment", {})
    print("## Equipment")
    for slot in SLOT_ORDER:
        if slot in eq:
            print(f"- {slot}: {item(eq[slot])}")


def show_bags(s, key="bags"):
    bags = s.get(key) or {}
    if key == "bank":
        at = s.get("bankCapturedAt")
        stale = ""
        try:
            from datetime import datetime
            snap_at = (s.get("basics") or {}).get("capturedAt")
            if at and snap_at:
                gap = (datetime.strptime(snap_at, "%Y-%m-%d %H:%M:%S") - datetime.strptime(at, "%Y-%m-%d %H:%M:%S")).total_seconds()
                if gap > 300:
                    stale = (f" -- {gap / 3600:.1f}h OLDER than the rest of the snapshot: items may have moved since "
                             "(only refreshed while the bank window is open)")
                elif gap > 0:
                    stale = f" ({int(gap)}s before the rest of the snapshot)"
        except ValueError:
            pass
        print(f"## Bank (captured {at}){stale}")
    else:
        print("## Bags")
    for bag, info in sorted(bags.items(), key=lambda kv: int(kv[0])):
        items = info.get("items") or []
        b = info.get("bag") or {}
        what = f": {b.get('name')} [{b.get('id')}]" + (f" ({b['subtype']})" if b.get("subtype") else "") if b.get("name") else ""
        print(f"- Bag {bag}{what} ({len(items)}/{info.get('slots')})")
        for e in items:
            print(f"  - {item(e)}")


def show_talents(s):
    t = s.get("talents", {})
    lvl = (s.get("basics") or {}).get("level") or 0
    spent = sum(tab.get("points") or 0 for tab in t.get("tabs") or [])
    avail = max(0, lvl - 9)  # 1 point per level from 10 (classic rule; verify for Forever)
    unspent = t.get("unspent") if t.get("unspent") is not None else f"~{avail - spent} (estimated)"
    print(f"## Talents ({t.get('system', 'classic')}{', ' + t['configName'] if t.get('configName') else ''}): {spent} spent, unspent {unspent}")
    for tab in t.get("tabs") or []:
        print(f"- {tab.get('name')}: {tab.get('points')} pts")
        for x in sorted(tab.get("talents") or [], key=lambda x: (x.get("y") or x.get("tier") or 0, x.get("x") or x.get("column") or 0)):
            pos = f" (tier {x['tier']})" if x.get("tier") else (f" [spell {x['spellId']}]" if x.get("spellId") else "")
            print(f"  - {x['name']} {x['rank']}/{x['max']}{pos}")


def show_skills(s):
    print("## Skills")
    for x in s.get("skills") or []:
        print(f"- [{x.get('category')}] {x['name']} {x.get('rank')}/{x.get('max')}")


def show_rep(s):
    print("## Reputation")
    for x in s.get("reputation") or []:
        print(f"- [{x.get('category')}] {x['name']}: {x.get('standingText')} ({(x.get('value') or 0) - (x.get('min') or 0)}/{(x.get('max') or 0) - (x.get('min') or 0)})")


def show_quests(s):
    print("## Quest log")
    for q in s.get("quests") or []:
        done = " (COMPLETE)" if q.get("complete") in (1, True) else ""
        print(f"- [{q.get('zone')}] {q.get('title')} (lvl {q.get('level')}, id {q.get('id')}){done}")
        for o in q.get("objectives") or []:
            print(f"  - {'x' if o.get('done') else ' '} {o.get('text')}")


def show_spells(s):
    print("## Spellbook")
    for tab, spells in (s.get("spells") or {}).items():
        print(f"- {tab}: " + ", ".join(spells))


def show_stable(s):
    st = s.get("stable")
    if not st:
        print("- Stable: not captured yet (open the Stable Master window once)")
        return
    pets = st.get("pets") or []
    print(f"- Stable (captured {s.get('stableCapturedAt')}, {st.get('slots')} slots bought):" + ("" if pets else " empty"))
    for p in pets:
        extra = f", loyalty: {p['loyalty']}" if p.get("loyalty") else ""
        abil = f"; knows {', '.join(p['abilities'])}" if p.get("abilities") else ""
        print(f"  - slot {p.get('slot')}: {p.get('name')}, level {p.get('level')} {p.get('family')}{extra}{abil}")


def show_beast_training(s):
    bt = s.get("beastTraining")
    if not bt:
        print("- Beast Training (abilities the hunter has learned): not captured yet (open the Beast Training window once)")
        return
    rows = bt.get("services") or []
    pet = f", pet out: {bt['pet']}" if bt.get("pet") else ""
    print(f"- Beast Training (abilities the hunter has learned; captured {bt.get('capturedAt')}{pet}):")
    for r in rows:
        name = r.get("name", "?") + (f" ({r['rank']})" if r.get("rank") else "")
        extra = f", needs pet level {r['level']}" if r.get("level") else ""
        print(f"  - {name}: {r.get('status')}{extra}")


def show_pet(s):
    p = s.get("pet")
    print("## Pet")
    if not p:
        print("- none out")
        show_stable(s)
        show_beast_training(s)
        return
    print(f"- {p.get('name')}: level {p.get('level')} {p.get('family')}, XP {p.get('xp')}/{p.get('xpMax')}"
          + (f", loyalty: {p['loyalty']}" if p.get("loyalty") else "") + (f", {p['happiness']}" if p.get("happiness") else ""))
    if p.get("trainingPoints") is not None:
        print(f"- Training points: {p.get('trainingPoints')} available, {p.get('trainingPointsSpent')} spent")
    if p.get("spells"):
        print("- Knows: " + ", ".join(p["spells"]))
    if p.get("diet"):
        print("- Eats: " + ", ".join(p["diet"]))
    if p.get("actionBar"):
        print("- Pet bar: " + ", ".join(f"{b['name']}{' (auto)' if b.get('autocast') else ''}{' (ACTIVE)' if b.get('active') else ''}" for b in p["actionBar"]))
    show_stable(s)
    show_beast_training(s)


def show_binds(s, search=None):
    rows = s.get("bindings") or []
    if not isinstance(rows, list) or not rows:
        print("## Key bindings\n- none captured yet (needs the updated addon + /reload)")
        return
    q = (search or "").lower()
    print(f"## Key bindings{' matching ' + repr(search) if search else ''}")
    cat = None
    for b in rows:
        text = f"{b.get('name')} {b.get('command')} {b.get('keys')} {b.get('category')}".lower()
        if q and q not in text:
            continue
        if b.get("category") != cat:
            cat = b.get("category")
            print(f"### {cat}")
        print(f"- {b.get('keys')}: {b.get('name')}")


def _aura(a):
    if isinstance(a, str):
        return a
    t = a.get("name", "?")
    if a.get("stacks"):
        t += f" x{a['stacks']}"
    if a.get("remaining") is not None:
        r = a["remaining"]
        t += f" ({r // 60}m{r % 60:02d}s)" if r >= 60 else f" ({r}s)"
    return t


def show_buffs(s):
    print("## Buffs\n- " + (", ".join(_aura(a) for a in s.get("buffs") or []) or "none"))
    if s.get("debuffs"):
        print("- Debuffs: " + ", ".join(_aura(a) for a in s["debuffs"]))
    f = s.get("forms")
    if f is None:
        print("- Stance bar: not captured yet (/snap with the updated addon)")
    elif not f.get("count"):
        print("- Stance bar: none (macro [form:N]/[stance:N] can't see aspects)")
    else:
        forms = f.get("list") or []
        forms = sorted(forms.values() if isinstance(forms, dict) else forms, key=lambda e: e.get("index") or 0)
        print("- Stance bar ([form:N] numbers): " + ", ".join(
            f"{e.get('index')}={e.get('name') or e.get('spellId')}" + (" (active)" if e.get("active") else "") for e in forms))


def show_prof(s):
    p = s.get("proficiencies")
    print("## Armor/weapon proficiencies")
    if not p:
        print("- not captured yet (needs /snap with the updated addon)")
        return
    print("- Can use: " + (", ".join(p.get("known") or []) or "?"))
    print("- Can't use: " + (", ".join(p.get("missing") or []) or "none"))


def show_tradeskills(s, search=None):
    ts = s.get("tradeskills") or {}
    if not ts:
        print("## Tradeskills\n- none recorded (open a profession window with the updated addon)")
        return
    order = {"optimal": 0, "medium": 1, "easy": 2, "trivial": 3}
    for name, p in ts.items():
        if search and search.lower() not in name.lower():
            continue
        print(f"## {name} {p.get('rank')}/{p.get('max')} (recipes recorded {p.get('capturedAt')})")
        for r in sorted(p.get("recipes") or [], key=lambda r: (order.get(r.get("difficulty"), 9), r.get("name") or "")):
            rg = ", ".join(f"{x.get('count')}x {x.get('name')}" for x in r.get("reagents") or [])
            avail = f", can make {r['available']}" if r.get("available") else ""
            ready = f", ON COOLDOWN until {r['readyAt']}" if r.get("readyAt") else ""
            print(f"- [{r.get('difficulty')}] {r.get('name')} (creates {r.get('creates')}): {rg}{avail}{ready}")


def show_bars(s):
    print("## Action bars")
    for a in s.get("actionBars") or []:
        print(f"- slot {a.get('slot')}: {a.get('name') or '?'} ({a.get('kind')} {a.get('id')})")


def show_sets(s):
    sets, seen = s.get("gearSets"), (s.get("sectionAge") or {}).get("gearSets")
    if sets is None:
        print("## Gear sets\n- not recorded yet (needs a /snap with the updated addon)")
        return
    print(f"## Gear sets (last listed by the game {seen}; much older than the snapshot = the game no longer lists them)")
    for g in sets or []:
        flags = (", equipped" if g.get("equipped") else "") + (f", {g['missing']} items not on you" if g.get("missing") else "")
        print(f"- {g.get('name')} ({g.get('numItems')} items{flags}): "
              + ", ".join(f"{i.get('name') or '?'} [{i.get('id')}]" for i in g.get("items") or []))
    if not sets:
        print("- none")


def show_misc(s):
    fp = s.get("flightPaths")
    by = (fp or {}).get("byContinent")
    if by:
        print("## Flight paths known (each continent is recorded when you open a flight map there)")
        for cont, c in sorted(by.items()):
            print(f"- {cont} (recorded {c.get('capturedAt')}): " + ", ".join(c.get("known") or []))
    else:
        print("## Flight paths known" + (f" (recorded {fp.get('capturedAt')}, current continent only)" if fp else ""))
        print("- " + (", ".join(fp.get("known")) if fp else "not recorded (open a flight map with the updated addon)"))
    cur = s.get("currencies") or []
    print("## Currencies\n- " + (", ".join(f"{c['name']} {c.get('quantity')}" + (f"/{c['max']}" if c.get("max") else "") for c in cur) or "none"))
    probe = s.get("apiProbe")
    if probe:
        print("## API probe (missing in this client)\n- " + (", ".join(k for k, v in sorted(probe.items()) if v is False) or "nothing missing"))
    show_cvars(s)


def show_cvars(s):
    cv = s.get("cvars")
    if not cv:
        print("## Settings (CVars)\n- not captured yet (/snap with the updated addon)")
        return
    print("## Settings (CVars; 'missing' = this client has no such setting)")
    for name, v in sorted((cv.get("known") or {}).items(), key=lambda kv: kv[0].lower()):
        if v is False:
            print(f"- {name}: missing")
        else:
            d = v.get("default")
            print(f"- {name} = {v.get('value')}" + (f" (default {d})" if d is not None and d != v.get("value") else ""))
    listed = cv.get("listed")
    if listed:
        print("## Other combat-looking CVars the client lists")
        for name, v in sorted(listed.items(), key=lambda kv: kv[0].lower()):
            if name not in (cv.get("known") or {}):
                print(f"- {name} = {v}")


def show_tree(s, search=None):
    t = s.get("talentTree")
    if not t:
        print("## Talent tree\n- not captured yet (/snap with the updated addon)")
        return
    configs = [t] + list(s.get("otherTraits") or [])
    for cfg in configs:
        # Count how many trees share each traitCurrencyID so shared pools (e.g. Legacy points) are explicit.
        cur_map = cfg.get("currency") or {}
        cid_trees = {}
        for tid, cur in cur_map.items():
            for c in (cur.values() if isinstance(cur, dict) else cur):
                if isinstance(c, dict) and c.get("traitCurrencyID") is not None:
                    cid_trees.setdefault(c["traitCurrencyID"], set()).add(tid)
        for tid, nodes in (cfg.get("trees") or {}).items():
            print(f"## {cfg.get('name') or 'Talent'} tree {tid} ({len(nodes)} nodes; sorted top to bottom)")
            cur = cur_map.get(tid)
            if cur:
                parts = []
                for c in (cur.values() if isinstance(cur, dict) else cur):
                    if not isinstance(c, dict):
                        continue
                    cid = c.get("traitCurrencyID")
                    qty = c.get("quantity")
                    spent = c.get("spent")
                    max_q = c.get("maxQuantity")
                    if cid is not None and len(cid_trees.get(cid, ())) > 1:
                        here = c.get("spentInTree", 0)
                        parts.append(f"{qty} available, {here} spent here ({spent}/{max_q} across shared pool #{cid})")
                    else:
                        parts.append(f"{qty} available, {spent} spent, max {max_q}")
                print("- points: " + "; ".join(parts))
            # Build child -> parent prerequisites from each node's unlocks list.
            prereqs = {}
            for n in nodes:
                unlocks = n.get("unlocks")
                if not isinstance(unlocks, list) or not unlocks:
                    continue
                entries = n.get("entries") or []
                pname = entries[0].get("name") if entries else str(n.get("id"))
                plabel = f"{pname} {n.get('rank')}/{n.get('max')}"
                for child_id in unlocks:
                    prereqs.setdefault(child_id, []).append(plabel)
            for n in sorted(nodes, key=lambda n: (n.get("y") or 0, n.get("x") or 0)):
                reqs = prereqs.get(n.get("id"))
                req_tag = f" [needs {', '.join(reqs)}]" if reqs else ""
                shown = set()
                for e in n.get("entries") or []:
                    if e.get("name") in shown:
                        continue
                    shown.add(e.get("name"))
                    line = f"- [{n.get('rank')}/{n.get('max')}] {e.get('name')}{req_tag} (row y={n.get('y')}, x={n.get('x')}): {e.get('desc') or ''}"
                    if search and search.lower() not in line.lower():
                        continue
                    print(line.replace("\n", " "))


def show_abilities(s, search=None):
    print("## Abilities (Forever descriptions)")
    # profession spells (Professions Book buttons, e.g. Disenchant) live outside the class tabs
    prof = [dict(sp, tab=sk.get("name")) for sk in s.get("skills") or [] for sp in sk.get("spells") or []]
    for a in (s.get("spellDetails") or []) + prof:
        name = a.get("name") + (f" ({a['sub']})" if a.get("sub") else "")
        line = f"- [{a.get('tab')}] {name} [spell {a.get('id')}]{' passive' if a.get('passive') else ''}: {(a.get('desc') or '').strip()}"
        if search and search.lower() not in line.lower():
            continue
        print(line.replace("\n", " "))


def show_rewards(s, search=None):
    print("## Quest rewards (quests in log)")
    for q in s.get("questDetails") or []:
        if search and search.lower() not in (q.get("title") or "").lower():
            continue
        bits = []
        if q.get("xp"):
            bits.append(f"{q['xp']} xp")
        if q.get("money"):
            bits.append(money(q["money"]))
        if q.get("carriedFrom"):
            bits.append(f"as read {q['carriedFrom']}; the client reported none at the last capture")
        print(f"- {q.get('title')} [{q.get('id')}]" + (f": {', '.join(bits)}" if bits else ""))
        for c in q.get("choices") or []:
            print(f"  - choose: {item(c)}")
        for c in q.get("rewards") or []:
            print(f"  - also get: {item(c)}")


def show_macros(s):
    print("## Macros")
    for m in s.get("macros") or []:
        print(f"- {m.get('name')} ({m.get('scope')}): " + (m.get("body") or "").replace("\n", " | "))


def show_addons(s):
    print("## Addons")
    for a in s.get("addons") or []:
        print(f"- {a.get('name')} {a.get('version') or ''}{'' if a.get('loaded') else ' (not loaded)'}")


def show_legacy(s, search=None):
    ch = s.get("legacyChallenges")
    if not ch:
        print("## Legacy Challenges\n- not captured yet (/snap with the updated addon)")
        return
    q = search.lower() if search else None
    done_n = sum(1 for c in ch if c.get("completed"))
    print(f"## Legacy Challenges ({done_n}/{len(ch)} completed)")
    for c in ch:
        crits = c.get("criteria") or []
        hay = " ".join(
            [c.get("category") or "", c.get("name") or "", c.get("desc") or "", c.get("reward") or ""]
            + [x.get("desc") or "" for x in crits]
        ).lower()
        if q and q not in hay:
            continue
        mark = "✓" if c.get("completed") else " "
        pts = f", {c['points']} pt" if c.get("points") else ""
        who = f" (by {c['earnedBy']})" if c.get("completed") and not c.get("earnedByMe") and c.get("earnedBy") else ""
        print(f"- [{mark}] [{c.get('category')}] {c.get('name')} [{c.get('id')}{pts}]{who}: {c.get('desc') or ''}")
        for x in crits:
            cm = "✓" if x.get("done") else " "
            prog = f" ({x['text']})" if x.get("text") else (f" ({x.get('qty', 0)}/{x['req']})" if x.get("req") else "")
            print(f"  - [{cm}] {x.get('desc')}{prog}")


def show_meter(s):
    m = s.get("dungeonMeter") or {}
    if not m.get("overall"):
        print("## Dungeon meter\n- nothing recorded yet (captured after each fight inside a dungeon or raid)")
        return
    secs = m.get("seconds") or 0
    print(f"## Dungeon meter: {m.get('instance')} (captured {m.get('at')}; {secs / 60:.0f}m in combat since the meter was last reset)")

    def rows(sources):
        total = sum(c.get("total") or 0 for c in sources) or 1
        for c in sorted(sources, key=lambda c: -(c.get("total") or 0)):
            amount, me = c.get("total") or 0, " <- me" if c.get("me") else ""
            yield f"{c.get('name')} ({c.get('class')}): {amount:,.0f} ({amount / total:.0%}, {c.get('perSecond') or 0:,.0f}/s){me}"

    for kind in ("damage", "healing", "damageTaken", "interrupts", "dispels", "deaths"):
        if m["overall"].get(kind):
            print(f"### {kind}")
            for r in rows(m["overall"][kind]):
                print(f"- {r}")
    for f in m.get("fights") or []:
        print(f"### Fight: {f.get('name')} ({f.get('seconds') or 0:.0f}s)")
        for kind in ("damage", "healing"):
            if f.get(kind):
                print(f"- {kind}: " + "; ".join(rows(f[kind])))


SECTIONS = {
    "basics": show_basics, "location": show_location, "stats": show_stats, "gear": show_gear,
    "bags": show_bags, "bank": lambda s: show_bags(s, "bank"), "talents": show_talents,
    "skills": show_skills, "rep": show_rep, "quests": show_quests, "spells": show_spells,
    "pet": show_pet, "buffs": show_buffs, "binds": show_binds,
    "prof": show_prof, "tradeskills": show_tradeskills, "bars": show_bars, "sets": show_sets, "misc": show_misc, "cvars": show_cvars,
    "tree": show_tree, "abilities": show_abilities, "rewards": show_rewards, "macros": show_macros, "addons": show_addons,
    "legacy": show_legacy, "meter": show_meter,
}
JSON_KEYS = {"gear": "equipment", "rep": "reputation", "legacy": "legacyChallenges", "sets": "gearSets"}


def main(argv):
    data, path = load()
    want = None
    if "--char" in argv:
        i = argv.index("--char")
        want = argv[i + 1]
        del argv[i : i + 2]
    char = pick(data, want) if argv[:1] != ["chars"] else None
    if argv[:1] == ["chars"]:
        for k in data:
            if not str(k).startswith("_"):
                print(k)
        return
    snap = data.get(char)
    if not snap:
        sys.exit(f"no snapshot for {char!r}; have: {[k for k in data if not str(k).startswith('_')]}")
    for sec, v in snap.items():
        if isinstance(v, dict) and "_error" in v:
            print(f"(warning: section {sec} errored in-game: {v['_error']})", file=sys.stderr)
    if argv[:1] == ["json"]:
        sec = argv[1] if len(argv) > 1 else None
        print(json.dumps(snap.get(JSON_KEYS.get(sec, sec)) if sec else snap, indent=1))
        return
    searchable = {"tradeskills": show_tradeskills, "tree": show_tree, "abilities": show_abilities, "rewards": show_rewards, "legacy": show_legacy}
    if argv[:1] and argv[0] in searchable and len(argv) > 1:
        searchable[argv[0]](snap, " ".join(argv[1:]))
        return
    if argv[:1] == ["api"]:
        nsd = data.get("_namespaces") or {}
        q = " ".join(argv[1:]).lower()
        for k in sorted(nsd):
            if not q or q in k.lower() or q in nsd[k].lower():
                print(f"{k}: {nsd[k]}")
        return
    if argv[:1] == ["binds"]:
        show_binds(snap, " ".join(argv[1:]) or None)
        return
    wanted = argv or ["basics", "location", "stats", "gear"]
    if wanted == ["all"]:
        wanted = list(SECTIONS)
    for w in wanted:
        if w not in SECTIONS:
            sys.exit(f"unknown section {w}; choose from {', '.join(SECTIONS)}, all, json, chars")
        SECTIONS[w](snap)
        print()


if __name__ == "__main__":
    main(sys.argv[1:])

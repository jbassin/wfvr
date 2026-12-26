# WoW Forever playthrough hub

This folder is for looking things up and tracking my **World of Warcraft: Forever** playthrough. Most of what happens here is searching, answering questions, and planning (routes, gear, talents, professions), not writing code.

## READ FIRST: which game version this is

I play **World of Warcraft: Forever**. Treat it as its own game. It is **not** retail and **not** Classic Era/Anniversary/SoD/Hardcore Classic.

| | WoW Forever | Classic Era / Anniversary | Retail (The War Within / Midnight etc.) |
|---|---|---|---|
| Released | Nov 4, 2026 | 2019 / 2024 | ongoing |
| Level cap | **60, permanently** | 60 | 80+ |
| Client version | **1.60.x** (product `wowf`, interface **16001**, addon game type `camelot`) | 1.15.x (interface 115xx) | 11.x / 12.x |
| Install folder | `_forever_` | `_classic_era_` | `_retail_` |
| Content | Vanilla zones, some revamped, plus new ones: **Mount Hyjal, Riverglades, Shen'dralas, Zephras Isle**, Dalaran in Alterac Mountains; 1000+ new quests; new raids (Barrow Deeps, Hyjal Summit); Onyxia returns | Original 2004–06 content | Modern |
| Systems | Reworked talents/abilities for all 9 classes, **dual spec at 40 (50g)**, **40-quest log cap**, Legacy points (account-wide, replaces achievements), Camping, reagent bags, weekly quests, early professions, new race **Skyborne**, 6 new race/class combos | Original 1.12 systems | Modern |

How this affects answers:
- **Never assume vanilla/Classic Era numbers are still right** for talents, abilities, quest rewards, drop locations, or item stats. Forever changed a lot. If the only source I find is Classic Era, **say so explicitly** ("Classic Era data, may differ in Forever").
- **Never use retail info** (Dragonflight/TWW talents, modern zones, M+, etc.) unless I specifically ask about retail.
- Many item, quest, and NPC IDs are new and high (e.g. 280000+). Questie and other Classic addons may be missing them.
- If you aren't sure whether something changed in Forever, look it up. Don't guess.
- **Don't state keybinds or UI navigation from memory** (e.g. "press Shift+P"). Look up my real bindings with `tools/char.py binds <search>`; the snapshot includes defaults. Forever's UI mixes Classic and modern clients and differs from both. Describe the window by name, or say it's unverified. For questions about what's in a window (pet abilities, talents, bags), read the snapshot instead of sending me to look.

## Where to search (in priority order)

1. **Wowhead Forever**: `https://www.wowhead.com/forever/...` (items, quests, NPCs, guides, blue tracker). Make sure the URL path has `/forever/`. `/classic/` is Classic Era and bare `wowhead.com` is retail.
2. **warcraft.wiki.gg**: patch notes (`/wiki/Patch_1.60`, `/wiki/1.60.1`) and API docs. Check that a page is about Forever and not Classic or retail.
3. Blizzard news (`worldofwarcraft.blizzard.com/news`), Blizzard Watch, Warcraft Tavern `/forever/`, Mobalytics `wow-forever`.
4. Classic Era sources (wowhead `/classic/`, classicdb) are **fallbacks only**, and label anything that comes from them.

Since the game is new (Nov 2026), web info is thin and changes fast. Prefer recent sources and mention dates when they matter. Before scripting or fetching web sources, check `notes/tools-and-sources.md` for what each site's API/pages can and can't return.

## My character's live data

The **ClaudeSnapshot** addon (source in `addon/ClaudeSnapshot/`) saves my character's state to SavedVariables. Read it with:

```
tools/char.py                 # summary: basics, location, stats, gear
tools/char.py quests          # also: gear stats bags bank talents skills rep spells pet buffs location
                              #       prof bars sets misc (flight paths, currencies, API probe)
tools/char.py tradeskills [leather]  # known recipes with skill-up colour + reagents (recorded when a profession window opens)
tools/char.py tree [search]   # FULL talent tree incl. untaken nodes, with Forever's descriptions
tools/char.py abilities [search]  # my spellbook with Forever's spell descriptions + IDs
tools/char.py rewards [quest] # reward choices for quests in my log (with CAN'T USE flags)
tools/char.py macros | addons
tools/char.py meter           # last dungeon: damage/healing/deaths per player, and per long fight
tools/char.py api [search]    # every C_* namespace/function in Forever's client (find Legacy/Camping APIs)
tools/char.py all
tools/char.py json [section]  # raw data
tools/char.py chars           # list snapshotted characters; --char Name-Realm to choose one
```

- **Three characters**: **Jubal** (Night Elf Hunter, LW/Skinning), **Calliope** (Human Priest, Tailoring/Enchanting, started 2026-11-24), and **Sylvie** (High Order Skyborne Druid, Feral, Herbalism/Alchemy, started 2026-12-18). Every tool (`char.py`, `bio.py`, `db.py`, `upgrades.py`, `craftplan.py`) uses the last captured character; for another one set `WOW_CHAR=Name` (or `--char Name` on char.py/bio.py). Check the name line of `char.py`'s summary before answering, and if it's unclear which character a question is about, ask.
- WoW only writes to disk on **/reload, logout, or exiting the game**. The summary shows when the snapshot was taken. If it's stale and the question depends on current state (location, quests, bags), ask me to type **`/snap`** in game (captures and reloads).
- The bank is only captured while the bank window is open (Forever uses bank tabs; the capture refreshes on every item move until the window closes). `char.py bank` warns when the bank capture is older than the rest of the snapshot. Treat it as "what was in the bank then", and cross-check Syndicator if it matters. Recipes (profession window) and flight paths (flight map) work the same way.
- Gear in bags/equipment carries `blocked` (the red tooltip lines, e.g. "Mail", "Requires Level 20") and `stats` (real stats incl. random suffixes). **Check `blocked` before calling any item wearable or an upgrade**. For talent/ability questions use `tree`/`abilities` (Forever's real text) before any web source; `char.py` prints it as CAN'T USE. `prof` lists armor/weapon proficiencies.
- When I ask "what should I do next", "is this an upgrade", etc., **check the snapshot first** so you don't have to ask me about my level, class, or gear.
- After editing the addon, run `lua5.3 tools/test_addon.lua addon/ClaudeSnapshot/ClaudeSnapshot.lua` and `lua5.3 tools/test_catalog.lua addon/ClaudeSnapshot` (`luajit` instead of `lua5.3` on the Mac, which has no Lua 5.3). The PC has Python 3.10 (the Mac's Homebrew Python is newer), so keep code 3.10-compatible: nested same-type quotes inside f-strings are a syntax error there. It's a smoke test against a stubbed WoW API. WoW itself runs Lua 5.1, so avoid 5.2+ features like `goto`, integer division `//`, and bitwise operators. Then run `tools/install-addon.sh` to copy it into the game (Windows can't follow WSL symlinks), then `/reload`.
- **If an answer depends on in-game state the snapshot doesn't have, say so in the answer, then add a capture for it to the addon** (don't guess, and don't send me to look it up if the game can report it).
- If a section shows `_error`, a WoW API call probably differs in Forever. Fix it in the addon and look up the API on warcraft.wiki.gg.

## My character's history (AutoBiographer)

The AutoBiographer addon records what has happened to my character over time: every quest turned in, deaths, first kills, items, spells learned, zones discovered, and per-level stats. Read it with:

```
tools/bio.py                      # summary + per-level table (time per level, quests, kills, XP sources)
tools/bio.py done <title|id>      # have I already turned in this quest?
tools/bio.py quests [search]      # every quest turned in, with location
tools/bio.py timeline [N] [type]  # recent events; type: quest level death kill item equip spell zone skill rep
tools/bio.py deaths | kills [N] | gear | zones
```

Use it for questions like "have I done X", "what killed me", "how fast am I leveling", "where was I". It only knows about things since it was installed (tracking started 2026-11-15, level 6). It's written to disk at the same times as the snapshot (/reload, logout, exit).

## World lookups and specialized tools

`data/wow.sqlite` is built from **QuestieDB** (Forever-specific build: NPCs, coords, trainers/vendors, quests, chains, item sources) and **Auctionator** (min buyout/quantity + ~21-day history from my own AH scans; no live AH access), rebuilding automatically when either addon updates. **Check here before searching the web** for "where is X" questions.

```
tools/db.py near [zone x y]            # services nearest my snapshot location (or anywhere)
tools/db.py find trainer:hunter [zone] # also trainer:<prof>, vendor, repair, flight, innkeeper, stable, banker, auctioneer, or title text
tools/db.py npc <name|id>
tools/db.py mobs [zone [x y]]          # hostile mobs + levels, con colour, spawn mix (--radius R, --level N)
tools/db.py quest <name|id>            # givers + coords, prereqs (✓ if done), chain, XP, rewards, wowhead link
tools/db.py quests-in [zone] [min max] # available quests in zone (filtered by faction/race/class/level, minus done)
tools/db.py item <name|id>             # sources + AH price
tools/db.py ah <name|id>               # local Auctionator + Umbral Market PvE prices & TSM US sales check
tools/db.py listings [--all]           # audit your active AH listings (Syndicator + Auctionator) vs TSM US sales
tools/db.py sales [days] [--all]       # what I actually sold/expired/bought (TradeSkillMaster ledger, from 2026-12-23)
tools/db.py train [levels-ahead]       # class spells to learn now/soon with costs and prereqs
tools/db.py weapons                    # weapon skills for my class + weapon masters
tools/db.py recipes <profession>       # recipes near my skill: trainer/vendor/drop/quest, cost, where
tools/db.py trainer <name> | vendor <name>  # full recorded list from visited NPCs
tools/db.py sells <item|id> [--all]    # who sells it, nearest first (recorded shops + warcraftdb + Questie + WhatsTraining)
tools/db.py sql "SELECT ..."           # ad-hoc; see docstring in tools/db.py for tables
```

Other tools (full mechanics, options, and data-source details are in **`notes/tools-and-sources.md`**):
- **Item stats:** `tools/tooltip.py <item id> [...] [--json]` (Wowhead Forever tooltip API, cached 7 days). Compare AH prices against vendor sell price.
- **Gear upgrades:** `tools/upgrades.py [slot ...] [--ahead N] [--budget 50s] [--item ID] [--trainable] [--spec S] [--enchants]`. Counts enchants; `--enchants` lists only the best ones I have, can cast, or can learn. **Use it for any "what should I buy / is X better" question instead of comparing a hand-picked few.**
- **Profession skill-ups:** `tools/craftplan.py <prof> [target] [<prof> [target] ...] [--vendor] [--known] [--gross] [--de] [--no-make]`. **Use it instead of a web leveling guide.** Name both professions to plan them jointly; user prefers `--no-make` over crafting bolts. Ask me to open the profession window and `/snap` if there's no recipe capture yet.
- **Recipes / disenchant tables:** `tools/frdata.py recipe <id|name>` / `de <item id>` (ForeverRecipes addon data; see `notes/professions.md`).
- **Travel times:** `tools/boats.py [dock]` (boat/zeppelin cycles) and **`tools/walk.py PLACE [PLACE ...] [--from PLACE]`** (directional navmesh walk times from Shortest Path Forever — **use it instead of straight-line sums**; see `notes/travel.md`).
- **Icons & client files:** `tools/icons.py macro|search|get` and `tools/casc.py` (reads local CASC client files by fileDataID — use instead of downloading).
- **Talent sims:** `tools/feralsim.py` (Feral, level 60) and `tools/lowsim.py [--spec shadow|holy] LEVEL [--plan|now|--next BUILD|BUILD ...]` (Sylvie Feral 10-39, Calliope Shadow/Holy 48-60; compares builds, not real DPS).
- **Hunter pets:** `tools/beasts.py abilities <family>` / `find <family> [min max]`.
- **New/popular addons:** `tools/addons.py [days] [--min-age N] [-n N]` (CurseForge Forever addons by downloads per day since upload; `*` = installed).
- **Forever's UI source:** `tools/uisrc.py grep|find|cat` (Blizzard's Forever Lua/XML; `--branch classic_era` to compare).

### Key lookup guardrails (full caveats & web-source quirks in `notes/tools-and-sources.md`)
- **Before quoting where to buy something or what it costs, run `tools/db.py sells <item>`.** Vendor goods are almost always cheaper than the AH. Never say "probably sells it".
- **Before calling an item junk or "vendor it":** check the bag snapshot's `type`/`subtype` (Forever reclassified some Classic greys as Quest items) and verify `tools/db.py item` has no `"NEEDED FOR quest"` line.
- **Don't pipe a lookup query through `head`** when the answer could be any row.
- **Check `tools/db.py mobs`** before calling a zone right for my level (quest levels alone don't show what you'll fight; note Questie spawns include patrol-path points).
- **Macros:** check `notes/macros.md` ("How macros work") and `tools/uisrc.py` before stating how a macro behaves. Don't reason from general WoW knowledge.
- **Pet ability trainers:** never infer which beast teaches an ability from family + level. Use Petopia's Classic table (label as Classic Era and confirm in combat log).
- **Trainers on warcraftdb:** `teaches` lists all spells but not eligibility; send a new profession learner to a Journeyman (or lower) trainer, not Artisan.
- **Wowhead / warcraftdb pages:** regular Wowhead item pages and `forever.warcraftdb.com` render via JS (use `tools/tooltip.py` / `tools/wcdb.py` APIs instead).

## "What's next": use `notes/next.md`

`notes/next.md` is Jubal's running to-do list; Calliope's is `notes/next-calliope.md`; Sylvie's is `notes/next-sylvie.md`. **Start every "what's next" answer from it**, and cross it against the fresh snapshot to tick off what's done. Whenever you recommend something I haven't done yet (a quest to pick up, a purchase, training), add it there, so a later answer can't drop it. The quest log only shows quests I've accepted, never ones I was told to go pick up.

## Before giving me a plan that costs real playtime

If following a plan would take me more than ~15 minutes (grinding, taming, farming, a long trip), do this first:

1. **List the assumptions it depends on** ("this pet knows Claw", "this mob drops X", "this quest is available to me").
2. **Check each one** against the snapshot, `tools/db.py`, notes, or a source. Mark each one *verified (how)*, *Classic Era data*, or *inferred/unverified*.
3. **Put a fail-fast check early in the plan**: something I'll see in the first few minutes that shows it's working ("the combat log shows Claw", "chat says you learned it", "the first 5 kills drop it"), and what to do if I don't see it.
4. If an assumption can't be verified, say so in the first line of the answer, not buried at the end.

This exists because of 2026-11-17: I lost hours trying to learn Claw/Bite from a pet the snapshot already showed didn't know them.

## Paths

Which machine: `uname` says Darwin on the Mac. The tools pick the right game folder by platform (`WOW_DIR` overrides), and on the Mac they use `luajit` where the PC uses `lua5.3`. Setup steps for a new machine are in `README.md`. The paths below are the PC's; on the Mac the game is `/Applications/World of Warcraft/_forever_/`, with the same layout under it.

- Game: `/mnt/c/blizzard_games/World of Warcraft/_forever_/`
- AddOns: `.../_forever_/Interface/AddOns/`
- Account SavedVariables: `.../_forever_/WTF/Account/865991840#1/SavedVariables/`
- Per-character SavedVariables: `.../WTF/Account/865991840#1/<realm-id>/<Name-Realm>/SavedVariables/`
- Other addons with useful data (Lua tables, can be parsed with `tools/char.py`'s `Parser`): Syndicator (inventory across alts), AutoBiographer (per-character event/leveling history), Questie / QuestieTrace, Auctionator (AH prices), WhatsTraining, ForeverLevelingBiS, **RXPGuides** (RestedXP — Calliope uses the **RestedXP Forever Dungeon Guide (A)** track, skinned to match EllesmereUI via our companion addon `addon/RXPEllesmereSkin/`; `tools/install-addon.sh` deploys all addons in `addon/*`; see `notes/tools-and-sources.md` for how to read RXP's compressed guides and per-character step progress).

## Version control

This is a **jj (Jujutsu) repo**, colocated with git. Use `jj`, not `git`, for history and changes: `jj status`, `jj diff`, `jj log`, `jj describe -m "..."`, `jj new`. The working copy is always a change and is snapshotted automatically, so there's no staging step.

**Commit on your own judgment. Don't wait to be asked.** When a coherent piece of work is done and tested (a new tool, an addon fix, a notes update, an AGENTS.md change), run `jj commit -m "<summary>"` (it describes the current change and starts a new empty one). Keep commits focused: one logical change each, with a short imperative summary line and a body if it's useful. Commit before starting unrelated work, so unrelated changes don't end up in the same commit. Don't commit half-finished or broken work. **Push without asking whenever `main@origin` is behind**, normally right after each commit: `jj bookmark set main -r @-`, then `jj git push`. The remote is `origin` = `git@git.iridi.cc:jbassin/wow-forever.git` (private to this tailnet, over SSH; only push to `origin`, not `github`). I work from two machines (the Windows PC under WSL and a Mac), so at the start of a session run `jj git fetch` and, if `main` moved, `jj rebase -o main` before doing anything else. If a push is rejected because origin moved, do the same and push again. `data/` (SQLite DB and tooltip caches) is gitignored and regenerates itself, so don't commit it.

## Notes

`notes/` holds anything worth keeping between sessions: plans, goals, research results, decisions. Put durable findings there, not just in chat. **Check `notes/` before re-researching something** (e.g. `notes/pets.md` covers pet abilities and where to learn Web and Bite, `notes/tools-and-sources.md` covers tool internals and web-source quirks). When a piece of research takes several steps, turn it into a script in `tools/` and record what each source can and can't do in `notes/tools-and-sources.md`. Keep `AGENTS.md` under 24 KB (Antigravity's per-file rule limit).

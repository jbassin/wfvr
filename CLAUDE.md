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
| Systems | Reworked talents/abilities for all 9 classes, **dual spec at 40 (50g)**, Legacy points (account-wide, replaces achievements), Camping, reagent bags, weekly quests, early professions, new race **Skyborne**, 6 new race/class combos | Original 1.12 systems | Modern |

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

Since the game is new (Nov 2026), web info is thin and changes fast. Prefer recent sources and mention dates when they matter.

## My character's live data

The **ClaudeSnapshot** addon (source in `addon/ClaudeSnapshot/`) saves my character's state to SavedVariables. Read it with:

```
tools/char.py                 # summary: basics, location, stats, gear
tools/char.py quests          # also: gear stats bags bank talents skills rep spells pet buffs location
                              #       prof bars misc (flight paths, currencies, API probe)
tools/char.py tradeskills [leather]  # known recipes with skill-up colour + reagents (recorded when a profession window opens)
tools/char.py tree [search]   # FULL talent tree incl. untaken nodes, with Forever's descriptions
tools/char.py abilities [search]  # my spellbook with Forever's spell descriptions + IDs
tools/char.py rewards [quest] # reward choices for quests in my log (with CAN'T USE flags)
tools/char.py macros | addons
tools/char.py api [search]    # every C_* namespace/function in Forever's client (find Legacy/Camping APIs)
tools/char.py all
tools/char.py json [section]  # raw data
tools/char.py chars           # list snapshotted characters; --char Name-Realm to choose one
```

- **Two characters**: **Jubal** (Night Elf Hunter, the main) and **Calliope** (Human Priest, alt, started 2026-11-24). Every tool (`char.py`, `bio.py`, `db.py`, `upgrades.py`, `craftplan.py`) uses the last captured character; for the other one set `WOW_CHAR=Calliope` (or `--char Name` on char.py/bio.py). Check the name line of `char.py`'s summary before answering, and if it's unclear which character a question is about, ask.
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

## World lookups: NPCs, trainers, vendors, quests, items, AH prices (`tools/db.py`)

`data/wow.sqlite` is built from two local sources. **Check here before searching the web** for "where is X" questions:
- **QuestieDB** (a Forever-specific build, including Forever's new quests, NPCs and zones): NPC spawn coordinates, titles and functions (trainer/vendor/flight/inn/etc.), quest givers and turn-ins, prerequisites, chains, item drop/vendor/reward sources.
- **Auctionator** price database: the minimum buyout and quantity from *my own* AH scans, with daily history for the last ~21 days. It is only as fresh as my last scan, which the output shows. There is no live AH access.

The database rebuilds itself whenever either addon's files change.

```
tools/db.py near                       # services nearest my current snapshot location
tools/db.py near darkshore 37 44       # ...or anywhere
tools/db.py find trainer:hunter        # also trainer:leatherworking, vendor, repair, flight, innkeeper,
tools/db.py find vendor:fishing ashenvale  #   stable, banker, auctioneer, or free text on NPC titles
tools/db.py npc <name|id>
tools/db.py mobs [zone [x y]]          # hostile mobs + levels, con colour for my level, spawn mix (--radius R, --level N)
tools/db.py quest <name|id>            # givers + coords, prereqs (✓ if done), chain, XP at my level, rewards, wowhead link
tools/db.py quests-in [zone] [min max] # quests I can pick up there (with XP), filtered by faction/race/class/level, minus done ones
tools/db.py item <name|id>             # sources + AH price
tools/db.py ah <name|id>
tools/db.py sql "SELECT ..."           # ad-hoc; see the docstring in tools/db.py for tables
```

**Before quoting where to buy something or what it costs, run `tools/db.py sells <item>`.** Vendor goods (thread, salt, dyes, vials, arrows) are almost always cheaper from a vendor than on the AH. Never say "probably sells it".

Training, recipes and shops:

```
tools/db.py train [levels-ahead]       # class spells to learn now/soon with costs and prereqs; hides known spells
tools/db.py weapons                    # weapon skills for my class and which weapon master teaches each
tools/db.py recipes leatherworking     # recipes near my skill: trainer/vendor/drop/quest, cost, where
tools/db.py trainer <name>             # full training list recorded when I last opened that trainer
tools/db.py vendor <name>              # full inventory and prices recorded when I last opened that vendor
tools/db.py sells <item|id> [--all]    # who sells it, nearest first: recorded shops + warcraftdb + Questie + WhatsTraining
```

- Class spells, weapon masters and recipes come from **WhatsTraining**'s Forever data (`tools/wt_export.lua` loads its Lua files directly). It stores only spell IDs, so the addon looks the names up in game. Until it has, some show as "spell 12345".
- **Vendor and trainer records** come from the ClaudeSnapshot addon. It saves the full list every time I open a vendor or trainer window, so this data is exact for Forever but only covers NPCs I've visited. For NPCs I haven't visited, `sells` (and the VENDOR line in `item`/`ah`) merges in warcraftdb's vendor lists, which give listed prices (before reputation discount), plus Questie and WhatsTraining. It sorts by straight-line distance from my snapshot position (`tools/geo.py`, from Forever's UiMapAssignment map data), which ignores terrain, so check the route before calling one "closer". A vendor tagged "Questie only" is unconfirmed in Forever, and the tag says whether warcraftdb has no data on it or its shop record lacks the item.
- If WhatsTraining updates, run `python3 tools/gen_addon_ids.py` to regenerate the ID list (`Ids.lua`), then reinstall the addon.

Item stats: `tools/tooltip.py <item id> [...]` (or `--json`) fetches Forever tooltips from Wowhead's tooltip API, cached for 7 days in `data/tooltips/`. Use it for stats, DPS, required level and vendor sell price. Regular Wowhead item pages draw their tooltips with JavaScript, so WebFetch can't see the stats. From Python: `import tooltip; tooltip.get(id)`. For "is this a good deal", compare the AH price with the item's vendor sell price and with similar items. An item listed near its vendor price is almost risk-free to buy.

**Gear upgrades: `tools/upgrades.py [slot ...] [--ahead N] [--budget 50s] [--item ID] [--trainable]`.** It scores every usable AH item for each slot against what I wear: ForeverLevelingBiS's model weights for my spec and level bracket, filtered by the snapshot's proficiencies and level. **Use it for any "what should I buy / is X better" question instead of comparing a hand-picked few.** `--trainable` also scores weapon types my class can still learn (tagged with the weapon master); a newly trained skill starts at 1, so flag the miss-chance cost. Its data: ForeverLevelingBiS's Forever item scrape (`tools/flbis_export.lua`, cached in `data/flbis.json`), plus Wowhead Forever tooltips for AH items the scrape lacks (mostly whites). Auctionator keys random-suffix items by ID only, so their price is the cheapest roll of any suffix; the tool lists them separately, with a score range.

**Profession skill-ups: `tools/craftplan.py <profession> [target] [<profession> [target] ...] [--vendor] [--known] [--gross] [--de] [--no-make]`.** The cheapest leveling route from my current skill, counting what the products are worth. **Name both professions to plan them together** (`craftplan.py tailoring enchanting`): products feed later crafts as they are (silk bolts into hoods) or, with Enchanting, through the disenchanter (capes into the Strange Dust for cloak enchants; greater/lesser essences convert 1:3), and an Order section sequences the steps. It also **chooses recipes jointly**: later passes re-plan each profession counting what the others still need (at its buy price, until covered) and have left over (at its sale price), e.g. a Soul Dust enchant because tailoring's hoods disenchant into Soul Dust. It prints what choosing per profession would have cost. Recipes: the ones I actually know (snapshot capture, exact reagents) plus trainer recipes (and vendor patterns with `--vendor`, with limited stock flagged). Colour thresholds, reagents, output quantity, trainer and pattern costs and level/specialization requirements come from the **ForeverRecipes** addon (`tools/frdata.py`, see below). Reagent prices are vendor-before-AH, with Honored and Bartering discounts. Each craft is worth the best of the AH sale after the 5% cut, the vendor sell price, or (with `--de`, on by default for a character with Enchanting) the disenchant value. Working Overtime's talent bonus applies to skill-up chance. Products are valued at the lower of the last scan and the 7-day median, so one day's spike doesn't count. For ranking, a craft never counts as cheaper than `--floor` (default 10%) of its materials, so fewer crafts beat squeezing out more profit; without the floor it once chose 114 green crafts over 22 orange. Trainers in my current zone beat cheaper ones elsewhere. Each line shows how to cash in the product and the margin; a thin margin means a small price drop turns it into a loss. Crafted intermediates (bolts, cured hides) are expanded into their own reagents on the shopping list, including from grey recipes; `--no-make` buys them instead (the user prefers that over crafting bolts). `--gross` ignores resale. It ends with a shopping list, minus what's in my bags and bank. **Use it instead of a web leveling guide.** The yellow/green skill-up chance is the Classic formula, so say so when it matters. Without a recipe capture it falls back to trainer data, so ask me to open the profession window and `/snap` first.

**ForeverRecipes data: `tools/frdata.py recipe <id|name>` / `de <item id>`.** `tools/fr_export.lua` loads the addon's generated `Data/*.lua` (cached in `data/foreverrecipes.json`, rebuilt when the addon updates). It has every recipe's thresholds, reagents, product quantity, recipe item, trainers with costs, recipe vendors with prices (copper or a currency such as Merchant's Favor), limited-stock flags, reagent vendors with stack and reputation faction, item binding, and disenchant tables. Its thresholds matched warcraftdb's yellow/green/grey on all 166 recipes compared, and its orange (learn requirement) is better: warcraftdb often shows 1 (2026-11-24). The disenchant yields are Classic reconstructions that the addon itself calls provisional. Its profession-talent values (Overtime 4%/rank, Bartering 5%/rank, Master Chef 10%/rank) don't match the talent text in the snapshot, so they're unverified. `notes/professions.md` covers what the in-game addon can and can't do.

Boats/zeppelins: `tools/boats.py [dock]` gives each route's cycle time, computed from Forever's client taxi-path data (wago.tools DB2 CSVs, which work and are cached in `data/wago/`). Dock waits are exact; sailing times assume Classic's ship speed. See `notes/travel.md`.

**Walking times: `tools/walk.py PLACE [PLACE ...] [--from PLACE]`** (PLACE = `me`, `"zone x y"`, or an NPC name/id; one quoted argument each). It runs the installed **Shortest Path Forever** addon's route search (navmesh baked from Forever's own terrain) under LuaJIT via `tools/walk.lua`, and prints yards and minutes both ways (costs are directional: one-way ledge drops make Ironforge -> Menethil 2.1k yd but Menethil -> Ironforge 7.2k), plus the zones crossed, flagging any whose lowest level is 5+ above mine. **Use it instead of straight-line sums.** It takes the exact shortest line and ignores mobs, so real runs take ~15% longer (one measurement). Cheetah run speed measured ~9.3 yd/s. `me` needs a `/snap`: logout captures have no map position. The addon's own `Data/Walks.lua` table is stale; don't read it directly. See `notes/travel.md`.

Icons (Stream Deck etc.): `tools/icons.py macro` exports every icon the macro icon picker offers as PNG into `C:\Users\jbassin\Pictures\WoW Forever Icons\macro\` (the list comes from the addon's once-per-build `_macroIcons` capture of `GetMacroIcons` & co., which are C functions, so only the game knows it). `icons.py search <text>` / `get <name|fdid|spell:X|item:X>`; `--size 144 --crop` makes key-ready images. Pixels come from **`tools/casc.py`**, which reads any client file by fileDataID straight out of the local install (Blizzard's CASC storage, stdlib only, same build as the client). Use it for other client files too (DB2s, art) instead of downloading.

Hunter pets: `tools/beasts.py abilities <family>` lists a family's pet abilities and the level each rank needs. `tools/beasts.py find <family> [min max]` finds beasts of that family near my faction.

### What each web source can and can't do (learned the hard way)
- **Wowhead normal pages** (`wowhead.com/forever/...`): WebFetch sees no tooltip or tab data because it's drawn with JavaScript, and `curl` gets a CloudFront 403. Use them only for guides and article text.
- **Wowhead tooltip API** (`nether.wowhead.com/forever/tooltip/{item|npc|spell}/<id>`): works. Items give stats, DPS, required level and sell price. NPCs give level, type and **creature family**. Spells give rank, required level and description. Wrapped by `tools/tooltip.py`.
- **forever.warcraftdb.com**: a single-page app, so WebFetch sees nothing. Its JSON API at `/api/data/node/<type>/<id>` and `/api/data/node/<type>/<id>/tab/<tab>?page=1` works. The user has OK'd scripting against it. It's useful for pet families (`pet-family/<id>` → `abilities` tab), spells (`ranks` tab), NPC loot (`loot` tab), and **who sells an item** (`item/<id>` → `sold-by` tab: vendors with zone, listed price, stock and faction badges; `npc/<id>` has spawn pins in `extra.npc_map.pins`). Wrapped by `tools/wcdb.py` and built into `tools/db.py sells`/`item`/`ah` and craftplan's reagent prices. Its NPC `teaches` tab is the trainer's full spell list but **doesn't show who the trainer will train**: Kitta Firewind <Artisan Enchanter> lists Apprentice Enchanting, yet wouldn't open a trainer window for a character without Enchanting (2026-11-24). Send a new learner to a Journeyman (or lower) trainer. It's fuller than Questie but **not complete**: it only knows shops someone has recorded, and some NPCs (Bhaldaran Ravenshade, Landria) have no level, spawn or shop data at all. Its faction badges are unreliable for neutral towns (Booty Bay and Gadgetzan vendors show Horde only), so Questie's faction wins.
- **Which beast teaches which pet ability**: Wowhead, warcraftdb and Questie don't list it. **Petopia's Classic list does** (WebFetch `https://www.wow-petopia.com/classic/abilities.php` and ask for the full table for that rank). It's Classic Era data, so label it and have the user confirm in the combat log. **Never infer this from family plus level.** Families don't predict it: in Classic, cats almost never teach Claw, bears and crabs do.
- **warcraft.wiki.gg**: WebFetch works for reading articles; `?action=raw` via curl is blocked.
- **Forever's own UI source** (Blizzard's Lua/XML): `tools/uisrc.py grep|find|cat`, from github.com/Gethe/wow-ui-source branch `forever`. Commits are tagged with the client build, and it matched the client (1.60.1 (71037)) on 2026-11-21. It answers what a slash command, macro command or Blizzard UI function actually does. Anything implemented in C (macro conditional parsing, `/cast !`, TargetUnit) isn't in it; use warcraft.wiki.gg's `MACRO_<command>` / `Macro_conditionals` pages. `--branch classic_era` compares with Classic. The `gh` CLI has bad credentials here, but unauthenticated api.github.com and raw.githubusercontent.com work.
- **Macros**: before saying how a macro behaves, check `notes/macros.md` ("How macros work") and the sources above. Don't reason it out from general WoW knowledge.
- **mobalytics.gg**: WebFetch gets a 403.
- **wago.tools**: besides DB2 CSVs (`/db2/<Table>/csv?build=`), `/api/casc/<fileDataID>` serves raw client files (BLP icons etc.; it normalizes one BLP header flag, pixels identical) and `/api/files?search=` searches the listfile. For more than a handful of files use local `tools/casc.py` instead.

Caveats:
- **Before calling an item junk or "vendor it"**: check the bag snapshot's `type`/`subtype` (the live game's classification; Forever reclassified some Classic grey items as Quest items), and check that `tools/db.py item` shows no "NEEDED FOR quest" line. Questie's item class can be stale (it calls Small Furry Paw "Miscellaneous", but the game says "Quest" because of a Darkmoon Faire turn-in). If you're unsure, check warcraftdb's `objective-of` tab (`/api/data/node/item/<id>/tab/objective-of?page=1`).
- **Don't pipe a lookup query through `head`** when the answer could be any row. A truncated SQL result once hid the one quest that mattered.
- Coordinates are zone-map percentages (same as the in-game map and Questie).
- **Mob levels: `tools/db.py mobs`** (Questie's NPC levels; spot-checks matched Wowhead Forever's NPC tooltips). Check it before calling a zone right for my level; quest levels alone don't tell you what you'll fight. Questie's Forever spawn lists include **patrol-path points**: Nightveiled Rotheap, one roaming elite, has 1,145 "spawns" covering all of Wetlands. So a big spawn count isn't proof of many mobs. Questie also has **no faction data for Forever-new NPCs** (id 260000+); `mobs` drops quest givers and service NPCs, but a friendly ambient NPC can still slip in.
- Quest rewards from Questie: **XP yes** (QuestieDB's `QuestXP` tables give base XP + quest level for ~80% of quests; Forever values observed by QuestieTrace override the Classic ones, which `db.py` marks). The level scaling is Questie's Classic formula and matched the live quest log exactly. **Money: no** (Questie only reads it live). **Items: only "which quests reward this item"**, with no choose-one vs. always-given split. For exact XP, money and reward choices, use the snapshot's quest log capture (`char.py rewards`, also shown by `db.py quest`). It only covers quests in my log.
- Questie only tracks items it cares about: quest items, vendor items for quests, notable drops. Use Wowhead Forever for general loot tables and full vendor inventories.
- Faction filtering defaults to my character's faction. Override with `--faction A|H`.
- "Done" status combines AutoBiographer turn-ins with the snapshot's `completedQuests` (the server's full list, available once `/snap` has run with the updated addon).

## "What's next": use `notes/next.md`

`notes/next.md` is Jubal's running to-do list; Calliope's is `notes/next-calliope.md`. **Start every "what's next" answer from it**, and cross it against the fresh snapshot to tick off what's done. Whenever you recommend something I haven't done yet (a quest to pick up, a purchase, training), add it there, so a later answer can't drop it. The quest log only shows quests I've accepted, never ones I was told to go pick up.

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
- Other addons with useful data (Lua tables, can be parsed with `tools/char.py`'s `Parser`): Syndicator (inventory across alts), AutoBiographer (per-character event/leveling history), Questie / QuestieTrace, Auctionator (AH prices), WhatsTraining, ForeverLevelingBiS.

## Version control

This is a **jj (Jujutsu) repo**, colocated with git. Use `jj`, not `git`, for history and changes: `jj status`, `jj diff`, `jj log`, `jj describe -m "..."`, `jj new`. The working copy is always a change and is snapshotted automatically, so there's no staging step.

**Commit on your own judgment. Don't wait to be asked.** When a coherent piece of work is done and tested (a new tool, an addon fix, a notes update, a CLAUDE.md change), run `jj commit -m "<summary>"` (it describes the current change and starts a new empty one). Keep commits focused: one logical change each, with a short imperative summary line and a body if it's useful. Commit before starting unrelated work, so unrelated changes don't end up in the same commit. Don't commit half-finished or broken work. **Push without asking whenever `main@origin` is behind**, normally right after each commit: `jj bookmark set main -r @-`, then `jj git push`. The remote is `origin` = github.com/jbassin/wfvr (**public**, so never commit secrets), over HTTPS with `gh`'s login (SSH keys aren't on that account). I work from two machines (the Windows PC under WSL and a Mac), so at the start of a session run `jj git fetch` and, if `main` moved, `jj rebase -o main` before doing anything else. If a push is rejected because origin moved, do the same and push again. `data/` (SQLite DB and tooltip caches) is gitignored and regenerates itself, so don't commit it.

## Notes

`notes/` holds anything worth keeping between sessions: plans, goals, research results, decisions. Put durable findings there, not just in chat. **Check `notes/` before re-researching something** (e.g. `notes/pets.md` covers pet abilities and where to learn Web and Bite). When a piece of research takes several steps, turn it into a script in `tools/` and record what each source can and can't do in the section above.

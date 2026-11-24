# Hunter pets (Jubal)

## How pet abilities work in Forever (as researched 2026-11-17)
- Active abilities (Bite, Web, Dash, ...): the hunter learns them by taming a beast that knows the ability and fighting with it until chat confirms it's learned. Then they're taught to any pet via **Beast Training** with training points. Source: Warcraft Tavern's Forever pet guides.
- Learning an ability from a tamed beast is a **random chance each time the beast uses it**, not a timer. Classic Era players report anything from a few casts to ~20 minutes of fighting; no Forever-specific rate published (searched 2026-11-17). Teaching it to a pet afterward via Beast Training is instant.
- **Each rank is learned separately** from a beast that knows *that* rank. Learning Claw 1 does not lead to Claw 2. Sources: explicit in Classic (EU Blizzard forum "Classic Hunter Pet Ranks"); for Forever, the author of Warcraft Tavern's Forever guide says to "tame a new pet who has Bite rank 2" (checked 2026-11-17). Skipping straight to rank 2 works in Classic but isn't confirmed for Forever.
- Passive abilities (Growl, Great Stamina, Natural Armor, resistances): bought from Pet Trainers.
- **Before planning to learn an ability from a pet, check `tools/char.py pet` shows the pet knows it.** (On 2026-11-17 a plan to learn Claw/Bite from Switchboard skipped this check and wasted hours.)
- Each individual beast knows its own set of abilities; two beasts of the same family can differ. Watch a wild beast fight (combat log) before taming it to learn something.
- A family's own abilities are **not** automatic at a pet level. Missy (level 14 Spider) had neither Bite nor Web.
- Newly tamed pets start at Rebellious loyalty with few or even negative training points. Feeding them and killing mobs raises loyalty and training points.
- Forever's addon API has no `GetPetLoyalty` or `GetPetTrainingPoints` (both came back nil), so the snapshot can't show them.

- Abilities are family-restricted: forever.warcraftdb.com lists **Web only under Spider** (checked all 18 families on 2026-11-17). A non-spider pet can't use Web even if the hunter has learned it.

- Taming needs no current pet: dismissing isn't enough, so stable or abandon the current one first. Up to 2 stable slots, buyable from a Stable Master (Warcraft Tavern / Icy Veins / Mobalytics Forever guides, Nov 2026). Nearest stable: Jaelysia, Auberdine (37.4, 44.3).

## Summon Hawk: the hawks follow the main pet's stance (2026-11-24)
- Each hawk is a guardian, a separate summon from the pet: client DB2 SummonProperties 6837/6838 have Control 1 (guardian) and slots 2 and 3, which is why two can be out at once. The creature is NPC 264850. It lasts 18 sec, and its melee hits are the "continuing its assault" part. A 2026-11-10 hotfix raised its melee damage by about 80% (warcraft.wiki.gg Summon_Hawk).
- **With the main pet on Passive, the hawk dive-bombs once and flies back to you.** On Defensive or Assist it stays on the target it was cast on. These are player reports from Oct 16-17, 2026 Blizzard forum threads (t/2384890 and t/2385516), several people saying the same thing. There's no blue post or fix.
- Pet commands (Attack, Follow, stances) go to the hawks too. No way was found to command only the hawk, so `/petattack` after a hawk cast also pulls the main pet over.
- Assist pulls the pet *and* the hawks onto whatever you shoot. Defensive leaves the pet on what you sent it at.
- The recall macro in `notes/macros.md` (`/petfollow` + `/petpassive`) leaves the pet on Passive, which breaks the hawks until you set Defensive again.
- ClaudeSnapshot marks the active stance in `tools/char.py pet` ("(ACTIVE)").

## Switchboard (Cat) skill plan (2026-11-17, hunter and pet both level 15)
- 2026-11-17: **Hunter learned Claw 2** from a level 12 Thistle Bear (confirmed by the user).
- **Faster Attack I–VII / Slower Attack II–III** is a fixed innate attack-speed passive on each beast. It can't be trained. Switchboard's V is good, so keep it. Source: Timesaver Forever guide, a boosting sales page, so not neutral.
- Actives: **the beast you learn from doesn't have to be a cat**. In Classic, cats almost never teach Claw or Bite (Petopia: Ghost Saber Claw 3 is the only cat source below 40; Moonstalker Runts teach only Cower). Claw comes from bears, crabs and owls; Bite from wolves, spiders and crocolisks. Classic Era data. Forever moved some levels (Moonstalker Runt was 10-11 in Classic, now 16-17), so confirm in the combat log.
  - Claw 2 (Darkshore): Thistle Bear 11-12 (all over, ~44, 30), Tide Crawler 13-14 (coast ~41, 25).
  - Claw 3: Den Mother 18-19, single spawn (51.5, 38.3); Ghost Saber 19-20 (~59, 20).
  - Bite 2: Webwood Silkspinner 8-9 / Giant Webwood Spider 10-11 (Teldrassil). Bite 3: Ghostpaw Runner wolf 19-20 (Ashenvale ~25, 52).
  - Beast Lore (level 24, 72s) shows a beast's abilities in Classic. It's on Forever's trainer list; unverified whether it shows abilities.
  - Source: wow-petopia.com/classic/abilities.php
- Passives the hunter already knows (no gold needed, just training points): Great Stamina 2 and Natural Armor 2 (rank 3 at 18). Growl 3 at 20 (pet trainer). Resistances not needed for leveling.
- Training point budget is unknown: the Forever API has no GetPetTrainingPoints. Check the Beast Training window.

## Spider family (from `tools/beasts.py abilities spider`)
- Bite: ranks at level 1 / 8 / 16 / 24 / 32 / 40 / 48 / 56
- Web (new in Forever; roots and deals Nature damage over 4 sec; 20 Focus, 40 sec cooldown): ranks at level 12 / 24 / 36 / 48 / 60
- Dash: level 30 / 40 / 50

## Status
- 2026-11-17: Missy stabled at Jaelysia (Auberdine). Active pet is now **Switchboard**, level 14 Cat (likely a Moonstalker), with Growl 2 and Faster Attack V. It knows no Bite or Claw, so it **can't teach them**. Plan: stable it, tame a temporary cat seen casting Claw/Bite (e.g. a Moonstalker in Darkshore), fight until learned, abandon that one, then teach Claw/Bite to Switchboard via Beast Training. Web dropped because it's spider-only and the user doesn't like spiders.
- Missy (Spider, level 14): knows only Growl 2, Great Stamina 2 and Natural Armor 2. Needs Bite and Web.
- **Don't rely on WhatsTraining's `WT_LearnedPetAbilities` to tell whether the hunter learned an ability.** On 2026-11-17 it was missing Claw 2 even though the hunter had learned it, probably because it only updates when the Beast Training window opens. To check, use `tools/char.py pet`. It shows the Beast Training list the addon recorded the last time the window was opened. If that's stale, look in the Beast Training window or for the "learned" chat message.
- Hunter has learned (from WhatsTraining's `WT_LearnedPetAbilities`, may be stale): Growl 1–2, Great Stamina 1–2, Natural Armor 1–2.

## Where to learn Web 1 / Bite 2 (Alliance side, level 12+)
- **Lady Sathrah** (npc 7319), level 12 rare, northern Teldrassil around (39–42, 25). Also drops Silvery Spinnerets for *Tears of the Moon*. Best bet.
- Moss Stalker (12–13) and Mist Creeper (13–14), northern Silverpine Forest around (35, 8–15).
- Deepmoss Hatchling (14), Stonetalon Mountains (53.3, 73.8). These only appear in small numbers.
- Level 10–11 spiders (Giant Webwood Spider, Befouled Webwood, Forest Lurker) can teach Bite 2 but are probably too low for Web 1.
- That a given spider *casts* Web is inferred from its level. No source lists NPC abilities, so confirm in game.

## Notable tameables, Darkshore / Ashenvale (2026-11-19, `tools/beasts.py find any 12 25 --zone Ashenvale --zone Darkshore`)
- **Mist Howler** (npc 10644), rare Wolf, level 22: Ashenvale (20.9, 36.9) and (26.8, 18.4), near Maestra's Post. Mobalytics' Forever pet guide lists it. Classic reports: long respawn (anecdotally 12-24 h), and its Terrifying Howl fear can interrupt the tame, so keep re-trying.
- **Ghost Saber** (npc 3619), Cat, level 19-20, north Darkshore. In Classic it spawns at random when you click a Cat Figurine (~10 clicks on average). Forever's Questie data still has Cat Figurines (objects 13359, 13873) at (56.9-61.2, 15-23), the same ruins as Mathystra Relics. No Forever source confirms the mechanic. Fail-fast: if ~15 figurine clicks spawn nothing, treat it as changed.
- **Den Mother** (npc 6788), Bear, level 18-19, single spawn at Darkshore (51.5, 38.3). Classic Petopia: teaches Claw 3.
- **Shadowclaw** (npc 2175), rare Cat, level 13, Darkshore (40.3, 40.5), just east of Auberdine.
- **Jai'vhanel** (npc 270196), Bird of Prey, level 12, new in Forever: 24 path points around Darkshore (43.5, 57-59), so probably a roamer. Nothing online (searched 2026-11-19); tameability unverified.
- Common: Ghostpaw Runner (Wolf 19-20) all around west Ashenvale (18-30, 47-55); Ghostpaw Howler (Wolf 23-24, ~54, 71).

## Notable tameables, Wetlands / Loch Modan / Dun Morogh (2026-11-19, `tools/beasts.py find any 10 26 --zone Wetlands --zone "Loch Modan" --zone "Dun Morogh"`)
- **Ghostfang** (npc 276111), rare Cat, level 10, new in Forever. East Dun Morogh, just inside the pass from Loch Modan. Questie spawns from (74.2, 63.1) up to ~(82, 43). A fan guide (on a boosting site) lists 74.5, 63.2 / 79.5, 43.0 / **80.8, 46.3** (where people tamed it after launch) / 81.7, 55.5, with a ~30 min respawn (German version only). Coat is white or icy blue; sources disagree. Several boosting services sell taming it, so it's in demand. Not the same as Ghostfang Alpha (a wolf in Hyjal).
- Loch Modan rares: **Kackle** (npc 210107, Crocolisk 15-16, around 49-50, 55-56, roams), **Lord Condar** (npc 14268, Carrion Bird 15-16, east side ~74-78, 67-75), Large Loch Crocolisk (Croc 22, ~59, 31-40), Ol' Sooty (elite Bear 20, 37.9, 63.4). Shanda the Spinner is a spider (19, 78.1, 52.4).
- Wetlands, later: **Carrodin** (npc 211965, rare Bird of Prey/owl 25) in Thelgen Rock cave ~(45.8, 60.8), entrance above Dun Algaz. It was an elite rune boss in Season of Discovery; Forever's tooltip says Rare, not Elite. Tameability unverified. Mottled Raptor (22-23) right outside Menethil (~23, 60) is the nearest raptor.
- Stable Master in Menethil: Bethaine Flinthammer (10.5, 59.7).

## Zephras Isle tameables: Ursera and Prideclaw (2026-11-19)

- **Ursera = Bear family** (Wowhead NPC tooltips): Scrawny 3-4, Ursera Scavenger 4, Highlands 7-8, Shadowgale 10-11. Rare **Mystmane** lvl 13 bear (conquestcapped guide, 9 Nov: same look, 1.6 attack speed; its spawn theory is unproven).
- **Prideclaw = Cat family**, lvl 5-6 (tooltip). "Cerulean Prideclaw" (271786) and "Prideclaw Raptor" (252813) have no level, family or spawn data anywhere yet.
- **Access without a Skyborne pack**: warcraft.wiki.gg/wiki/Zephras_Isle (edited 15 Nov) says "All players, whether or not they've purchased the Skyborne Heroic Pack or other packs, can travel to Zephras". The pack only gates finishing the zone campaign. Not tested in game yet.
- **Alliance route**: skyship from the north end of Dalaran (Alterac Mountains) to Valanaar's eastern skydock. Not in `tools/boats.py` (no timing data).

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

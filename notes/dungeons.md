# Dungeons at 27-30 (Forever)

Researched 2026-11-24 at level 27. Sources: Questie (quests, givers, mob levels), ForeverLevelingBiS scrape (drops, scored with `tools/upgrades.py` weights for BM 25-29), Wowhead Forever tooltips (item stats, drop %), web guides for the two new dungeons. Deadmines is done: see notes/deadmines.md.
Quest XP below is Questie's **Classic** value unless marked (F) = observed in Forever by QuestieTrace.
Scratch scorer for "which dungeon drops beat my gear": loop over FLBiS items whose `sources` have a dungeon `zoneId` and type drop/boe, score with `upgrades.score_range` vs `current_item` (rerun it when gear changes).

## The Stockade (Stormwind, mobs 23-29 elite)
Quests (all Alliance, ~12,350 xp at 27):
- What Comes Around... [386] 2,000: Guard Berton, Lakeshire (21.2, 46.6). Kill Targorr
- Crime and Punishment [377] 2,100: Councilman Millstipe, Darkshire (71.9, 47.8). Dextren Ward
- Quell the Uprising [387] 2,650: Warden Thelwater, SW (51.5, 69.4). Kill 10 Prisoners, 8 Convicts, 8 Insurgents
- The Color of Blood [388] 2,650: Nikova Raskol, SW (76.4, 63.7). 10 Red Wool Bandanas
- The Stockade Riots [391] 2,950: Warden Thelwater (unlocked: Bazil Thredd [389] done). Bazil Thredd (29)
- The Fury Runs Deep [378] 2,750: needs The Dark Iron War [303] (lvl 30, Dun Modr, Wetlands 49.7, 18.2), not done. Reward **Belt of Vindication [3562]** +7 Agi (+6.9 vs Dark Leather Belt)
Drops for a hunter: nothing reliable (Executioner Mantle 1.1%, Defias Renegade Ring 1% trash).

## Blackfathom Deeps (Ashenvale coast, mobs 22-28 elite)
**Two bows, both better than the Ranger Bow (12.59 dps) planned from the AH:**
- Fallenroot Longbow [273843] (new in Forever): 13.86 dps @2.2, +2 Agi +4 Sta, req 23. Lorgus Jett. Wowhead 32.3% (FLBiS says 8.8%)
- Naga Heartpiercer [3078]: 13.33 dps @2.4, proc vs naga, req 22. Lady Sarevess, Wowhead 30.1%
Quests (~13,000 xp, rewards are no upgrades):
- In Search of Thaelrid [1198] 2,400: Dawnwatcher Shaedlass, Darnassus (55.4, 25.0) -> Blackfathom Villainy [1200] 1,650 (kill Kelris, to Dawnwatcher Selgorm 56.2, 24.4)
- Twilight Falls [1199] 2,550: Argent Guard Manados, Darnassus (55.2, 24.0). 10 Twilight Pendants
- Knowledge in the Deeps [971] 2,750: Gerrig Bonegrip, Ironforge (50.8, 5.6). Lorgalis Manuscript. Sustaining Ring (+4 Sta)
- The Corruption Abroad [3765] 1,450 (F): Argos Nightwhisper, SW (36.2, 67.6) -> Gershala, Auberdine -> Researching the Corruption [1275] 2,400 (F), 8 Corrupted Brain Stems
- Skip The Heart of the Void [78916] (SoD raid quest in Questie)

## Excavation Site: Wetlands (new)
- Level range disputed: 24-29 (Wowhead, expcarry), 24-32 (Mobalytics), 26-33 (Icy Veins, Warcraft Tavern); expcarry says Blizzard lists 26-31. Questie has no mob data inside
- Entrance: path up the mountain near Thelgen Rock (~53.9, 65.4) to the upper dig site; the meeting stone is below the portal. Menethil is the nearest Alliance flight path
- Quests (XP mostly unknown): Songblade Search [95772] (Dorin Songblade, Lakeshire 25.8, 46.4) -> Fallen in the Fen [95795] (plate belt, can't use); Lost in the Thicket Things [95647] (Caitlin Grassman, Menethil 11.9, 58.8) ... Heartwoven [95809] (Satchel of Potions); Highland Hides [98815] 1,150 (F) (James Halloran, Menethil 8.6, 55.7); Lost Relic Carry [95810] 1,250 (F) -> Prehistoric Prism [98824] -> **Explorer's League Dustcover [271716]** cloak +5 Agi (+7.8); Horrors in the Highland [95646] needs Blisters on The Land [275] (not done); Seeking Caitlin [95737] 1,250 (F) is a breadcrumb from Llana, Astranaar
- Drops: nothing physical for a hunter (Relic Guardian's ring is Mp5/spell power)

## City of Dalaran (new, 28-33)
- Entrance: sewer gate on the Lordamere Lake shore by the Image of Archmage Modera (Questie puts her in Silverpine 68.6, 45.1). **Guides say the gate needs a key from Heart of Disruption [92458]**, which needs An Alarming Request [92432] (**requires level 30**, Emissary Jacques, Southshore 48.3, 60.0). Unverified whether a groupmate's key lets you in
- Drops (req 28): **Unstable Crystalline Shoulderpads [273047]** +9 Agi +6 Sta, 32.8% (+30 vs Hillman's); Cartilage Shapers [273054] gloves +9 Agi (+12.8); Slitherwrap Girdle [273041] +9 Agi +6 Sta (+12.6); Archmagister's Faceted Pendant [273049] neck +12 AP (req 30)
- Quests from SW (req 24): A Green Sample [92456] (Shylamiir 31.5, 62.6), Power Overwhelming [92489] (High Sorcerer Andromath 48.7, 87.6; Runebound Gloves +12 AP, +3.1)

## Not worth it at 27
- Shadowfang Keep: mobs 18-26, no Alliance quests in Questie, drops weak for us
- Wailing Caverns: mobs 17-25, in the Barrens (Sylvie's case is below)

## Next up (29-31)
- Razorfen Kraul: **Nightstalker Bow [6696]** 17.06 dps @1.7, req 29, Blind Hunter 27.4% (Wowhead). Biggest ranged upgrade in range. Mantle of Thieves [2264] +10 Agi (Halmgar 12.5%)
- Scarlet Monastery (30+): Ironspine's Eye ring +9 Agi (41%), Ghostshard Talisman neck +14 AP

## Group rules (notes/leveling.md)
Group Finder doesn't teleport. No kill XP for anyone if a group member is 12+ levels above the mob, so a high-level carry kills your XP.

## Wailing Caverns for Sylvie (level 23 bear, 2026-12-24)
- Alliance quest XP, Method's Forever guide (17 Nov 2026): The Glowing Shard [6981] 7,150, Deviate Hides [1486] 4,000 (~3,250 at 23, level 17 quest), Deviate Eradication [1487] 3,100, Trouble at the Docks [959] 2,650, Smart Drinks [1491] 2,650 (needs Raptor Horns [865] first). Then In Nightmares [3370] 2,000 (QuestieTrace), handed in at Darnassus. ~18,150 at 23 without Smart Drinks. Method says Deviate Hides often takes two runs.
- Questie's Classic values are too low for some dungeon quests: Deadmines [166] paid 6,200 (Classic 2,600), [2040] 3,700 (Classic 1,550); [167] and [168] matched.
- Time: ~20 min walking (Ashenvale border -> Ratchet 6.8, -> caverns 4.5, and back to Ratchet and up again 9) plus the run (Method 30-40 min; her Deadmines took ~46). Her questing pace at 22-23 is ~15k xp/h, so it's about even, before any waiting.
- Bear gear: Deep Fathom Ring [6463] +3 Sta (Mutanus, 28.5%) over the statless Ancient Heirloom. Leggings/Footpads of the Fang gain little once the current enchant and armor kit are lost. Quest rewards: nothing.

## Weekly dungeon quests ("In Demand", researched 2026-12-29)
Pix Xizzix, Booty Bay (28.4, 75.8). Level 60 only, one of four active per week, removed from the log at weekly reset. Three items from three bosses for an Undermine Satchel (10-100g treasure). LFG groups marked "weekly" are after that one boss.
- **Titan Relics** [96088]: Shade of Eranikus (Sunken Temple), Varrox Bleakhoof (Blackmaw Hold), Nanaya (Shaper's Terrace).
- **Plague Records** [96087]: Gandling (Scholomance), Rivendare and Dathrohan (Stratholme).
- **Blackrock Legal Records** [96075]: Drakkisath (UBRS), Wyrmthalak (LBRS), Thaurissan (BRD).
- **Ancient Elven Curiosities** [96076]: Alzzin, Tortheldrin, King Gordok (Dire Maul).
- Week of the 2026-12-29 US reset: Titan Relics, inferred from Sunken Temple "weekly" LFG listings. Before it: Plague Records (kami-labs.fr, EU until 12-30).
- No source found says which Sunken Temple bosses weekly groups skip.

## Tarnished Undermine Reals (researched 2026-12-30)
Currency 3469, hold at most 165 (snapshot). Spent at Pix Xizzix, Booty Bay (28.5, 75.8). Unlock/intro quest: *Show Me the Money!* [83934], level 55+, 8,300 XP, asks for 1 Real.
- **Source:** non-rare dungeon bosses, mostly level 55+, each once per day. Method (16 Dec 2026, marked work in progress), Reals per clear: Scholomance 13, Shaper's Terrace 10, LBRS 10, Stratholme Living 8, Undead 7, Blackmaw Hold 7, UBRS 6, Sunken Temple 6, Dire Maul East 5, West 5, North 3; BRD total unconfirmed (Emperor 2, most others 1, some 0). Per hour: Scholomance, Shaper's Terrace, Stratholme Living ~11; LBRS/UBRS 9. Also the weekly "In Demand" quest's Undermine Satchel.
- **Shop (recorded 2026-12-25), gear needs level 60:** belts 100, cloaks 75, rings 75, trinkets 125 (only one Undermine trinket worn at a time), relics 50, Damaged Undermine Supply Crate 5 (materials; timesaver.gg estimates ~4.5g average, not checked).
- **Priest, Shadow:** Weakness Analyzer [272438] (+18 spell power, crit use), Magician's Cord [272393] (+13.0 over Devout Belt, but -5 if it breaks the Devout 3-piece +18), Arcanoweave Cloak [272411] (+5.0 over Priestess Cloak), rings +2-3. **Holy:** Penitent's Cinch [272394] (90.3 against Devout Belt's 43.2).

## Level 58-60 dungeon entrances (Method, Nov 2026; fetched 2026-12-31)
- **Blackmaw Hold** (55-60): northern Azshara, just west of Timbermaw Hold. Fly to Talrendis Point, travel northeast.
- **Shaper's Terrace** (58-60): Un'Goro, path north of the Northern Crystal Pylon, near Marshal's Refuge. Four bosses are summoned with Power Crystals (15 per summon); bring at least 10 of each colour.
- **UBRS:** one party member needs the Seal of Ascension. Onyxia is the only launch raid with an attunement (guides); Barrow Deeps and Hyjal Summit have none. Raids opened 2026-12-09.
- mobalytics.gg and conquestcapped.com refuse automated fetches (403).

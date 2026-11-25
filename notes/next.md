# Open to-dos (keep current: add when recommended, remove when the snapshot shows it done)

Updated 2026-11-23 09:45. Jubal is level 24 (30,945/31,700), in Stormwind with 4g 66s. Hearth: Darkshire (ready). Flight paths: Rut'theran, Auberdine, Astranaar, Stonetalon Peak. Missy is level 21 with Claw 2 and Bite 3. All class spells through 22 are trained (Hunter's Mark learned 11-21). **Skip Scorpid Sting** (70s): in Forever it only lowers the target's hit chance by 2% and takes the one sting slot Serpent Sting uses.

- [ ] **Train Aimed Shot (Rank 2)** (level 28; Jubal dinged 28 on 11-24): 67s 50c at Jocaste, Darnassus (her recorded 11-19 list), 75s list price. `db.py train` hid it until 11-24 because of a rank-matching bug. The priest alt Calliope has a separate list: `notes/next-calliope.md`

Done since the last update (verified with bio.py and the snapshot): level-20 training, Expert Skinning (142/225), Short Ash Bow and Forest Leather Bracers, the Stonetalon trip (On Guard 1070/1085, Stonetalon Peak flight path, Super Reaper, A Gnome's Respite), Raene's Cleansing 991/1023, Zoram Strand, A Lost Master, Trek to Ashenvale, the Astranaar flight path, Wetlands 942/98461, and the Westfall/Deadmines quests. Buzzbox 323 [1002] isn't in the log anymore and was never turned in, so it was probably abandoned.

## Duskwood (plan 11-23; mobs mostly 23-26, so yellow at 24). Hub: Darkshire
Before leaving Stormwind:
- [ ] **Buy Razor Arrows** (req 25, 7.5 dps vs Sharp Arrow's 3.5): Thurman Mullby, Trade District (64.8, 72.2), 3s per 200 (in game 11-18). Marda Weller (64.1, 68.4) also sells them
- [ ] **Buy a Bronze Tube on the AH (~6s)** for Look to the Stars [174] (2,000 xp). Vendors are unconfirmed in Forever
Turn in (complete in log):
- [ ] The Legend of Stalvan [66] -> Clerk Daltry, Darkshire Town Hall (72.5, 46.9)
- [ ] The Hermit [165] -> Abercrombie (28.1, 31.5); opens Supplies from Darkshire [148] and the Bride of the Embalmer chain
- [ ] Raven Hill [163] -> Jitters (18.4, 56.4); opens Jitters' Growling Gut [5]
- [ ] Deliveries to Sven [164] -> Sven (7.8, 34.1); opens Sven's Revenge [95] and the Morbent Fel chain. Also Wolves at Our Heels [226] from Lars (7.7, 33.2)
Pick up in Darkshire (not taken yet):
- [ ] **The Night Watch [56]** (Althea Ebonlocke 73.5, 46.8) -> 57 -> 58: ~6,000 xp, ends with **Quiver of the Night Watch** (12-slot quiver, +11% ranged attack speed). Compare with the current 10-slot quiver once `char.py bags` shows its name (addon capture added 11-23, needs /reload)
- [ ] **The Valor Family [96139]** (Sirra Von'Indi 72.6, 47.6), new in Forever: the Raven Hill Tome at Memory of Valor (21.1, 55.6), next to Jitters. Then 4 quests started by items from patrolling Lost Knight/Stalker/Watcher/Defender (24-25): Grant's Shield [79362], Silvia's Sword [79363], Ira's Dagger [96137], Merrick's Bow [96138], then The Valor Family [98447]. ~12,250 xp; no gear reward listed. Questie wrongly says 79362 isn't available to you (an SoD quest with the same ID got merged in)
- [ ] Seasoned Wolf Kabobs [90] (Chef Grual 73.8, 43.5, 2,000 xp): 10 Lean Wolf Flanks from any Duskwood wolf
- [ ] Eight-Legged Menaces [245] (Watcher Dodds 45.1, 67.0, 1,250 xp): 15 Pygmy Venom Web Spiders (18-19, north ~66, 17). Its reward gauntlets are mail, so it's XP only
In log, XP only: The Totem of Infliction [101] (2,550): Ghoul Fangs from Flesh Eaters/Bone Chewers/Brain Eaters around (24, 28-38), Skeleton Fingers from any skeleton (same mobs as Night Watch), Spider Venom from Venom Web/Pygmy spiders or Green Recluses. Look to the Stars [174-181] (~6,950): rewards are useless (Spi/Int gloves, mail belt)
Longer chains, finales need 30+ or a group:
- [ ] The Legend of Stalvan [66 -> 98] (~13,200 xp): Stalvan Mistmantle (32). **Ring of Ruin [270053] (+6 Agi +4 Str, Forever)**: Finger2 is empty, upgrades.py +14.3, the best reward in the zone for you
- [ ] Sven -> Morbent Fel [164 -> 55] (~17,400 xp): goes through Stormwind (Bishop Farthing, Grimand Elmore) and Menethil (Glorin Steelbrow; the Flying Osprey wreck at 12.1, 64.2 is next to the 28-29 Bluegill Raiders). Morbent Fel (32 elite). No usable reward
- [ ] Abercrombie -> Bride of the Embalmer [148 -> 253] (~12,600 xp): Eliza (31 elite). Darkshire Shoulderguards are only a small upgrade (+3.4)
- Worgen in the Woods [173 -> 223] (28-31, ~7,950 xp, no reward for you). Mor'Ladim (35 elite): later
- Watch for **Stitches** (35 elite) walking the road between Darkshire and Raven Hill
- Skip "Duskwood Mission I-XVIII" (Field Captain Palandar): Season of Discovery Nightmare Incursion dailies in Questie/warcraftdb, not confirmed in Forever. Crime and Punishment [377] is a Stockades dungeon quest

## Now: Darnassus AH (scan 11-21 19:00)
- [ ] **Precision Bow [8183], 27s 45c** (req 22, 10.96 dps vs Short Ash Bow's 9.21, +0.3% hit; upgrades.py +24.3). It vendors for 24s 26c, so there's almost no risk.
- [ ] **Shoulders (the slot is empty)**: Bristlebark Amice [14573] 1g, +6 Agi +3 Str (upgrades.py +14.3). Superior Shoulders [9807] starts at ~33s, but only an Agility ("of the Monkey"/"of Agility") roll beats the Amice, so check the suffix
- [ ] Optional: Toughened Leather Gloves [4253] 41s (+8.1 over Hammerfist), Feet of the Lynx [1121] 1g 29s (+7.2)
- [ ] Ranged goal later: Ranger Bow [3021], 12.59 dps (+43.7). 3g 30s on 11-21; it has ranged from 2g 30s to 3g 42s. Guns start at skill 1, so skip them

## Darkshore sweep: DONE 11-21 19:55 (Holy Diver, Mathystra Relics, Swelling Forces, Sleeper Has Awakened; reached level 23 and ended at Maestra's Post). Precision Bow bought and equipped. The shoulder slot is still empty
(The plan, kept for reference:)
About 6,600 quest XP plus kills, all easy mobs. This is the reason to do Darkshore before Ashenvale: most of Ashenvale's remaining quests are against level 23-25 mobs.
1. [ ] Fly Rut'theran -> Auberdine, then ride south to the Grove of the Ancients
2. [ ] Pick up **Swelling Forces [98013]** from Arbal (43.6, 76.4) (new in Forever, 1,550 xp: 12 Stormscale Myrmidons, 8 Sorceresses, 6 Warriors, all at Mathystra). Leave The Sleeper Has Awakened for the way out
3. [ ] **Holy Diver [87760]** (in log): Rod of Deep Dominion from Stormscale Beastmistresses, lvl 19-20, north Darkshore ~(48, 12)
4. [ ] **Ruins of Mathystra** (58-61, 21-26): Mathystra Relics [951] (in log, 0/6) plus the Swelling Forces kills. Watch for **Baron Marinous** (elite 21, new in Forever, patrols the ruins) and Dark Strand Voidcallers (28-29) at (56, 25.7) on the SW edge. Lady Vespira (rare 22) is there too
5. [ ] Auberdine: turn in Holy Diver to Gwennyth Bly'Leggonde (36.6, 45.6)
6. [ ] Grove: turn in Mathystra Relics (Onu 43.5, 76.3) and Swelling Forces (Arbal), then take **The Sleeper Has Awakened [5321]** (Kerlonian 44.4, 76.4, 1,550 xp). The escort ends at Maestra's Post in Ashenvale (27.3, 35.6), right where the Ashenvale list starts. None of its rewards are upgrades: Owlsight Rifle vendors for the most (10s 63c)
- Skip Gyromast's Retrieval [2098]: the key pieces drop all over Darkshore (south-coast crawlers, Foreststriders, Greymist murlocs)
- Optional Claw 3 for Missy (see notes/pets.md, Classic data): Den Mother (bear 18-19, single spawn 51.5, 38.3) or Ghost Saber (from Cat Figurines at Mathystra). You need to stable Missy first (Jaelysia, Auberdine 37.4, 44.3). Before taming, check the combat log for Claw

## Ashenvale (from Maestra's Post; best at 23+)
- [ ] The Tower of Althalaxx [970] (in log): Glowing Soul Gem at Ordil'Aran (30-32, 29-32). The mobs there are 18-21 now, green or yellow, so it's safe (you died there twice at 20). Turn in to Delgren (26.2, 38.7)
- [ ] The Tower of Althalaxx [973] (lvl 24, 1,950 xp, after 970): Ilkrud Magthrull at Fire Scar Shrine (25.3, 60.7). Felguards 23-24, Fel Interlopers 25-28, so do it at 23-24
- [ ] Bathran's Hair [1010] (Orendil Broadleaf 26.4, 38.6, 775 xp) -> Orendil's Cure [1020] (1,950) -> Pelturas Whitemoon in Astranaar (37.4, 51.8) -> Elune's Tear [1033] (1,750) -> The Ruins of Stardust [1034] (1,850)
- [ ] Raene's Cleansing [1024] (in log, complete): Shael'dryn at the moonwell (53.5, 46.2). Come from the west, because Ghostpaw Alphas and Crazed Ancients (27-28) sit at (58-59, 41). Its follow-up [1026] is level 27, so leave it for later
- [ ] An Aggressive Defense [1025] (in log, lvl 24): Foulweald furbolgs 23-25 at (49-57, 60-65)
- [ ] Culling the Threat [1054] (in log, lvl 25): Dal Bloodclaw (25) at Thistlefur Village (39.6, 36.3), packed with 23-24 furbolgs. Do it at 24+
- [ ] Elemental Bracers [1016] (lvl 24): Sentinel Velene Starstrike, Silverwind Refuge (49.8, 67.2)
- [ ] Optional tame: Mist Howler (rare wolf 22, 20.9, 36.9), next to Maestra's Post. Stable Missy first: Maluressian, Astranaar (36.5, 50.4)

## Stonetalon (walk through the Talondeep Path from Ashenvale, or fly to Stonetalon Peak)
- [ ] Turn in **Ineptitude + Chemicals = Fun [1074]** and **Special Delivery for Gaxim [1077]** (both complete, 825 xp each) to Gaxim Rustfizzle, Windshear Crag (59.5, 67.2). Together they unlock **Covert Ops - Alpha [1079] and Beta [1080]** (2,200 xp each, at the Windshear lumber mill)
- [ ] Pridewings of Stonetalon [1134] (in log, 1/12): Pridewing Wyverns/Consorts 21-23 at ~(45-47, 45-47). Turn in to Shindrell, Astranaar
- [ ] Retrieval for Mauren [1078] (in log, lvl 26): 8 Crystalized Scales from Blackened Basilisks 23-24 at (35-46, 44-48). Turn in to Collin Mauren, Stormwind (53.0, 86.6). The reward (a wand) is useless to a hunter, so it's just XP
- [ ] Also nearby: Further Instructions [1094] (Ziz Fizziks 59.0, 62.6), Gerenzo's Orders [1090] (Piznik 71.9, 60.0, 2,200 xp), Stonetalon Supply Run [86574] (Night Elf Courier 48.7, 39.9, lvl 24, supplies from Pridewing Wyverns, turned in at Stonetalon Peak)

## Dungeons (options 11-24 at 27, details in notes/dungeons.md)
- [ ] **Stockade quests** (~12k xp, mobs 23-29): pick up What Comes Around [386] from Guard Berton, Lakeshire (21.2, 46.6), and Crime and Punishment [377] from Councilman Millstipe, Darkshire (71.9, 47.8); Quell the Uprising [387] + Stockade Riots [391] from Warden Thelwater, SW (51.5, 69.4); Color of Blood [388] from Nikova Raskol, SW (76.4, 63.7)
- [ ] **BFD for a bow**: Fallenroot Longbow (13.86 dps, Lorgus Jett) or Naga Heartpiercer (13.33, Lady Sarevess). Either beats the Ranger Bow, so hold off buying that. Quests: In Search of Thaelrid [1198] + Twilight Falls [1199] (Darnassus), Knowledge in the Deeps [971] (Ironforge), The Corruption Abroad [3765] (SW 36.2, 67.6)
- [ ] Excavation Site: Wetlands: Songblade Search [95772] from Dorin Songblade, Lakeshire (25.8, 46.4); Highland Hides [98815] + Lost in the Thicket Things [95647] in Menethil
- [ ] At 30: City of Dalaran key chain (An Alarming Request [92432], Southshore) for the shoulders; RFK at 29+ for Nightstalker Bow

## Elsewhere
- [ ] **"... and that note you found" chain** (in progress 11-23; Questie chain, every step's XP observed in Forever by QuestieTrace; ~10,950 xp total). Rewards are from Questie, not yet seen in game:
  1. [79008] Burned-Out Remains / Nailed Plank, Barrens (46.4, 73.9), 1,750. Questie lists Bound Elementals (elite 21) right at the spot
  2. Stepping Stones [79192] (Nailed Plank, same spot) -> Pocket Litter, Stonetalon (40.8, 52.6), 1,950, Old Toolbox (12-slot bag, same size as yours). The basilisks for Retrieval for Mauren [1078] are right there (37.4, 51.3)
  3. Scramble [79980] -> Mound of Dirt (39.6, 49.8), 200. Done 11-23 12:16. **What it actually gave** (AutoBiographer): Student Fodder, 200 Feathered Arrows [3464], Exploding Shot [3465], Iron Star [281660], 35s. Questie's Precision Bow [217315] / Moonsight Rifle never appeared
  4. Wet Job [79974] -> Carved Figurine, Loch Modan (49.4, 12.9), 2,550 (grey mobs; Thelsamar flight path)
  5. Eagle's Fist [79975] -> Messenger Bag, Arathi Highlands (22.5, 24.1), 2,550. Mobs nearby are 30-39 red: get in and out
  6. This Must Be The Place [79976] (same spot), 1,950: **Cozy Sleeping Bag** (rest in it 1 min for bonus XP, stacks 3x, 1h cooldown) + Student Fodder
- [ ] Theramore flight path (Menethil -> Theramore boat): it joins Ratchet to Auberdine and the rest of the Night Elf flight network
- [ ] Shelf Picked [97237] (lvl 18): Donyal Tovald, Stormwind (75.0, 30.1) -> Roy Lewells (38.8, 62.4)
- [ ] Researching the Corruption [1275] (lvl 24, Gershala, Auberdine 38.3, 43.0): Blackfathom Deeps-related, so only if you run BFD

## Now (11-22): city trip from Menethil (4 Wetlands turn-ins done 14:23)
Eastern Kingdoms flight paths (flight map 11-22 14:25): Menethil, Southshore, Stormwind, Sentinel Hill, Lakeshire. **No Ironforge or Thelsamar**, and Menethil can't route to Stormwind through any of them (client taxi data).
- [x] Walked to Ironforge 11-22 (18m20s, see notes/travel.md); got the Thelsamar flight path
- [ ] **Ironforge flight path: Gryth Thurden, Great Forge (55.5, 47.7). Not in the 15:15 snapshot yet**
- [ ] (was) Either walk to Ironforge (~6,600 yd, ~12 min with Cheetah: Wetlands road east, Dun Algaz, Loch Modan, South Gate tunnel, Dun Morogh) and **learn the Thelsamar (33.9, 51.0) and Ironforge (55.5, 47.7) flight paths** so Menethil-Ironforge is a ~2 min flight from then on, or take the boat to Auberdine (via Southshore) then the Stormwind Harbor boat (~10-20 min, depending on boat timing)
- [ ] **A Friend of the Family [98190]** (complete): Menethil Statuette to Highlord Bolvar Fordragon, Stormwind Keep (80.2, 38.4). Leads to [98191]
- [ ] While in Stormwind: Shelf Picked [97237] (Donyal Tovald 75.0, 30.1 -> Roy Lewells 38.8, 62.4)
- [ ] Hearth (Deepwater Tavern) back to Menethil when done

## Wetlands / Menethil Harbor (quests are level 21-24 now)
Mob levels near Menethil (Questie, matches Wowhead Forever): Bluegill Murloc 20-21 and Fen Dweller 20-26 (~16-19, 41-45), Young Wetlands Crocolisk 21-22, Mottled Raptor 22-23, Wetlands Crocolisk 23-24, Giant Wetlands Crocolisk 25-26 (17.6, 59.9). AVOID Bluegill Raiders 28-29 just south of town (~10.8, 67.6) and Nightveiled Rotheap: ONE level 31-32 elite that patrols the whole zone (dam to coast), mostly at night per guides. Its patrol path passes Tarrel Rockweaver (11.5, 52.2), so look before running there. Later: it drops Rotheap Innards, which Rethiel the Greenwarden (56.4, 40.4) trades for the Malignant Root ring (third-party guides, beta-era; Alliance only).
- [ ] Alchemical Hazards [98282] (in log, 0/1 Unruptured Stalker Gland; Caitlin Grassman 11.9, 58.8). Done 11-22: Absent Minded Prospector 943, Excavation Team 305/306, Claws from the Deep, Young Crocolisk Skins, Spoils of War, Digging Through the Ooze, Return the Statuette

## Professions
- [ ] **Leatherworking 102 -> 150** (plan 11-22, see notes/leatherworking.md "Plan from 102"): trainer is **Simon Tanner, Old Town (71.8, 62.9)**, not Randal Worth. Learn Light Leather Pants 4s + Cured Medium Hide 2s; pants x~28 to 119 (learn Hillman's Shoulders 5s at 105), shoulders x~6 to 125 (**equip one: shoulder slot is empty**), Hillman's Cloak 6s x~26 to 150 in batches. Sell the pants and cloaks to a vendor. Past 150 needs Expert (50s)
- [ ] Skinning 142/225: keep skinning as you go
- [ ] First Aid is 23/75, unused so far

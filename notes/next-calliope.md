# Calliope (Human Priest) open to-dos (keep current: add when recommended, remove when the snapshot shows it done)

Jubal's list is `notes/next.md`. Run the tools with `WOW_CHAR=Calliope` when Jubal logged out last (`tools/char.py chars`).

Updated 2026-11-24 22:45 (snapshot 22:42, Stormwind). Started 2026-11-24. Level 8 (3668/5400), 1g 19s. Hearth: Goldshire. Wearing Friar's Robes of the Light; Novice's Practice Wand (4 dps). Fishing and Cooking learned (secondary skills, no profession slot). Trained through 6 (Power Word: Shield, Smite 2).

- **Wild Harvest** [247841]: **don't use it.** It learns Herbalism, which would take one of the two profession slots, and the plan is Tailoring + Enchanting. It has no vendor price, so destroy it once both professions are learned (it does nothing then).

## Professions: Tailoring 75/150, Enchanting 75/150 (snapshot 11-25 13:31)
Both Journeyman ranks trained. Journeyman ranks come from the **Expert** trainers: Sellandus <Expert Tailor> (52.2, 83.1) and Lucan Cordell <Expert Enchanter> (52.9, 74.5). The Journeyman-titled trainers (Lawrence Schneider, Betty Quin) didn't offer them. Learn tailoring recipes at Sellandus: craftplan names Lawrence, but his list lacks Soft-soled Linen Boots and everything at 60-70.
User prefers buying bolts over crafting intermediates (2026-11-25), so plan with `craftplan.py ... --no-make`.
Money is the limit: 1g 30s. Tailoring 75 -> 150 needs ~13g 40s up front (~1g 70s net after selling), enchanting ~2g 45s. Jubal's snapshot is broken, so his gold is unknown.
Step 1 (fits the budget, ~1g up front, ~33s back):
- [ ] Sellandus: learn Reinforced Linen Cape (2s). AH: 86 Bolt of Linen Cloth (~54c, ~46s). Alexandra Bolero (53.1, 81.8): 129 Coarse Thread (10c, ~13s). Craft ~43 capes: Tailoring 75 -> 90
- [ ] Disenchant the capes: about 52 Strange Dust + 13 Lesser Magic Essence expected (ForeverRecipes' provisional Classic table; the first 5 capes should give ~6 dust)
- [ ] Jessara Cordell (52.8, 74.3): 30 Simple Wood (38c). AH: ~12 more Lesser Magic Essence (~1s 94c) on top of the 5 + disenchanted ones. Craft 30 Lesser Magic Wands: Enchanting 75 -> 97. Vendor them (1s 10c each; AH 1s 23c after the cut)
- [ ] Lucan Cordell: learn Enchant Cloak - Minor Protection (2s, needs 90; **unverified that Lucan teaches it**, his 11-25 record predates Journeyman). Cast it on her own equipped cape with the dust: ~26 casts, 97 -> ~120
Later (needs more gold):
- [ ] Enchanting ~120 -> 150: ~23 more cloak enchants, then Enchant Boots - Minor Stamina x~15 (14s, needs 125, 4 dust each). About 105 Strange Dust (~1g 12s at AH)
- [ ] Tailoring 90 -> 150: Linen Boots / Soft-soled Linen Boots to 100, Bolt of Silk Cloth to 120 (keep them for the Azure Silk Hoods and Small Silk Packs), Bolt of Mageweave to 150
- Joint plan: `WOW_CHAR=Calliope tools/craftplan.py tailoring enchanting --no-make` (11-25: ~10g 43s up front, ~5g of materials from her own disenchants and bolts, ~3g 68s net). It goes Soft-soled Linen Boots 88 -> 100 instead of Linen Boots, and finishes enchanting 135 -> 150 on **Enchant Bracer - Lesser Stamina** (15s, 1 Soul Dust each) using Soul Dust from disenchanting her Azure Silk Hoods, so that step waits for tailoring 120+. If tailoring stalls, Enchant Boots - Minor Stamina on bought Strange Dust works on its own
- Leftovers: 6 Lesser Magic Essence (Enchant Bracer - Minor Deflect needs a bracer; Princess Must Die! offers Brass-studded Bracers), 27 Motes of Magic (no skill use past 25)

## Gear (upgrades.py, AH scan 11-24 19:32; buy, don't craft: she's capped at 75, so crafting gives no skill, and the AH is about the price of the mats)
- [ ] **Lesser Magic Wand** [11287] 1s 63c (224 listed): 11.3 dps against her 4-dps practice wand, the biggest upgrade by far
- [ ] **Heavy Linen Gloves** [4307] 1s 98c, **Reinforced Linen Cape** [2580] 1s 35c (+1 spell power each, replacing white items)
- [ ] Chest: **Red Linen Vest** [6239] 2s 60c now (req 7), or wait for **Barbaric Linen Vest** [2578] 2s 39c at 9. Her robe now has Enchant Chest - Inferior Stamina (HP 457 -> 477), so re-enchant the new chest (she has 1 Strange Dust left)
- [ ] At 9: **Handstitched Linen Britches** [4309] 2s 44c (legs). At 10: Simple Kilt [10047] 1s 50c is about the same
- Optional: Priest's Mace [2075] from 3s 89c is a random-suffix item, only worth it with a spell-power roll ("of Magic" scored +5.3); check the actual listing
- Wrist: nothing cheap is worth it; Princess Must Die! [88] rewards Brass-studded Bracers for free

## Getting to 10 (22:42: level 8, 3668/5400; ~1,730 XP to 9)
- [ ] **East Elwynn loop** (Stormwind -> Tower of Azora ~4.5 min): Further Concerns [35] (complete, 420 xp) -> Guard Thomas (74.0, 72.2); **Delicate Instruments [91724]** (850 xp, 8 Defias Rogue Wizards, level 9-10, Stone Cairn Lake ~72, 56) -> Hamish Bergwort (65.1, 69.8); **Stolen Enchanting Supplies [91725]** (625 xp, 5 from the gnoll camps around Stone Cairn Lake) -> Blixie Fitzwink (63.2, 72.6); **The Jasperlode Mine [76]** (850 xp, explore it, 61-65, 50-58) -> Marshal Dughan, Goldshire (42.1, 65.9)
- [ ] In Goldshire: Baited for Success [99131] (complete, 65 xp) -> Jason Mathers (47.5, 62.2); Collecting Kelp [112] (320 xp, 4 Crystal Kelp Fronds) -> William Pestle (43.3, 65.7)
- [ ] South: Lost Necklace [85] (complete, 140 xp) -> Billy Maclure (43.1, 85.7); Princess Must Die! [88] (775 xp, Brass Collar; choose Weather-worn Boots / Brass-studded Bracers / Farmer's Boots) -> Ma Stonefield (34.7, 84.5)
- [ ] At the Tower, now that she has Enchanting: **An Enchanting Lesson [91753]** (480 xp) from Kitta Firewind (64.9, 70.7): disenchant Crude Wax Effigies from Kobold Geomancers into 3 Luminous Residue
- [ ] Camping 101: Tailoring [97925] (turn in: Eldrin) and Camping 101: Enchanting [97917] (turn in: Betty Quin) from Sam Sarsaparilla, Goldshire (44.9, 63.4), if offered

## Other quests in the log (22:42)
- [ ] Book Return [91775]: Picture Book: Fun with Elementals (6/6 Lost Books done) -> Marshal Dughan (42.1, 65.9)
- [ ] Bounty on Garrick Padfoot [6]: Garrick's Head -> Deputy Willem, Northshire (48.2, 42.9)
- [ ] Camping 101: Fishing [97920]: fishing skill 20. Her **Shiny Silver Coin** (from Bottles and Baubles) gives +30 Fishing for 30 min when tossed into water (Wowhead Forever tooltip); unverified whether temporary skill counts for the quest

## Training
- Level 10: Lesser Heal 3, Mind Blast, Resurrection, Shadow Word: Pain 2 (3s each). Tailoring/Enchanting Journeyman needs level 10 and skill 50
- Level 10: **Divine Grace** [94773], the human priest quest chain from High Priestess Laurena, Stormwind Cathedral (49.5, 44.6). Instant heal on a friendly target below 50% health for 146-181, removes Weakened Soul, 10 min cooldown, can't be cast on yourself (Wowhead Forever spell tooltip)

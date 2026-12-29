# Talents

## Resetting talents (respec), researched 2026-11-21
- **Where:** at a hunter trainer. You can't do it from the talent window. Forever's UI source confirms it (`tools/uisrc.py`): the reset is a trainer gossip option that fires `CONFIRM_TALENT_WIPE`, and the confirmation popup closes if you walk away from the trainer (`CheckTalentMasterDist`). The popup shows the gold cost before you accept.
- Ashenvale hunter trainers (both locations are Questie data): Alenndaar Lapidaar (18.0, 59.8), at a small hunters' camp in SW Ashenvale with Bolyun <Pet Trainer> and Harlown Darkweave <Leatherworking Supplies>; and Danlaar Nightstride, Silverwind Refuge (50.1, 68.0). Astranaar has none.
- Darnassus hunter trainers, Cenarion Enclave: Jocaste (40.4, 8.6), Jeen'ra Nightrunner (39.7, 5.4), Dorion (42.2, 7.3). Jocaste taught Hunter's Mark on 11-21.
- **Cost:** live servers charge **1g** for the first reset, and every reset after that costs more. Blizzard hasn't published the full price ladder (games.gg, 2026-11-16). The beta's 1s reset that dropped back after an hour was beta-only. Other guide sites mention a 50g cap or a weekly decay; neither is verified. Check the popup.
- Legacy talents are reset separately, at the same trainer.
- Dual spec ("Secondary Talents"): level 40, bought from the class trainer. CLAUDE.md says 50g; games.gg calls 50g the price "most players give".
- Sources: Forever UI source (GameDialogDefs.lua, Vanilla/EventImplementation.lua); games.gg/world-of-warcraft/guides/wow-forever-respec-cost-how-to-reset-talents-and-get-dual-spec/ (2026-11-16). Icy Veins' Forever respec articles return 403 to WebFetch.

## How Forever's hunter tree unlocks rows (client data, checked 2026-11-21)
- It's one tree (traits tree 1091) with three sections: BM (left), MM (middle) and Survival (right). Each section has Classic-style row gates: rows 2-7 need **5/10/15/20/25/30 points spent in that section**. Source: wago.tools DB2 for build 1.60.1.70959. TraitCond rows 42813-42838 (SpentAmountRequired 5..30, currency 3820) use gate text SharedString 911, "Spend %d more points in %s Talents"; the %s is the section name.
- The capstones (Bestial Wrath / Sniper Shot / Lacerating Strikes) need 30 in their section. With every point in BM that's level 39. Each point spent outside BM delays it by one level.

## Current build (level 23, 14 points)
- BM 10: Deadly Aspects 5/5, Focused Fire 2/2, Improved Revive Pet 2/2, Endurance Training 1/5. This opens BM row 3 (Unleashed Fury).
- MM 4: Hawk Eye 3/3, Lethal Attacks 1/5.
- No damage from: Hawk Eye (range only) and Improved Revive Pet (faster, cheaper revives). Improved Revive Pet still counts toward the BM gates.
- Plan without a reset: levels 24-28 go into Unleashed Fury 5/5 (pet damage, "20%" in the tooltip), then Ferocity at 15 BM.
- With a reset (about 1g): Deadly Aspects 5, Focused Fire 2, Endurance Training 3, Unleashed Fury 4. The 4 MM points also push Bestial Wrath from level 39 to 43, so a reset any time before 39 fixes that.
- Forever's talent tooltips (Wowhead and the snapshot) give one number, e.g. "20%". It isn't clear whether that's per rank or at max rank.

## Druid Feral: real per-rank values (2026-12-23)
- **Snapshot and Wowhead talent tooltips are unreliable for ranks**: some numbers are rank 1, some are max rank, some are wrong (Naturalist "100%"). Real values are in wago.tools DB2 for the client build: `TraitDefinition` (SpellID -> ID) -> `TraitDefinitionEffectPoints` (CurveID) -> `CurvePoint` (Pos_0 = rank, Pos_1 = value). CSV: `https://wago.tools/db2/<table>/csv?build=1.60.1.71619`.
- At max rank: Ferocity -5 rage/energy; Feral Swiftness +30% Cat speed, +4% dodge; Sharpened Claws +6% crit; Savage Fury +10%; Predatory Strikes AP = 150% of level; Blood Frenzy 100% (both effects); Natural Instinct +20% crit damage; Rend and Tear +15%; Shredding Attacks -18 energy on Shred; Heart of the Wild +20% Sta (bear), +10% Str (cat), +10% Int; Naturalist +10% damage; Nature's Majesty +4% crit; Nature's Reach +4% hit; Furor 100%; Feral Instinct +30% Swipe damage.
- Thick Hide 3/3 is **3 base armor per level in total** (45 at level 15, 180 at 60; the tooltip's "45 per level" is the total), then multiplied by the form (Bear +180%). At level 17 that's about +143 bear armor, roughly 5% less physical damage taken by Classic's armor formula.
- Swipe rank 1 does 18 damage (rank 2: 25) plus, per the WoWSims Forever source, 3% of attack power per target and 1.75x threat. Feral Instinct 3/3 adds ~15% group threat at 19-30 in the low-level sim (an earlier note here said it was worth almost nothing: wrong).
- **Low-level sim, Sylvie's level 15 gear, 2026-12-23** (`tools/lowsim.py`, no world buffs, compare builds only):
  - 15: Thick Hide and Feral Swiftness are equal for a first point (244-246 health lost per kill). No other choice adds damage.
  - 19: Feral Instinct 3/3 instead of Thick Hide 3/3: +15% threat on 3 enemies, +5% damage taken, no solo gain.
  - 20-23: Savage Fury and Sharpened Claws are tied (~2% Cat damage, 2.5-4% bear per point).
  - 25: Lacerate vs Predatory Strikes 1/3: bear solo 28.2 vs 21.0 dps, boss threat 98 vs 60/s, Cat 51.8 vs 53.1. Holds with +60 and +120 attack power.
  - From 20, Cat kills a same-level enemy in about half the time Bear does (17s vs 37s).
  - 30: swapping one Blood Frenzy point for Leader of the Pack is ~1-3%.
- Nature's Reach's +4% hit and Nature's Majesty's crit apply to melee too (SpellEffect auras 54 and 290).
- Row gates checked in TraitCond for tree 1089: rows 2-7 need 5/10/15/20/25/30 points in that section, same as hunter.
- Guides: Timesaver (1.60.1, 2026-12-16) has full point lists: leveling 7/34/10 (Furor first), raid 9/32/10. Method (2026-11-29 to 12-11) has prose only: leveling is Ferocity, then Feral Swiftness, capstone Shifting Power. Icy Veins and Mobalytics return 403.

## Druid: Feral that heals (2026-12-24, `tools/lowsim.py` cat solo scene, Sylvie's level 21 gear)
Moving points from the tank plan into Heart of the Wild and Naturalist, compared with the plan at the same level. Not in the sim: any healing.

| Level | Plan dps | Healing-friendly build | Its dps |
|---|---|---|---|
| 26 | 64.4 | `-50200302122-` Feral Charge, Predatory Strikes 2 | 66.0 |
| 31 | 80.9 | `-50200302122-05` + Heart of the Wild 5 | 75.5 |
| 36 | 97.3 | `-50200302122-055` + Naturalist 5 | 94.4 |
| 39 | 108.9 | `-50200302123002-055` + Predatory Strikes 3, Blood Frenzy 2 | 105.6 |

- Resto per rank (client data 1.60.1.71619): Naturalist -0.1 s Healing Touch and +2% damage; Gift of Nature +2% healing; Reflection 17/33/50% regen while casting; Improved Rejuvenation 5%; Living Spirit 5%; Improved Regrowth +10% crit; Natural Instinct (Feral) 12/25% of Intellect as healing; Nature's Focus 14%.
- So the first 10 Resto points add no healing per cast. Swiftmend needs 15 points in Resto, Nature's Swiftness 20, Wild Growth 30.
- Mana costs: Healing Touch R4 190, R5 280; Regrowth R2 125, R3 170; Rejuvenation R3 75, R4 105. Tooltip healing per mana at 21: Regrowth R2 3.1, Healing Touch R4 2.3, Rejuvenation R3 2.1. Bear and Cat Form cost 55% of base mana.
- Legacy talent Talented: talent points start at level 9/8/7/6/5 by rank, still capped at 51.
- Guides on healing dungeons as Feral: none found. Wowhead's Resto leveling guide doesn't render for WebFetch.

## Druid: bear threat (2026-12-23)
Source: WoWSims Forever v1.0.131 (client data plus `docs/evidence/EV-0034`, `EV-0037`, `EV-0268`, measured by druids at levels 25-60, not at 18).
- Bear Form is **+115% threat** (x2.15) on everything done in the form, Thorns included. Lost for new threat when out of the form.
- **Faerie Fire works in Bear Form**: free, 6 s cooldown, 30 yd, flat threat of 2 x level x 2.15 (77 at level 18). None in Cat Form.
- Damage multipliers on top of the form: Maul 1.2, Swipe 1.75 (never more than 3 targets), Lacerate 1.5 hit / 2.3 ticks, Primal Bite 2.1.
- Rage gained from abilities makes 5 threat per point, split between the enemies in combat; none if gained before the pull (EV-0044, measured on a warrior's Bloodrage). Rage from hits makes none extra. Enrage itself was never measured: the sim assumes x2.15 on all 30 rage = ~320 in total, but Bloodrage's instant part and Blood Frenzy read unscaled, so ~265 if Enrage's first 10 rage works that way. Best pressed just after the pull. Growl has an 8 s cooldown and no global cooldown.
- Demoralizing Roar: no measured threat found.

## Druid Feral: level 60 sims (WoWSims Forever v1.0.131, 2026-12-23, `tools/feralsim.py`)
Same pre-raid hybrid gear for every build, generic enemies, 10,000 fights each. Compare builds, not absolute numbers.

| Build | Solo cat 15s, no Shred | Raid cat | Bear 1 target: threat / damage taken | Bear 3 targets: threat / damage taken |
|---|---|---|---|---|
| Sylvie's plan 9/32/10 (`050022-50200302123112125011-055`) | 442 | 574 | 771 / 84.8 | 829 / 108.8 |
| Plan with Natural Reaction instead of Rend and Tear | 398 | 522 | 723 / 74.4 | 884 / 95.6 |
| Plan with Shredding Attacks instead of Thick Hide | 442 | 593 | 850 / 92.2 | 897 / 118.3 |
| WoWSims cat preset | 440 | 588 | 405 / 91.8 | 731 / 118.5 |
| WoWSims hybrid preset | 408 | 555 | 723 / 84.7 | 807 / 108.9 |
| WoWSims bear preset | 380 | 527 | 752 / 74.5 | 904 / 96.0 |
| Timesaver leveling | 419 | 574 | 390 / 91.9 | 750 / 118.8 |

- Shredding Attacks also cuts Lacerate's rage cost, so it's a threat talent for bears too.
- Not covered: leveling order, survival in solo fights, or anything below 60.

## Calliope, Shadow: low-level sim (2026-12-23, `tools/lowsim.py --spec shadow`)
Her level 48 gear at every level, no world buffs or potions. dps solo (same-level enemy, ~10 s) / 3 elites for 25 s / one level+2 enemy for 90 s.

| Level | Build (Discipline-Holy-Shadow) | Solo | Pack | Boss |
|---|---|---|---|---|
| 48 | now `024--50502201211312251` | 274 | 354 | 267, out of mana the last ~15 s |
| 52 | Mental Strength 3 | 323 | 432 | 310 |
| 52 | Improved Mind Blast 3 | 322 | 436 | 294 |
| 55 | Mental Strength 3, Inner Focus, Meditation 2 | 350 | 441 | 369 |
| 55 | Mental Strength 1, Improved Mind Blast 5 | 338 | 439 | 308 |
| 60 | **plan** `02500300103--50502201251312251` | 422 | 536 | 455 |
| 60 | Improved Mind Blast 4 instead of Dark Inspiration `02500300103--50542201211312251` | 422 | 543 | 445 |
| 60 | WoWSims standard `00530200103-3-50042201251312051` | 422 | 542 | 450 |
| 60 | no Meditation or Inner Focus (2 points unspent) `025005--50502201251312251` | 410 | 526 | 370 |

- **Rerun 2026-12-28 in her level 56 gear, at 60:** Improved Mind Blast 4 now beats Dark Inspiration 5: solo 442/442, pack 572/565, boss 485/479 (mana no longer runs out). Plan changed to Improved Mind Blast.
- **Mind Blast matters more than the last 4 points (2026-12-29, level 60, 47 points spent).** Removing `cast mind_blast` from the sim's rotation: solo 412 -> 373, pack 516 -> 488, boss 439 -> 410. Without Mind Blast no 57-60 choice adds over 0.1%; with it, Improved Mind Blast 4 adds 0/1.4/1.5% and Dark Inspiration 0.
- **Inner Focus is overstated in every short scene (found 2026-12-28).** Each simulated fight starts with it ready, but it has a 3 min cooldown (Wowhead Forever). It's ~215 damage per use on Mind Flay, ~165 on Mind Blast, so about 1 dps (0.3%) averaged over time. The sim lets it raise Mind Flay's crit (Mind Flay is in the client data's crit mask), but the tooltip says non-periodic spells only: untested in game.
- Next point at 49: only Twin Disciplines adds damage (+0.8%). One point of Improved Mind Blast, Dark Inspiration or Mental Strength adds under 0.5%.
- Not modelled: Blackout stuns, Spirit Tap across several pulls, casting pushback, drinking. Shadow Word: Death is only used as a finisher (30% of max health if it doesn't kill).

## Calliope, Holy: low-level sim (2026-12-23, `tools/lowsim.py --spec holy`)
Raw healing at level 48 in her saved Holy gear with her real talents. No overhealing, buffs, potions or drinking.

| Spell (best rank at 48) | Heal per cast | Mana | Heal per mana | Heal per second | Her recorded average per cast at 48 |
|---|---|---|---|---|---|
| Greater Heal | 1,527 | 387 | 3.95 | 602 | 1,479 |
| Heal | 1,033 | 259 | 3.99 | 409 | 906 |
| Prayer of Mending (2 heals assumed) | 682 | 178 | 3.82 | 455 | 389 (about one heal) |
| Prayer of Healing (all 5) | 1,996 | 560 | 3.56 | 653 | not cast |
| Renew | 770 | 250 | 3.08 | 513 | 574 |
| Flash Heal | 723 | 265 | 2.73 | 479 | not cast |
| Power Word: Shield | not measured | 355 | ~1.7 (from her record) | | 617 absorbed |

- **Litany of Light refunds 10% of base cost at 2/2, not 20%** (game files: 5/10). Alternating Greater Heal and Heal gives 4.50 healing per mana against 4.04 for Greater Heal alone, but heals ~8% slower.
- Healing per second, 90 s without a break: 48 now 195 | 54 Meditation 262, Mental Agility instead 240, Holy Specialization instead 231 | 60 plan `00500503103-33205103130121531-` 305, WoWSims' Holy preset 303, no Meditation 255.
- Rerun 2026-12-28 at 60, Holy Specialization 3 vs Inner Focus + Holy Specialization 2: burst 896/896, party 770/766, steady 392/386, long 398/399, with Inner Focus ready at the start of every fight. Plan changed to Holy Specialization 3.
- Not modelled: overhealing, Divine Grace, Inspiration's armor, Twilight Focus (casting pushback), Holy Binding's self-heal is counted in party healing only.

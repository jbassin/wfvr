# Combat / shot rotation (Jubal, hunter)

Written 2026-11-20 at level 19, 10 points spent: Deadly Aspects 5, Hawk Eye 3, Lethal Attacks 1, Focused Fire 1.

## Forever spell data (warcraftdb spell effects + Wowhead Forever tooltips)
| Spell | Cost | CD | Effect |
|---|---|---|---|
| Serpent Sting r3 | 50 mana | none | 14 Nature per tick, 15 sec (5 ticks, so 70 total). Poison |
| Arcane Shot r2 | 11% of base mana (~47) | 6 sec | flat 35 Arcane |
| Multi-Shot r1 | 13.9% of base mana (~60) | 6 sec, shared with Aimed Shot only | **normalized weapon damage**, Physical, 3 targets, instant |
| Hunter's Mark r1 | 15 mana | none | +26 RAP for ranged attackers, 2 min |
| Concussive Shot | 8% of base mana (~34) | 12 sec | 50% slow, 4 sec |

Base mana is estimated at ~428 (673 max minus Intellect's share), so the % costs are approximate.
Shot range is 8-35 yd, +6 from Hawk Eye.

## Serpent Sting refresh
The tooltip says one sting per hunter per target, so a recast overwrites. Classic has no pandemic carryover. Unverified in Forever: recast with a few seconds left and see whether the debuff timer shows 15 (reset) or more (carryover).

## Single-target priority (solo, pet tanking)
1. Hunter's Mark + send pet (opener macro). Let Missy land Growl/Claw for ~2 sec.
2. Serpent Sting once, unless the mob will die within ~6 sec. Don't refresh it while it's ticking.
3. Multi-Shot on cooldown (only when no other mobs stand near the target; it hits 3).
4. Arcane Shot on cooldown if mana allows.
5. Otherwise Auto Shot. Don't spend shots on a mob that's nearly dead.

Multi-Shot is weapon damage with no flat bonus. Rough estimate: ~60+ per hit at level 19 with Light Bow, versus Arcane Shot's flat 35. So Multi-Shot comes before Arcane Shot. This estimate hasn't been checked against combat text.

## Ranged weapon types (checked 2026-11-23, client 1.60.1.71037)
- **Shots only work with Bow, Gun or Crossbow.** SpellEquippedItems (wago DB2) gives Auto Shot (75), Aimed, Multi, Arcane, Serpent/Viper/Scorpid Sting, Concussive, Volley and Sniper Shot the mask Bow|Gun|Crossbow. Thrown weapons only work with the separate Throw spell, so a hunter with a thrown weapon gets no Auto Shot and no shots.
- **Ammo** (ItemSparse.AmmunitionType): bows and crossbows take arrows (type 2), guns take bullets (type 3), thrown takes none. Arrows go in a quiver, bullets in an ammo pouch (Wowhead MM guide, Nov 14: no ammo-system changes).
- **No weapon-type racials in Forever.** Dwarf Gun Specialization was replaced by Big Game Hunter (+5% damage vs Beasts, spell 1259721). Troll Bow Specialization is gone too (Warcraft Tavern's racial list). Night Elf has nothing weapon-related.
- **Speed** (FLBiS Forever item scrape, 83 bows / 65 guns / 18 crossbows): bows have a median speed of 2.4 (range 1.7 to 2.9), guns 2.5 (1.7 to 3.0), crossbows 2.75 (2.0 to 3.4, ~3.0 at ilvl 51+). DPS per item level is about the same for all three. Aimed Shot adds a flat bonus to one shot of weapon damage and Multi-Shot is pure weapon damage, so at equal DPS the slower weapon makes those shots hit harder.
- **Skill**: Jubal knows Bows only. Crossbows: Woo Ping (Stormwind 63.9, 69.1). Guns: Buliwyf Stonehand (Ironforge 61.2, 89.5). A new weapon skill starts at 1, so expect many misses until it's levelled.

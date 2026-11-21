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

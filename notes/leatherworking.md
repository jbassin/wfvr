# Leatherworking plan (researched 2026-11-18, skill 45/75, char level 15)

Route source: Wowhead Forever's leveling guide (https://www.wowhead.com/forever/profession-leveling-guides/leatherworking).
Reagents come from Wowhead Forever spell tooltips (`tooltip.fetch(spell_id, 'spell')`). AH prices are from the 2026-11-17 Auctionator scan.

**Known recipes (from the in-game capture on 2026-11-18, skill 45):** orange right now: Rugged Leather Pants (5 Light Leather, 5 Coarse Thread), Cured Light Hide, White Leather Jerkin (needs Bleach). Embossed Leather Gloves are *not* known yet; buy them from the trainer. Run `tools/char.py tradeskills leather` for the current colours.

| Skill | Craft | Reagents each | Notes |
|---|---|---|---|
| 45-55 | Cured Light Hide (spell 3816) | Light Hide + Salt | Light Hide costs 1s29 on the AH, Salt 55c. Optional: you can skip it and go straight to gloves |
| ~45-85 | Embossed Leather Gloves (3756) | 3 Light Leather, 2 Coarse Thread | cheapest per point. Vendors for 71c each |
| 50 | **Train Journeyman (5s, spell 3104)** | | raises the cap from 75 to 150. Darnassus trainers are at about (64, 21): Darianna/Faldron |
| 85-100 | Fine Leather Belt (3763) | 6 Light Leather, 2 Coarse Thread | used later in Dark Leather Belt, so keep some |
| 100-115 | Dark Leather Pants (7135) | 12 Medium Leather, Gray Dye, Fine Thread | |
| 115-125 | Gray Leather Boots, then Dark Leather Belt | | |

Prices: Light Leather 34c (21k listed), Coarse Thread 9c from Gorbold Steelhand in Auberdine (24c on the AH), Medium Leather 90c, Fine Thread 1s01, Gray Dye 3s89.
For 1-300 after this, follow the Wowhead route. Its 145-155 step (Toughened Leather Gloves) looks expensive, so check the alternatives first.

## Verified plan from 45 (2026-11-18; colour thresholds from forever.warcraftdb.com `/api/data/node/spell/<id>`, field `difficulty`)
Thresholds are orange/yellow/green/grey:
- Cured Light Hide 30/50/60/70
- Rugged Leather Pants 30/60/75/90
- **Embossed Leather Gloves 40/70/85/100** (3 Light Leather, 2 Coarse Thread; trainer, 1s50, needs skill 40)
- Embossed Leather Cloak 40/70/85/100 (5 Light Leather)
- Light Leather Bracers 45/75/90/105 (6 Light Leather)
- Fine Leather Belt 55/85/100/115 (6 Light Leather, 2 thread; 3s)
- Embossed Leather Boots 50/80/95/110 (8 Light Leather)

Plan:
1. Cured Light Hide x6 (45→~51).
2. Journeyman plus Embossed Leather Gloves from Randal Worth in Stormwind (72.1, 62.9).
3. Gloves from 51 to 70 (~19 crafts, 57 Light Leather).
4. Fine Leather Belt from 70 to 85.

Coarse Thread costs 10c and Salt 50c from **Edna Mullby, the Trade Supplier in Stormwind (64.7, 71.3)**. Don't buy them on the AH.

**Superseded 2026-11-18:** use `tools/craftplan.py leatherworking [target]` for the current plan. It reads the recipes you actually know and current prices. At skill 65 it says to keep making gloves to 85 (yellow gloves are still cheaper per point than orange belts), then Fine Leather Belt to ~107.

## Plan from 102 (2026-11-22, craftplan `--net`, AH scan 11-22 17:15)
**Stormwind trainer: Simon Tanner, Old Town (71.8, 62.9).** Randal Worth (72.1, 62.8) next to him only teaches up to skill 50 (his recorded list stops there). Simon has Light Leather Pants 4s (70), Cured Medium Hide 2s (75), Hillman's Shoulders 5s (105), Hillman's Cloak 6s (125), Heavy Leather/Heavy Armor Kit (125), the Forever 150 belts (20s each), and Expert (50s at 125). Faldron in Darnassus charges ~10% less.

The cheapest route sells the crafts to a vendor. Products sell for close to what the mats cost:
| Skill | Craft | Thresholds o/y/g/grey | Mats each | Vendor price |
|---|---|---|---|---|
| 102-119 | Light Leather Pants x~28 | 70/100/115/130 | 10 Light Leather, Cured Light Hide, Fine Thread | 5s 99c |
| 119-125 | Hillman's Shoulders x~6 | 105/130/142/155 | Cured Medium Hide, 4 Medium Leather, Fine Thread | 6s 59c (AH ~10s) |
| 125-150 | Hillman's Cloak x~26 | 125/145/155/165 | 5 Heavy Leather, 2 Fine Thread | 10s 27c (AH ~13s 87c) |

- The default (non-`--net`) plan (belts, Heavy Leather, Heavy Armor Kits) costs about twice as much net once vendor returns are counted.
- Hillman's Shoulders (65 armor, +5 Sta, +3 Spi, req 21) score +3.6 in upgrades.py over an empty slot. Bristlebark Amice (+14.3) is better if you buy it.
- Heavy Leather is cheaper on the AH (2s 08c, 7.7k listed) than crafting it (5 Medium Leather = 3s 90c).
- Medium Hide jumped to 9s 45c on the AH on 11-22 (usually ~3s). Cure your own skinned ones (2s recipe) rather than buying hides.

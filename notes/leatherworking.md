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

# Professions: tools and what they can do

## ForeverRecipes addon (v2.2.0, installed 2026-11-24; read its source on 2026-11-24)

An in-game addon that adds every recipe, learned or not, to the profession window, with costs and skill-up chances.

**What it computes** (`Pricing/Crafting.lua`, `Filters/SortMetrics.lua`):
- Reagent cost per craft: the cheaper of the vendor price (unlimited-stock offers, with reputation and Bartering discounts) and the AH price (Auctionator first, then AuctionMaster, then TSM). Making intermediates yourself is only counted when its subcraft-cost option is on (off by default).
- Skill-up chance: 100% below yellow, then `(grey - skill) / (grey - yellow)`. That's the same Classic formula craftplan uses, **plus Forever's Overtime profession talent** (up to +20%), read from your committed talents.
- What a craft returns: the AH sale (minus the 5% cut), the vendor sell price, or the disenchant value (which the README calls "provisional"). Master Chef's extra output counts for Cooking.
- For leveling, sort by **Cost - best value** with **Per skill-up** on: `(craft cost - best of AH/vendor/DE return) / chance`. A negative number means each skill point earns money.

**What it doesn't do:**
- **No route.** It ranks recipes at your *current* skill only. It won't tell you "make 12 of A, then 8 of B" and has no shopping list, so you have to re-sort as you go. The chance falls as you level, so today's top recipe can be a bad pick 5 points later.
- **Ignores the trainer cost of learning a recipe.** Unlearned recipes show their full craft cost with the learning requirement in red. It doesn't give them a cost per skill point.
- **Assumes every craft sells at today's minimum buyout.** It doesn't account for flooding the market with 20 copies, items that never sell, or deposits.
- **Its filters hide learned recipes too.** On 2026-11-24 Calliope's new Enchant Chest - Inferior Stamina didn't show until she cleared a filter. Blizzard's filter-reset X clears ForeverRecipes' Skill/Level ranges and options as well. A `/snap` with the window open lists every learned recipe whatever the filters are.
- The "AH profit" sorts rank by profit per craft and use the skill-up chance only to break ties, so they're about earning gold, not leveling.

## Built into our scripts (2026-11-24)

`tools/frdata.py` loads the addon's data tables and ports its calculations. `tools/craftplan.py` now uses them for a whole route, which the addon can't do: thresholds, reagents, output quantity, trainer and pattern costs, resale (AH after the cut, vendor, DE), Honored/Bartering vendor discounts and Working Overtime. Resale is counted by default now (`--gross` turns it off; the old `--net` is accepted and does nothing).

Decisions and findings:
- **Ranking:** a craft never counts as cheaper than `--floor` (default 10%) of its materials. Ranking by raw (cost - worth) / chance, the addon's per-skill-up sort, favours low-chance profitable recipes without limit. My first fix (profitable = free, highest chance wins) failed on Calliope's tailoring at 47 (2026-11-24): it chose 114 green Linen Reagent Bags over orange Brown Linen Robes, because the robe's 45c training cost beat a "free" known recipe. With the floor it plans 30 Brown Linen Vests + 24 Brown Linen Pants (+31s) instead of 43 Linen Belts (-21s, `--gross`).
- **Price spikes:** Brown Linen Robe was 4s 60c on the 11-24 scan after a week at 1s 30c to 1s 75c. Products are now valued at the lower of the last scan and the 7-day median.
- **Forever made some Classic whites green:** Brown Linen Pants and Brown Linen Robe are uncommon (item level 10) on Wowhead Forever, so they can be disenchanted.
- **Margins can be razor-thin:** Turtle Scale Bracers came out at 0.1% (1g 40s 40c of mats against a 1g 40s 60c sale after the cut). The plan prints the margin so these stand out.
- **Forever raised vendor sell prices on crafted gear:** Dusky Leather Armor sells to a vendor for 37s 60c (Wowhead tooltip), and the AH sits at that price (116 listed at 37s 99c on 11-24). The vendor route is risk-free, so it matters.
- **Recipes known under another spell ID:** Forever camping recipes such as Basic Campfire are 1229737 in the snapshot but 818 in ForeverRecipes. craftplan skips a learnable recipe when a known one makes the same item or has the same name.
- **Fixed:** the shopping list now expands intermediates into their reagents.
- **Fixed 2026-11-24, vendor prices:** a recorded vendor price used to beat the AH whatever it was, even a limited-stock offer: Jessara Cordell's 4 Strange Dust at 8s beat the ~1s AH, so Calliope's enchanting plan picked wands at ~33s net over dust enchants at ~16s. Now only unlimited-stock records count, and the current character's records come first (another character's price carries their reputation discount).
- **Joint plans (2026-11-25):** `craftplan.py tailoring enchanting` pools products across segments and professions: kept as is for a later craft, then disenchanted for a later craft's materials, then sold. On Calliope at 75/75 it cut the up-front cost from 13g 38s + 2g 44s (separate runs) to 11g 62s; the capes' disenchants alone cover ~52 Strange Dust and ~13 Lesser Magic Essence. ForeverRecipes excludes enchanter-made wands from disenchanting. Recipe choices are joint too: passes re-plan each profession counting the others' unmet needs at buy price (until covered) and leftovers at sale price. A first version valued every unit at buy price and oscillated (Linen Boots <-> Soft-soled Linen Boots each pass, as Lesser Magic Essence flipped between short and covered); using the value up as the plan goes fixed it. Joint result on Calliope: 10g 43s up front (vs 11g 62s), net 3g 68s (vs 3g 57s), with Enchant Bracer - Lesser Stamina on Soul Dust from her Azure Silk Hoods. Disenchanting skill requirements aren't checked.
- **Fixed 2026-12-13, DE resale pricing & `--uncap`:** `craftplan.py` used to pass raw `ah` (last local scan min buyout) instead of `ah_sell` (capped by 7-day median + TSM US avg sale) into `frdata.resale` / `de_value`, so a spiked local scan (Strange Dust 6s 23c, Dream Dust 48s, Greater Mystic Essence 1g) inflated disenchant values by 2–4x. Fixed to use `ah_sell` everywhere for DE resale. Also added `--uncap` to plan past the current profession rank cap (noting rank-training thresholds/costs).
- **Still not handled:** enchant recipes need an item to cast on (and the rod in your bags); craftplan doesn't check that. DE value only exists for items in the addon's bundled per-item table (it covers 8.5k items, which includes the crafted gear checked).

## Crafts with a cooldown (2026-12-26, client build 1.60.1.71619)

Source: wago.tools DB2 `SpellCooldowns` joined with `SpellCategories`, `SpellCategory` and `SkillLineAbility`; no profession spell uses charges or a weekly limit.
- **Enchanting: none** (0 of 273 spells).
- **Tailoring:** Mooncloth, 95 h.
- **Alchemy:** transmutes at skill 275 share one cooldown (category 310). Casting one locks the rest for the time of the one cast: Arcanite and Legionite 47 h; the essence transmutes 23 h; Elemental Fire ~10 min and Refined Scale of Onyxia 2 h (skill 300). Iron to Gold and Mithril to Truesilver (skill 225) have separate 1 h cooldowns.
- **Profit per cast** (AH scan 2026-12-26, after the 5% cut): Arcanite ~8g 20s, Legionite ~7g 80s, Earth to Life ~4g 60s, Undeath to Water ~4g, Earth to Water ~2g 50s; Mooncloth ~31g.
- **Recipes:** Arcanite 5g from Alchemist Pestlezugg (Tanaris 50.9, 27.0); Legionite ~6g 80s on the AH (drops in Mount Hyjal); Undeath to Water ~51g and Earth to Life ~58g on the AH.

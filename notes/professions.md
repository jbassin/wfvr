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
- The "AH profit" sorts rank by profit per craft and use the skill-up chance only to break ties, so they're about earning gold, not leveling.

## Built into our scripts (2026-11-24)

`tools/frdata.py` loads the addon's data tables and ports its calculations. `tools/craftplan.py` now uses them for a whole route, which the addon can't do: thresholds, reagents, output quantity, trainer and pattern costs, resale (AH after the cut, vendor, DE), Honored/Bartering vendor discounts and Working Overtime. Resale is counted by default now (`--gross` turns it off; the old `--net` is accepted and does nothing).

Decisions and findings:
- **Ranking:** a recipe that pays for itself counts as free, and among free ones the highest chance wins. Ranking by raw (cost - worth) / chance, the addon's per-skill-up sort, would favour low-chance profitable recipes without limit. Example from a simulated LW 150 -> 225: Hillman's Shoulders took 58 crafts for 5 points at a 23% margin, which is still a good gold-for-time trade if they sell (266 were listed).
- **Margins can be razor-thin:** Turtle Scale Bracers came out at 0.1% (1g 40s 40c of mats against a 1g 40s 60c sale after the cut). The plan prints the margin so these stand out.
- **Forever raised vendor sell prices on crafted gear:** Dusky Leather Armor sells to a vendor for 37s 60c (Wowhead tooltip), and the AH sits at that price (116 listed at 37s 99c on 11-24). The vendor route is risk-free, so it matters.
- **Recipes known under another spell ID:** Forever camping recipes such as Basic Campfire are 1229737 in the snapshot but 818 in ForeverRecipes. craftplan skips a learnable recipe when a known one makes the same item or has the same name.
- **Still not handled:** the shopping list says "make N" for intermediates (e.g. Cured Medium Hide) but doesn't add *their* reagents. DE value only exists for items in the addon's bundled per-item table (it covers 8.5k items, which includes the crafted gear checked).

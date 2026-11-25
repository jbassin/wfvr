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

**tools/craftplan.py vs this addon:** craftplan plans the whole route (counting trainer costs, the shopping list, what's in your bags), but its `--net` only subtracts the vendor sell price. ForeverRecipes counts AH/DE resale and profession talents, but only one step ahead. For a leveling plan use craftplan, then use ForeverRecipes in game to check whether any step's product sells for more than craftplan assumed.

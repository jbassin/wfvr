-- Export the ForeverRecipes addon's generated data tables as JSON on stdout.
-- Usage: lua5.3 tools/fr_export.lua "<path to AddOns/ForeverRecipes>"
-- Runs the addon's own Data/*.lua files against a stub `ns` namespace (like wt_export.lua),
-- then reshapes the positional rows into named fields. Read by tools/frdata.py.
local root = assert(arg[1], "pass the ForeverRecipes addon folder")

local ns = {}
local function run(path)
  local chunk, err = loadfile(root .. "/" .. path)
  if not chunk then io.stderr:write("skip " .. path .. ": " .. tostring(err) .. "\n"); return end
  local ok, e = pcall(chunk, "ForeverRecipes", ns)
  if not ok then io.stderr:write("error in " .. path .. ": " .. tostring(e) .. "\n") end
end
for _, f in ipairs({ "Disenchant", "Npcs", "Recipes", "Sources" }) do run("Data/" .. f .. ".lua") end

-- Recipes: [spell] = { skillLine, {orange, yellow, green, grey}, {reagent, qty, ...},
--                      {product, qty} | false, teachItem | false, categoryID }  (+ .meta)
local recipes = {}
for spell, row in pairs(ns.Recipes or {}) do
  local reagents = {}
  for i = 1, #row[3], 2 do reagents[#reagents + 1] = { row[3][i], row[3][i + 1] } end
  local product = row[4] and row[4][1] and { row[4][1], row[4][2] or 1 } or nil
  recipes[spell] = {
    line = row[1], th = row[2], reagents = reagents, product = product,
    teach = row[5] or nil, category = row[6], meta = ns.RecipeMeta and ns.RecipeMeta[spell],
    name = ns.RecipeNames and ns.RecipeNames[spell],
  }
end

-- Trainers: [spell] = { {npc, cost, skill}, ... }
local trainers = {}
for spell, list in pairs(ns.Trainers or {}) do
  local t = {}
  for _, r in ipairs(list) do t[#t + 1] = { npc = r[1], cost = r[2], skill = r[3] } end
  trainers[spell] = t
end

-- NPCs: [npc] = { name, faction ("A"/"H"/false), {zone, uiMapId, x, y, approximate=bool}, ... }
local npcs = {}
for id, r in pairs(ns.Npcs or {}) do
  local loc = r[3]
  npcs[id] = { name = r[1], faction = r[2] or nil,
               zone = loc and loc[1], map = loc and loc[2], x = loc and loc[3], y = loc and loc[4] }
end

local limited = {}
for spell, m in pairs(ns.SourceMeta or {}) do
  if m.limitedStockVendors then limited[spell] = m.limitedStockVendors end
end

---------------------------------------------------------------- tiny JSON encoder (as wt_export.lua)
local function isArray(t)
  local n = 0
  for k in pairs(t) do
    if type(k) ~= "number" or k < 1 or k % 1 ~= 0 then return false end
    n = n + 1
  end
  return n == #t
end

local out = {}
local function emit(s) out[#out + 1] = s end
local function enc(v)
  local t = type(v)
  if t == "nil" then emit("null")
  elseif t == "boolean" then emit(tostring(v))
  elseif t == "number" then
    if v ~= v or v == math.huge or v == -math.huge then emit("null")
    elseif math.type and math.type(v) == "integer" then emit(tostring(v))
    elseif v == math.floor(v) and math.abs(v) < 2^53 then emit(string.format("%d", v))
    else emit(string.format("%.14g", v)) end
  elseif t == "string" then
    emit('"' .. v:gsub('[%c"\\]', function(c)
      return ({ ['"'] = '\\"', ["\\"] = "\\\\", ["\n"] = "\\n", ["\t"] = "\\t", ["\r"] = "\\r" })[c]
        or string.format("\\u%04x", c:byte())
    end) .. '"')
  elseif t == "table" then
    if next(v) ~= nil and isArray(v) then
      emit("[")
      for i, x in ipairs(v) do if i > 1 then emit(",") end; enc(x) end
      emit("]")
    else
      emit("{")
      local first = true
      for k, x in pairs(v) do
        if type(x) ~= "function" then
          if not first then emit(",") end
          first = false
          enc(tostring(k)); emit(":"); enc(x)
        end
      end
      emit("}")
    end
  else emit("null") end
end

local function keys(set)
  local l = {}
  for k, v in pairs(set or {}) do if v then l[#l + 1] = k end end
  table.sort(l)
  return l
end

enc({
  recipes = recipes,
  itemNames = ns.ItemNames,
  trainers = trainers,
  automatic = keys(ns.AutomaticRecipes),
  sellers = ns.Sellers,                     -- [teachItem] = { npc, ... }
  recipeVendorCosts = ns.RecipeVendorCosts, -- [teachItem] = { [npc] = "N copper" | "N <currency>" }
  limitedStock = limited,                   -- [spell] = { [teachItem] = { [npc] = true } }
  merchantFavor = keys(ns.MerchantFavorItems),
  vendorSellers = ns.VendorSellers,         -- [reagent] = { {npc, price, stack, repFactionID, faction, factionGroup, enemyGroup, ...} }
  vendorBuy = ns.VendorBuy,
  binding = ns.RecipeItemBinding,           -- [item] = "none" | "onEquip" | "onPickup" | "onUse"
  de = {
    profiles = ns.DisenchantProfiles,       -- [profile] = { {material, chance, min, max}, ... } | false
    rules = ns.DisenchantRules,             -- { {classID, subclassID|-1, quality, minIlvl, maxIlvl, profile, ...}, ... }
    excluded = keys(ns.DisenchantExcluded),
    items = ns.DisenchantItems,             -- [item] = { profile | false }
    eligible = keys(ns.DisenchantEligible),
  },
  npcs = npcs,
})
io.write(table.concat(out))

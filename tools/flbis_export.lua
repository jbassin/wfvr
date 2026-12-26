-- Export ForeverLevelingBiS's Forever item database, random-suffix tables and
-- model stat weights as JSON on stdout.
-- Usage: lua5.3 tools/flbis_export.lua "<path to AddOns/ForeverLevelingBiS>"
-- Runs the addon's own data files against a stub `ns` namespace (like wt_export.lua).
local root = assert(arg[1], "pass the ForeverLevelingBiS addon folder")

GetLocale = function() return "enUS" end -- Data/Enchants.lua ends with a locale check
local ns = { L = setmetatable({}, { __index = function(_, k) return k end }) }
local function run(path)
  local chunk, err = loadfile(root .. "/" .. path)
  if not chunk then io.stderr:write("skip " .. path .. ": " .. tostring(err) .. "\n"); return end
  local ok, e = pcall(chunk, "ForeverLevelingBiS", ns)
  if not ok then io.stderr:write("error in " .. path .. ": " .. tostring(e) .. "\n") end
end
run("Data/Items.lua")
run("Data/Tables.lua")
run("Data/ModelWeights.lua")
run("Data/Overrides.lua")
run("Data/Enchants.lua")
run("Data/EnchantEffects.lua")
run("Racials.lua")

-- apply Overrides the way the addon does: a table replaces the listed fields, false hides
for id, o in pairs(ns.Overrides or {}) do
  if o == false then
    ns.Items[id] = nil
  elseif ns.Items[id] then
    for k, v in pairs(o) do ns.Items[id][k] = v end
  else
    ns.Items[id] = o
  end
end

local function isArray(t)
  local n = #t
  if n == 0 then return next(t) == nil end
  for k in pairs(t) do
    if type(k) ~= "number" or k < 1 or k > n or k % 1 ~= 0 then return false end
  end
  return true
end

local out = {}
local function emit(s) out[#out + 1] = s end
local function enc(v)
  local tv = type(v)
  if tv == "table" then
    if isArray(v) then
      emit("[")
      for i = 1, #v do if i > 1 then emit(",") end; enc(v[i]) end
      emit("]")
    else
      emit("{")
      local first = true
      for k, x in pairs(v) do
        if type(x) ~= "function" then
          if not first then emit(",") end
          first = false
          emit(string.format("%q", tostring(k)):gsub("\\\n", "\\n"))
          emit(":")
          enc(x)
        end
      end
      emit("}")
    end
  elseif tv == "string" then
    emit((string.format("%q", v):gsub("\\\n", "\\n")))
  elseif tv == "number" then
    if v ~= v or v == math.huge or v == -math.huge then emit("null")
    elseif math.type and math.type(v) == "integer" then emit(tostring(v))
    elseif v == math.floor(v) and math.abs(v) < 2^53 then emit(string.format("%d", v)) -- LuaJIT: no math.type
    else emit(string.format("%.6g", v)) end
  elseif tv == "boolean" then
    emit(tostring(v))
  else
    emit("null")
  end
end

enc({
  info = ns.DataInfo,
  items = ns.Items,
  suffixTrees = ns.SuffixTrees,
  suffixes = ns.Suffixes,
  suffixNames = ns.SuffixNames,
  statBudget = ns.StatBudget,
  weights = ns.ModelWeights,
  -- keyed "r<id>" so the encoder never sees a sparse array
  racials = (function() local t = {}; for id, r in pairs(ns.Racials or {}) do t["r" .. id] = r end; return t end)(),
  enchants = ns.Enchants,
  enchantEffects = ns.EnchantEffects,
})
io.write(table.concat(out))

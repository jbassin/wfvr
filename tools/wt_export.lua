-- Export WhatsTraining's Forever ("Camelot") data as JSON on stdout.
-- Usage: lua5.3 tools/wt_export.lua "<path to AddOns/WhatsTraining>"
-- Runs the addon's own data files against a stub `wt`/`ns` namespace.
local root = assert(arg[1], "pass the WhatsTraining addon folder")

tinsert = table.insert
local L = setmetatable({}, { __index = function(_, k) return k end })
local wt = { gameVersion = "forever", locale = "enUS", L = L, ClassData = {} }
function wt.forClass(token)
  wt.ClassData[token] = wt.ClassData[token] or {}
  return wt.ClassData[token]
end
local questSpells
function wt.AddQuestSpells(q) questSpells = q end
local ns = { L = L, Recipes = {} }

local function run(path, namespace)
  local chunk, err = loadfile(root .. "/" .. path)
  if not chunk then io.stderr:write("skip " .. path .. ": " .. tostring(err) .. "\n"); return end
  local ok, e = pcall(chunk, "WhatsTraining", namespace)
  if not ok then io.stderr:write("error in " .. path .. ": " .. tostring(e) .. "\n") end
end

for _, f in ipairs({ "Druid", "Hunter", "HunterPets", "Mage", "Paladin", "Priest", "Rogue", "Shaman",
                     "Warlock", "WarlockTomes", "Warrior", "QuestSpells", "TrainerFactions" }) do
  run("Classes/Camelot/" .. f .. ".lua", wt)
end
run("Classes/WeaponSkills.lua", wt)
run("Classes/Camelot/WeaponSkills.lua", wt)
for _, f in ipairs({ "Alchemy", "Blacksmithing", "Cooking", "Enchanting", "Engineering", "FirstAid", "Fishing",
                     "Herbalism", "Leatherworking", "Mining", "Skinning", "Tailoring" }) do
  run("Crafting/Recipes/Camelot/" .. f .. ".lua", ns)
end

-- QuestSpells may be stored on wt directly instead of via AddQuestSpells
questSpells = questSpells or wt.QuestSpells

local weapons = {}
for skillId, w in pairs(wt.WeaponSkills or {}) do
  weapons[skillId] = { level = w.level, cost = w.cost, classes = w.classes, trainers = w.trainers }
end

---------------------------------------------------------------- tiny JSON encoder
local function isArray(t)
  local n = 0
  for k in pairs(t) do
    if type(k) ~= "number" or k < 1 or k % 1 ~= 0 then return false end
    n = n + 1
  end
  return n == #t
end

local function enc(v)
  local t = type(v)
  if t == "nil" then return "null" end
  if t == "boolean" then return tostring(v) end
  if t == "number" then
    if v ~= v or v == math.huge or v == -math.huge then return "null" end
    return (math.type and math.type(v) == "integer") and tostring(v) or string.format("%.14g", v)
  end
  if t == "string" then
    return '"' .. v:gsub('[%c"\\]', function(c)
      return ({ ['"'] = '\\"', ["\\"] = "\\\\", ["\n"] = "\\n", ["\t"] = "\\t", ["\r"] = "\\r" })[c]
        or string.format("\\u%04x", c:byte())
    end) .. '"'
  end
  if t == "table" then
    local out = {}
    if next(v) ~= nil and isArray(v) then
      for _, x in ipairs(v) do out[#out + 1] = enc(x) end
      return "[" .. table.concat(out, ",") .. "]"
    end
    for k, x in pairs(v) do
      if type(x) ~= "function" then out[#out + 1] = enc(tostring(k)) .. ":" .. enc(x) end
    end
    return "{" .. table.concat(out, ",") .. "}"
  end
  return "null" -- functions, userdata
end

local classes = {}
for token, data in pairs(wt.ClassData) do
  classes[token] = {
    spellsByLevel = data.spellsByLevel,
    petAbilityIds = data.petAbilityIds,
    tomesByLevel = data.tomesByLevel,
  }
end

io.write(enc({ classes = classes, questSpells = questSpells, weapons = weapons, recipes = ns.Recipes }))

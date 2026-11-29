-- Usage: lua5.3 tools/test_catalog.lua addon/ClaudeSnapshot
-- Smoke test for Catalog.lua (vendor/trainer capture, name resolution) against a stubbed WoW API.
local dir = assert(arg[1])
local handlers
function CreateFrame() return { RegisterEvent=function() end, SetScript=function(_,_,h) handlers=h end } end
local pending = {}
C_Timer = { After=function(_, fn) table.insert(pending, fn) end, NewTicker=function() end }
local function flush() while #pending > 0 do table.remove(pending, 1)() end end
SlashCmdList = {}
date = os.date; time = os.time
function strsplit(sep, s) local out = {} for p in (s .. sep):gmatch("(.-)" .. sep:gsub("%-", "%%-")) do out[#out+1] = p end return (table.unpack or unpack)(out) end
function UnitName(u) return u == "npc" and "Woo Ping" or "Jubal" end
function UnitGUID() return "Creature-0-1-2-3-11867-0000" end
function GetRealmName() return "Bell" end
function UnitLevel() return 14 end
function GetBuildInfo() return "1.60.1", "70959" end
function GetRealZoneText() return "Stormwind City" end
function GetSubZoneText() return "Trade District" end
C_Map = { GetBestMapForUnit=function() return 1453 end,
  GetPlayerMapPosition=function() return { GetXY=function() return 0.639, 0.691 end } end }
-- merchant
function GetMerchantNumItems() return 2 end
function GetMerchantItemLink(i) return "|Hitem:" .. (2514 + i) .. "|h[Arrow " .. i .. "]|h" end
function GetMerchantItemID(i) return 2514 + i end
function GetMerchantItemInfo(i) return "Arrow " .. i, nil, 10 * i, 200, -1, true, true, false end
-- trainer
local filters = { available = 1, unavailable = 0, used = 0 }
function GetTrainerServiceTypeFilter(f) return filters[f] == 1 end
function SetTrainerServiceTypeFilter(f, v) filters[f] = v end
local services = {
  { "Weapons", nil, "header" },
  { "Staves", "", "available", 1000, 1 },
  { "Polearms", "", "unavailable", 10000, 20 },
}
function GetNumTrainerServices()
  -- only "available" rows are visible unless the filters were opened up
  return (filters.unavailable == 1) and #services or 2
end
function GetTrainerServiceInfo(i) local s = services[i] return s[1], s[2], s[3] end
function GetTrainerServiceCost(i) return services[i][4] end
function GetTrainerServiceLevelReq(i) return services[i][5] end
function GetTrainerServiceSkillReq() return nil end
-- spells
ns = {}
C_Spell = { GetSpellInfo=function(id) return { name = "Spell" .. id } end, GetSpellSubtext=function() return "Rank 1" end }
C_Item = { GetItemNameByID=function(id) return "Item" .. id end, RequestLoadItemDataByID=function() end }

local function load(name) assert(loadfile(dir .. "/" .. name))("ClaudeSnapshot", ns) end
load("Ids.lua")
load("ClaudeSnapshot.lua")
local mainHandlers = handlers
load("Catalog.lua")
ClaudeSnapshotDB = {} -- saved variables replace the global after load

handlers(nil, "MERCHANT_SHOW"); flush()
handlers(nil, "TRAINER_SHOW"); flush()
handlers(nil, "PLAYER_ENTERING_WORLD"); flush()

-- Beast Training: trainer window with no NPC, trainer type Pet
Enum = { TrainerType = { Pet = 2 } }
C_Trainer = { GetTrainerType=function() return 2 end }
function UnitExists(u) return u == "pet" end
local realGuid = UnitGUID
UnitGUID = function() return nil end
services = { { "Claw", "Rank 2", "available", 0, 8 }, { "Growl", "Rank 2", "used", 0, 10 } }
-- swap the services table the stubs read
function GetTrainerServiceInfo(i) local s = services[i] return s[1], s[2], s[3] end
function GetTrainerServiceCost(i) return services[i][4] end
function GetTrainerServiceLevelReq(i) return services[i][5] end
function GetNumTrainerServices() return #services end
handlers(nil, "TRAINER_SHOW"); flush()
UnitGUID = realGuid
local bt = ClaudeSnapshotDB["Jubal-Bell"].beastTraining
print("beast training:", #bt.services, bt.services[1].name, bt.services[1].rank, bt.pet)

local v = ClaudeSnapshotDB._vendors[11867]
print("vendor:", v.name, v.zone, v.x, v.y, #v.items, v.items[2].name, v.items[2].price)
local t = ClaudeSnapshotDB._trainers[11867].byChar["Jubal-Bell"]
print("trainer services:", #t.services, t.services[2].name, t.services[2].status, t.services[2].level, t.services[2].cost)
print("filters restored:", filters.unavailable == 0 and filters.used == 0)
local n = 0 for _ in pairs(ClaudeSnapshotDB._spellNames) do n = n + 1 end
local m = 0 for _ in pairs(ClaudeSnapshotDB._itemNames) do m = m + 1 end
print("spell names:", n, "of", #ns.spellIds, "item names:", m, "of", #ns.itemIds)

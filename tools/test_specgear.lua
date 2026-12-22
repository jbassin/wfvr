-- Usage: lua5.3 tools/test_specgear.lua   (luajit on the Mac)
-- Smoke test for addon/SpecGear against a stubbed WoW API.
local onEvent, timers, out, used, group, combat, useFails
local sets
local function reset(db)
  timers, out, used, group, combat, useFails = {}, {}, {}, 1, false, 0
  sets = { [0] = { "Shadow", true, 0 }, [3] = { "Holy", false, 0 } }
  SpecGearDB, SlashCmdList = db, {}
  dofile("addon/SpecGear/SpecGear.lua")
  onEvent(nil, "PLAYER_LOGIN")
end
function print(s) out[#out + 1] = s end
function CreateFrame() return { RegisterEvent = function() end, SetScript = function(_, _, h) onEvent = h end } end
function InCombatLockdown() return combat end
C_Timer = { After = function(_, fn) timers[#timers + 1] = fn end }
C_SpecializationInfo = { GetActiveSpecGroup = function() return group end }
C_EquipmentSet = {
  GetEquipmentSetIDs = function() local t = {} for id in pairs(sets) do t[#t + 1] = id end return t end,
  GetEquipmentSetInfo = function(id) local s = sets[id] if s then return s[1], 1, id, s[2], 16, 0, 0, s[3], 0 end end,
  UseEquipmentSet = function(id)
    if useFails > 0 then useFails = useFails - 1 return false end
    used[#used + 1] = id
    for k, s in pairs(sets) do s[2] = k == id end
    return true
  end,
}
local function run() while #timers > 0 do table.remove(timers, 1)() end end
local function switch(g) group = g onEvent(nil, "ACTIVE_TALENT_GROUP_CHANGED") end
local function said(p) for _, s in ipairs(out) do if s:find(p, 1, true) then return true end end end

-- linking: case-insensitive, stored under the current spec, unknown names refused
reset(nil)
SlashCmdList.SPECGEAR(" shadow ") assert(SpecGearDB[1] == "Shadow")
group = 2 SlashCmdList.SPECGEAR("Holy") assert(SpecGearDB[2] == "Holy" and SpecGearDB[1] == "Shadow")
SlashCmdList.SPECGEAR("Fishing") assert(SpecGearDB[2] == "Holy" and said("no gear set called Fishing"))
SlashCmdList.SPECGEAR("") assert(said("spec 2: Holy (active)"))
SlashCmdList.SPECGEAR("off") assert(SpecGearDB[2] == nil and SpecGearDB[1] == "Shadow")

local both = function() return { "Shadow", "Holy" } end
-- switching there and back equips each once; repeat events do nothing
reset(both()) switch(2) switch(2) run() switch(1) run()
assert(#used == 2 and used[1] == 3 and used[2] == 0)
-- a talent event without a spec change, or with the set already on, does nothing
reset(both()) switch(1) run() assert(#used == 0)
reset(both()) sets[0][2], sets[3][2] = false, true switch(2) run() assert(#used == 0)
-- a spec with no link leaves gear alone
reset({ "Shadow" }) switch(2) run() assert(#used == 0 and #out == 0)
-- switching twice quickly only equips the final spec's set
reset(both()) sets[0][2] = false switch(2) switch(1) run() assert(#used == 1 and used[1] == 0)
-- combat: waits, then equips once
reset(both()) combat = true switch(2) run() assert(#used == 0 and said("after combat"))
combat = false onEvent(nil, "PLAYER_REGEN_ENABLED") run() onEvent(nil, "PLAYER_REGEN_ENABLED") run()
assert(#used == 1 and used[1] == 3)
-- refused swaps are retried, then reported
reset(both()) useFails = 2 switch(2) run() assert(#used == 1)
reset(both()) useFails = 9 switch(2) run() assert(#used == 0 and said("couldn't equip Holy"))
-- missing items and deleted sets are reported
reset(both()) sets[3][3] = 2 switch(2) run() assert(said("2 of its items"))
reset(both()) sets[3] = nil switch(2) run() assert(#used == 0 and said("no gear set called Holy any more"))
io.write("specgear ok\n")

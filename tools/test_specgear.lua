-- Usage: lua5.3 tools/test_specgear.lua   (luajit on the Mac)
-- Smoke test for addon/SpecGear against a stubbed WoW API.
local onEvent, timers, out, used, group, combat, useFails
local sets
-- action bar stub: a slot holds { kind, id, text }; pickups go to the cursor
local slots, cursor, cantPlace = {}, nil, {}
local RANKS = { [100] = "Flash Heal", [101] = "Flash Heal", [200] = "Silence", [300] = "Greater Heal" }
local top = { ["Flash Heal"] = 100, Silence = 200, ["Greater Heal"] = 300 }
local macros = { "Shoot", "Stop" }
local known = { [100] = true, [200] = true, [300] = true }
function GetActionInfo(s) local a = slots[s] if a then return a[1], a[2] end end
function GetCursorInfo() return cursor and cursor[1] end
function ClearCursor() cursor = nil end
function PickupAction(s) cursor, slots[s] = slots[s], nil end
function PlaceAction(s) assert(not combat and cursor) if not cantPlace[s] then slots[s], cursor = cursor, slots[s] end end
function GetMacroIndexByName(n) for i, m in ipairs(macros) do if m == n then return i end end return 0 end
function PickupMacro(i) cursor = { "macro", i, macros[i] } end
C_ActionBar = { GetActionText = function(s) return slots[s][3] end,
  IsHighestSpellRank = function(id) return top[RANKS[id]] == id end }
C_Spell = { GetSpellName = function(id) return RANKS[id] end,
  GetSpellIDForSpellIdentifier = function(n) return top[n] end,
  PickupSpell = function(id) if known[id] then cursor = { "spell", id } end end }
C_Item = { PickupItem = function(id) cursor = { "item", id } end }
C_MountJournal = { GetMountInfoByID = function() end }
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
SlashCmdList.SPECGEAR("") assert(said("spec 2: Holy, bars not saved (active)"))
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

-- action bars: save, notice after a switch, exact restore
local cmd = function(m) SlashCmdList.SPECGEAR(m) end
local function good() slots = { [1] = { "spell", 100 }, [2] = { "spell", 200 }, [3] = { "spell", 300 }, [4] = { "macro", 1, "Shoot" }, [5] = { "item", 9 }, [180] = { "spell", 200 } } end
local function isGood() return slots[1][2] == 100 and slots[2][2] == 200 and slots[3][2] == 300 and slots[4][3] == "Shoot" and slots[5][2] == 9 and slots[180][2] == 200 and slots[6] == nil end
reset({}) good() run() assert(#out == 0) -- nothing saved: silent
cmd("save") assert(said("saved 6 action buttons for spec 1") and not SpecGearDB.bars[2])
switch(2) run() switch(1) run() assert(not said("differ")) -- unchanged: silent
-- moved, duplicated, added and missing buttons are only reported, then put back
switch(2) run()
slots[1], slots[3], slots[2], slots[4] = { "spell", 200 }, { "spell", 100 }, { "spell", 300 }, nil
switch(1) run() assert(said("4 action buttons differ") and slots[1][2] == 200 and not said("removed extra"))
cmd("Restore") assert(isGood() and cursor == nil and said("put back 4") and not said("couldn't fix"))
-- login checks too; the message names the choice, nothing moves
local db = SpecGearDB
reset(db) slots[6] = { "item", 9 } run() assert(said("1 action buttons differ") and slots[6])
cmd("restore") assert(isGood())
-- a newly trained rank isn't damage, and is what a restore places
top["Flash Heal"], known[101] = 101, true
reset(db) slots[1] = { "spell", 101 } run() assert(not said("differ"))
slots[1] = nil cmd("restore") assert(slots[1][2] == 101)
top["Flash Heal"] = 100
-- a lower rank saved on purpose stays that rank
reset({}) good() slots[1] = { "spell", 101 } cmd("save") slots[1] = nil cmd("restore") assert(slots[1][2] == 101)
-- combat: the check waits, restore refuses; a full cursor refuses too
reset({}) good() cmd("save") slots[1], combat = nil, true switch(2) switch(1) run() assert(not said("differ"))
cmd("restore") assert(said("in combat") and slots[1] == nil)
combat = false onEvent(nil, "PLAYER_REGEN_ENABLED") run() assert(said("1 action buttons differ"))
cursor = { "item", 9 } cmd("restore") assert(said("cursor") and slots[1] == nil) cursor = nil
-- what can't be put back is named; unknown kinds are left alone
macros[1] = "Renamed" slots[4], cantPlace[5], slots[5] = nil, true, nil slots[6] = { "flyout", 7 }
cmd("restore") assert(said("slot 4 (Shoot)") and said("slot 5 (item)") and said("slot 6 (should be empty)") and slots[6][1] == "flyout" and slots[1][2] == 100)
-- wiped bars can't overwrite a good copy
slots = {} cmd("save") assert(said("nothing was saved") and SpecGearDB.bars[1][1])
-- the game's extra copies after a switch are undone, over an empty or a used slot
macros[1], cantPlace[5] = "Shoot", nil
reset({}) good() cmd("save") switch(2) run()
slots[6], slots[7], slots[5] = { "spell", 100 }, { "spell", 200 }, { "spell", 300 }
switch(1) run() assert(isGood() and slots[7] == nil and said("Greater Heal, Flash Heal, Silence") and not said("differ"))
-- not at login, and in combat only once it ends
db = SpecGearDB
reset(db) slots[6] = { "spell", 100 } run() assert(slots[6] and said("1 action buttons differ"))
switch(2) run() combat = true switch(1) run() assert(slots[6])
combat = false onEvent(nil, "PLAYER_REGEN_ENABLED") run() assert(isGood())
-- a copy you saved yourself stays
slots[6] = { "spell", 100 } cmd("save") switch(2) run() switch(1) run() assert(slots[6])
io.write("specgear ok\n")

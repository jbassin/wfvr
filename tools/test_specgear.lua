-- Usage: lua5.3 tools/test_specgear.lua   (luajit on the Mac)
-- Smoke test for addon/SpecGear against a stubbed WoW API.
local onEvent, timers, out, used, group, combat, useFails
local sets
-- gear stub: an item is { id, guid }; sets[i].items is slot -> item
local worn, bags, locked, ignore, creates
-- action bar stub: a slot holds { kind, id, text }; pickups go to the cursor
local slots, cursor, cantPlace = {}, nil, {}
local known
local RANKS = { [100] = "Flash Heal", [101] = "Flash Heal", [102] = "Flash Heal", [200] = "Silence", [300] = "Greater Heal" }
local top = { ["Flash Heal"] = 100, Silence = 200, ["Greater Heal"] = 300 }
SUBTEXT = { [100] = "Rank 1", [101] = "Rank 2", [102] = "Rank 3" }
local macros = { "Shoot", "Stop" }
-- the spellbook lists every known rank
local function book() local t = {} for _, id in ipairs({ 100, 101, 102, 200, 300 }) do if known[id] then t[#t + 1] = id end end return t end
Enum = { SpellBookSpellBank = { Player = 0 }, SpellBookItemType = { Spell = 1 } }
C_SpellBook = { GetNumSpellBookSkillLines = function() return 1 end,
  GetSpellBookSkillLineInfo = function() return { itemIndexOffset = 0, numSpellBookItems = #book() } end,
  GetSpellBookItemType = function() return 1 end, IsSpellBookItemPassive = function() return false end,
  IsSpellBookItemLowRank = function(i) local id = book()[i] return top[RANKS[id]] ~= id end,
  GetSpellBookItemInfo = function(i) local id = book()[i] return { spellID = id, name = RANKS[id] } end }
known = { [100] = true, [200] = true, [300] = true }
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
  GetSpellSubtext = function(id) return SUBTEXT[id] end,
  PickupSpell = function(id) if known[id] then cursor = { "spell", id } end end }
local function at(loc) if loc[1] then return bags[loc[2]] end return worn[loc[2]] end
C_Item = { PickupItem = function(id) cursor = { "item", id } end,
  DoesItemExist = function(loc) return at(loc) ~= nil end, GetItemGUID = function(loc) return at(loc)[2] end,
  GetItemNameByID = function(id) return "Item" .. id end }
ItemLocation = { CreateFromBagAndSlot = function(_, b, s) return { b, s } end, CreateFromEquipmentSlot = function(_, s) return { nil, s } end }
-- one bag of 6 slots; places are slot (worn) or 1000 + slot (bag)
function EquipmentManager_GetLocationData(p) return { isPlayer = true, isBags = p > 1000, bag = 0, slot = p % 1000 } end
MAX_EQUIPMENT_SETS_PER_PLAYER = 10
function GetInventoryItemID(_, s) return worn[s] and worn[s][1] end
function IsInventoryItemLocked(s) return locked[s] or false end
local hand -- { table, slot } the picked-up item came from; a swap lands at the end of the pass
local moves = {}
local function pick(t, s)
  if hand then moves[#moves + 1] = { hand, { t, s } } if t == worn then locked[s] = true end if hand[1] == worn then locked[hand[2]] = true end hand = nil
  elseif t[s] then hand = { t, s } end
end
local function land()
  for _, m in ipairs(moves) do local a, b = m[1], m[2] a[1][a[2]], b[1][b[2]] = b[1][b[2]], a[1][a[2]] end
  moves, locked = {}, {}
  if worn[16] and worn[16][1] == 500 and worn[17] then for s = 1, 6 do if not bags[s] then bags[s], worn[17] = worn[17], nil break end end end
end
function PickupInventoryItem(s) assert(not combat) pick(worn, s) end
C_PaperDollInfo = { CursorCanGoInSlot = function() return true end }
C_Container = {
  GetContainerNumSlots = function(b) return b == 0 and 6 or 0 end,
  GetContainerItemID = function(b, s) return b == 0 and bags[s] and bags[s][1] or nil end,
  GetContainerItemInfo = function(_, s) return bags[s] and { isLocked = false } end,
  GetContainerNumFreeSlots = function() return 0, 0 end,
  GetContainerFreeSlots = function(b) local t = {} if b == 0 then for s = 1, 6 do if not bags[s] then t[#t + 1] = s end end end return t end,
  PickupContainerItem = function(_, s) assert(not combat) pick(bags, s) end,
}
C_MountJournal = { GetMountInfoByID = function() end }
local function reset(db)
  timers, out, used, group, combat, useFails = {}, {}, {}, 1, false, 0
  worn, bags, locked, ignore, creates = {}, {}, {}, {}, 0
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
  GetNumEquipmentSets = function() local n = 0 for _ in pairs(sets) do n = n + 1 end return n end,
  GetItemIDs = function(id) local t = {} for s, i in pairs(sets[id].items or {}) do t[s] = i[1] end return t end,
  GetIgnoredSlots = function(id) return sets[id].ignored or {} end,
  GetItemLocations = function(id)
    local t = {}
    for s, i in pairs(sets[id].items or {}) do
      t[s] = -1
      for w, x in pairs(worn) do if x[2] == i[2] then t[s] = w end end
      for b, x in pairs(bags) do if x[2] == i[2] then t[s] = 1000 + b end end
    end
    return t
  end,
  IsSlotIgnoredForSave = function(s) return ignore[s] or false end,
  IgnoreSlotForSave = function(s) ignore[s] = true end,
  UnignoreSlotForSave = function(s) ignore[s] = nil end,
  CreateEquipmentSet = function(name, icon)
    assert(not combat and icon == 1) creates = creates + 1
    local set = { name, true, 0, items = {}, ignored = {} }
    for s = 1, 19 do if ignore[s] then set.ignored[s] = true elseif worn[s] then set.items[s] = worn[s] end end
    sets[7] = set
    onEvent(nil, "EQUIPMENT_SETS_CHANGED")
  end,
  UseEquipmentSet = function(id)
    if useFails > 0 then useFails = useFails - 1 return false end
    used[#used + 1] = id
    for k, s in pairs(sets) do s[2] = k == id end
    return true
  end,
}
local function run() while #timers > 0 do table.remove(timers, 1)() land() end end
local function switch(g) group = g onEvent(nil, "ACTIVE_TALENT_GROUP_CHANGED") end
local function said(p) for _, s in ipairs(out) do if s:find(p, 1, true) then return true end end end

-- linking: case-insensitive, stored under the current spec, unknown names refused
reset(nil)
SlashCmdList.SPECGEAR(" shadow ") assert(SpecGearDB[1] == "Shadow")
group = 2 SlashCmdList.SPECGEAR("Holy") assert(SpecGearDB[2] == "Holy" and SpecGearDB[1] == "Shadow")
SlashCmdList.SPECGEAR("Fishing") assert(SpecGearDB[2] == "Holy" and said("no gear set called Fishing"))
SlashCmdList.SPECGEAR("") assert(said("spec 2: Holy, set OK, no copy, bars not saved (active)"))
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

-- ranks trained in the other spec reach this one's bars on the next switch
local function train(id) top["Flash Heal"], known[id] = id, true end
local function untrain() top["Flash Heal"], known[101], known[102] = 100, nil, nil end
reset({}) good() cmd("save") switch(2) run() train(101) switch(1) run()
assert(slots[1][2] == 101 and cursor == nil and said("newest rank on the bars: Flash Heal.") and not said("differ"))
switch(2) run() train(102) switch(1) run() assert(slots[1][2] == 102) -- again, without a new save
untrain()
-- a lower rank stays, saved or placed since the save
reset({}) good() train(101) cmd("save") slots[1] = { "spell", 100 } switch(2) run() train(102) switch(1) run()
assert(slots[1][2] == 100 and not said("newest rank"))
cmd("save") switch(2) run() switch(1) run() assert(slots[1][2] == 100)
untrain()
-- nothing moves at login; in combat it waits
reset({}) good() cmd("save") train(101) db = SpecGearDB reset(db) run() assert(slots[1][2] == 100)
switch(2) run() combat = true switch(1) run() assert(slots[1][2] == 100)
combat = false onEvent(nil, "PLAYER_REGEN_ENABLED") run() assert(slots[1][2] == 101)
untrain()
-- /specgear upgrade: works with nothing saved, and on buttons added since
reset({}) good() train(101) cmd("upgrade") assert(slots[1][2] == 101 and said("newest rank on the bars: Flash Heal."))
cmd("save") slots[6] = { "spell", 100 } cmd("Upgrade") assert(slots[6][2] == 101 and slots[2][2] == 200 and slots[4][3] == "Shoot")
cmd("upgrade") assert(said("no old ranks"))
-- a lower rank you saved stays; combat and a full cursor refuse
slots[1] = { "spell", 100 } cmd("save") cmd("upgrade") assert(slots[1][2] == 100)
slots[6], combat = { "spell", 100 }, true cmd("upgrade") assert(said("in combat") and slots[6][2] == 100)
combat, cursor = false, { "item", 9 } cmd("upgrade") assert(said("cursor") and slots[6][2] == 100 and cursor) cursor = nil
untrain()

-- lost sets: gear goes on from SpecGear's copy and the set is saved again
local H, S, neck = { 11, "h" }, { 10, "s" }, { 20, "n" }
local r1, r2 = { 30, "r1" }, { 30, "r2" } -- two rings with the same item ID
local staff, sword, orb, trinket = { 500, "st" }, { 501, "sw" }, { 502, "or" }, { 40, "t" }
local function geared()
  reset(both())
  -- slot 2+ only: the stub's place numbers for worn slot 1 look like "ignored"
  worn = { [3] = S, [2] = neck, [11] = r1, [12] = r2, [16] = sword, [17] = orb, [13] = trinket }
  bags = { [1] = H, [2] = staff }
  sets[0].items = { [3] = S, [2] = neck, [11] = r1, [12] = r2, [16] = sword, [17] = orb }
  sets[0].ignored = { [13] = true }
  sets[3].items = { [3] = H, [2] = neck, [11] = r2, [12] = r1, [16] = staff }
  sets[3].ignored = { [13] = true }
  run() -- the login copy
  assert(SpecGearDB.sets.holy.items[3].guid == "h" and SpecGearDB.sets.shadow.items[11].guid == "r1")
end
local function holyOn() return worn[3] == H and worn[2] == neck and worn[11] == r2 and worn[12] == r1 and worn[16] == staff and worn[17] == nil and worn[13] == trinket end
geared() sets = {} ignore = { [5] = true } switch(2) run()
assert(holyOn() and creates == 1 and sets[7][1] == "Holy" and sets[7].ignored[13] and not sets[7].ignored[5])
assert(said("lost your Holy set") and said("saved in the Equipment Manager again") and ignore[5] and not ignore[13])
cmd("") assert(said("spec 1: Shadow, SET LOST BY THE GAME, copy kept") and said("spec 2: Holy, set OK, copy kept"))
-- and back again
sets = {} switch(1) run()
assert(worn[3] == S and worn[11] == r1 and worn[12] == r2 and worn[16] == sword and worn[17] == orb and creates == 2)
-- copies survive a relog with the sets gone
geared() local kept = SpecGearDB reset(kept) sets = {} worn, bags = { [3] = S, [2] = neck, [11] = r1, [12] = r2, [16] = staff }, { [1] = H }
run() switch(2) run() assert(worn[3] == H and worn[11] == r2 and creates == 1)
-- a set the game still has is used as before
geared() switch(2) run() assert(#used == 1 and used[1] == 3 and creates == 0)
-- combat at the start, and partway through
geared() sets = {} combat = true switch(2) run() assert(worn[3] == S and said("after combat"))
combat = false onEvent(nil, "PLAYER_REGEN_ENABLED") run() assert(holyOn() and creates == 1)
geared() sets = {} switch(2) table.remove(timers, 1)() land() combat = true run() assert(said("will finish putting on Holy") and creates == 0)
combat = false onEvent(nil, "PLAYER_REGEN_ENABLED") run() assert(holyOn() and creates == 1)
-- switching back at once leaves you in the last spec's gear
geared() sets = {} switch(2) switch(1) run() assert(worn[3] == S and worn[16] == sword and SpecGearDB[1] == "Shadow")
-- a sold item is named, the rest goes on, and the wrong set isn't saved
geared() sets = {} bags[1] = nil switch(2) run()
assert(said("except for Item11") and worn[16] == staff and creates == 0 and SpecGearDB.sets.holy.items[3].id == 11)
-- the same item with a new identity will do
geared() sets = {} bags[1] = { 11, "other" } switch(2) run() assert(worn[3][2] == "other" and creates == 1)
-- an extra piece where the set has an empty slot comes off
geared() worn[5] = { 60, "x" } sets = {} switch(2) run() assert(worn[5] == nil and creates == 1)
-- full bags with nowhere to put it: gives up and says so
geared() worn[5] = { 60, "x" } for s = 1, 6 do bags[s] = bags[s] or { 90 + s, "junk" .. s } end sets = {} switch(2) run()
assert(said("Are your bags full") and creates == 0)
-- no room for another set
geared() sets = {} for i = 20, 29 do sets[i] = { "x" .. i, false, 0 } end switch(2) run() assert(creates == 0 and said("no room") and holyOn())
-- saving over a set updates the copy; an emptied one doesn't
geared() sets[3].items[3] = S onEvent(nil, "EQUIPMENT_SETS_CHANGED") run() assert(SpecGearDB.sets.holy.items[3].guid == "s")
sets[3].items = {} onEvent(nil, "EQUIPMENT_SETS_CHANGED") run() assert(SpecGearDB.sets.holy.items[3].guid == "s")
io.write("specgear ok\n")

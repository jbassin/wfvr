-- Smoke & logic test for addon/SmartDrink/SmartDrink.lua against a stubbed WoW API.
-- Run: lua5.3 tools/test_smartdrink.lua addon/SmartDrink/SmartDrink.lua

local path = arg[1] or "addon/SmartDrink/SmartDrink.lua"

local state = {
    level = 45,
    inCombat = false,
    bags = {},
    macros = {},
    numAccountMacros = 0,
    editCount = 0,
    createCount = 0,
    printed = {},
}

local handlers = {}
local registered = {}

function CreateFrame()
    return {
        RegisterEvent = function(_, ev) registered[ev] = true end,
        SetScript = function(_, name, fn) handlers[name] = fn end,
    }
end

function UnitLevel() return state.level end
function InCombatLockdown() return state.inCombat end

C_Item = {
    GetItemCount = function(id) return state.bags[id] or 0 end,
    IsItemDataCachedByID = function() return true end,
    RequestLoadItemDataByID = function() end,
}

function GetMacroInfo(name)
    local m = state.macros[name]
    if not m then return nil end
    return m.name, m.icon, m.body
end

function GetNumMacros()
    return state.numAccountMacros, 0
end

function CreateMacro(name, icon, body)
    state.createCount = state.createCount + 1
    state.numAccountMacros = state.numAccountMacros + 1
    state.macros[name] = { name = name, icon = icon, body = body }
    return state.numAccountMacros
end

function EditMacro(name, newName, icon, body)
    local m = state.macros[name]
    assert(m, "EditMacro on missing macro " .. tostring(name))
    state.editCount = state.editCount + 1
    if newName then m.name = newName end
    if icon then m.icon = icon end
    if body then m.body = body end
    return 1
end

SlashCmdList = {}
local realPrint = print
function print(msg)
    state.printed[#state.printed + 1] = msg
end

local chunk, err = loadfile(path)
assert(chunk, err)
chunk("SmartDrink")

local function fire(ev, arg1)
    assert(registered[ev], "Event not registered: " .. ev)
    handlers.OnEvent(nil, ev, arg1)
end

local function expectBody(expected, label)
    local m = state.macros["Drink"]
    assert(m, label .. ": Drink macro missing")
    assert(m.body == expected, string.format("%s:\n  got:      %q\n  expected: %q", label, m.body, expected))
end

-- 1. Login at 45 with Moonberry Juice only (Calliope's current bag state)
state.bags = { [1645] = 14 }
fire("PLAYER_LOGIN")
assert(state.createCount == 1, "should create macro once")
assert(state.macros["Drink"].icon == "INV_MISC_QUESTIONMARK", "should use question-mark icon")
expectBody("#showtooltip\n/use item:1645", "fallback to Moonberry Juice")

-- 2. Repeated BAG_UPDATE_DELAYED with no change should NOT call EditMacro
local editsBefore = state.editCount
fire("BAG_UPDATE_DELAYED")
assert(state.editCount == editsBefore, "should skip redundant EditMacro")

-- 3. Carrying level 55 mage water at level 45 should skip it and drink usable water
state.bags = { [8079] = 20, [231778] = 20, [1645] = 14 }
fire("BAG_UPDATE_DELAYED")
expectBody("#showtooltip\n/use item:1645", "skip lvl 55 conjured water at lvl 45")

-- 4. Getting lvl 35 Conjured Mineral Water while holding lvl 45 Morning Glory Dew -> prefers mage water
state.bags = { [8077] = 10, [8766] = 20, [1645] = 14 }
fire("BAG_UPDATE_DELAYED")
expectBody("#showtooltip\n/use item:8077", "prefer mage water over regular water")

-- 5. Getting lvl 45 Conjured Sparkling Water -> picks highest usable mage water
state.bags = { [8078] = 20, [8077] = 10, [8766] = 20 }
fire("BAG_UPDATE_DELAYED")
expectBody("#showtooltip\n/use item:8078", "pick highest usable mage water")

-- 6. Running out of all mage water -> falls back to highest regular water (Morning Glory Dew)
state.bags = { [8766] = 20, [1645] = 14 }
fire("BAG_UPDATE_DELAYED")
expectBody("#showtooltip\n/use item:8766", "fall back to highest regular water")

-- 7. Bag change during combat defers until PLAYER_REGEN_ENABLED
state.inCombat = true
state.bags = { [8078] = 5, [8766] = 20 }
fire("BAG_UPDATE_DELAYED")
expectBody("#showtooltip\n/use item:8766", "must not EditMacro in combat")
state.inCombat = false
fire("PLAYER_REGEN_ENABLED")
expectBody("#showtooltip\n/use item:8078", "must flush pending update after combat")

-- 8. Leveling up to 55 unlocks Forever Rank 8 Mountain Spring Water (even if UnitLevel lags)
state.bags = { [231778] = 20, [8079] = 20, [8078] = 5 }
fire("PLAYER_LEVEL_UP", 55)
expectBody("#showtooltip\n/use item:231778", "PLAYER_LEVEL_UP unlocks Mountain Spring Water")

-- 9. No water in bags -> level-appropriate greyed-out fallback
state.level = 55
state.bags = {}
fire("BAG_UPDATE_DELAYED")
expectBody("#showtooltip\n/use item:8766", "empty bags fallback at 55 -> Morning Glory Dew")

-- 10. Slash command works
state.printed = {}
SlashCmdList["SMARTDRINK"]("")
assert(#state.printed == 1 and state.printed[1]:find("No usable water"), "slash command status output")

realPrint("SmartDrink tests passed (10/10).")

-- SmartDrink: keeps an account-wide "Drink" macro updated to your highest
-- usable conjured mage water, or if you have none, your highest usable regular
-- water.
--
-- Item IDs, level requirements, and mana values verified from WoW Forever
-- (1.60.1) tooltips / warcraftdb.

local ADDON_NAME = ...

local MACRO_NAME = "Drink"
local MACRO_ICON = "INV_MISC_QUESTIONMARK"
local MAX_ACCOUNT_MACROS = 120

-- Priority 1: Conjured mage waters, highest mana/level first.
local MAGE_WATERS = {
    { id = 231778, level = 55, name = "Mountain Spring Water" },    -- 6133 mana (Forever Rank 8)
    { id = 8079,   level = 55, name = "Conjured Crystal Water" },   -- 5048 mana (Rank 7)
    { id = 8078,   level = 45, name = "Conjured Sparkling Water" }, -- 3525 mana (Rank 6)
    { id = 8077,   level = 35, name = "Conjured Mineral Water" },   -- 2394 mana (Rank 5)
    { id = 3772,   level = 25, name = "Conjured Spring Water" },    -- 1679 mana (Rank 4)
    { id = 2136,   level = 15, name = "Conjured Purified Water" },  -- 1046 mana (Rank 3)
    { id = 2288,   level = 5,  name = "Conjured Fresh Water" },     -- 546 mana (Rank 2)
    { id = 5350,   level = 1,  name = "Conjured Water" },           -- 191 mana (Rank 1)
}

-- Priority 2: Non-conjured pure drinks, highest mana/level first.
-- Excludes Well Fed buff teas (Peace/Royal/Root/Triage/Sunny/Sage's/Goldthorn Tea).
local REGULAR_WATERS = {
    { id = 18300,  level = 55, name = "Hyjal Nectar" },                 -- 5048 mana
    { id = 19318,  level = 55, name = "Bottled Alterac Spring Water" }, -- 4240 mana + 10 Spirit
    { id = 13813,  level = 45, name = "Blessed Sunfruit Juice" },       -- 4240 mana + 10 Spirit
    { id = 8766,   level = 45, name = "Morning Glory Dew" },            -- 3525 mana
    { id = 285359, level = 45, name = "Warm Apple Juice" },             -- 3525 mana (Forever)
    { id = 287964, level = 1,  name = "Morning Glory Dew (BoA)" },      -- 2821 mana (Forever BoA)
    { id = 1645,   level = 35, name = "Moonberry Juice" },              -- 2394 mana
    { id = 19300,  level = 35, name = "Bottled Winterspring Water" },   -- 2394 mana
    { id = 1708,   level = 25, name = "Sweet Nectar" },                 -- 1679 mana
    { id = 4791,   level = 25, name = "Enchanted Water" },              -- 1679 mana
    { id = 17405,  level = 25, name = "Green Garden Tea" },             -- 1679 mana
    { id = 1205,   level = 15, name = "Melon Juice" },                  -- 1046 mana
    { id = 9451,   level = 15, name = "Bubbling Water" },               -- 1046 mana
    { id = 1179,   level = 5,  name = "Ice Cold Milk" },                -- 546 mana
    { id = 252027, level = 5,  name = "Gustberry Juice" },              -- 546 mana (Forever)
    { id = 17404,  level = 5,  name = "Blended Bean Brew" },            -- 546 mana
    { id = 159,    level = 1,  name = "Refreshing Spring Water" },      -- 191 mana
    { id = 252031, level = 1,  name = "Crisp Spring Water" },           -- 191 mana (Forever)
    { id = 18005,  level = 1,  name = "Refreshing Spring Water" },      -- 191 mana (alt ID)
}

-- Shown greyed-out (count 0) when bags contain no usable water.
local FALLBACK_WATERS = {
    { id = 8766, level = 45, name = "Morning Glory Dew" },
    { id = 1645, level = 35, name = "Moonberry Juice" },
    { id = 1708, level = 25, name = "Sweet Nectar" },
    { id = 1205, level = 15, name = "Melon Juice" },
    { id = 1179, level = 5,  name = "Ice Cold Milk" },
    { id = 159,  level = 1,  name = "Refreshing Spring Water" },
}

local pendingUpdate = false
local warnedFull = false
local knownLevel = nil
local lastPicked = nil
local lastKind = nil
local lastCount = 0

local function GetBagItemCount(itemID)
    if C_Item and C_Item.GetItemCount then
        return C_Item.GetItemCount(itemID, false, false, false, false) or 0
    end
    if GetItemCount then
        return GetItemCount(itemID, false) or 0
    end
    return 0
end

local function PlayerLevel()
    local lvl = UnitLevel and UnitLevel("player") or 1
    if knownLevel and knownLevel > lvl then
        lvl = knownLevel
    end
    return lvl
end

local function PickDrink()
    local level = PlayerLevel()

    for i = 1, #MAGE_WATERS do
        local entry = MAGE_WATERS[i]
        if level >= entry.level then
            local count = GetBagItemCount(entry.id)
            if count > 0 then
                return entry, "mage", count
            end
        end
    end

    for i = 1, #REGULAR_WATERS do
        local entry = REGULAR_WATERS[i]
        if level >= entry.level then
            local count = GetBagItemCount(entry.id)
            if count > 0 then
                return entry, "regular", count
            end
        end
    end

    for i = 1, #FALLBACK_WATERS do
        local entry = FALLBACK_WATERS[i]
        if level >= entry.level then
            return entry, "none", 0
        end
    end

    return FALLBACK_WATERS[#FALLBACK_WATERS], "none", 0
end

local function BuildBody(itemID)
    return "#showtooltip\n/use item:" .. tostring(itemID)
end

local function UpdateMacro()
    if InCombatLockdown and InCombatLockdown() then
        pendingUpdate = true
        return false
    end
    pendingUpdate = false

    local picked, kind, count = PickDrink()
    lastPicked, lastKind, lastCount = picked, kind, count

    if C_Item and C_Item.RequestLoadItemDataByID and C_Item.IsItemDataCachedByID then
        if not C_Item.IsItemDataCachedByID(picked.id) then
            C_Item.RequestLoadItemDataByID(picked.id)
        end
    end

    local body = BuildBody(picked.id)
    local name, _, existingBody = GetMacroInfo(MACRO_NAME)
    if not name then
        local numAccount = GetNumMacros()
        if numAccount >= MAX_ACCOUNT_MACROS then
            if not warnedFull then
                warnedFull = true
                print("|cff33ccffSmartDrink:|r General macro list is full (" .. numAccount .. "/" .. MAX_ACCOUNT_MACROS .. "). Free a slot and run /smartdrink.")
            end
            return false
        end
        CreateMacro(MACRO_NAME, MACRO_ICON, body)
        warnedFull = false
        return true
    end

    if existingBody ~= body then
        EditMacro(MACRO_NAME, nil, nil, body)
    end
    return true
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("BAG_UPDATE_DELAYED")
frame:RegisterEvent("PLAYER_LEVEL_UP")
frame:RegisterEvent("PLAYER_REGEN_ENABLED")

frame:SetScript("OnEvent", function(_, event, arg1)
    if event == "PLAYER_LEVEL_UP" and type(arg1) == "number" then
        knownLevel = arg1
    elseif event == "PLAYER_REGEN_ENABLED" then
        if not pendingUpdate then
            return
        end
    end
    UpdateMacro()
end)

SLASH_SMARTDRINK1 = "/smartdrink"
SLASH_SMARTDRINK2 = "/sdrink"
SlashCmdList["SMARTDRINK"] = function()
    local updated = UpdateMacro()
    if not updated and InCombatLockdown and InCombatLockdown() then
        print("|cff33ccffSmartDrink:|r In combat — will update \"" .. MACRO_NAME .. "\" as soon as combat ends.")
        return
    end
    if not lastPicked then
        print("|cff33ccffSmartDrink:|r Macro not initialized yet.")
        return
    end
    if lastKind == "none" then
        print("|cff33ccffSmartDrink:|r No usable water in bags (macro \"" .. MACRO_NAME .. "\" set to fallback " .. lastPicked.name .. ").")
    else
        print(string.format("|cff33ccffSmartDrink:|r Macro \"%s\" -> %s (%s, x%d).", MACRO_NAME, lastPicked.name, lastKind, lastCount))
    end
end

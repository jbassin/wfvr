-- SpecGear: when you switch talent spec, equip the Equipment Manager set
-- linked to that spec. Nothing else: sets are made, saved and edited in the
-- game's own Equipment Manager.
--
--   /specgear <set name>   link a set to the spec you're in now
--   /specgear off          unlink the spec you're in now
--   /specgear              show what's linked

local MAX_TRIES = 3

local lastGroup          -- spec group we last saw, so repeat events do nothing
local waitingForCombat = false
local attempt = 0        -- bumped on every spec change; stale timers check it

local function Say(text)
	print("|cff66ccffSpecGear:|r " .. text)
end

local function ActiveGroup()
	return C_SpecializationInfo.GetActiveSpecGroup() or 1
end

-- Links are stored by name, not ID: the game can give a deleted set's ID to a
-- new set, which would then be equipped by mistake.
local function FindSet(name)
	for _, setID in ipairs(C_EquipmentSet.GetEquipmentSetIDs()) do
		local setName, _, _, isEquipped, _, _, _, numLost = C_EquipmentSet.GetEquipmentSetInfo(setID)
		if setName and setName:lower() == name:lower() then
			return setID, setName, isEquipped, numLost or 0
		end
	end
end

local function EquipForSpec(try, token)
	if token ~= attempt then return end -- the spec changed again since
	local name = SpecGearDB[ActiveGroup()]
	if not name then return end
	if InCombatLockdown() then
		waitingForCombat = true
		Say(("will equip %s after combat."):format(name))
		return
	end
	local setID, setName, isEquipped, numLost = FindSet(name)
	if not setID then
		Say(("there's no gear set called %s any more. Link one with /specgear <set name>."):format(name))
		return
	end
	if isEquipped then return end
	if C_EquipmentSet.UseEquipmentSet(setID) then
		if numLost > 0 then
			Say(("equipping %s, but %d of its items aren't on you."):format(setName, numLost))
		else
			Say(("equipping %s."):format(setName))
		end
	elseif try < MAX_TRIES then
		C_Timer.After(1, function() EquipForSpec(try + 1, token) end)
	else
		Say(("couldn't equip %s. Are your bags full, or items in the bank?"):format(setName))
	end
end

local function StartSwap(delay)
	attempt = attempt + 1
	waitingForCombat = false
	local token = attempt
	C_Timer.After(delay, function() EquipForSpec(1, token) end)
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("ACTIVE_TALENT_GROUP_CHANGED")
frame:RegisterEvent("PLAYER_REGEN_ENABLED")
frame:SetScript("OnEvent", function(_, event)
	if event == "PLAYER_LOGIN" then
		SpecGearDB = SpecGearDB or {}
		lastGroup = ActiveGroup()
	elseif event == "ACTIVE_TALENT_GROUP_CHANGED" then
		if not lastGroup then return end -- still logging in
		local group = ActiveGroup()
		if group == lastGroup then return end
		lastGroup = group
		StartSwap(0.5) -- let the spec switch finish first
	elseif waitingForCombat then
		StartSwap(0.2)
	end
end)

SLASH_SPECGEAR1 = "/specgear"
SlashCmdList.SPECGEAR = function(msg)
	msg = (msg or ""):match("^%s*(.-)%s*$")
	local group = ActiveGroup()
	if msg == "" then
		for g = 1, 2 do
			Say(("spec %d: %s%s"):format(g, SpecGearDB[g] or "no set linked", g == group and " (active)" or ""))
		end
		Say("/specgear <set name> links a set to your current spec, /specgear off unlinks it.")
	elseif msg:lower() == "off" then
		SpecGearDB[group] = nil
		Say(("spec %d no longer changes your gear."):format(group))
	else
		local _, setName = FindSet(msg)
		if not setName then
			Say(("no gear set called %s. Save it in the game's Equipment Manager first."):format(msg))
			return
		end
		SpecGearDB[group] = setName
		Say(("%s is linked to spec %d."):format(setName, group))
	end
end

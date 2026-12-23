-- SpecGear: when you switch talent spec, equip the Equipment Manager set
-- linked to that spec. Sets are made, saved and edited in the game's own
-- Equipment Manager.
--
-- It can also keep a copy of each spec's action bars, because on a spec switch
-- Forever adds extra copies of talent spells to them, sometimes over another
-- button. After a switch those extra copies are undone. Any other difference is
-- only reported, so a copy that's out of date can't undo your changes.
--
--   /specgear <set name>   link a set to the spec you're in now
--   /specgear off          unlink the spec you're in now
--   /specgear save         save this spec's action bars
--   /specgear restore      put this spec's action bars back as saved
--   /specgear              show what's linked and saved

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

-- Action bars ---------------------------------------------------------------

local MAX_SLOT = 180
local CHECK_DELAY = 4    -- let the game finish rebuilding the bars first
local checkAttempt = 0
local checkAfterCombat = false
local afterSwitch = false  -- the pending check follows a spec switch

-- A button as "kind", id, name. Macros go by name because their indexes shift.
-- Kinds we can't pick up again (flyouts and such) are recorded but never touched.
local function ReadSlot(slot)
	local kind, id = GetActionInfo(slot)
	if not kind then return nil end
	local entry = { kind = kind, id = id }
	if kind == "spell" then
		entry.name = C_Spell.GetSpellName(id)
		entry.top = C_ActionBar.IsHighestSpellRank(id) or nil
	elseif kind == "macro" then
		entry.name = C_ActionBar.GetActionText(slot)
	end
	return entry
end

-- Ranks of one spell count as the same button, so training doesn't look like damage.
local function Same(a, b)
	if not a or not b then return a == b end
	if a.kind ~= b.kind then return false end
	if a.kind == "macro" or (a.kind == "spell" and a.name) then return a.name == b.name end
	return a.id == b.id
end

local PICKUP = {
	spell = function(e)
		local id = e.id
		-- saved as the highest rank: use whatever the highest rank is now
		if e.top and not C_ActionBar.IsHighestSpellRank(id) and e.name then
			id = C_Spell.GetSpellIDForSpellIdentifier(e.name) or id
		end
		C_Spell.PickupSpell(id)
	end,
	item = function(e) C_Item.PickupItem(e.id) end,
	macro = function(e)
		local index = e.name and GetMacroIndexByName(e.name) or 0
		if index > 0 then PickupMacro(index) end
	end,
	summonmount = function(e)
		local _, spellID = C_MountJournal.GetMountInfoByID(e.id)
		if spellID then C_Spell.PickupSpell(spellID) end
	end,
	equipmentset = function(e)
		local setID = tonumber(e.id) or C_EquipmentSet.GetEquipmentSetID(e.id)
		if setID then C_EquipmentSet.PickupEquipmentSet(setID) end
	end,
}

local function SavedBars()
	return SpecGearDB.bars and SpecGearDB.bars[ActiveGroup()]
end

local function CountDifferent(saved)
	local n = 0
	for slot = 1, MAX_SLOT do
		if not Same(ReadSlot(slot), saved[slot]) then n = n + 1 end
	end
	return n
end

-- Puts one slot back as saved. Out of combat with an empty cursor only.
local function FixSlot(slot, saved)
	local want, have = saved[slot], ReadSlot(slot)
	if have and not PICKUP[have.kind] then return false end -- couldn't be put back later
	if not want then
		PickupAction(slot)
	else
		local pickup = PICKUP[want.kind]
		if pickup then pickup(want) end
		if GetCursorInfo() then PlaceAction(slot) end
	end
	ClearCursor()
	return Same(ReadSlot(slot), want)
end

-- The game's extra copies: a spell sitting in the wrong slot while every slot it
-- was saved in still has it too. (If one doesn't, the spell was moved, not added.)
local function UndoExtraCopies(saved)
	local home = {}
	for slot = 1, MAX_SLOT do
		local e = saved[slot]
		if e and e.kind == "spell" and e.name then
			home[e.name] = home[e.name] ~= false and Same(ReadSlot(slot), e)
		end
	end
	local fixed = {}
	for slot = 1, MAX_SLOT do
		local have = ReadSlot(slot)
		if have and have.kind == "spell" and home[have.name] and not Same(have, saved[slot]) and FixSlot(slot, saved) then
			fixed[#fixed + 1] = have.name
		end
	end
	if #fixed > 0 then
		Say("removed extra buttons the game added: " .. table.concat(fixed, ", ") .. ".")
	end
end

local function CheckBars(token)
	if token ~= checkAttempt then return end
	local saved = SavedBars()
	if not saved then return end
	if InCombatLockdown() then
		checkAfterCombat = true
		return
	end
	if afterSwitch and not GetCursorInfo() then
		afterSwitch = false
		UndoExtraCopies(saved)
	end
	local n = CountDifferent(saved)
	if n > 0 then
		Say(("%d action buttons differ from this spec's saved bars. /specgear restore puts them back, /specgear save keeps them as they are now."):format(n))
	end
end

local function StartBarCheck(delay)
	checkAttempt = checkAttempt + 1
	checkAfterCombat = false
	local token = checkAttempt
	C_Timer.After(delay, function() CheckBars(token) end)
end

local function SaveBars()
	local saved, n = {}, 0
	for slot = 1, MAX_SLOT do
		saved[slot] = ReadSlot(slot)
		if saved[slot] then n = n + 1 end
	end
	if n == 0 then
		Say("your action bars are empty, so nothing was saved.")
		return
	end
	SpecGearDB.bars = SpecGearDB.bars or {}
	SpecGearDB.bars[ActiveGroup()] = saved
	Say(("saved %d action buttons for spec %d."):format(n, ActiveGroup()))
end

local function RestoreBars()
	local saved = SavedBars()
	if not saved then
		Say("no action bars saved for this spec. /specgear save saves them.")
		return
	end
	if InCombatLockdown() then
		Say("can't change action bars in combat. Try again afterwards.")
		return
	end
	if GetCursorInfo() then
		Say("put down what's on your cursor first.")
		return
	end
	local changed, failed = 0, {}
	for slot = 1, MAX_SLOT do
		if not Same(ReadSlot(slot), saved[slot]) then
			if FixSlot(slot, saved) then
				changed = changed + 1
			else
				failed[#failed + 1] = slot
			end
		end
	end
	Say(("put back %d action buttons."):format(changed))
	if #failed > 0 then
		local names = {}
		for i, slot in ipairs(failed) do
			local want = saved[slot]
			names[i] = ("slot %d (%s)"):format(slot, want and (want.name or want.kind) or "should be empty")
		end
		Say("couldn't fix " .. table.concat(names, ", ") .. ".")
	end
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("ACTIVE_TALENT_GROUP_CHANGED")
frame:RegisterEvent("PLAYER_REGEN_ENABLED")
frame:SetScript("OnEvent", function(_, event)
	if event == "PLAYER_LOGIN" then
		SpecGearDB = SpecGearDB or {}
		lastGroup = ActiveGroup()
		StartBarCheck(CHECK_DELAY)
	elseif event == "ACTIVE_TALENT_GROUP_CHANGED" then
		if not lastGroup then return end -- still logging in
		local group = ActiveGroup()
		if group == lastGroup then return end
		lastGroup = group
		StartSwap(0.5) -- let the spec switch finish first
		afterSwitch = true
		StartBarCheck(CHECK_DELAY)
	else -- combat ended
		if waitingForCombat then StartSwap(0.2) end
		if checkAfterCombat then StartBarCheck(0.5) end
	end
end)

SLASH_SPECGEAR1 = "/specgear"
SlashCmdList.SPECGEAR = function(msg)
	msg = (msg or ""):match("^%s*(.-)%s*$")
	local group = ActiveGroup()
	if msg == "" then
		for g = 1, 2 do
			Say(("spec %d: %s, %s%s"):format(g, SpecGearDB[g] or "no set linked",
				SpecGearDB.bars and SpecGearDB.bars[g] and "bars saved" or "bars not saved", g == group and " (active)" or ""))
		end
		Say("/specgear <set name> links a set to your current spec, /specgear off unlinks it.")
		Say("/specgear save saves this spec's action bars, /specgear restore puts them back.")
	elseif msg:lower() == "save" then
		SaveBars()
	elseif msg:lower() == "restore" then
		RestoreBars()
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

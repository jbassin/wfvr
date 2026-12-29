-- SpecGear: when you switch talent spec, equip the Equipment Manager set
-- linked to that spec. Sets are made, saved and edited in the game's own
-- Equipment Manager.
--
-- Forever sometimes loses those sets on a relog, so SpecGear keeps its own copy
-- of each linked set. If the game's set is missing when you switch to its spec,
-- the gear goes on from the copy and the set is saved in the game again.
--
-- It can also keep a copy of each spec's action bars, because on a spec switch
-- Forever adds extra copies of talent spells to them, sometimes over another
-- button. After a switch those extra copies are undone. Any other difference is
-- only reported, so a copy that's out of date can't undo your changes.
--
-- Ranks you train while in the other spec don't reach this spec's bars, so after
-- a switch the buttons saved with the highest rank get the new highest rank.
--
--   /specgear <set name>   link a set to the spec you're in now
--   /specgear off          unlink the spec you're in now
--   /specgear save         save this spec's action bars
--   /specgear restore      put this spec's action bars back as saved
--   /specgear upgrade      put the highest rank of every spell on the bars now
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

-- Copies of the linked sets --------------------------------------------------

local LAST_SLOT = 19     -- equipment slots 1 (head) to 19 (tabard)
local LAST_BAG = 4       -- 0 is the backpack; bag 5 only holds reagents
local MAX_PASSES = 5     -- a second apart; swapping two rings takes more than one

local function SavedCopy(name)
	return SpecGearDB.sets and SpecGearDB.sets[name:lower()]
end

-- An item's own ID, which tells apart two items with the same name. bag is nil
-- for something you're wearing.
local function GuidAt(bag, slot)
	local loc = bag and ItemLocation:CreateFromBagAndSlot(bag, slot) or ItemLocation:CreateFromEquipmentSlot(slot)
	return C_Item.DoesItemExist(loc) and C_Item.GetItemGUID(loc) or nil
end

local function CopySet(name)
	local setID, setName = FindSet(name)
	if not setID then return end -- lost or deleted: keep the copy we have
	local ids = C_EquipmentSet.GetItemIDs(setID) or {}
	local ignored = C_EquipmentSet.GetIgnoredSlots(setID) or {}
	local places = C_EquipmentSet.GetItemLocations(setID) or {}
	local old = SavedCopy(name)
	local _, icon = C_EquipmentSet.GetEquipmentSetInfo(setID)
	local copy, n = { name = setName, icon = icon, items = {}, ignored = {} }, 0
	for slot = 1, LAST_SLOT do
		local id = ids[slot] or 0
		if ignored[slot] then
			copy.ignored[slot] = true
		elseif id > 1 then -- 0, 1 and -1 aren't items
			local guid
			local at = places[slot] and places[slot] > 1 and EquipmentManager_GetLocationData(places[slot])
			if at and at.isPlayer then guid = GuidAt(at.isBags and at.bag or nil, at.slot) end
			local before = old and old.items[slot]
			if not guid and before and before.id == id then guid = before.guid end -- it's in the bank, say
			copy.items[slot] = { id = id, guid = guid }
			n = n + 1
		end
	end
	if n == 0 then return end
	SpecGearDB.sets = SpecGearDB.sets or {}
	SpecGearDB.sets[name:lower()] = copy
end

local function CopyLinkedSets()
	for group = 1, 2 do
		if SpecGearDB[group] then CopySet(SpecGearDB[group]) end
	end
end

-- Where the exact saved item is: found, bag (nil if worn), slot.
local function FindExact(want)
	if not want.guid then return false end
	for slot = 1, LAST_SLOT do
		if GuidAt(nil, slot) == want.guid then return true, nil, slot end
	end
	for bag = 0, LAST_BAG do
		for slot = 1, C_Container.GetContainerNumSlots(bag) do
			if C_Container.GetContainerItemID(bag, slot) == want.id and GuidAt(bag, slot) == want.guid then
				return true, bag, slot
			end
		end
	end
	return false
end

-- Is this slot as the copy has it? If not, also where its item is.
local function CheckSlot(copy, slot)
	local want, worn = copy.items[slot], GetInventoryItemID("player", slot)
	if not want then return worn == nil end
	local found, bag, at = FindExact(want)
	if found then return bag == nil and at == slot, true, bag, at end
	if worn == want.id then return true end
	-- the exact item is gone: another one of the same item will do
	for b = 0, LAST_BAG do
		for s = 1, C_Container.GetContainerNumSlots(b) do
			if C_Container.GetContainerItemID(b, s) == want.id then return false, true, b, s end
		end
	end
	return false, false
end

local function FreeBagSlots()
	local free = {}
	for bag = 0, LAST_BAG do
		local _, bagType = C_Container.GetContainerNumFreeSlots(bag)
		if bagType == 0 then -- not a quiver or herb bag
			for _, slot in ipairs(C_Container.GetContainerFreeSlots(bag) or {}) do free[#free + 1] = { bag, slot } end
		end
	end
	return free
end

local function PutOn(slot, bag, from)
	if IsInventoryItemLocked(slot) then return end -- still moving from an earlier swap
	if bag then
		local info = C_Container.GetContainerItemInfo(bag, from)
		if not info or info.isLocked then return end
		C_Container.PickupContainerItem(bag, from)
	else
		if IsInventoryItemLocked(from) then return end
		PickupInventoryItem(from)
	end
	if C_PaperDollInfo.CursorCanGoInSlot(slot) then PickupInventoryItem(slot) else ClearCursor() end
end

local function TakeOff(slot, free)
	local to = table.remove(free, 1)
	if not to or IsInventoryItemLocked(slot) then return end
	PickupInventoryItem(slot)
	C_Container.PickupContainerItem(to[1], to[2])
end

-- Saves what you're wearing as a new game set with the copy's name and icon.
-- The game skips the slots marked as ignored, so set those marks for this set
-- and then put them back.
local function SaveInGame(copy)
	local E = C_EquipmentSet
	if FindSet(copy.name) then return end
	if E.GetNumEquipmentSets() >= MAX_EQUIPMENT_SETS_PER_PLAYER then
		Say(("%s is on, but the game has no room for another gear set, so it wasn't saved there."):format(copy.name))
		return
	end
	local before = {}
	for slot = 1, LAST_SLOT do
		before[slot] = E.IsSlotIgnoredForSave(slot)
		if copy.ignored[slot] then E.IgnoreSlotForSave(slot) else E.UnignoreSlotForSave(slot) end
	end
	E.CreateEquipmentSet(copy.name, copy.icon)
	for slot = 1, LAST_SLOT do
		if before[slot] then E.IgnoreSlotForSave(slot) else E.UnignoreSlotForSave(slot) end
	end
	C_Timer.After(1, function()
		if FindSet(copy.name) then
			Say(("%s is on and saved in the Equipment Manager again."):format(copy.name))
		else
			Say(("%s is on, but the game didn't save the set. SpecGear still has its copy."):format(copy.name))
		end
	end)
end

local function EquipFromCopy(copy, pass, token)
	if token ~= attempt then return end -- the spec changed again since
	if InCombatLockdown() then
		waitingForCombat = true
		Say(("will finish putting on %s after combat."):format(copy.name))
		return
	end
	local wrong, missing = {}, {}
	for slot = 1, LAST_SLOT do
		if not copy.ignored[slot] then
			local right, found, bag, from = CheckSlot(copy, slot)
			local want = copy.items[slot]
			if not right and want and not found then
				missing[#missing + 1] = C_Item.GetItemNameByID(want.id) or ("item " .. want.id)
			elseif not right then
				wrong[#wrong + 1] = { slot, bag, from, want }
			end
		end
	end
	if #wrong == 0 then
		if #missing == 0 then
			SaveInGame(copy)
		else
			Say(("%s is on except for %s, which you don't have on you. The set wasn't saved in the game again."):format(copy.name, table.concat(missing, ", ")))
		end
		return
	end
	if pass > MAX_PASSES then
		Say(("couldn't finish putting on %s. Are your bags full?"):format(copy.name))
		return
	end
	if pass == 1 then Say(("the game has lost your %s set. Putting it on from SpecGear's copy."):format(copy.name)) end
	if not GetCursorInfo() then
		local free = FreeBagSlots()
		for _, w in ipairs(wrong) do
			local slot, bag, from, want = w[1], w[2], w[3], w[4]
			if want then
				PutOn(slot, bag, from)
			elseif pass > 1 then -- a two-hander clears the off hand by itself first
				TakeOff(slot, free)
			end
		end
	end
	C_Timer.After(1, function() EquipFromCopy(copy, pass + 1, token) end)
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
		local copy = SavedCopy(name)
		if copy then
			EquipFromCopy(copy, 1, token)
			return
		end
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

-- The highest rank of each spell in the spellbook, by name, and the same as a
-- set of IDs (two different spells can share a name).
local function TopRanks()
	local byName, isTop = {}, {}
	local bank = Enum.SpellBookSpellBank.Player
	for line = 1, C_SpellBook.GetNumSpellBookSkillLines() or 0 do
		local info = C_SpellBook.GetSpellBookSkillLineInfo(line)
		if info and not info.offSpecID then
			for i = info.itemIndexOffset + 1, info.itemIndexOffset + info.numSpellBookItems do
				if C_SpellBook.GetSpellBookItemType(i, bank) == Enum.SpellBookItemType.Spell
					and not C_SpellBook.IsSpellBookItemPassive(i, bank)
					and not C_SpellBook.IsSpellBookItemLowRank(i, bank) then
					local spell = C_SpellBook.GetSpellBookItemInfo(i, bank)
					if spell and spell.name and spell.spellID then
						byName[spell.name] = spell.spellID
						isTop[spell.spellID] = true
					end
				end
			end
		end
	end
	return byName, isTop
end

local function Rank(id)
	return tonumber((C_Spell.GetSpellSubtext(id) or ""):match("%d+")) or 0
end

-- After a switch: only buttons saved with what was then the highest rank. A lower
-- rank than the saved one was put there on purpose since, so it stays too.
local function IsOutdated(have, want)
	return want and want.top and Same(have, want) and (have.id == want.id or Rank(have.id) > Rank(want.id))
end

-- With all (the command), every old rank except the ones saved as a lower rank.
-- Out of combat with an empty cursor only. Returns how many buttons changed.
local function UpgradeRanks(saved, all)
	local byName, isTop = TopRanks()
	local done = {}
	for slot = 1, MAX_SLOT do
		local want, have = saved[slot], ReadSlot(slot)
		if have and have.kind == "spell" and have.name then
			local best = byName[have.name]
			local old
			if all then old = not (Same(have, want) and not want.top) else old = IsOutdated(have, want) end
			if best and not isTop[have.id] and old then
				C_Spell.PickupSpell(best)
				if GetCursorInfo() then PlaceAction(slot) end
				ClearCursor()
				local now = ReadSlot(slot)
				if now and now.id == best then done[#done + 1] = have.name end
			end
		end
	end
	if #done > 0 then
		Say("put your newest rank on the bars: " .. table.concat(done, ", ") .. ".")
	end
	return #done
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
		UpgradeRanks(saved)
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

local function UpgradeNow()
	if InCombatLockdown() then
		Say("can't change action bars in combat. Try again afterwards.")
	elseif GetCursorInfo() then
		Say("put down what's on your cursor first.")
	elseif UpgradeRanks(SavedBars() or {}, true) == 0 then
		Say("no old ranks to upgrade. Lower ranks you saved with /specgear save stay as they are.")
	end
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("ACTIVE_TALENT_GROUP_CHANGED")
frame:RegisterEvent("PLAYER_REGEN_ENABLED")
frame:RegisterEvent("EQUIPMENT_SETS_CHANGED")
frame:SetScript("OnEvent", function(_, event)
	if event == "PLAYER_LOGIN" then
		SpecGearDB = SpecGearDB or {}
		lastGroup = ActiveGroup()
		StartBarCheck(CHECK_DELAY)
		C_Timer.After(CHECK_DELAY, CopyLinkedSets) -- the sets may load late
	elseif event == "EQUIPMENT_SETS_CHANGED" then
		if lastGroup then C_Timer.After(0.5, CopyLinkedSets) end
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
			local name = SpecGearDB[g]
			local gear = name and (", " .. (FindSet(name) and "set OK" or "SET LOST BY THE GAME") .. (SavedCopy(name) and ", copy kept" or ", no copy")) or ""
			Say(("spec %d: %s%s, %s%s"):format(g, name or "no set linked", gear,
				SpecGearDB.bars and SpecGearDB.bars[g] and "bars saved" or "bars not saved", g == group and " (active)" or ""))
		end
		Say("/specgear <set name> links a set to your current spec, /specgear off unlinks it.")
		Say("/specgear save saves this spec's action bars, /specgear restore puts them back.")
		Say("/specgear upgrade puts the highest rank of every spell on the bars now.")
	elseif msg:lower() == "save" then
		SaveBars()
	elseif msg:lower() == "restore" then
		RestoreBars()
	elseif msg:lower() == "upgrade" then
		UpgradeNow()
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
		CopySet(setName)
		Say(("%s is linked to spec %d."):format(setName, group))
	end
end

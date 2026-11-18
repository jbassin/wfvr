-- ClaudeSnapshot: capture character state into ClaudeSnapshotDB.
-- WoW only writes SavedVariables to disk on /reload, logout, or exit,
-- so `/snap` captures and reloads in one step.
-- Every API call is wrapped in pcall: Forever's API is a Classic/modern hybrid
-- and some functions may be missing or renamed.

ClaudeSnapshotDB = ClaudeSnapshotDB or {}

local function passOk(ok, ...)
  if ok then return ... end
  return nil
end

-- call f safely; returns its results, or nil if f is missing or errors
local function try(f, ...)
  if type(f) ~= "function" then return nil end
  return passOk(pcall(f, ...))
end

-- like try, but returns results packed in a table (index-safe with nil holes)
local function tryPack(f, ...)
  if type(f) ~= "function" then return nil end
  local function pack(ok, ...)
    if not ok then return nil end
    return { n = select("#", ...), ... }
  end
  return pack(pcall(f, ...))
end

local function charKey()
  local name = UnitName("player")
  local realm = GetRealmName()
  return (name or "?") .. "-" .. (realm or "?")
end

local function parseLink(link)
  if not link then return nil end
  local id = tonumber(link:match("item:(%d+)"))
  local name = link:match("%[(.-)%]")
  return id, name
end

local function itemEntry(link, count)
  if not link then return nil end
  local id, name = parseLink(link)
  local e = { id = id, name = name, link = link, count = count }
  local info = tryPack(C_Item and C_Item.GetItemInfo or GetItemInfo, link)
  if not (info and info[1]) then info = tryPack(GetItemInfo, link) end
  if info and info[1] and info[1] ~= "" then
    e.name = info[1]
    e.quality = info[3]
    e.ilvl = info[4]
    e.reqLevel = info[5]
    e.type = info[6]
    e.subtype = info[7]
    e.equipLoc = info[9]
  end
  return e
end

---------------------------------------------------------------- sections

local function captureBasics()
  local _, class = UnitClass("player")
  local _, race = UnitRace("player")
  local guild, guildRank = try(GetGuildInfo, "player")
  local ver, build = try(GetBuildInfo)
  return {
    name = UnitName("player"),
    realm = GetRealmName(),
    level = UnitLevel("player"),
    class = class,
    classLocalized = (UnitClass("player")),
    race = race,
    raceLocalized = (UnitRace("player")),
    sex = UnitSex("player"),
    faction = (UnitFactionGroup("player")),
    xp = UnitXP("player"),
    xpMax = UnitXPMax("player"),
    rested = try(GetXPExhaustion),
    money = GetMoney(),
    guild = guild,
    guildRank = guildRank,
    hp = UnitHealthMax("player"),
    power = UnitPowerMax("player"),
    powerType = select(2, UnitPowerType("player")),
    clientVersion = ver,
    clientBuild = build,
    capturedAt = date("%Y-%m-%d %H:%M:%S"),
    capturedEpoch = time(),
  }
end

local function captureLocation()
  local loc = {
    zone = GetRealZoneText(),
    zoneText = GetZoneText(),
    subzone = GetSubZoneText(),
    minimapZone = GetMinimapZoneText(),
    hearth = try(GetBindLocation),
  }
  if C_Map and C_Map.GetBestMapForUnit then
    local mapID = try(C_Map.GetBestMapForUnit, "player")
    loc.mapID = mapID
    if mapID then
      local info = try(C_Map.GetMapInfo, mapID)
      if info then loc.mapName = info.name end
      local pos = try(C_Map.GetPlayerMapPosition, mapID, "player")
      if pos then
        local x, y = pos:GetXY()
        if x then
          loc.x = math.floor(x * 1000 + 0.5) / 10
          loc.y = math.floor(y * 1000 + 0.5) / 10
        end
      end
    end
  end
  return loc
end

local STAT_NAMES = { "Strength", "Agility", "Stamina", "Intellect", "Spirit" }
local SCHOOLS = { [2] = "Holy", [3] = "Fire", [4] = "Nature", [5] = "Frost", [6] = "Shadow", [7] = "Arcane" }
local RESISTS = { [0] = "Armor", [1] = "Holy", [2] = "Fire", [3] = "Nature", [4] = "Frost", [5] = "Shadow", [6] = "Arcane" }

local function captureStats()
  local s = { primary = {}, resist = {}, spellCrit = {}, spellDamage = {} }
  for i, n in ipairs(STAT_NAMES) do
    local r = tryPack(UnitStat, "player", i)
    if r then s.primary[n] = { base = r[1], effective = r[2], pos = r[3], neg = r[4] } end
  end
  for i, n in pairs(RESISTS) do
    local r = tryPack(UnitResistance, "player", i)
    if r then s.resist[n] = r[2] end
  end
  local armor = tryPack(UnitArmor, "player")
  if armor then s.armor = armor[2] end

  local ap = tryPack(UnitAttackPower, "player")
  if ap then s.attackPower = (ap[1] or 0) + (ap[2] or 0) + (ap[3] or 0) end
  local rap = tryPack(UnitRangedAttackPower, "player")
  if rap then s.rangedAttackPower = (rap[1] or 0) + (rap[2] or 0) + (rap[3] or 0) end

  local mh, oh = try(UnitAttackSpeed, "player")
  s.mainhandSpeed, s.offhandSpeed = mh, oh
  local dmg = tryPack(UnitDamage, "player")
  if dmg then s.meleeDamage = { min = dmg[1], max = dmg[2], ohMin = dmg[3], ohMax = dmg[4] } end
  local rdmg = tryPack(UnitRangedDamage, "player")
  if rdmg then s.rangedDamage = { speed = rdmg[1], min = rdmg[2], max = rdmg[3] } end

  s.meleeCrit = try(GetCritChance)
  s.rangedCrit = try(GetRangedCritChance)
  s.dodge = try(GetDodgeChance)
  s.parry = try(GetParryChance)
  s.block = try(GetBlockChance)
  s.meleeHit = try(GetHitModifier)
  s.spellHit = try(GetSpellHitModifier)
  s.healing = try(GetSpellBonusHealing)
  s.mp5 = tryPack(GetManaRegen)
  for i, n in pairs(SCHOOLS) do
    s.spellCrit[n] = try(GetSpellCritChance, i)
    s.spellDamage[n] = try(GetSpellBonusDamage, i)
  end
  return s
end

local SLOT_NAMES = {
  [0] = "Ammo", "Head", "Neck", "Shoulder", "Shirt", "Chest", "Waist", "Legs", "Feet",
  "Wrist", "Hands", "Finger1", "Finger2", "Trinket1", "Trinket2", "Back",
  "MainHand", "OffHand", "Ranged", "Tabard",
}

local function captureEquipment()
  local eq = {}
  for slot = 0, 19 do
    local link = GetInventoryItemLink("player", slot)
    if link then
      local e = itemEntry(link)
      e.slot = SLOT_NAMES[slot]
      local cur, max = try(GetInventoryItemDurability, slot)
      if cur and max then e.durability = cur .. "/" .. max end
      if slot == 0 then e.count = GetInventoryItemCount("player", slot) end
      eq[SLOT_NAMES[slot]] = e
    end
  end
  return eq
end

local function containerSlots(bag)
  if C_Container and C_Container.GetContainerNumSlots then
    return try(C_Container.GetContainerNumSlots, bag) or 0
  end
  return try(GetContainerNumSlots, bag) or 0
end

local function containerItem(bag, slot)
  if C_Container and C_Container.GetContainerItemInfo then
    local info = try(C_Container.GetContainerItemInfo, bag, slot)
    if info then return info.hyperlink, info.stackCount end
    return nil
  end
  local link = try(GetContainerItemLink, bag, slot)
  local _, count = try(GetContainerItemInfo, bag, slot)
  return link, count
end

local function captureBags(bagList)
  local out = {}
  for _, bag in ipairs(bagList) do
    local n = containerSlots(bag)
    if n and n > 0 then
      local items = {}
      for slot = 1, n do
        local link, count = containerItem(bag, slot)
        if link then table.insert(items, itemEntry(link, count)) end
      end
      out[tostring(bag)] = { slots = n, items = items }
    end
  end
  return out
end

local function spellName(spellId)
  if C_Spell and C_Spell.GetSpellInfo then
    local info = try(C_Spell.GetSpellInfo, spellId)
    if type(info) == "table" and info.name then return info.name end
  end
  return (try(GetSpellInfo, spellId))
end

-- Forever exposes talents through retail-style trait trees (C_ClassTalents / C_Traits).
local function captureTraitTalents()
  if not (C_ClassTalents and C_ClassTalents.GetActiveConfigID and C_Traits and C_Traits.GetConfigInfo) then return nil end
  local configId = try(C_ClassTalents.GetActiveConfigID)
  if not configId then return nil end
  local config = try(C_Traits.GetConfigInfo, configId)
  if not (config and config.treeIDs) then return nil end
  local t = { tabs = {}, system = "traits", configId = configId, configName = config.name }
  for _, treeId in ipairs(config.treeIDs) do
    local entry = { name = "Tree " .. treeId, talents = {}, points = 0 }
    local nodes = try(C_Traits.GetTreeNodes, treeId) or {}
    for _, nodeId in ipairs(nodes) do
      local node = try(C_Traits.GetNodeInfo, configId, nodeId)
      local rank = node and node.activeRank or 0
      if rank > 0 and node.activeEntry then
        local entryId = node.activeEntry.entryID
        local e = try(C_Traits.GetEntryInfo, configId, entryId)
        local def = e and e.definitionID and try(C_Traits.GetDefinitionInfo, e.definitionID)
        local spellId = def and (def.spellID or def.overriddenSpellID)
        table.insert(entry.talents, {
          name = (spellId and spellName(spellId)) or (def and def.overrideName) or ("entry " .. tostring(entryId)),
          rank = rank, max = node.maxRanks, id = entryId, spellId = spellId,
          x = node.posX, y = node.posY,
        })
        entry.points = entry.points + rank
      end
    end
    table.insert(t.tabs, entry)
  end
  t.unspent = try(GetUnspentTalentPoints)
  return t
end

local function captureTalents()
  local traits = captureTraitTalents()
  if traits then
    for _, tab in ipairs(traits.tabs) do
      if next(tab.talents) then return traits end
    end
  end
  local t = { tabs = {} }
  local spec = C_SpecializationInfo
  t.activeGroup = (spec and try(spec.GetActiveSpecGroup, false, false)) or try(GetActiveTalentGroup) or 1
  t.numGroups = (spec and try(spec.GetNumSpecGroups, false, false)) or try(GetNumTalentGroups)
  t.unspent = try(GetUnspentTalentPoints, false, false, t.activeGroup)
  local _, _, classId = UnitClass("player")
  local tabs = try(GetNumTalentTabs, false, false)
    or (spec and try(spec.GetNumSpecializationsForClassID, classId))
    or try(GetNumSpecializations, false, false) or 0

  local function add(entry, name, rank, maxRank, tier, column, id)
    if name and type(rank) == "number" and rank > 0 then
      table.insert(entry.talents, { name = name, rank = rank, max = maxRank, tier = tier, column = column, id = id })
      entry.points = (entry.points or 0) + rank
    end
  end

  for tab = 1, tabs do
    local entry = { talents = {} }
    local ti = tryPack(GetTalentTabInfo, tab, false, false, t.activeGroup)
    if ti and ti[1] then
      if type(ti[1]) == "string" then entry.name = ti[1] else entry.name = ti[2] end
    end
    if not entry.name then
      local si = tryPack(GetSpecializationInfoForClassID, classId, tab)
      if si then entry.name = si[2] end
    end
    local num = try(GetNumTalents, tab, false, false)
    if num and num > 0 then
      for i = 1, num do
        if spec and spec.GetTalentInfo then
          local info = try(spec.GetTalentInfo, { specializationIndex = tab, talentIndex = i, isInspect = false, isPet = false, groupIndex = t.activeGroup })
          if info then add(entry, info.name, info.rank, info.maxRank, info.tier, info.column, info.talentID) end
        else
          local r = tryPack(GetTalentInfo, tab, i, false, false, t.activeGroup)
          if r then add(entry, r[1], r[5], r[6], r[3], r[4]) end
        end
      end
    elseif spec and spec.GetTalentInfo then
      local tiers = MAX_NUM_TALENT_TIERS or MAX_TALENT_TIERS or 15
      local columns = NUM_TALENT_COLUMNS or 4
      for tier = 1, tiers do
        for column = 1, columns do
          local info = try(spec.GetTalentInfo, { specializationIndex = tab, tier = tier, column = column, isInspect = false, isPet = false, groupIndex = t.activeGroup })
          if info then
            local rank = info.rank
            if type(rank) ~= "number" then rank = info.selected and 1 or 0 end
            add(entry, info.name, rank, info.maxRank, tier, column, info.talentID)
          end
        end
      end
    end
    t.tabs[tab] = entry
  end
  return t
end

local function captureSkills()
  local out = {}
  -- modern API (Forever): professions only
  local profs = tryPack(GetProfessions)
  if profs and GetProfessionInfo then
    for i = 1, (profs.n or 6) do
      local idx = profs[i]
      if idx then
        local r = tryPack(GetProfessionInfo, idx)
        if r and r[1] then
          table.insert(out, { name = r[1], category = "Professions", rank = r[3], max = r[4], id = r[7], mod = r[8] })
        end
      end
    end
  end
  -- classic skill list (also weapon skills) when available
  local n = try(GetNumSkillLines) or 0
  local header
  for i = 1, n do
    local r = tryPack(GetSkillLineInfo, i)
    if r and r[1] then
      if r[2] then
        header = r[1]
      else
        table.insert(out, { name = r[1], category = header, rank = r[4], max = r[7], temp = r[5], mod = r[6] })
      end
    end
  end
  return out
end

local function captureReputation()
  local out = {}
  local R = C_Reputation
  if R and R.GetNumFactions and R.GetFactionDataByIndex then
    -- expand collapsed headers so every faction is listed
    if R.ExpandAllFactionHeaders then try(R.ExpandAllFactionHeaders) end
    local n = try(R.GetNumFactions) or 0
    local header
    for i = 1, n do
      local f = try(R.GetFactionDataByIndex, i)
      if f and f.name then
        if f.isHeader and not f.isHeaderWithRep then
          header = f.name
        else
          local standing = f.reaction
          table.insert(out, {
            name = f.name, category = header, standing = standing,
            standingText = _G["FACTION_STANDING_LABEL" .. (standing or 0)],
            min = f.currentReactionThreshold, max = f.nextReactionThreshold, value = f.currentStanding,
            atWar = f.atWarWith,
          })
        end
      end
    end
    if #out > 0 then return out end
  end
  local n = try(GetNumFactions) or 0
  local header
  for i = 1, n do
    local r = tryPack(GetFactionInfo, i)
    if r and r[1] then
      local isHeader, hasRep = r[9], r[11]
      if isHeader and not hasRep then
        header = r[1]
      else
        table.insert(out, {
          name = r[1], category = header, standing = r[3],
          standingText = _G["FACTION_STANDING_LABEL" .. (r[3] or 0)],
          min = r[4], max = r[5], value = r[6], atWar = r[7],
        })
      end
    end
  end
  return out
end

local function captureQuests()
  local out = {}
  if C_QuestLog and C_QuestLog.GetNumQuestLogEntries and C_QuestLog.GetInfo then
    local n = try(C_QuestLog.GetNumQuestLogEntries) or 0
    local header
    for i = 1, n do
      local q = try(C_QuestLog.GetInfo, i)
      if q then
        if q.isHeader then
          header = q.title
        else
          local complete = try(C_QuestLog.IsComplete, q.questID)
          local objs = {}
          local o = try(C_QuestLog.GetQuestObjectives, q.questID)
          if o then for _, ob in ipairs(o) do table.insert(objs, { text = ob.text, done = ob.finished }) end end
          table.insert(out, { id = q.questID, title = q.title, level = q.level, zone = header, complete = complete, objectives = objs })
        end
      end
    end
    if #out > 0 then return out end
  end
  local n = try(GetNumQuestLogEntries) or 0
  local header
  for i = 1, n do
    local r = tryPack(GetQuestLogTitle, i)
    if r and r[1] then
      if r[4] then
        header = r[1]
      else
        local objs = {}
        local no = try(GetNumQuestLeaderBoards, i) or 0
        for j = 1, no do
          local text, _, done = try(GetQuestLogLeaderBoard, j, i)
          table.insert(objs, { text = text, done = done })
        end
        table.insert(out, { id = r[8], title = r[1], level = r[2], zone = header, complete = r[6], objectives = objs })
      end
    end
  end
  return out
end

local function captureSpells()
  local out = {}
  local SB = C_SpellBook
  if SB and SB.GetNumSpellBookSkillLines and SB.GetSpellBookSkillLineInfo then
    local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
    local lines = try(SB.GetNumSpellBookSkillLines) or 0
    for line = 1, lines do
      local info = try(SB.GetSpellBookSkillLineInfo, line)
      if info and info.name then
        local list = {}
        local offset, num = info.itemIndexOffset or 0, info.numSpellBookItems or 0
        for i = offset + 1, offset + num do
          local name, sub = try(SB.GetSpellBookItemName, i, bank)
          if name then table.insert(list, (sub and sub ~= "") and (name .. " (" .. sub .. ")") or name) end
        end
        out[info.name] = list
      end
    end
    if next(out) then return out end
  end
  local tabs = try(GetNumSpellTabs) or 0
  for tab = 1, tabs do
    local tname, _, offset, num = try(GetSpellTabInfo, tab)
    if tname then
      local list = {}
      for i = offset + 1, offset + num do
        local name, rank = try(GetSpellBookItemName or GetSpellName, i, "spell")
        if name then table.insert(list, (rank and rank ~= "") and (name .. " (" .. rank .. ")") or name) end
      end
      out[tname] = list
    end
  end
  return out
end

local function capturePet()
  if not UnitExists("pet") then return nil end
  local p = {
    name = UnitName("pet"),
    level = UnitLevel("pet"),
    family = try(UnitCreatureFamily, "pet"),
    hp = UnitHealthMax("pet"),
  }
  local happy = try(GetPetHappiness)
  p.happiness = ({ "Unhappy", "Content", "Happy" })[happy or 0]
  local xp, xpMax = try(GetPetExperience)
  p.xp, p.xpMax = xp, xpMax
  p.loyalty = try(GetPetLoyalty)
  local tp, spent = try(GetPetTrainingPoints)
  p.trainingPoints, p.trainingPointsSpent = tp, spent

  -- pet spellbook (abilities the pet knows, whether or not they're on the pet bar)
  local spells = {}
  local SB = C_SpellBook
  local petBank = Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Pet
  if SB and SB.HasPetSpells and petBank then
    local n = try(SB.HasPetSpells) or 0
    for i = 1, n do
      local name, sub = try(SB.GetSpellBookItemName, i, petBank)
      if name then table.insert(spells, (sub and sub ~= "") and (name .. " (" .. sub .. ")") or name) end
    end
  end
  if #spells == 0 then
    local n = try(HasPetSpells) or 0
    for i = 1, n do
      local name, sub = try(GetSpellBookItemName or GetSpellName, i, "pet")
      if name then table.insert(spells, (sub and sub ~= "") and (name .. " (" .. sub .. ")") or name) end
    end
  end
  p.spells = spells

  -- what's actually on the pet action bar
  local bar = {}
  for i = 1, 10 do
    local name, _, _, isActive, autoCastAllowed, autoCastEnabled = try(GetPetActionInfo, i)
    if name then table.insert(bar, { slot = i, name = _G[name] or name, autocast = autoCastEnabled or nil }) end
  end
  p.actionBar = bar
  return p
end

local function captureBuffs()
  local out = {}
  for i = 1, 40 do
    local name
    if C_UnitAuras and C_UnitAuras.GetAuraDataByIndex then
      local a = try(C_UnitAuras.GetAuraDataByIndex, "player", i, "HELPFUL")
      name = a and a.name
    else
      name = try(UnitBuff, "player", i)
    end
    if not name then break end
    table.insert(out, name)
  end
  return out
end

-- every key binding (defaults included); only bound commands are kept
local function captureBindings()
  local out = {}
  local n = try(GetNumBindings) or 0
  for i = 1, n do
    local command, category, key1, key2 = try(GetBinding, i)
    if command and (key1 or key2) then
      table.insert(out, {
        command = command,
        name = _G["BINDING_NAME_" .. command] or command,
        category = category and (_G[category] or category) or nil,
        keys = key2 and (key1 .. ", " .. key2) or key1,
      })
    end
  end
  return out
end

-- every quest ID the server says this character has completed (includes pre-addon history)
local function captureCompletedQuests()
  local ids = {}
  if C_QuestLog and C_QuestLog.GetAllCompletedQuestIDs then
    local list = try(C_QuestLog.GetAllCompletedQuestIDs)
    if list then
      for _, id in ipairs(list) do table.insert(ids, id) end
      return ids
    end
  end
  local map = try(GetQuestsCompleted)
  if map then
    for id in pairs(map) do table.insert(ids, id) end
    table.sort(ids)
  end
  return ids
end

---------------------------------------------------------------- driver

local function section(name, f)
  local ok, res = pcall(f)
  if ok then return res end
  return { _error = tostring(res) }
end

local function isEmpty(v)
  if v == nil or (type(v) == "table" and next(v) == nil) then return true end
  -- talents: the tab skeleton can exist with no talents when the API isn't ready
  if type(v) == "table" and v.tabs then
    for _, tab in pairs(v.tabs) do
      if tab.talents and next(tab.talents) then return false end
    end
    return true
  end
  return false
end

local SECTIONS = {
  { "basics", captureBasics },
  { "location", captureLocation },
  { "stats", captureStats },
  { "equipment", captureEquipment },
  -- 0 = backpack, 1-4 = bags, 5 = reagent bag (Forever)
  { "bags", function() return captureBags({ 0, 1, 2, 3, 4, 5 }) end },
  { "talents", captureTalents },
  { "skills", captureSkills },
  { "reputation", captureReputation },
  { "quests", captureQuests },
  { "completedQuests", captureCompletedQuests },
  { "spells", captureSpells },
  { "pet", capturePet },
  { "buffs", captureBuffs },
  { "bindings", captureBindings },
}

-- Some APIs return nothing during logout; keep the last good value instead of
-- overwriting it with an empty/errored one. (pet/buffs legitimately go empty.)
local MAY_BE_EMPTY = { pet = true, buffs = true, quests = true }

local function capture(reason)
  local key = charKey()
  local prev = ClaudeSnapshotDB[key] or {}
  local snap = { reason = reason, bank = prev.bank, bankCapturedAt = prev.bankCapturedAt,
    stable = prev.stable, stableCapturedAt = prev.stableCapturedAt,
    beastTraining = prev.beastTraining, sectionAge = {} }
  local now = date("%Y-%m-%d %H:%M:%S")
  for _, s in ipairs(SECTIONS) do
    local name, fn = s[1], s[2]
    local val = section(name, fn)
    local bad = isEmpty(val) or (type(val) == "table" and val._error)
    if bad and not MAY_BE_EMPTY[name] and not isEmpty(prev[name]) and not (type(prev[name]) == "table" and prev[name]._error) then
      snap[name] = prev[name]
      snap.sectionAge[name] = (prev.sectionAge and prev.sectionAge[name]) or "previous capture"
    else
      snap[name] = val
      snap.sectionAge[name] = now
    end
  end
  ClaudeSnapshotDB[key] = snap
  ClaudeSnapshotDB._last = key
  return snap
end

local function captureBank()
  local key = charKey()
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  -- -1 = main bank slots, 6-12 = bank bag slots (5 is the player's reagent bag in Forever)
  ClaudeSnapshotDB[key].bank = captureBags({ -1, 6, 7, 8, 9, 10, 11, 12 })
  ClaudeSnapshotDB[key].bankCapturedAt = date("%Y-%m-%d %H:%M:%S")
end

-- Stabled pets. Only readable while the Stable Master window is open.
-- Classic API: GetStablePetInfo(i) -> icon, name, level, family, loyalty (0 = current pet).
-- Modern API: C_StableInfo.GetStablePetInfo(i) -> table. Try both; Forever is a hybrid.
local function captureStable()
  local pets = {}
  local slots = try(GetNumStableSlots)
  local SI = C_StableInfo
  local maxIndex = math.max(slots or 0, 5)
  for i = 1, maxIndex do
    local e
    local info = SI and try(SI.GetStablePetInfo, i)
    if type(info) == "table" and info.name then
      e = { slot = i, name = info.name, level = info.level, family = info.familyName or info.type,
            specialization = info.specialization, abilities = info.abilities }
    else
      local r = tryPack(GetStablePetInfo, i)
      if r and r[2] then
        e = { slot = i, name = r[2], level = r[3], family = r[4], loyalty = r[5] }
      end
    end
    if e then
      -- modern abilities come back as spell IDs; turn them into names
      if type(e.abilities) == "table" then
        local names = {}
        for _, id in ipairs(e.abilities) do
          local si = C_Spell and try(C_Spell.GetSpellInfo, id)
          table.insert(names, (type(si) == "table" and si.name) or ("spell " .. tostring(id)))
        end
        e.abilities = names
      end
      table.insert(pets, e)
    end
  end
  local key = charKey()
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  ClaudeSnapshotDB[key].stable = { slots = slots, pets = pets }
  ClaudeSnapshotDB[key].stableCapturedAt = date("%Y-%m-%d %H:%M:%S")
end

local f = CreateFrame("Frame")
f:RegisterEvent("PLAYER_ENTERING_WORLD")
f:RegisterEvent("PLAYER_LOGOUT")
f:RegisterEvent("PLAYER_LEVEL_UP")
f:RegisterEvent("BANKFRAME_OPENED")
f:RegisterEvent("PLAYERBANKSLOTS_CHANGED")
f:RegisterEvent("PET_STABLE_SHOW")
f:RegisterEvent("PET_STABLE_UPDATE")
local tickerStarted = false
f:SetScript("OnEvent", function(_, event)
  if event == "BANKFRAME_OPENED" or event == "PLAYERBANKSLOTS_CHANGED" then
    captureBank()
  elseif event == "PET_STABLE_SHOW" or event == "PET_STABLE_UPDATE" then
    -- slot data can lag the event slightly
    C_Timer.After(0.5, function() pcall(captureStable) end)
  elseif event == "PLAYER_ENTERING_WORLD" then
    -- capture once things settle so position/quest/talent data are populated,
    -- then keep refreshing so the logout write has good data even if logout APIs are flaky
    C_Timer.After(5, function() capture("login") end)
    if not tickerStarted and C_Timer.NewTicker then
      tickerStarted = true
      C_Timer.NewTicker(60, function()
        if not InCombatLockdown() then capture("periodic") end
      end)
    end
  elseif event == "PLAYER_LEVEL_UP" then
    C_Timer.After(2, function() capture("levelup") end)
  elseif event == "PLAYER_LOGOUT" then
    capture("logout")
  end
end)

SLASH_CLAUDESNAP1 = "/snap"
SlashCmdList.CLAUDESNAP = function(msg)
  capture("manual")
  if msg ~= "noreload" then ReloadUI() else print("|cff88ccffClaudeSnapshot:|r captured (will be written on next reload/logout)") end
end

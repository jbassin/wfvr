-- ClaudeSnapshot: capture character state into ClaudeSnapshotDB.
-- WoW only writes SavedVariables to disk on /reload, logout, or exit,
-- so `/snap` captures and reloads in one step.
-- Every API call is wrapped in pcall: Forever's API is a Classic/modern hybrid
-- and some functions may be missing or renamed.

ClaudeSnapshotDB = ClaudeSnapshotDB or {}

local capture -- defined below; /snap is registered first so it exists even if a later line errors
SLASH_CLAUDESNAP1 = "/snap"
SlashCmdList.CLAUDESNAP = function(msg)
  local ok, err = false, "addon did not finish loading (check for a Lua error on login)"
  if capture then ok, err = pcall(capture, "manual") end
  if not ok then
    print("|cffff5555ClaudeSnapshot error:|r " .. tostring(err) .. " (not reloading)")
    return
  end
  if msg ~= "noreload" then ReloadUI() else print("|cff88ccffClaudeSnapshot:|r captured (will be written on next reload/logout)") end
end

local showAuctions -- defined below; /ah prints Syndicator's cached active auctions in chat
SLASH_CLAUDEAH1 = "/ah"
SlashCmdList.CLAUDEAH = function(msg)
  local ok, err = false, "addon did not finish loading (check for a Lua error on login)"
  if showAuctions then ok, err = pcall(showAuctions, msg) end
  if not ok then
    print("|cffff5555ClaudeSnapshot /ah error:|r " .. tostring(err))
  end
end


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

-- copy an unknown API result into SavedVariables-safe plain data
local function dump(v, depth)
  depth = depth or 0
  if type(v) ~= "table" then
    if type(v) == "function" or type(v) == "userdata" then return nil end
    return v
  end
  if depth > 3 then return "<deep>" end
  local o = {}
  for k, x in pairs(v) do
    if type(k) == "string" or type(k) == "number" then o[k] = dump(x, depth + 1) end
  end
  return o
end

local function charKey()
  local name = UnitName("player")
  local realm = GetRealmName()
  return (name or "?") .. "-" .. (realm or "?")
end

local function parseLink(link)
  if not link then return nil end
  local id, ench = link:match("item:(%d+):(%d*)")
  local name = link:match("%[(.-)%]")
  ench = tonumber(ench)
  if ench == 0 then ench = nil end
  return tonumber(id), name, ench
end

-- Red tooltip lines ("Mail", "Requires Level 20", "Classes: Mage") mean the item
-- can't be used/equipped by this character. Also read permanent enchant text so
-- enchants (e.g. Fiery Weapon, +7 Agility) aren't invisible to gear comparisons.
local function isRed(c)
  return type(c) == "table" and (c.r or 0) > 0.99 and (c.g or 1) < 0.2 and (c.b or 1) < 0.2
end
local function isGreen(c)
  return type(c) == "table" and (c.r or 1) < 0.2 and (c.g or 0) > 0.99 and (c.b or 1) < 0.2
end
local function tooltipExtras(link, enchantId)
  local reasons, enchants = {}, {}
  local TI = C_TooltipInfo
  local data = TI and TI.GetHyperlink and try(TI.GetHyperlink, link)
  if type(data) == "table" and type(data.lines) == "table" then
    local enchantLineType = (Enum and Enum.TooltipDataLineType and Enum.TooltipDataLineType.ItemEnchantmentPermanent) or 15
    for _, line in ipairs(data.lines) do
      if line.leftText and isRed(line.leftColor) then table.insert(reasons, line.leftText) end
      if line.rightText and isRed(line.rightColor) then table.insert(reasons, line.rightText) end
      if line.leftText and line.type == enchantLineType then
        table.insert(enchants, line.leftText)
      end
    end
    if enchantId and #enchants == 0 then
      for _, line in ipairs(data.lines) do
        local t = line.leftText
        if t and isGreen(line.leftColor)
          and not t:match("^Equip:") and not t:match("^Use:")
          and not t:match("^Chance on hit:") and not t:match("^Set:")
          and not t:match("^%(") and not t:match("^Requires ") then
          table.insert(enchants, t)
        end
      end
    end
    local blocked = (#reasons > 0) and reasons or false
    local enchant = (#enchants > 0) and table.concat(enchants, "; ") or nil
    return blocked, enchant
  end
  return nil, nil -- unknown
end

local function itemEntry(link, count)
  if not link then return nil end
  local id, name, enchantId = parseLink(link)
  local e = { id = id, name = name, link = link, count = count }
  if enchantId then e.enchantId = enchantId end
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
    e.sellPrice = info[11] -- copper per item; 0 = vendors won't buy it
  end
  if e.type == "Armor" or e.type == "Weapon" then
    -- can this character actually use it? (armor/weapon proficiency, level, class) + permanent enchant text
    local blocked, enchant = tooltipExtras(link, enchantId)
    e.blocked = blocked
    if enchant then e.enchant = enchant end
    -- real stats, including random "of the Bear" suffixes Wowhead's base tooltip lacks
    local stats = try(C_Item and C_Item.GetItemStats or GetItemStats, link)
    if type(stats) == "table" and next(stats) then
      local st = {}
      for k, v in pairs(stats) do st[_G[k] or k] = v end
      e.stats = st
    end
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
    hpCurrent = UnitHealth and UnitHealth("player"),
    power = UnitPowerMax("player"),
    powerType = select(2, UnitPowerType("player")),
    clientVersion = ver,
    clientBuild = build,
    capturedAt = date("%Y-%m-%d %H:%M:%S"),
    capturedEpoch = time(),
  }
end

local HEARTHSTONE = 6948

-- Hearthstone cooldown: start is GetTime() (uptime) seconds, so also store an epoch ready time
-- that stays meaningful on disk. Fields stay nil if neither cooldown API answers.
local function hearthCooldown(loc)
  local st, dur = try(C_Container and C_Container.GetItemCooldown, HEARTHSTONE)
  if st == nil then st, dur = try(GetItemCooldown, HEARTHSTONE) end
  if type(st) == "table" then st, dur = st.startTime, st.duration end
  if type(st) ~= "number" then return end
  local left = 0
  -- dur <= 1.5 is just the global cooldown, not the hearthstone's own
  if st > 0 and type(dur) == "number" and dur > 1.5 and GetTime then
    left = math.max(0, math.floor(st + dur - GetTime()))
  end
  loc.hearthCooldown = left
  loc.hearthReadyAt = left > 0 and (time() + left) or 0
end

local function captureLocation()
  local loc = {
    zone = GetRealZoneText(),
    zoneText = GetZoneText(),
    subzone = GetSubZoneText(),
    minimapZone = GetMinimapZoneText(),
    hearth = try(GetBindLocation),
  }
  hearthCooldown(loc)
  local count = try(C_Item and C_Item.GetItemCount, HEARTHSTONE)
  if count == nil then count = try(GetItemCount, HEARTHSTONE) end
  if type(count) == "number" then loc.hasHearthstone = count > 0 end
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

-- soulbound? (nil when the client can't say)
local function slotBound(bag, slot)
  if C_Item and C_Item.IsBound and ItemLocation and ItemLocation.CreateFromBagAndSlot then
    local loc = try(ItemLocation.CreateFromBagAndSlot, ItemLocation, bag, slot)
    if loc then
      local b = try(C_Item.IsBound, loc)
      if b ~= nil then return b and true or false end
    end
  end
  return nil
end

local function containerItem(bag, slot)
  if C_Container and C_Container.GetContainerItemInfo then
    local info = try(C_Container.GetContainerItemInfo, bag, slot)
    if info then
      local bound = info.isBound
      if bound == nil then bound = slotBound(bag, slot) end
      return info.hyperlink, info.stackCount, bound
    end
    return nil
  end
  local link = try(GetContainerItemLink, bag, slot)
  local _, count = try(GetContainerItemInfo, bag, slot)
  return link, count, slotBound(bag, slot)
end

-- the bag item itself (quiver, ammo pouch, reagent bag); nil for the backpack or when unknown
local function containerBagItem(bag)
  if bag < 1 then return nil end
  local toInv = (C_Container and C_Container.ContainerIDToInventoryID) or ContainerIDToInventoryID
  if not toInv then return nil end
  local inv = try(toInv, bag)
  if not inv then return nil end
  local link = try(GetInventoryItemLink, "player", inv)
  if not link then return nil end
  local e = itemEntry(link)
  if e then e.link = nil end
  return e
end

local function captureBags(bagList)
  local out = {}
  for _, bag in ipairs(bagList) do
    local n = containerSlots(bag)
    if n and n > 0 then
      local items = {}
      for slot = 1, n do
        local link, count, bound = containerItem(bag, slot)
        if link then
          local e = itemEntry(link, count)
          if e and bound ~= nil then e.bound = bound and true or false end
          table.insert(items, e)
        end
      end
      out[tostring(bag)] = { slots = n, items = items, bag = containerBagItem(bag) }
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
          local e = { name = r[1], category = "Professions", rank = r[3], max = r[4], id = r[7], mod = r[8] }
          -- The Professions Book's spell buttons (e.g. Enchanting's Disenchant): spellbook slots
          -- spellOffset+1 .. spellOffset+numSpells (Blizzard_ProfessionsBook/Camelot). The class tabs miss them.
          local num, offset = tonumber(r[5]) or 0, tonumber(r[6]) or 0
          local SB = C_SpellBook
          if num > 0 and SB and SB.GetSpellBookItemInfo then
            local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
            e.spells = {}
            for k = 1, num do
              local it = try(SB.GetSpellBookItemInfo, offset + k, bank)
              if type(it) == "table" and it.spellID then
                table.insert(e.spells, { name = it.name, id = it.spellID, passive = it.isPassive or nil,
                                         desc = C_Spell and C_Spell.GetSpellDescription and try(C_Spell.GetSpellDescription, it.spellID) or nil })
              end
            end
          end
          table.insert(out, e)
        end
      end
    end
  end
  -- Forever: C_SkillInfo (weapon skills, languages, ...)
  local seen = {}
  for _, e in ipairs(out) do seen[e.name] = true end
  local SI = C_SkillInfo
  if SI and SI.GetNumSkillLines and SI.GetSkillLineInfo then
    if SI.ExpandSkillHeader then for i = 1, 40 do try(SI.ExpandSkillHeader, i) end end
    local header
    for i = 1, (try(SI.GetNumSkillLines) or 0) do
      local r = tryPack(SI.GetSkillLineInfo, i)
      local t = r and r[1]
      if type(t) == "table" then
        local name = t.skillName or t.name
        if t.isHeader or t.header then header = name
        elseif name and not seen[name] then
          seen[name] = true
          table.insert(out, { name = name, category = header, rank = t.skillRank or t.rank, max = t.skillMaxRank or t.maxRank,
                              mod = t.skillModifier or t.modifier, raw = dump(t) })
        end
      elseif r and type(t) == "string" then
        if r[2] then header = t else table.insert(out, { name = t, category = header, rank = r[4], max = r[7], temp = r[5], mod = r[6] }) end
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
  local diet = tryPack(C_PetInfo and C_PetInfo.GetPetFoodTypes or GetPetFoodTypes)
  if diet and type(diet[1]) == "table" then
    local t = diet[1]; diet = { n = #t }; for i, v in ipairs(t) do diet[i] = v end
  end
  local pt = C_PetInfo and C_PetInfo.GetPetTalentTree and tryPack(C_PetInfo.GetPetTalentTree)
  if pt and pt.n > 0 then p.talentTreeRaw = dump(pt) end
  if diet and diet.n > 0 then
    p.diet = {}
    for i = 1, diet.n do if diet[i] then table.insert(p.diet, diet[i]) end end
  end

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
    if name then table.insert(bar, { slot = i, name = _G[name] or name, autocast = autoCastEnabled or nil, active = isActive or nil }) end
  end
  p.actionBar = bar
  return p
end

local function auraList(filter)
  local out = {}
  local now = GetTime and GetTime() or 0
  for i = 1, 40 do
    local a
    if C_UnitAuras and C_UnitAuras.GetAuraDataByIndex then
      a = try(C_UnitAuras.GetAuraDataByIndex, "player", i, filter)
    else
      local r = tryPack(UnitAura or (filter == "HELPFUL" and UnitBuff or UnitDebuff), "player", i, filter)
      if r and r[1] then a = { name = r[1], applications = r[3], duration = r[5], expirationTime = r[6], spellId = r[10] } end
    end
    if not (a and a.name) then break end
    local e = { name = a.name, spellId = a.spellId }
    if a.applications and a.applications > 1 then e.stacks = a.applications end
    if a.expirationTime and a.expirationTime > 0 then e.remaining = math.floor(a.expirationTime - now) end
    table.insert(out, e)
  end
  return out
end

local function captureBuffs()
  return auraList("HELPFUL")
end

local function captureDebuffs()
  return auraList("HARMFUL")
end

-- Armor/weapon proficiencies. The spellbook lumps these into "Armor Proficiency",
-- so test the individual proficiency spells.
local PROFICIENCIES = {
  Cloth = 9078, Leather = 9077, Mail = 8737, Plate = 750, Shield = 9116,
  Bows = 264, Guns = 266, Crossbows = 5011, Thrown = 2567, Wands = 5009,
  Daggers = 1180, ["Fist Weapons"] = 15590, Staves = 227, Polearms = 200,
  ["One-Handed Axes"] = 196, ["Two-Handed Axes"] = 197,
  ["One-Handed Maces"] = 198, ["Two-Handed Maces"] = 199,
  ["One-Handed Swords"] = 201, ["Two-Handed Swords"] = 202,
  ["Dual Wield"] = 674,
}
local function knows(id)
  local v = try(IsPlayerSpell, id)
  if v == nil then v = try(IsSpellKnown, id) end
  if v == nil and C_SpellBook and C_SpellBook.IsSpellKnown then v = try(C_SpellBook.IsSpellKnown, id) end
  return v
end
local function captureProficiencies()
  local known, missing = {}, {}
  for name, id in pairs(PROFICIENCIES) do
    local k = knows(id)
    if k == true then table.insert(known, name) elseif k == false then table.insert(missing, name) end
  end
  table.sort(known); table.sort(missing)
  return { known = known, missing = missing }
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

-- What's on the action bars (slot -> spell/item/macro name).
local function captureActionBars()
  local out = {}
  for slot = 1, 120 do
    local kind, id = try(GetActionInfo, slot)
    if kind then
      local name
      if kind == "spell" then name = spellName(id)
      elseif kind == "item" then name = try(C_Item and C_Item.GetItemNameByID or GetItemInfo, id)
      elseif kind == "macro" then name = try(GetMacroInfo, id) or try(GetActionText, slot)
      end
      -- icon: fileDataID of what the button shows now (macros: the #showtooltip spell's icon)
      table.insert(out, { slot = slot, kind = kind, id = id, name = name or try(GetActionText, slot),
                          icon = try(GetActionTexture, slot) })
    end
  end
  return out
end

-- Equipment Manager sets. The game keeps them on the server, not in SavedVariables. When it lists
-- none, the last list it gave is kept (see the driver below), so a lost set can be rebuilt.
local function captureGearSets()
  local out = {}
  local E = C_EquipmentSet
  if not E then return out end
  for _, setID in ipairs(try(E.GetEquipmentSetIDs) or {}) do
    local name, _, _, isEquipped, numItems, _, _, numLost = try(E.GetEquipmentSetInfo, setID)
    if name then
      local items = {}
      for slot, id in pairs(try(E.GetItemIDs, setID) or {}) do
        if type(id) == "number" and id > 1 then -- 0/1/-1: empty or ignored slot
          table.insert(items, { slot = slot, id = id, name = try(C_Item and C_Item.GetItemNameByID or GetItemInfo, id) })
        end
      end
      table.sort(items, function(a, b) return a.slot < b.slot end)
      table.insert(out, { id = setID, name = name, equipped = isEquipped or nil, numItems = numItems, missing = numLost, items = items })
    end
  end
  return out
end

-- Currencies (Forever may track Legacy points etc. here).
local function captureCurrencies()
  local out = {}
  local C = C_CurrencyInfo
  if C and C.GetCurrencyListSize and C.GetCurrencyListInfo then
    for i = 1, (try(C.GetCurrencyListSize) or 0) do
      local c = try(C.GetCurrencyListInfo, i)
      if type(c) == "table" and c.name and not c.isHeader then
        table.insert(out, { name = c.name, quantity = c.quantity, max = (c.maxQuantity and c.maxQuantity > 0) and c.maxQuantity or nil })
      end
    end
  end
  return out
end

-- Which API families exist in this client; tells us why a section comes back empty.
local function captureApiProbe()
  local names = { "GetNumSkillLines", "GetSkillLineInfo", "GetProfessions", "IsPlayerSpell", "GetWeaponSkill",
    "GetCombatRatingBonus", "GetTradeSkillLine", "GetNumTradeSkills", "NumTaxiNodes", "GetPetFoodTypes",
    "GetActionInfo", "RequestTimePlayed", "GetNumSavedInstances" }
  local ns2 = { "C_TradeSkillUI", "C_TaxiMap", "C_TooltipInfo", "C_CurrencyInfo", "C_SpellBook", "C_Container",
    "C_UnitAuras", "C_PlayerInfo", "C_Traits" }
  local out = {}
  for _, n in ipairs(names) do out[n] = type(_G[n]) == "function" end
  for _, n in ipairs(ns2) do out[n] = type(_G[n]) == "table" end
  out.numSkillLines = try(GetNumSkillLines)
  return out
end

-- Interface/combat settings (CVars). A CVar this client doesn't have is saved as false,
-- so "Forever has no such option" can be told apart from "it's switched off".
local CVARS = { "autoRangedCombat", "autoSelfCast", "stopAutoAttackOnTargetChange", "assistAttack",
  "autoInteract", "autoLootDefault", "autoDismount", "autoDismountFlying", "autoUnshift", "autoClearAFK",
  "ActionButtonUseKeyDown", "ActionButtonUseKeyHeldSpell", "deselectOnClick", "enableMouseoverCast",
  "softTargetEnemy", "SpellQueueWindow" }
local function captureCVars()
  local get = (C_CVar and C_CVar.GetCVar) or GetCVar
  local getDefault = (C_CVar and C_CVar.GetCVarDefault) or GetCVarDefault
  local out = { known = {} }
  for _, name in ipairs(CVARS) do
    local v = try(get, name)
    if v == nil then out.known[name] = false
    else out.known[name] = { value = v, default = try(getDefault, name) } end
  end
  -- If the client can list its console commands, also keep every CVar whose name looks
  -- combat-related, in case Forever renamed one.
  if type(ConsoleGetAllCommands) == "function" then
    local found = {}
    for _, c in ipairs(try(ConsoleGetAllCommands) or {}) do
      local n = type(c) == "table" and c.command
      local l = n and n:lower() or ""
      if l:find("auto") or l:find("attack") or l:find("shot") or l:find("ranged") or l:find("combat") then
        found[n] = try(get, n) or c.help or true
      end
    end
    out.listed = found
  end
  return out
end

-- Stance bar / shapeshift forms. Macro [form:N] / [stance:N] conditionals count these, so this
-- says whether e.g. hunter aspects can be tested in a macro. Saved as { count = 0 } when none.
local function captureForms()
  local n = try(GetNumShapeshiftForms) or 0
  local out = { count = n, active = try(GetShapeshiftForm), list = {} }
  for i = 1, n do
    local r = tryPack(GetShapeshiftFormInfo, i)
    if r then
      -- modern clients: icon, active, castable, spellID; 1.12: icon, name, active, castable
      local e = { index = i }
      if type(r[2]) == "string" then e.name, e.active, e.castable = r[2], r[3], r[4]
      else e.active, e.castable, e.spellId = r[2], r[3], r[4]; e.name = e.spellId and spellName(e.spellId) end
      out.list[#out.list + 1] = e
    end
  end
  return out
end

local function spellDesc(id)
  if not id then return nil end
  local d = C_Spell and C_Spell.GetSpellDescription and try(C_Spell.GetSpellDescription, id)
  if not d or d == "" then d = try(GetSpellDescription, id) end
  if d == "" then d = nil end
  return d
end

-- The whole talent tree, taken or not, with descriptions (Forever reworked every tree).
local function captureConfigTree(configId)
  local config = configId and try(C_Traits.GetConfigInfo, configId)
  if not (config and config.treeIDs) then return nil end
  local out = { configId = configId, name = config.name, type = config.type, trees = {} }
  for _, treeId in ipairs(config.treeIDs) do
    local nodes = {}
    for _, nodeId in ipairs(try(C_Traits.GetTreeNodes, treeId) or {}) do
      local node = try(C_Traits.GetNodeInfo, configId, nodeId)
      if node and node.ID and node.ID ~= 0 then
        local n = { id = nodeId, x = node.posX, y = node.posY, rank = node.activeRank, max = node.maxRanks,
                    visible = node.isVisible, entries = {} }
        for _, entryId in ipairs(node.entryIDs or {}) do
          local e = try(C_Traits.GetEntryInfo, configId, entryId)
          local def = e and e.definitionID and try(C_Traits.GetDefinitionInfo, e.definitionID)
          local sid = def and (def.spellID or def.overriddenSpellID)
          local desc = spellDesc(sid)
          if not desc and C_Traits.GetTraitDescription then
            desc = try(C_Traits.GetTraitDescription, entryId, math.max(node.activeRank or 0, 1))
            if desc == "" then desc = nil end
          end
          table.insert(n.entries, { id = entryId, spellId = sid, name = (sid and spellName(sid)) or (def and def.overrideName),
                                    desc = desc, max = e and e.maxRanks })
        end
        if node.visibleEdges then
          n.unlocks = {}
          for _, edge in ipairs(node.visibleEdges) do table.insert(n.unlocks, edge.targetNode) end
        end
        table.insert(nodes, n)
      end
    end
    out.trees[tostring(treeId)] = nodes
    local cur = C_Traits.GetTreeCurrencyInfo and try(C_Traits.GetTreeCurrencyInfo, configId, treeId, false)
    if type(cur) == "table" and next(cur) then
      out.currency = out.currency or {}
      out.currency[tostring(treeId)] = dump(cur)
    end
  end
  return out
end

local function captureTalentTree()
  if not (C_ClassTalents and C_Traits) then return nil end
  return captureConfigTree(try(C_ClassTalents.GetActiveConfigID))
end

-- Every other trait config the game has (Forever's Legacy points may be one).
local function captureOtherTraits()
  if not (C_Traits and C_Traits.GetConfigsByType) then return nil end
  local active = C_ClassTalents and try(C_ClassTalents.GetActiveConfigID)
  local out, seen = {}, {}
  for ty = 0, 12 do
    for _, id in ipairs(try(C_Traits.GetConfigsByType, ty) or {}) do
      if id ~= active and not seen[id] then
        seen[id] = true
        local t = captureConfigTree(id)
        if t then t.configType = ty; table.insert(out, t) end
      end
    end
  end
  return out
end

-- Every spellbook ability with its ID and Forever's own description.
local function captureSpellDetails()
  local out = {}
  local SB = C_SpellBook
  if SB and SB.GetNumSpellBookSkillLines and SB.GetSpellBookItemInfo then
    local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
    for line = 1, (try(SB.GetNumSpellBookSkillLines) or 0) do
      local info = try(SB.GetSpellBookSkillLineInfo, line)
      if info and info.name then
        for i = (info.itemIndexOffset or 0) + 1, (info.itemIndexOffset or 0) + (info.numSpellBookItems or 0) do
          local it = try(SB.GetSpellBookItemInfo, i, bank)
          if type(it) == "table" and it.spellID then
            table.insert(out, { tab = info.name, name = it.name, sub = it.subName ~= "" and it.subName or nil,
              id = it.spellID, passive = it.isPassive or nil, desc = spellDesc(it.spellID) })
          end
        end
      end
    end
    if #out > 0 then return out end
  end
  for tab = 1, (try(GetNumSpellTabs) or 0) do
    local tname, _, offset, num = try(GetSpellTabInfo, tab)
    for i = (offset or 0) + 1, (offset or 0) + (num or 0) do
      local _, id = try(GetSpellBookItemInfo, i, "spell")
      local name, sub = try(GetSpellBookItemName, i, "spell")
      if id then table.insert(out, { tab = tname, name = name, sub = sub ~= "" and sub or nil, id = id, desc = spellDesc(id) }) end
    end
  end
  return out
end

-- Quest text and reward choices for quests in the log.
local function captureQuestDetails()
  local out = {}
  if not (C_QuestLog and C_QuestLog.GetNumQuestLogEntries and C_QuestLog.SetSelectedQuest) then return out end
  local prevSel = try(C_QuestLog.GetSelectedQuest)
  for i = 1, (try(C_QuestLog.GetNumQuestLogEntries) or 0) do
    local q = try(C_QuestLog.GetInfo, i)
    if q and not q.isHeader and q.questID then
      try(C_QuestLog.SetSelectedQuest, q.questID)
      local d = { id = q.questID, title = q.title, choices = {}, rewards = {} }
      local _, obj = try(GetQuestLogQuestText)
      d.objectiveText = obj
      d.money = try(GetQuestLogRewardMoney)
      d.xp = try(GetQuestLogRewardXP)
      -- reward data loads lazily; ask for it so the next periodic capture has it
      if (d.xp or 0) == 0 and (d.money or 0) == 0 and C_QuestLog.RequestLoadQuestByID then
        try(C_QuestLog.RequestLoadQuestByID, q.questID)
      end
      for j = 1, (try(GetNumQuestLogChoices, q.questID, true) or try(GetNumQuestLogChoices) or 0) do
        local name, _, count = try(GetQuestLogChoiceInfo, j)
        local link = try(GetQuestLogItemLink, "choice", j)
        table.insert(d.choices, itemEntry(link, count) or { name = name, count = count })
      end
      for j = 1, (try(GetNumQuestLogRewards, q.questID) or try(GetNumQuestLogRewards) or 0) do
        local name, _, count = try(GetQuestLogRewardInfo, j)
        local link = try(GetQuestLogItemLink, "reward", j)
        table.insert(d.rewards, itemEntry(link, count) or { name = name, count = count })
      end
      table.insert(out, d)
    end
  end
  if prevSel then try(C_QuestLog.SetSelectedQuest, prevSel) end
  return out
end

local function captureMacros()
  local out = {}
  local nAcct, nChar = try(GetNumMacros)
  local function add(i, scope)
    local name, icon, body = try(GetMacroInfo, i)
    if name then table.insert(out, { name = name, scope = scope, body = body, icon = icon }) end
  end
  for i = 1, (nAcct or 0) do add(i, "account") end
  for i = 1, (nChar or 0) do add(120 + i, "character") end
  return out
end

local function captureAddons()
  local out = {}
  local A = C_AddOns
  local num = (A and try(A.GetNumAddOns)) or try(GetNumAddOns) or 0
  for i = 1, num do
    local name, title = try(A and A.GetAddOnInfo or GetAddOnInfo, i)
    local loaded = try(A and A.IsAddOnLoaded or IsAddOnLoaded, i)
    local ver = try(A and A.GetAddOnMetadata or GetAddOnMetadata, i, "Version")
    if name then table.insert(out, { name = name, version = ver, loaded = loaded and true or false }) end
  end
  return out
end

-- Legacy Challenges (Forever's account-wide replacement for achievements).
local function captureLegacyChallenges()
  if not (GetCategoryList and GetCategoryNumAchievements and GetAchievementInfo) then return nil end
  local cats = try(GetCategoryList)
  if type(cats) ~= "table" or #cats == 0 then return nil end
  local catName, catParent = {}, {}
  for _, cid in ipairs(cats) do
    local name, parentId = try(GetCategoryInfo, cid)
    catName[cid] = name
    catParent[cid] = parentId
  end
  local function fullCat(cid)
    local name = catName[cid] or tostring(cid)
    local pid = catParent[cid]
    if pid and pid ~= -1 and catName[pid] then return catName[pid] .. " > " .. name end
    return name
  end
  local out, seen = {}, {}
  for _, cid in ipairs(cats) do
    local num = try(GetCategoryNumAchievements, cid) or 0
    for i = 1, num do
      local id, name, points, completed, _, _, _, desc, _, _, reward, _, wasEarnedByMe, earnedBy =
        try(GetAchievementInfo, cid, i)
      if id and not seen[id] then
        seen[id] = true
        local e = {
          id = id,
          name = name,
          category = fullCat(cid),
          points = points,
          desc = (desc and desc ~= "") and desc or nil,
          completed = completed and true or false,
          earnedByMe = wasEarnedByMe and true or false,
          earnedBy = (earnedBy and earnedBy ~= "") and earnedBy or nil,
          reward = (reward and reward ~= "") and reward or nil,
        }
        if GetAchievementNumCriteria and GetAchievementCriteriaInfo then
          local nc = try(GetAchievementNumCriteria, id) or 0
          if nc > 0 then
            local crits = {}
            for j = 1, nc do
              local cdesc, _, cdone, qty, reqQty, _, _, _, qtyStr = try(GetAchievementCriteriaInfo, id, j)
              if cdesc then
                table.insert(crits, {
                  desc = cdesc,
                  done = cdone and true or false,
                  qty = (reqQty and reqQty > 1) and qty or nil,
                  req = (reqQty and reqQty > 1) and reqQty or nil,
                  text = (qtyStr and qtyStr ~= "" and qtyStr ~= "0/1" and qtyStr ~= "1/1") and qtyStr or nil,
                })
              end
            end
            if #crits > 0 then e.criteria = crits end
          end
        end
        table.insert(out, e)
      end
    end
  end
  return out
end

-- Every C_* namespace in this client, with its function names: shows where
-- Forever-only systems (Legacy, Camping, ...) live.
local function captureNamespaces()
  local out = {}
  for k, v in pairs(_G) do
    if type(k) == "string" and k:sub(1, 2) == "C_" and type(v) == "table" then
      local fns = {}
      for fk, fv in pairs(v) do if type(fv) == "function" then table.insert(fns, fk) end end
      table.sort(fns)
      out[k] = table.concat(fns, " ")
    end
  end
  return out
end

-- The game's own damage meter, per player, for the last dungeon/raid. Read only inside an instance
-- and out of combat (Forever hides the numbers in combat); elsewhere this returns {} so the driver
-- keeps the last run's numbers. "Overall" covers everything since the meter was last reset.
local METER_TYPES = { damage = 0, healing = 2, interrupts = 5, dispels = 6, damageTaken = 7, deaths = 9 } -- Enum.DamageMeterType
local METER_MIN_FIGHT, METER_MAX_FIGHTS = 30, 25 -- seconds; fights kept
local function meterSources(session)
  local out = {}
  local function plain(v)
    if issecretvalue and issecretvalue(v) then return nil end
    return v
  end
  for _, c in ipairs(type(session) == "table" and session.combatSources or {}) do
    table.insert(out, { name = plain(c.name), class = plain(c.classFilename), me = plain(c.isLocalPlayer) or nil,
      total = plain(c.totalAmount), perSecond = plain(c.amountPerSecond) })
  end
  return out
end
local function captureDungeonMeter()
  local D = C_DamageMeter
  local inside, kind = try(IsInInstance)
  if not D or not inside or (kind ~= "party" and kind ~= "raid") or InCombatLockdown() then return {} end
  local out = { overall = {}, fights = {} }
  for name, id in pairs(METER_TYPES) do
    local list = meterSources(try(D.GetCombatSessionFromType, 0, id)) -- 0 = Overall
    if #list > 0 then out.overall[name] = list end
  end
  if not next(out.overall) then return {} end
  out.instance = try(GetInstanceInfo)
  out.at = date("%Y-%m-%d %H:%M:%S")
  out.seconds = try(D.GetSessionDurationSeconds, 0)
  local long = {}
  for _, a in ipairs(try(D.GetAvailableCombatSessions) or {}) do
    if (a.durationSeconds or 0) >= METER_MIN_FIGHT then table.insert(long, a) end
  end
  for i = math.max(1, #long - METER_MAX_FIGHTS + 1), #long do
    local a = long[i]
    table.insert(out.fights, { name = a.name, seconds = a.durationSeconds,
      damage = meterSources(try(D.GetCombatSessionFromID, a.sessionID, METER_TYPES.damage)),
      healing = meterSources(try(D.GetCombatSessionFromID, a.sessionID, METER_TYPES.healing)) })
  end
  return out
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
  { "debuffs", captureDebuffs },
  { "proficiencies", captureProficiencies },
  { "actionBars", captureActionBars },
  { "gearSets", captureGearSets },
  { "currencies", captureCurrencies },
  { "apiProbe", captureApiProbe },
  { "cvars", captureCVars },
  { "forms", captureForms },
  { "talentTree", captureTalentTree },
  { "otherTraits", captureOtherTraits },
  { "spellDetails", captureSpellDetails },
  { "questDetails", captureQuestDetails },
  { "macros", captureMacros },
  { "addons", captureAddons },
  { "bindings", captureBindings },
  { "legacyChallenges", captureLegacyChallenges },
  { "dungeonMeter", captureDungeonMeter },
}

-- Some APIs return nothing during logout; keep the last good value instead of
-- overwriting it with an empty/errored one. (pet/buffs legitimately go empty.)
local MAY_BE_EMPTY = { pet = true, buffs = true, debuffs = true, quests = true, currencies = true, questDetails = true, macros = true, otherTraits = true }

-- At logout (and right after login) Forever's quest log keeps titles but reports level 0 and no
-- rewards. Per quest, keep the last real values instead of saving zeros; `carriedFrom` is when
-- they were actually read.
local QUEST_CARRY = { quests = { "level" }, questDetails = { "xp", "money", "choices", "rewards" } }
local function questUnloaded(name, q)
  if name == "quests" then return (q.level or 0) == 0 end
  return (q.xp or 0) == 0 and (q.money or 0) == 0 and isEmpty(q.choices) and isEmpty(q.rewards)
end
local function carryQuestFields(name, new, old, oldTime)
  if type(new) ~= "table" or type(old) ~= "table" or new._error then return end
  local byId = {}
  for _, q in ipairs(old) do
    if type(q) == "table" and q.id then byId[q.id] = q end
  end
  for _, q in ipairs(new) do
    local o = type(q) == "table" and q.id and byId[q.id]
    if o and questUnloaded(name, q) and not questUnloaded(name, o) then
      for _, f in ipairs(QUEST_CARRY[name]) do q[f] = o[f] end
      q.carriedFrom = o.carriedFrom or oldTime or "previous capture"
    end
  end
end

-- Every icon the macro icon picker offers: the same four C calls Blizzard's IconDataProvider
-- makes (Blizzard_FrameXMLBase/IconDataProvider.lua). Each fills the table it is given with
-- fileDataIDs (or INTERFACE\ICONS\ file names). The list is fixed per client build.
local function captureMacroIcons()
  local function grab(fn)
    local t = {}
    try(fn, t)
    return t
  end
  local out = {
    looseSpell = grab(GetLooseMacroIcons), looseItem = grab(GetLooseMacroItemIcons),
    spell = grab(GetMacroIcons), item = grab(GetMacroItemIcons),
  }
  local n = #out.looseSpell + #out.looseItem + #out.spell + #out.item
  if n == 0 then return nil end
  out.count = n
  return out
end

-- Some logouts (including the /reload that /snap does, which fires PLAYER_LOGOUT too) run after
-- Forever has torn the player down: max health 0, XP 0/0, money 0, a stale level, no map position.
-- None of those are "empty", so the per-section fallback below doesn't catch them; saving would
-- wipe the last good capture. A live player (even dead or a ghost) always has max health > 0.
local function playerTornDown()
  local hp = try(UnitHealthMax, "player")
  return not hp or hp == 0
end

capture = function(reason)
  local key = charKey()
  local prev = ClaudeSnapshotDB[key] or {}
  if prev.basics and playerTornDown() then
    prev.skippedCapture = { reason = reason, at = date("%Y-%m-%d %H:%M:%S") }
    ClaudeSnapshotDB._last = key
    return prev
  end
  local snap = { reason = reason, bank = prev.bank, bankCapturedAt = prev.bankCapturedAt,
    stable = prev.stable, stableCapturedAt = prev.stableCapturedAt,
    beastTraining = prev.beastTraining, tradeskills = prev.tradeskills, flightPaths = prev.flightPaths, sectionAge = {} }
  local now = date("%Y-%m-%d %H:%M:%S")
  for _, s in ipairs(SECTIONS) do
    local name, fn = s[1], s[2]
    local val = section(name, fn)
    if QUEST_CARRY[name] then
      carryQuestFields(name, val, prev[name], prev.sectionAge and prev.sectionAge[name])
    end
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
  -- account-wide, once per client build: the C_* API surface
  local build = select(2, GetBuildInfo())
  if ClaudeSnapshotDB._namespacesBuild ~= build then
    local ok, ns = pcall(captureNamespaces)
    if ok then ClaudeSnapshotDB._namespaces, ClaudeSnapshotDB._namespacesBuild = ns, build end
  end
  if ClaudeSnapshotDB._macroIconsBuild ~= build then
    local ok, icons = pcall(captureMacroIcons)
    if ok and icons then ClaudeSnapshotDB._macroIcons, ClaudeSnapshotDB._macroIconsBuild = icons, build end
  end
  return snap
end

-- Bank containers. Forever uses retail-style bank tabs (Syndicator stores them as bankTabs):
-- C_Bank.FetchPurchasedBankTabIDs(Enum.BankType.X) gives their container IDs. Fall back to the
-- classic layout (-1 = main bank, 6-12 = bank bags; 5 is the player's reagent bag).
local function bankContainers(bankType)
  local ids = {}
  local BT = Enum and Enum.BankType and Enum.BankType[bankType]
  if BT and C_Bank and C_Bank.FetchPurchasedBankTabIDs then
    for _, id in ipairs(try(C_Bank.FetchPurchasedBankTabIDs, BT) or {}) do table.insert(ids, id) end
  end
  if bankType == "Character" then
    if #ids == 0 then ids = { 6, 7, 8, 9, 10, 11, 12 } end
    table.insert(ids, 1, -1)
  end
  return ids
end

-- Only readable while the bank is open; refreshed on every bag change until it closes
-- (moving items in/out of a bank tab fires BAG_UPDATE*, not PLAYERBANKSLOTS_CHANGED).
local function captureBank()
  local key = charKey()
  local now = date("%Y-%m-%d %H:%M:%S")
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  ClaudeSnapshotDB[key].bank = captureBags(bankContainers("Character"))
  ClaudeSnapshotDB[key].bankCapturedAt = now
  local acct = bankContainers("Account")
  if #acct > 0 and (not (C_Bank and C_Bank.CanViewBank) or try(C_Bank.CanViewBank, Enum.BankType.Account)) then
    ClaudeSnapshotDB._accountBank = captureBags(acct)
    ClaudeSnapshotDB._accountBankCapturedAt = now
  end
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

-- The continent a map belongs to (walks up parentMapID to a map of type Continent = 2).
local function continentName(mapID)
  local guard = 0
  while mapID and guard < 10 do
    local info = try(C_Map.GetMapInfo, mapID)
    if not info then return nil end
    if info.mapType == 2 then return info.name end
    mapID, guard = info.parentMapID, guard + 1
  end
end

-- Flight paths this character knows. Only readable while the flight map is open, and the
-- flight map only lists the current continent's nodes, so each continent is kept separately.
local function captureTaxi()
  local known = {}
  local TM = C_TaxiMap
  local mapID = C_Map and try(C_Map.GetBestMapForUnit, "player")
  if TM and TM.GetAllTaxiNodes and mapID then
    for _, n in ipairs(try(TM.GetAllTaxiNodes, mapID) or {}) do
      -- state: 0 current, 1 reachable, 2 unreachable (unknown)
      if n.name and n.state ~= 2 then table.insert(known, n.name) end
    end
  end
  if #known == 0 and NumTaxiNodes then
    for i = 1, (try(NumTaxiNodes) or 0) do
      local t = try(TaxiNodeGetType, i)
      if t == "CURRENT" or t == "REACHABLE" then table.insert(known, try(TaxiNodeName, i)) end
    end
  end
  if #known == 0 then return end
  table.sort(known)
  local key = charKey()
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  local prev = ClaudeSnapshotDB[key].flightPaths or {}
  local by = prev.byContinent or {}
  if not prev.byContinent and prev.known then
    by["(older capture, continent not recorded)"] = { known = prev.known, capturedAt = prev.capturedAt }
  end
  local now = date("%Y-%m-%d %H:%M:%S")
  by[(mapID and continentName(mapID)) or "(continent unknown)"] = { known = known, capturedAt = now }
  local all, seen = {}, {}
  for _, c in pairs(by) do
    for _, n in ipairs(c.known or {}) do
      if not seen[n] then seen[n] = true; table.insert(all, n) end
    end
  end
  table.sort(all)
  ClaudeSnapshotDB[key].flightPaths = { known = all, capturedAt = now, byContinent = by }
end

-- Profession window: every known recipe, its skill-up colour and reagents.
-- Only readable while the profession window is open.
local DIFF = { [0] = "optimal", [1] = "medium", [2] = "easy", [3] = "trivial" }
local function captureTradeSkill()
  local prof = { recipes = {}, capturedAt = date("%Y-%m-%d %H:%M:%S") }
  local T = C_TradeSkillUI
  -- Someone else's window (a chat link, a guild view, an NPC crafter) isn't what this character knows.
  for _, fn in ipairs({ "IsTradeSkillLinked", "IsTradeSkillGuild", "IsTradeSkillGuildMember", "IsNPCCrafting" }) do
    if T and T[fn] and try(T[fn]) then return end
  end
  if T and T.GetAllRecipeIDs and T.GetRecipeInfo then
    local line = T.GetBaseProfessionInfo and try(T.GetBaseProfessionInfo)
      or (T.GetChildProfessionInfo and try(T.GetChildProfessionInfo))
    if type(line) == "table" then
      prof.name = line.professionName or line.parentProfessionName
      prof.rank, prof.max = line.skillLevel, line.maxSkillLevel
    end
    for _, id in ipairs(try(T.GetAllRecipeIDs) or {}) do
      local r = try(T.GetRecipeInfo, id)
      if type(r) == "table" and r.learned then
        local e = { name = r.name, id = id, difficulty = DIFF[r.relativeDifficulty] or r.relativeDifficulty,
                    available = r.numAvailable, reagents = {} }
        local cd = T.GetRecipeCooldown and try(T.GetRecipeCooldown, id) -- seconds left, e.g. Mooncloth
        if type(cd) == "number" and cd > 60 then e.readyAt = date("%Y-%m-%d %H:%M", time() + cd) end
        local sch = T.GetRecipeSchematic and try(T.GetRecipeSchematic, id, false)
        if type(sch) == "table" then
          e.creates = sch.outputItemID
          for _, slot in ipairs(sch.reagentSlotSchematics or {}) do
            local rg = slot.reagents and slot.reagents[1]
            if rg and rg.itemID then
              local nm = try(C_Item and C_Item.GetItemNameByID or GetItemInfo, rg.itemID)
              table.insert(e.reagents, { id = rg.itemID, name = nm, count = slot.quantityRequired })
            end
          end
        end
        table.insert(prof.recipes, e)
      end
    end
  end
  if #prof.recipes == 0 and GetNumTradeSkills then
    local name, rank, max = try(GetTradeSkillLine)
    prof.name, prof.rank, prof.max = name, rank, max
    for i = 1, (try(GetNumTradeSkills) or 0) do
      local nm, kind, avail = try(GetTradeSkillInfo, i)
      if nm and kind ~= "header" and kind ~= "subheader" then
        local e = { name = nm, difficulty = kind, available = avail, reagents = {} }
        local link = try(GetTradeSkillItemLink, i)
        e.creates = link and tonumber(link:match("item:(%d+)"))
        for j = 1, (try(GetTradeSkillNumReagents, i) or 0) do
          local rn, _, cnt = try(GetTradeSkillReagentInfo, i, j)
          local rl = try(GetTradeSkillReagentItemLink, i, j)
          table.insert(e.reagents, { id = rl and tonumber(rl:match("item:(%d+)")), name = rn, count = cnt })
        end
        table.insert(prof.recipes, e)
      end
    end
  end
  if not prof.name or #prof.recipes == 0 then return end
  local key = charKey()
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  ClaudeSnapshotDB[key].tradeskills = ClaudeSnapshotDB[key].tradeskills or {}
  ClaudeSnapshotDB[key].tradeskills[prof.name] = prof
end

-- /ah [all]: print cached active auctions from Syndicator (with posted buyout from Auctionator).
local function formatCopper(copper)
  copper = math.floor((copper or 0) + 0.5)
  local g = math.floor(copper / 10000)
  local s = math.floor((copper % 10000) / 100)
  local c = copper % 100
  local parts = {}
  if g > 0 then table.insert(parts, g .. "|cffffd700g|r") end
  if s > 0 or (g > 0 and c > 0) then table.insert(parts, s .. "|cffc7c7cfs|r") end
  if c > 0 or #parts == 0 then table.insert(parts, c .. "|cffeda55fc|r") end
  return table.concat(parts, " ")
end

local function formatTimeLeft(exp, now)
  if type(exp) ~= "number" or exp <= 0 then return "|cff999999?|r" end
  local left = math.floor(exp - now)
  if left <= 0 then return "|cffff6666expired?|r" end
  local h = math.floor(left / 3600)
  local m = math.floor((left % 3600) / 60)
  local color = (left < 7200) and "|cffffff55" or "|cff55ff55"
  if h > 0 then
    return color .. h .. "h " .. m .. "m left|r"
  end
  return color .. math.max(1, m) .. "m left|r"
end

local function lookupPostedPrice(auction, now)
  if type(AUCTIONATOR_POSTING_HISTORY) ~= "table" then return nil end
  local iid = auction.itemID
  if not iid then return nil end
  local idStr = tostring(iid)
  local exp = auction.expirationTime
  local linkName = type(auction.itemLink) == "string" and auction.itemLink:match("%[(.-)%]") or ""
  local suffix = linkName:match(" (of .+)$")

  local candidateKeys = {}
  if suffix then
    table.insert(candidateKeys, "gr:" .. idStr .. ":" .. suffix)
  end
  -- Check any gr:<id>:* keys (Auctionator uses gr:<id>:<ilvl> or gr:<id>:<suffix>)
  local prefix = "gr:" .. idStr .. ":"
  for k, v in pairs(AUCTIONATOR_POSTING_HISTORY) do
    if type(k) == "string" and k:sub(1, #prefix) == prefix and type(v) == "table" and #v > 0 then
      local seen = false
      for _, ck in ipairs(candidateKeys) do
        if ck == k then seen = true; break end
      end
      if not seen then table.insert(candidateKeys, k) end
    end
  end
  table.insert(candidateKeys, idStr)

  local best = nil
  for _, k in ipairs(candidateKeys) do
    local entries = AUCTIONATOR_POSTING_HISTORY[k]
    if type(entries) == "table" and #entries > 0 then
      local validBest, anyBest = nil, nil
      for _, e in ipairs(entries) do
        if type(e) == "table" and type(e.price) == "number" then
          local t = e.time or 0
          if not anyBest or t > (anyBest.time or 0) then anyBest = e end
          if not exp or t <= exp then
            if not validBest or t > (validBest.time or 0) then validBest = e end
          end
        end
      end
      best = validBest or anyBest
      if best then break end
    end
  end
  return best and best.price or nil
end

local function printCharAuctions(cname, cdata, now)
  local aucs = type(cdata) == "table" and type(cdata.auctions) == "table" and cdata.auctions or {}
  local label = cname
  if type(cdata) == "table" and type(cdata.details) == "table" and cdata.details.character then
    label = cdata.details.character
  end
  if #aucs == 0 then
    print("|cff88ccffAuctions (" .. label .. "):|r none cached.")
    return 0, 0
  end

  local sorted = {}
  for i = 1, #aucs do sorted[i] = aucs[i] end
  table.sort(sorted, function(a, b)
    return (a.expirationTime or 0) < (b.expirationTime or 0)
  end)

  local totalCopper, expiredCount = 0, 0
  local lines = {}
  for _, a in ipairs(sorted) do
    local cnt = a.itemCount or 1
    local link = a.itemLink or ("item:" .. tostring(a.itemID or "?"))
    local qtyStr = cnt > 1 and (" x" .. cnt) or ""
    local price = lookupPostedPrice(a, now)
    local priceStr
    if price then
      totalCopper = totalCopper + (price * cnt)
      if cnt > 1 then
        priceStr = formatCopper(price) .. " ea (" .. formatCopper(price * cnt) .. ")"
      else
        priceStr = formatCopper(price)
      end
    else
      priceStr = "|cff999999price?|r"
    end
    if type(a.expirationTime) == "number" and a.expirationTime <= now then
      expiredCount = expiredCount + 1
    end
    table.insert(lines, "  " .. link .. qtyStr .. " — " .. priceStr .. " — " .. formatTimeLeft(a.expirationTime, now))
  end

  local totalStr = totalCopper > 0 and (", ~" .. formatCopper(totalCopper) .. " total") or ""
  print("|cff88ccffAuctions (" .. label .. "):|r " .. #sorted .. " cached" .. totalStr)
  for _, l in ipairs(lines) do print(l) end
  return #sorted, expiredCount
end

showAuctions = function(msg)
  local chars = type(SYNDICATOR_DATA) == "table" and type(SYNDICATOR_DATA.Characters) == "table" and SYNDICATOR_DATA.Characters or nil
  if not chars then
    print("|cff88ccffAuctions:|r Syndicator data not loaded.")
    return
  end
  local now = time()
  local arg = type(msg) == "string" and msg:lower():match("^%s*(.-)%s*$") or ""
  local totalCount, totalExpired = 0, 0

  if arg == "all" then
    local names = {}
    for k in pairs(chars) do table.insert(names, k) end
    table.sort(names)
    for _, k in ipairs(names) do
      local c, ex = printCharAuctions(k, chars[k], now)
      totalCount = totalCount + c
      totalExpired = totalExpired + ex
    end
  else
    local curKey = Syndicator and Syndicator.API and Syndicator.API.GetCurrentCharacter and try(Syndicator.API.GetCurrentCharacter)
    if not (curKey and chars[curKey]) then
      local pname = (UnitName("player") or ""):lower()
      for k, v in pairs(chars) do
        local c = type(v) == "table" and type(v.details) == "table" and v.details.character
        if (type(c) == "string" and c:lower() == pname) or k:lower():sub(1, #pname) == pname then
          curKey = k
          break
        end
      end
    end
    if not (curKey and chars[curKey]) then
      print("|cff88ccffAuctions:|r no Syndicator entry for current character (try |cffffff55/ah all|r).")
      return
    end
    totalCount, totalExpired = printCharAuctions(curKey, chars[curKey], now)
  end

  if totalExpired > 0 then
    print("|cff999999  (" .. totalExpired .. " past expiry — check mail or visit AH to sync; /ah all for alts)|r")
  elseif totalCount > 0 then
    print("|cff999999  (Syndicator cache — live sales/expiries update in-session; /ah all for alts)|r")
  end
end

local f = CreateFrame("Frame")
-- pcall each: registering an event this client doesn't know throws and would abort the file
for _, ev in ipairs({ "PLAYER_ENTERING_WORLD", "PLAYER_LOGOUT", "PLAYER_LEVEL_UP", "BANKFRAME_OPENED", "BANKFRAME_CLOSED", "PLAYERBANKSLOTS_CHANGED", "BAG_UPDATE_DELAYED", "PET_STABLE_SHOW", "PET_STABLE_UPDATE", "TRADE_SKILL_SHOW", "TAXIMAP_OPENED", "TRADE_SKILL_LIST_UPDATE", "TRADE_SKILL_UPDATE", "PLAYER_REGEN_ENABLED" }) do
  if not pcall(f.RegisterEvent, f, ev) then
    ClaudeSnapshotDB._badEvents = ClaudeSnapshotDB._badEvents or {}
    ClaudeSnapshotDB._badEvents[ev] = true
  end
end
local tickerStarted = false
local bankOpen, bankPending = false, false
local function refreshBankSoon()
  if bankPending then return end
  bankPending = true
  C_Timer.After(0.5, function()
    bankPending = false
    if bankOpen then pcall(captureBank) end
  end)
end
f:SetScript("OnEvent", function(_, event)
  if event == "BANKFRAME_OPENED" then
    bankOpen = true
    pcall(captureBank)
    refreshBankSoon() -- tab contents can lag the event slightly
  elseif event == "BANKFRAME_CLOSED" then
    bankOpen = false
  elseif event == "PLAYERBANKSLOTS_CHANGED" or event == "BAG_UPDATE_DELAYED" then
    if bankOpen then refreshBankSoon() end
  elseif event == "PET_STABLE_SHOW" or event == "PET_STABLE_UPDATE" then
    -- slot data can lag the event slightly
    C_Timer.After(0.5, function() pcall(captureStable) end)
  elseif event == "TAXIMAP_OPENED" then
    C_Timer.After(0.3, function() pcall(captureTaxi) end)
  elseif event == "TRADE_SKILL_SHOW" or event == "TRADE_SKILL_LIST_UPDATE" or event == "TRADE_SKILL_UPDATE" then
    C_Timer.After(0.3, function() pcall(captureTradeSkill) end)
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
  elseif event == "PLAYER_REGEN_ENABLED" then
    -- after each fight, so the last boss is recorded even when leaving straight away
    C_Timer.After(2, function()
      local snap, m = ClaudeSnapshotDB[charKey()], section("dungeonMeter", captureDungeonMeter)
      if snap and not isEmpty(m) and not m._error then
        snap.dungeonMeter = m
        if snap.sectionAge then snap.sectionAge.dungeonMeter = m.at end
      end
    end)
  elseif event == "PLAYER_LEVEL_UP" then
    C_Timer.After(2, function() capture("levelup") end)
  elseif event == "PLAYER_LOGOUT" then
    capture("logout")
  end
end)

-- Catalog: things that build up over time, shared by all characters on the account.
--   ClaudeSnapshotDB._spellNames[id] = { name, subtext }   (WhatsTraining spell IDs, resolved in-game)
--   ClaudeSnapshotDB._itemNames[id]  = name                (recipe items)
--   ClaudeSnapshotDB._vendors[npcId] = { name, zone, x, y, seenAt, items = {...} }
--   ClaudeSnapshotDB._trainers[npcId] = { name, zone, x, y, seenAt, byChar = { [char] = { services } } }
-- Note: the ClaudeSnapshotDB global is replaced by the saved copy after files load,
-- so always reference it at call time, never cache it in a local.
local _, ns = ...

local function try(f, ...)
  if type(f) ~= "function" then return nil end
  local function pass(ok, ...) if ok then return ... end end
  return pass(pcall(f, ...))
end

local function db(key)
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  return ClaudeSnapshotDB[key]
end

local function npcIdFromGuid(guid)
  if not guid then return nil end
  local unitType, _, _, _, _, id = strsplit("-", guid)
  if unitType == "Creature" or unitType == "Vehicle" then return tonumber(id) end
  return nil
end

local function whereAmI()
  local loc = { zone = GetRealZoneText(), subzone = GetSubZoneText() }
  if C_Map and C_Map.GetBestMapForUnit then
    local mapID = try(C_Map.GetBestMapForUnit, "player")
    local pos = mapID and try(C_Map.GetPlayerMapPosition, mapID, "player")
    if pos then
      local x, y = pos:GetXY()
      if x then loc.x, loc.y = math.floor(x * 1000 + 0.5) / 10, math.floor(y * 1000 + 0.5) / 10 end
    end
    loc.mapID = mapID
  end
  return loc
end

local function charKey()
  return (UnitName("player") or "?") .. "-" .. (GetRealmName() or "?")
end

---------------------------------------------------------------- name resolution

local function resolveNames()
  local ids = ns.spellIds or {}
  local names = db("_spellNames")
  local build = select(2, GetBuildInfo())
  local meta = db("_nameMeta")
  if meta.build == build and meta.count == #ids then return end -- already done for this client build

  local i = 0
  local function step()
    local stop = math.min(i + 250, #ids)
    for j = i + 1, stop do
      local id = ids[j]
      local name, sub
      if C_Spell and C_Spell.GetSpellInfo then
        local info = try(C_Spell.GetSpellInfo, id)
        name = type(info) == "table" and info.name or nil
        sub = try(C_Spell.GetSpellSubtext, id)
      end
      if not name then name, sub = try(GetSpellInfo, id), nil end
      if name then names[id] = { name, (sub ~= "" and sub) or nil } end
    end
    i = stop
    if i < #ids then
      C_Timer.After(0.05, step)
    else
      meta.build, meta.count = build, #ids
    end
  end
  step()

  -- items need to be fetched from the server before their names are available
  local items = ns.itemIds or {}
  local itemNames = db("_itemNames")
  if C_Item and C_Item.RequestLoadItemDataByID then
    for _, id in ipairs(items) do
      if not itemNames[id] then try(C_Item.RequestLoadItemDataByID, id) end
    end
  end
  C_Timer.After(15, function()
    for _, id in ipairs(items) do
      if not itemNames[id] then
        local name = (C_Item and try(C_Item.GetItemNameByID, id)) or try(GetItemInfo, id)
        if name then itemNames[id] = name end
      end
    end
  end)
end
ns.resolveNames = resolveNames

---------------------------------------------------------------- vendors

local function captureMerchant()
  local npc = npcIdFromGuid(UnitGUID("npc"))
  if not npc then return end
  local loc = whereAmI()
  local entry = { name = UnitName("npc"), zone = loc.zone, subzone = loc.subzone, x = loc.x, y = loc.y,
                  mapID = loc.mapID, seenAt = date("%Y-%m-%d %H:%M:%S"), seenBy = charKey(), items = {} }
  local n = try(GetMerchantNumItems) or 0
  for i = 1, n do
    local link = try(GetMerchantItemLink, i)
    local id = try(GetMerchantItemID, i) or (link and tonumber(link:match("item:(%d+)")))
    local item = { id = id, link = link }
    local info = C_MerchantFrame and C_MerchantFrame.GetItemInfo and try(C_MerchantFrame.GetItemInfo, i)
    if type(info) == "table" then
      item.name, item.price, item.stack, item.available = info.name, info.price, info.stackCount, info.numAvailable
      item.usable, item.extendedCost = info.isUsable, info.hasExtendedCost
    else
      local name, _, price, quantity, available, _, usable, extended = try(GetMerchantItemInfo, i)
      item.name, item.price, item.stack, item.available, item.usable, item.extendedCost =
        name, price, quantity, available, usable, extended
    end
    if item.extendedCost and GetMerchantItemCostInfo then
      local costs = {}
      local nc = try(GetMerchantItemCostInfo, i) or 0
      for c = 1, nc do
        local _, value, costLink, currencyName = try(GetMerchantItemCostItem, i, c)
        table.insert(costs, { amount = value, link = costLink, currency = currencyName })
      end
      item.costs = costs
    end
    if item.name or item.id then table.insert(entry.items, item) end
  end
  if #entry.items > 0 then db("_vendors")[npc] = entry end
end

---------------------------------------------------------------- trainers

local FILTERS = { "available", "unavailable", "used" }

-- Read every service in the open trainer window (including ones not yet learnable),
-- then restore the player's filters.
local function readServices()
  local saved = {}
  if GetTrainerServiceTypeFilter and SetTrainerServiceTypeFilter then
    for _, f in ipairs(FILTERS) do
      saved[f] = try(GetTrainerServiceTypeFilter, f)
      if not saved[f] then try(SetTrainerServiceTypeFilter, f, 1) end
    end
  end

  local services = {}
  local n = try(GetNumTrainerServices) or 0
  local header
  for i = 1, n do
    local name, sub, category = try(GetTrainerServiceInfo, i)
    if category == "header" then
      header = name
    elseif name then
      local s = { name = name, rank = (sub ~= "" and sub) or nil, status = category, group = header }
      s.cost = try(GetTrainerServiceCost, i)
      s.level = try(GetTrainerServiceLevelReq, i)
      local skill, skillRank = try(GetTrainerServiceSkillReq, i)
      if skill and skill ~= "" then s.skill, s.skillRank = skill, skillRank end
      if C_TooltipInfo and C_TooltipInfo.GetTrainerService then
        local tip = try(C_TooltipInfo.GetTrainerService, i)
        if type(tip) == "table" and tip.id then s.spellId = tip.id end
      end
      table.insert(services, s)
    end
  end

  for f, was in pairs(saved) do
    if not was then try(SetTrainerServiceTypeFilter, f, 0) end
  end
  return services
end

-- Forever's Beast Training (the hunter spell) opens the trainer window with no NPC,
-- listing the pet abilities the hunter has learned (WhatsTraining relies on the same thing).
-- Saved per character as ClaudeSnapshotDB[char].beastTraining.
local function isBeastTraining()
  local ok = C_Trainer and C_Trainer.GetTrainerType and Enum and Enum.TrainerType and Enum.TrainerType.Pet
  return ok and try(C_Trainer.GetTrainerType) == Enum.TrainerType.Pet
end

local function captureBeastTraining()
  local services = readServices()
  if #services == 0 then return end
  local key = charKey()
  ClaudeSnapshotDB[key] = ClaudeSnapshotDB[key] or {}
  ClaudeSnapshotDB[key].beastTraining = {
    capturedAt = date("%Y-%m-%d %H:%M:%S"),
    pet = UnitExists and UnitExists("pet") and UnitName("pet") or nil,
    services = services,
  }
end

local function captureTrainer()
  local npc = npcIdFromGuid(UnitGUID("npc"))
  if not npc then
    if isBeastTraining() then captureBeastTraining() end
    return
  end
  local services = readServices()
  if #services == 0 then return end
  local loc = whereAmI()
  local trainers = db("_trainers")
  local entry = trainers[npc] or { byChar = {} }
  entry.name, entry.zone, entry.subzone, entry.x, entry.y, entry.mapID =
    UnitName("npc"), loc.zone, loc.subzone, loc.x, loc.y, loc.mapID
  entry.title = try(GetTrainerGreetingText)
  entry.tradeskill = try(IsTradeskillTrainer)
  entry.seenAt = date("%Y-%m-%d %H:%M:%S")
  entry.byChar = entry.byChar or {}
  entry.byChar[charKey()] = { seenAt = entry.seenAt, level = UnitLevel("player"), services = services }
  trainers[npc] = entry
end

local f = CreateFrame("Frame")
f:RegisterEvent("MERCHANT_SHOW")
f:RegisterEvent("TRAINER_SHOW")
f:RegisterEvent("PLAYER_ENTERING_WORLD")
local resolved = false
f:SetScript("OnEvent", function(_, event)
  if event == "MERCHANT_SHOW" then
    -- merchant item data can arrive a moment after the window opens
    C_Timer.After(0.5, captureMerchant)
  elseif event == "TRAINER_SHOW" then
    C_Timer.After(0.3, captureTrainer)
  elseif event == "PLAYER_ENTERING_WORLD" and not resolved then
    resolved = true
    C_Timer.After(10, resolveNames)
  end
end)

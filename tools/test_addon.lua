-- Usage: lua5.3 tools/test_addon.lua addon/ClaudeSnapshot/ClaudeSnapshot.lua
-- Minimal fake WoW API to exercise ClaudeSnapshot's pure-Lua logic.
local handlers
function CreateFrame() return { RegisterEvent=function(_, ev) if ev == "TRADE_SKILL_UPDATE" then error("Attempt to register unknown event") end end, SetScript=function(_,_,h) handlers=h end } end
C_Timer = { After=function(_, fn) fn() end, NewTicker=function() end }
SlashCmdList = {}
function UnitName() return "Jubal" end
function GetRealmName() return "Bell" end
function UnitClass() return "Hunter", "HUNTER", 3 end
function UnitRace() return "Night Elf", "NightElf" end
function UnitLevel() return 14 end
function UnitSex() return 3 end
function UnitFactionGroup() return "Alliance" end
function UnitXP() return 1 end function UnitXPMax() return 2 end
function GetMoney() return 1096 end
function UnitHealthMax() return 578 end function UnitPowerMax() return 558 end
function UnitPowerType() return 0, "MANA" end
function GetBuildInfo() return "1.60.1", "70959" end
function GetRealZoneText() return "Darkshore" end
GetZoneText, GetSubZoneText, GetMinimapZoneText = GetRealZoneText, GetRealZoneText, GetRealZoneText
function UnitStat(_, i) return 10, 12, 2, 0 end
function UnitArmor() return 300, 305 end
function GetInventoryItemLink(_, slot)
  if slot == 1 then return "|cnIQ1:|Hitem:2101::::|h[Cap]|h|r" end
  if slot == 16 then return "|cnIQ1:|Hitem:2132:803::::|h[Short Staff]|h|r" end
end
C_Item = { GetItemInfo=function(link)
  if link and link:find("2132") then return "Short Staff", nil, 1, 4, 1, "Weapon", "Staves", 1, "INVTYPE_2HWEAPON" end
  return "Cap", nil, 2, 15, 10, "Armor", "Leather", 1, "INVTYPE_HEAD"
end }
function GetProfessions() return 1, nil, nil, 2 end
function GetProfessionInfo(i) return i == 1 and "Skinning" or "First Aid", nil, 95, 150, i == 1 and 1 or 0, 40, 393 end
-- profession spells: Skinning's one Professions Book button sits at spellbook slot 40 + 1
C_SpellBook = { GetSpellBookItemInfo=function(slot) if slot == 41 then return { name="Skinning", spellID=8613 } end end }
C_SpecializationInfo = {
  GetActiveSpecGroup=function() return 1 end,
  GetNumSpecializationsForClassID=function() return 3 end,
  GetTalentInfo=function(q) if q.tier == 1 and q.column == 2 then return { name="Lethal Shots", rank=3, maxRank=5, talentID=1 } end end,
}
C_ClassTalents = { GetActiveConfigID=function() return 7 end }
C_Traits = {
  GetConfigInfo=function() return { name="Main", treeIDs={ 100 } } end,
  GetTreeNodes=function() return { 1, 2 } end,
  GetNodeInfo=function(_, n) return { activeRank = n == 1 and 3 or 0, maxRanks=5, activeEntry={ entryID=129677 }, posX=1, posY=2 } end,
  GetEntryInfo=function() return { definitionID=55 } end,
  GetDefinitionInfo=function() return { spellID=19500 } end,
}
C_Spell = { GetSpellInfo=function() return { name="Hawk Eye" } end }
function GetUnspentTalentPoints() return 1 end
C_Reputation = { GetNumFactions=function() return 2 end,
  GetFactionDataByIndex=function(i) if i == 1 then return { name="Alliance", isHeader=true } end
    return { name="Darnassus", reaction=6, currentStanding=9500, currentReactionThreshold=9000, nextReactionThreshold=21000 } end }
C_QuestLog = { GetAllCompletedQuestIDs=function() return { 952, 940 } end }
FACTION_STANDING_LABEL6 = "Honored"
function UnitExists() return false end
function InCombatLockdown() return false end
C_TooltipInfo = { GetHyperlink=function(link)
  if link and link:find("2132") then
    return { lines={
      { leftText="Short Staff", leftColor={r=1,g=1,b=1} },
      { leftText="Fiery Weapon", leftColor={r=0,g=1,b=0}, type=15 },
    } }
  end
  return { lines={ { leftText="Cap", leftColor={r=1,g=1,b=1} }, { leftText="Head", leftColor={r=1,g=1,b=1}, rightText="Mail", rightColor={r=1,g=0.125,b=0.125} } } }
end }
C_Item.GetItemStats = function() return { ITEM_MOD_STAMINA_SHORT=3 } end
ITEM_MOD_STAMINA_SHORT = "Stamina"
function IsPlayerSpell(id) return id == 9077 or id == 264 end
function UnitHealth() return 300 end
function GetTime() return 100 end
function GetItemCooldown(id) if id == 6948 then return 40, 1800, 1 end end
function GetItemCount(id) return id == 6948 and 1 or 0 end
C_UnitAuras = { GetAuraDataByIndex=function(_, i, f) if i == 1 and f == "HELPFUL" then return { name="Arcane Intellect", spellId=1459, expirationTime=400 } end end }
date = os.date; time = os.time
dofile(arg[1])
handlers(nil, "PLAYER_ENTERING_WORLD")
SlashCmdList.CLAUDESNAP("noreload")
local s = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
for _, k in ipairs({ "basics", "location", "stats", "equipment", "talents", "skills", "reputation", "completedQuests", "spells" }) do
  local v = s[k]
  print(k, type(v), type(v) == "table" and (v._error or (next(v) and "ok" or "EMPTY")) or v)
end
print("head:", s.equipment.Head.name, s.equipment.Head.quality, s.equipment.Head.ilvl)
print("talent:", s.talents.tabs[1].talents[1].name, s.talents.tabs[1].points)
print("skill:", s.skills[1].name, s.skills[1].rank, "rep:", s.reputation[1].name, s.reputation[1].standingText)
print("profession spells:", s.skills[1].spells and #s.skills[1].spells, s.skills[1].spells and s.skills[1].spells[1].name,
      s.skills[1].spells and s.skills[1].spells[1].id, "first aid:", s.skills[2].spells and #s.skills[2].spells)
assert(s.skills[1].spells[1].id == 8613, "profession spell capture")
-- logout with APIs returning nothing should keep the old talents
C_SpecializationInfo.GetTalentInfo = function() return nil end
C_Traits.GetNodeInfo = function() return nil end
handlers(nil, "PLAYER_LOGOUT")
print("after flaky logout, talents kept:", ClaudeSnapshotDB[ClaudeSnapshotDB._last].talents.tabs[1].talents[1] ~= nil)
-- torn-down logout (max health 0, zero XP/money, stale level) must not replace the good capture
local realHM, realLevel = UnitHealthMax, UnitLevel
UnitHealthMax = function() return 0 end
UnitLevel = function() return 2 end
handlers(nil, "PLAYER_LOGOUT")
local td = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
print("torn-down logout skipped:", td.basics.hp == 578 and td.basics.level ~= 2, td.skippedCapture and td.skippedCapture.reason)
UnitHealthMax, UnitLevel = realHM, realLevel
-- stable: Classic-style API
function GetNumStableSlots() return 1 end
function GetStablePetInfo(i) if i == 1 then return "icon", "Missy", 14, "Spider", "Loyalty Level 1" end end
handlers(nil, "PET_STABLE_SHOW")
local st = ClaudeSnapshotDB[ClaudeSnapshotDB._last].stable
print("stable:", st.slots, #st.pets, st.pets[1].name, st.pets[1].family)
SlashCmdList.CLAUDESNAP("noreload")
print("stable kept after capture:", ClaudeSnapshotDB[ClaudeSnapshotDB._last].stable.pets[1].name)
local s2 = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
print("blocked:", s2.equipment.Head.blocked and s2.equipment.Head.blocked[1], "stats:", s2.equipment.Head.stats and s2.equipment.Head.stats.Stamina)
assert(s2.equipment.MainHand.enchantId == 803 and s2.equipment.MainHand.enchant == "Fiery Weapon", "enchant capture")
assert(s2.equipment.Head.enchantId == nil and s2.equipment.Head.enchant == nil, "unenchanted item has no enchant")
print("prof known:", table.concat(s2.proficiencies.known, ","), "missing has Mail:", table.concat(s2.proficiencies.missing, ","):find("Mail") ~= nil)
print("buff:", s2.buffs[1].name, s2.buffs[1].remaining, "hpCurrent:", s2.basics.hpCurrent)
-- tradeskill window (Classic API)
function GetTradeSkillLine() return "Leatherworking", 45, 75 end
function GetNumTradeSkills() return 2 end
function GetTradeSkillInfo(i) if i == 1 then return "Armor", "header" end return "Embossed Leather Gloves", "optimal", 1 end
function GetTradeSkillItemLink() return "|Hitem:4239::|h[x]|h" end
function GetTradeSkillNumReagents() return 1 end
function GetTradeSkillReagentInfo() return "Light Leather", nil, 3, 7 end
function GetTradeSkillReagentItemLink() return "|Hitem:2318::|h[x]|h" end
C_Timer.After = function(_, fn) fn() end
handlers(nil, "TRADE_SKILL_SHOW")
local lw = ClaudeSnapshotDB[ClaudeSnapshotDB._last].tradeskills.Leatherworking
print("tradeskill:", lw.rank, lw.max, #lw.recipes, lw.recipes[1].name, lw.recipes[1].difficulty, lw.recipes[1].creates, lw.recipes[1].reagents[1].count)
SlashCmdList.CLAUDESNAP("noreload")
print("tradeskills kept after capture:", ClaudeSnapshotDB[ClaudeSnapshotDB._last].tradeskills.Leatherworking ~= nil)
-- another player's linked window must not overwrite this character's own recipes
do
  local old, line = C_TradeSkillUI, GetTradeSkillLine
  C_TradeSkillUI = { IsTradeSkillLinked = function() return true, "Someone" end }
  GetTradeSkillLine = function() return "Leatherworking", 300, 300 end
  handlers(nil, "TRADE_SKILL_SHOW")
  assert(ClaudeSnapshotDB[ClaudeSnapshotDB._last].tradeskills.Leatherworking.rank == 45, "linked tradeskill ignored")
  C_TradeSkillUI = { IsTradeSkillLinked = function() return false end }
  handlers(nil, "TRADE_SKILL_SHOW")
  assert(ClaudeSnapshotDB[ClaudeSnapshotDB._last].tradeskills.Leatherworking.rank == 300, "own tradeskill captured")
  C_TradeSkillUI = { GetBaseProfessionInfo = function() return { professionName = "Tailoring", skillLevel = 234, maxSkillLevel = 300 } end,
    GetAllRecipeIDs = function() return { 1, 2 } end,
    GetRecipeInfo = function(id) return { learned = true, name = id == 1 and "Mooncloth" or "Linen Bag", relativeDifficulty = 0 } end,
    GetRecipeCooldown = function(id) if id == 1 then return 342000, false, 0, 0 end end }
  handlers(nil, "TRADE_SKILL_SHOW")
  local rs = ClaudeSnapshotDB[ClaudeSnapshotDB._last].tradeskills.Tailoring.recipes
  assert(rs[1].readyAt and not rs[2].readyAt, "recipe cooldown captured")
  C_TradeSkillUI, GetTradeSkillLine = old, line
end
function GetActionInfo(slot) if slot == 1 then return "spell", 75 end end
function GetMacroIcons(t) t[1] = 132369; t[2] = "Ability_Hunter_AimedShot" end
function GetMacroItemIcons(t) t[1] = 133916 end
function GetActionTexture(slot) if slot == 1 then return 132369 end end
function GetPetFoodTypes() return "Meat", "Fish" end
function NumTaxiNodes() return 2 end
function TaxiNodeGetType(i) return i == 1 and "CURRENT" or "NONE" end
function TaxiNodeName(i) return i == 1 and "Auberdine, Darkshore" or "Astranaar" end
handlers(nil, "TAXIMAP_OPENED")
SlashCmdList.CLAUDESNAP("noreload")
local s3 = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
print("macroIcons:", ClaudeSnapshotDB._macroIcons and ClaudeSnapshotDB._macroIcons.count, ClaudeSnapshotDB._macroIconsBuild ~= nil)
print("actionbar:", s3.actionBars[1].kind, s3.actionBars[1].name, s3.actionBars[1].icon, "flight:", table.concat(s3.flightPaths.known, ","), "probe skills:", s3.apiProbe.GetNumSkillLines, "hearth:", s3.location.hearthCooldown, s3.location.hearthReadyAt - os.time(), s3.location.hasHearthstone)
-- Flight maps list only the current continent: a second continent must not erase the first.
local MAPS = { [1439] = { name = "Darkshore", mapType = 3, parentMapID = 1414 }, [1414] = { name = "Kalimdor", mapType = 2, parentMapID = 947 },
  [1437] = { name = "Wetlands", mapType = 3, parentMapID = 1415 }, [1415] = { name = "Eastern Kingdoms", mapType = 2, parentMapID = 947 } }
local here = 1439
local savedCMap = C_Map
C_Map = { GetBestMapForUnit = function() return here end, GetMapInfo = function(id) return MAPS[id] end }
handlers(nil, "TAXIMAP_OPENED")
here = 1437
function TaxiNodeName(i) return i == 1 and "Menethil Harbor, Wetlands" or "Ironforge" end
handlers(nil, "TAXIMAP_OPENED")
C_Map = savedCMap
local fpc = ClaudeSnapshotDB[ClaudeSnapshotDB._last].flightPaths
print("flight per continent:", table.concat(fpc.byContinent["Kalimdor"].known, ","), "|", table.concat(fpc.byContinent["Eastern Kingdoms"].known, ","), "| all:", table.concat(fpc.known, ","), "| older kept:", fpc.byContinent["(older capture, continent not recorded)"] ~= nil)
C_Traits.GetNodeInfo = function(_, n) return { ID = n, activeRank = n == 1 and 3 or 0, maxRanks = 5, entryIDs = { 10 + n }, posX = 1, posY = 2, isVisible = true, visibleEdges = { { targetNode = 2 } } } end
C_Spell.GetSpellDescription = function() return "Increases ranged attack power by 5%." end
function GetNumMacros() return 1, 0 end
function GetMacroInfo() return "PetAttack", "icon", "/petattack" end
C_AddOns = { GetNumAddOns = function() return 1 end, GetAddOnInfo = function() return "Questie", "Questie" end, IsAddOnLoaded = function() return true end, GetAddOnMetadata = function() return "11.0" end }
C_QuestLog.GetNumQuestLogEntries = function() return 1 end
C_QuestLog.GetInfo = function() return { questID = 952, title = "Grove of the Ancients" } end
C_QuestLog.SetSelectedQuest = function() end
function GetNumQuestLogChoices() return 1 end
function GetQuestLogChoiceInfo() return "Cap", nil, 1 end
function GetQuestLogItemLink() return "|cnIQ1:|Hitem:2101::::|h[Cap]|h|r" end
SlashCmdList.CLAUDESNAP("noreload")
local s4 = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
local tree = s4.talentTree and s4.talentTree.trees["100"]
print("tree:", tree and #tree, tree and tree[1].entries[1].name, tree and tree[1].entries[1].desc, tree and tree[2].rank)
print("macro:", s4.macros[1].name, s4.macros[1].body, s4.macros[1].icon, "addon:", s4.addons[1].name, s4.addons[1].version)
print("quest choice:", s4.questDetails[1].choices[1].name, s4.questDetails[1].choices[1].blocked and s4.questDetails[1].choices[1].blocked[1])
-- logout: titles stay, levels/rewards read as 0 -> keep the last real values per quest
C_QuestLog.GetInfo = function() return { questID = 952, title = "Grove of the Ancients", level = 15 } end
function GetQuestLogRewardXP() return 1150 end
SlashCmdList.CLAUDESNAP("noreload")
local requested
C_QuestLog.RequestLoadQuestByID = function(id) requested = id end
C_QuestLog.GetInfo = function() return { questID = 952, title = "Grove of the Ancients", level = 0 } end
function GetQuestLogRewardXP() return 0 end
function GetNumQuestLogChoices() return 0 end
SlashCmdList.CLAUDESNAP("noreload")
local sc = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
print("carried:", sc.quests[1].level, sc.questDetails[1].xp, sc.questDetails[1].choices[1] and sc.questDetails[1].choices[1].name,
  sc.questDetails[1].carriedFrom ~= nil, "requested:", requested)
GetQuestLogRewardXP = nil
local nsc = 0 for _ in pairs(ClaudeSnapshotDB._namespaces) do nsc = nsc + 1 end
print("namespaces:", nsc, ClaudeSnapshotDB._namespaces.C_Traits ~= nil)
print("spellDetails type:", type(s4.spellDetails))
C_SkillInfo = { GetNumSkillLines = function() return 2 end, GetSkillLineInfo = function(i)
  if i == 1 then return { skillName = "Weapon Skills", isHeader = true } end
  return { skillName = "Bows", skillRank = 75, skillMaxRank = 80 } end }
C_PetInfo = { GetPetFoodTypes = function() return { "Meat", "Fish" } end }
C_Traits.GetConfigsByType = function(ty) if ty == 3 then return { 7, 99 } end end
C_Traits.GetConfigInfo = function(id) return { name = id == 99 and "Legacy" or "Main", treeIDs = { 100 + id } } end
SlashCmdList.CLAUDESNAP("noreload")
local s5 = ClaudeSnapshotDB[ClaudeSnapshotDB._last]
local bows for _, k in ipairs(s5.skills) do if k.name == "Bows" then bows = k end end
print("weapon skill:", bows and bows.category, bows and bows.rank, bows and bows.max)
print("other traits:", #s5.otherTraits, s5.otherTraits[1].name)
-- bank: tabs from C_Bank, refreshed on BAG_UPDATE_DELAYED only while open
Enum = Enum or {}; Enum.BankType = { Character = 0, Account = 2 }
C_Bank = { FetchPurchasedBankTabIDs = function(bt) if bt == 0 then return { 6 } end return {} end }
local bankItems = { [6] = { "|cnIQ1:|Hitem:2318::::|h[Light Leather]|h|r" } }
C_Container = { GetContainerNumSlots = function(b) if b == 6 then return 48 elseif b == -1 then return 32 end return 0 end,
  ContainerIDToInventoryID = function(b) if b == 6 then return 1 end error("not a bag slot") end,  -- slot 1 stub returns [Cap]
  GetContainerItemInfo = function(b, slot) local l = bankItems[b] and bankItems[b][slot]; if l then return { hyperlink = l, stackCount = 20, isBound = (slot == 1) } end end }
handlers(nil, "BANKFRAME_OPENED")
local bk = ClaudeSnapshotDB[ClaudeSnapshotDB._last].bank
print("bank tab 6:", bk["6"] and bk["6"].slots, bk["6"] and #bk["6"].items, bk["-1"] and bk["-1"].slots)
assert(bk["6"].bag and bk["6"].bag.name == "Cap" and bk["6"].bag.link == nil, "bag item capture")
assert(bk["-1"].bag == nil, "no bag item for container -1")
bankItems[6] = {}  -- withdraw everything
handlers(nil, "BAG_UPDATE_DELAYED")
print("after withdraw, tab 6 items:", #ClaudeSnapshotDB[ClaudeSnapshotDB._last].bank["6"].items)
handlers(nil, "BANKFRAME_CLOSED")
bankItems[6] = { "|cnIQ1:|Hitem:2318::::|h[Light Leather]|h|r" }
handlers(nil, "BAG_UPDATE_DELAYED")
print("closed: not recaptured:", #ClaudeSnapshotDB[ClaudeSnapshotDB._last].bank["6"].items == 0)
-- hearthstone: modern C_Container API wins; start 0 = ready; no API = fields omitted
C_Container.GetItemCooldown = function() return 0, 0, 1 end
GetItemCount = function() return 0 end
SlashCmdList.CLAUDESNAP("noreload")
local hl = ClaudeSnapshotDB[ClaudeSnapshotDB._last].location
print("hearth ready:", hl.hearthCooldown, hl.hearthReadyAt, "has:", hl.hasHearthstone)
C_Container.GetItemCooldown, GetItemCooldown, GetItemCount = nil, nil, nil
SlashCmdList.CLAUDESNAP("noreload")
hl = ClaudeSnapshotDB[ClaudeSnapshotDB._last].location
print("hearth no API:", hl.hearthCooldown, hl.hearthReadyAt, hl.hasHearthstone)
-- legacy challenges
function GetCategoryList() return { 10, 11 } end
function GetCategoryInfo(cid)
  if cid == 10 then return "Dungeons", -1 end
  return "Mid-Level", 10
end
function GetCategoryNumAchievements(cid) return cid == 11 and 1 or 0 end
function GetAchievementInfo(cid, idx)
  if cid == 11 and idx == 1 then
    return 5001, "Experienced Spelunker", 1, false, nil, nil, nil, "Clear mid-level dungeons", 0, 0, "", false, false, ""
  end
end
function GetAchievementNumCriteria(id) return id == 5001 and 2 or 0 end
function GetAchievementCriteriaInfo(id, j)
  if j == 1 then return "Scarlet Monastery: Graveyard", 0, false, 0, 1, "", 0, 0, "0/1" end
  return "Scarlet Monastery: Library", 0, true, 1, 1, "", 0, 0, "1/1"
end
SlashCmdList.CLAUDESNAP("noreload")
local lc = ClaudeSnapshotDB[ClaudeSnapshotDB._last].legacyChallenges
assert(lc and #lc == 1 and lc[1].name == "Experienced Spelunker", "legacy challenge capture")
assert(lc[1].category == "Dungeons > Mid-Level", "legacy category hierarchy")
assert(lc[1].criteria and #lc[1].criteria == 2 and lc[1].criteria[2].done == true, "legacy criteria capture")
print("legacy challenges:", #lc, lc[1].name, lc[1].category, #lc[1].criteria)
-- gear sets: recorded, and the last list is kept when the game stops listing them
C_EquipmentSet = { GetEquipmentSetIDs=function() return { 0 } end,
  GetEquipmentSetInfo=function() return "Holy", 1, 0, false, 2, 0, 1, 1, 0 end,
  GetItemIDs=function() return { [1]=270099, [4]=0, [10]=18083 } end }
SlashCmdList.CLAUDESNAP("noreload")
local gs = ClaudeSnapshotDB[ClaudeSnapshotDB._last].gearSets
assert(#gs == 1 and gs[1].name == "Holy" and gs[1].missing == 1, "gear set capture")
assert(#gs[1].items == 2 and gs[1].items[2].id == 18083, "gear set items")
C_EquipmentSet.GetEquipmentSetIDs = function() return {} end
SlashCmdList.CLAUDESNAP("noreload")
assert(ClaudeSnapshotDB[ClaudeSnapshotDB._last].gearSets[1].name == "Holy", "lost gear sets kept")
-- dungeon meter: read after a fight inside an instance, kept after leaving, skipped in combat
local meterAmount, meterInside, meterCombat = 900, true, false
local realCombat = InCombatLockdown
InCombatLockdown = function() return meterCombat end
IsInInstance = function() return meterInside, meterInside and "party" or "none" end
GetInstanceInfo = function() return "Blackrock Depths", "party" end
local function meterSession(_, kind)
  if kind ~= 0 and kind ~= 2 then return { combatSources = {} } end
  return { combatSources = { { name = "Calliope", classFilename = "PRIEST", isLocalPlayer = true, totalAmount = meterAmount, amountPerSecond = 9 } } }
end
C_DamageMeter = { GetCombatSessionFromType = meterSession, GetCombatSessionFromID = meterSession,
  GetSessionDurationSeconds = function() return 100 end,
  GetAvailableCombatSessions = function() return { { sessionID = 1, name = "Trash", durationSeconds = 5 }, { sessionID = 2, name = "Magmus", durationSeconds = 60 } } end }
local function meter() return ClaudeSnapshotDB[ClaudeSnapshotDB._last].dungeonMeter end
handlers(nil, "PLAYER_REGEN_ENABLED")
assert(meter().instance == "Blackrock Depths" and meter().overall.damage[1].total == 900, "dungeon meter capture")
assert(meter().overall.damage[1].me and not meter().overall.deaths, "dungeon meter sources")
assert(#meter().fights == 1 and meter().fights[1].name == "Magmus" and #meter().fights[1].healing == 1, "dungeon meter fights")
meterAmount, meterCombat = 5, true
SlashCmdList.CLAUDESNAP("noreload")
assert(meter().overall.damage[1].total == 900, "dungeon meter not read in combat")
meterCombat, meterInside = false, false
SlashCmdList.CLAUDESNAP("noreload")
handlers(nil, "PLAYER_REGEN_ENABLED")
assert(meter().overall.damage[1].total == 900, "dungeon meter kept after leaving")
InCombatLockdown, C_DamageMeter = realCombat, nil
-- /ah command: Syndicator cache + Auctionator posting history
local realPrint = print
local ahOut = {}
print = function(...)
  local parts = {}
  for i = 1, select("#", ...) do parts[i] = tostring(select(i, ...)) end
  table.insert(ahOut, table.concat(parts, "\t"))
end
assert(type(SlashCmdList.CLAUDEAH) == "function", "/ah registered")
SlashCmdList.CLAUDEAH("")
assert(ahOut[1] and ahOut[1]:find("Syndicator data not loaded"), "/ah handles missing Syndicator")
ahOut = {}
local now = os.time()
SYNDICATOR_DATA = {
  Characters = {
    ["Jubal-Bell"] = {
      details = { character = "Jubal" },
      auctions = {
        { itemID = 1708, itemCount = 15, expirationTime = now + 7500, itemLink = "|cnIQ1:|Hitem:1708|h[Sweet Nectar]|h|r" },
        { itemID = 9877, itemCount = 1, expirationTime = now - 600, itemLink = "|cnIQ2:|Hitem:9877|h[Sorcerer Cloak of Shadow Wrath]|h|r" },
      },
    },
    ["Calliope-Bell"] = {
      details = { character = "Calliope" },
      auctions = {},
    },
  },
}
Syndicator = { API = { GetCurrentCharacter = function() return "Jubal-Bell" end } }
AUCTIONATOR_POSTING_HISTORY = {
  ["1708"] = { { price = 197, quantity = 15, time = now - 3600 } },
  ["gr:9877:45"] = { { price = 22000, quantity = 1, time = now - 40000 } },
}
SlashCmdList.CLAUDEAH("")
local joined = table.concat(ahOut, "\n")
assert(joined:find("Auctions %(Jubal%)"), "/ah header")
assert(joined:find("Sorcerer Cloak of Shadow Wrath") and joined:find("expired%?"), "/ah expired item")
assert(joined:find("Sweet Nectar") and joined:find("x15") and joined:find("2h"), "/ah active stack + time")
assert(joined:find("2|cffffd700g|r 20|cffc7c7cfs|r"), "/ah Auctionator gr: price match")
ahOut = {}
SlashCmdList.CLAUDEAH("all")
local joinedAll = table.concat(ahOut, "\n")
assert(joinedAll:find("Auctions %(Calliope%).*none cached"), "/ah all includes alts")
print = realPrint
print("/ah tests passed")

-- Usage: lua5.3 tools/test_addon.lua addon/ClaudeSnapshot/ClaudeSnapshot.lua
-- Minimal fake WoW API to exercise ClaudeSnapshot's pure-Lua logic.
local handlers
function CreateFrame() return { RegisterEvent=function() end, SetScript=function(_,_,h) handlers=h end } end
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
function GetInventoryItemLink(_, slot) if slot == 1 then return "|cnIQ1:|Hitem:2101::::|h[Cap]|h|r" end end
C_Item = { GetItemInfo=function() return "Cap", nil, 2, 15, 10, "Armor", "Leather", 1, "INVTYPE_HEAD" end }
function GetProfessions() return 1, nil, nil, 2 end
function GetProfessionInfo(i) return i == 1 and "Skinning" or "First Aid", nil, 95, 150, nil, nil, 393 end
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
-- logout with APIs returning nothing should keep the old talents
C_SpecializationInfo.GetTalentInfo = function() return nil end
C_Traits.GetNodeInfo = function() return nil end
handlers(nil, "PLAYER_LOGOUT")
print("after flaky logout, talents kept:", ClaudeSnapshotDB[ClaudeSnapshotDB._last].talents.tabs[1].talents[1] ~= nil)
-- stable: Classic-style API
function GetNumStableSlots() return 1 end
function GetStablePetInfo(i) if i == 1 then return "icon", "Missy", 14, "Spider", "Loyalty Level 1" end end
handlers(nil, "PET_STABLE_SHOW")
local st = ClaudeSnapshotDB[ClaudeSnapshotDB._last].stable
print("stable:", st.slots, #st.pets, st.pets[1].name, st.pets[1].family)
SlashCmdList.CLAUDESNAP("noreload")
print("stable kept after capture:", ClaudeSnapshotDB[ClaudeSnapshotDB._last].stable.pets[1].name)

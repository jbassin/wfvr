-- Override Questie's DropDB.GetItemDroprate so it uses Wowhead data (plus
-- Questie's manual numeric corrections) and skips cMaNGOS private-server
-- estimates (which slap 80%/100% placeholders on hundreds of quest items).
--
-- QuestieDB.GetItemDroprate calls DropDB.GetItemDroprate dynamically, and
-- DropDB:Initialize() only populates tableWowhead/tablePserver/tableCorrections
-- without replacing the function, so overriding it at load time (with
-- ## Dependencies: Questie) is sufficient and survives Questie updates.

if not QuestieLoader or type(QuestieLoader.ImportModule) ~= "function" then
    return
end

local DropDB = QuestieLoader:ImportModule("DropDB")
if not DropDB then
    return
end

function DropDB.GetItemDroprate(itemId, npcId)
    local corr = DropDB.tableCorrections and DropDB.tableCorrections[itemId]
    local cval = corr and corr[npcId]
    if cval then
        if cval >= 0 then
            return { cval, "questie" }
        end
        if DropDB.correctionKeys and cval == DropDB.correctionKeys.WOWHEAD then
            local wh = DropDB.tableWowhead and DropDB.tableWowhead[itemId]
            if wh and wh[npcId] then
                return { wh[npcId], "wowhead" }
            end
        end
    end

    local wh = DropDB.tableWowhead and DropDB.tableWowhead[itemId]
    if wh and wh[npcId] then
        return { wh[npcId], "wowhead" }
    end

    return nil
end

-- NoTinkerMusic: silences Tinker Town and Gnomeregan music everywhere in
-- WoW Forever (1.60.1) and plays Ruins of Lordaeron (Horde dungeon,
-- ZoneMusic 3657) music in its place.
--
-- Data verified from Forever 1.60.1.71309 DB2s (AreaTable, WMOAreaTable,
-- ZoneMusic, SoundKitEntry) and local CASC MP3 headers.

local ADDON_NAME = ...

-- Gnome tracks to mute engine-wide so they never sneak in on zone transitions
-- or unnamed WMOs: Forever 2026 remasters + Classic originals as fallback.
local MUTED_IDS = {
    8181317, -- Tinkertown Intro Moment (Forever 2026, ZoneMusic 230)
    8181329, -- Gnomeragon 01 Zone (Forever 2026, ZoneMusic 235)
    8181331, -- Gnomeragon 02 Zone (Forever 2026, ZoneMusic 235)
    53196,   -- tinkertownintro-moment (Classic)
    53189,   -- gnomeragon01-zone (Classic)
    53190,   -- gnomeragon02-zone (Classic)
}

-- Replacement playlist: Ruins of Lordaeron (Forever Horde dungeon,
-- ZoneMusic 3657 "1.60 Dungeon - General - Undead"). Lengths measured from
-- the client's CASC MP3 frames.
local PLAYLIST = {
    { file = 8158676, length = 52.32, name = "Mourning's Rest A" },
    { file = 8158678, length = 51.07, name = "Mourning's Rest B" },
    { file = 8158680, length = 67.32, name = "Mourning's Rest C" },
    { file = 8181003, length = 67.55, name = "Undercity 01 Zone" },
    { file = 8181005, length = 87.41, name = "Undercity 02 Zone" },
    { file = 8181007, length = 74.68, name = "Undercity 03 Zone" },
}

-- Subzones that use ZoneMusic 230 (Zone-TinkerTown Intro) or 235 (Zone-Gnomeragon).
local TARGET_SUBZONES = {
    ["Tinker Town"] = true,    -- Ironforge (ZM 230)
    ["The Clean Zone"] = true, -- Gnomeregan (ZM 230)
    ["Tower of Azora"] = true, -- Elwynn Forest (ZM 230)
    ["Everlook"] = true,       -- Winterspring (ZM 235)
}

-- Gnomeregan entrance tunnel subzones (WMO 1220, Area 721, ZM 235).
local GNOMER_TUNNEL_SUBZONES = {
    ["Train Depot"] = true,
    ["Loading Room"] = true,
    ["Workshop Entrance"] = true,
}

local GNOMEREGAN_INSTANCE_ID = 90

local enabled = true
local forceTest = false
local playing = false
local currentIdx = nil
local queue = {}
local timer = nil

local function MusicAllowed()
    if not GetCVarBool then return true end
    return GetCVarBool("Sound_EnableAllSound") and GetCVarBool("Sound_EnableMusic")
end

local function ApplyMutes(mute)
    local fn = mute and MuteSoundFile or UnmuteSoundFile
    if not fn then return end
    for i = 1, #MUTED_IDS do
        fn(MUTED_IDS[i])
    end
end

local function InTargetArea()
    if GetInstanceInfo then
        local instanceID = select(8, GetInstanceInfo())
        if instanceID == GNOMEREGAN_INSTANCE_ID then
            return true
        end
    end

    local zone = (GetRealZoneText and GetRealZoneText()) or (GetZoneText and GetZoneText()) or ""
    local subzone = (GetSubZoneText and GetSubZoneText()) or ""
    if subzone == "" and GetMinimapZoneText then
        subzone = GetMinimapZoneText() or ""
    end

    if TARGET_SUBZONES[subzone] then
        return true
    end

    -- Inside Gnomeregan's indoor entrance tunnel (Area 721); outdoors in Dun
    -- Morogh (Area 133) zone is "Dun Morogh" with subzone "Gnomeregan" and
    -- uses Zone-Mountain, not Zone-Gnomeragon.
    if zone == "Gnomeregan" then
        return true
    end
    if GNOMER_TUNNEL_SUBZONES[subzone] and (zone == "Dun Morogh" or zone == "Gnomeregan") then
        return true
    end

    return false
end

local function ShuffleQueue(count, lastIdx)
    local order = {}
    for i = 1, count do
        order[i] = i
    end
    for i = count, 2, -1 do
        local j = math.random(i)
        order[i], order[j] = order[j], order[i]
    end
    if count > 1 and order[1] == lastIdx then
        order[1], order[count] = order[count], order[1]
    end
    return order
end

local function CancelTimer()
    if timer then
        timer:Cancel()
        timer = nil
    end
end

local function PlayNext()
    CancelTimer()
    if not PlayMusic then return end
    if #queue == 0 then
        queue = ShuffleQueue(#PLAYLIST, currentIdx)
    end
    currentIdx = table.remove(queue, 1)
    local track = PLAYLIST[currentIdx]
    if StopMusic then
        StopMusic()
    end
    PlayMusic(track.file)
    playing = true
    if C_Timer and C_Timer.NewTimer then
        timer = C_Timer.NewTimer(math.max(1, track.length - 0.25), PlayNext)
    end
end

local function StopReplacement()
    CancelTimer()
    if playing and StopMusic then
        StopMusic()
    end
    playing = false
    currentIdx = nil
    queue = {}
end

local function Sync()
    local shouldPlay = MusicAllowed() and (forceTest or (enabled and InTargetArea()))
    if shouldPlay and not playing then
        PlayNext()
    elseif not shouldPlay and playing then
        StopReplacement()
    end
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("ZONE_CHANGED")
frame:RegisterEvent("ZONE_CHANGED_INDOORS")
frame:RegisterEvent("ZONE_CHANGED_NEW_AREA")
pcall(frame.RegisterEvent, frame, "CVAR_UPDATE")

frame:SetScript("OnEvent", function(_, event)
    if event == "PLAYER_LOGIN" then
        ApplyMutes(enabled)
        Sync()
    elseif event == "PLAYER_ENTERING_WORLD" then
        ApplyMutes(enabled)
        Sync()
    else
        Sync()
    end
end)

SLASH_NOTINKERMUSIC1 = "/ntm"
SLASH_NOTINKERMUSIC2 = "/notinkermusic"
SlashCmdList["NOTINKERMUSIC"] = function(msg)
    local cmd = (msg or ""):lower():match("^%s*(%S*)")
    if cmd == "toggle" then
        enabled = not enabled
        forceTest = false
        ApplyMutes(enabled)
        Sync()
        print("|cff88ccff" .. ADDON_NAME .. ":|r " .. (enabled and "enabled" or "disabled"))
    elseif cmd == "test" then
        forceTest = not forceTest
        Sync()
        local track = currentIdx and PLAYLIST[currentIdx]
        if forceTest and track then
            print("|cff88ccff" .. ADDON_NAME .. ":|r previewing Ruins of Lordaeron (" .. track.name .. "). Type /ntm test again to stop.")
        elseif forceTest then
            print("|cff88ccff" .. ADDON_NAME .. ":|r preview on (enable game Music in Audio settings to hear it).")
        else
            print("|cff88ccff" .. ADDON_NAME .. ":|r preview stopped.")
        end
    elseif cmd == "skip" then
        if playing then
            PlayNext()
            local track = PLAYLIST[currentIdx]
            print("|cff88ccff" .. ADDON_NAME .. ":|r now playing " .. track.name)
        else
            print("|cff88ccff" .. ADDON_NAME .. ":|r not currently playing (use /ntm test to preview).")
        end
    else
        local zone = (GetRealZoneText and GetRealZoneText()) or ""
        local subzone = (GetSubZoneText and GetSubZoneText()) or ""
        local track = currentIdx and PLAYLIST[currentIdx]
        print(string.format(
            "|cff88ccff%s:|r %s | area=%s / %s | %s",
            ADDON_NAME,
            enabled and "on" or "off",
            zone,
            subzone,
            playing and ("playing: " .. (track and track.name or "?")) or "idle"
        ))
        print("  Commands: /ntm test (preview anywhere), /ntm skip (next track), /ntm toggle (on/off)")
    end
end

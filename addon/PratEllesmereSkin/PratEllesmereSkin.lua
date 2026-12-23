-- PratEllesmereSkin: EllesmereUI's "WoW Forever" chat look (bronze panel, input box, tabs and
-- button column) drawn around Prat's chat windows. EllesmereUIChat itself has to stay disabled
-- next to Prat, but its bronze frame art lives in EllesmereUI's core (EllesmereUI.ForeverBorder)
-- and its icons still load from disk. Prat keeps doing everything to do with the text.
--
-- Rules kept from EllesmereUIChat, because breaking them taints chat (blocked messages, dead tab
-- menus): our frames are never parented to a chat frame or tab, panels are placed by numbers
-- rather than anchored to the chat frame, nothing here selects/opens/closes windows, and any
-- value read off a chat frame may be "secret" (instance lockdown) and is tested before use.

local EUI, Prat = _G.EllesmereUI, _G.Prat
if not (EUI and EUI.RegisterSkin and EUI.ForeverBorder and EUI.IS_FOREVER and Prat) then return end

local BORDER = EUI.FOREVER_BORDER
local ICONS = "Interface\\AddOns\\EllesmereUIChat\\Media\\"
-- Geometry and colours from EllesmereUIChat_Forever.lua (UI units off the chat frame's rect).
local X, TOP, MSG_B, GAP, IN_PAD, EB_X, TAB_X = 20, 3, 11, 4, 5, 15, 8
local TAB_H, BTN, BTN_GAP = 28, 34, 8
local TAN = { 0.83, 0.71, 0.52 }
local FADE_IN, FADE_OUT = 0.35, 2

local old       -- the chat settings saved in the active EllesmereUI profile
local kind      -- border art: "textured" or "slim"
local fontPath, fontFlag
local panels = {}   -- chat frame -> panel; every docked window shares ChatFrame1's
local ghosts = {}   -- chat frame -> tab
local strip, scrollClip, column
local dirty = true

local function Secret(v) return issecretvalue and issecretvalue(v) or false end
local function True(v) return not Secret(v) and v and true or false end
local function Module(name)
    local m = Prat:GetModule(name, true)
    return m and m:IsEnabled() and m.db and m or nil
end
local function Dock() return _G.GENERAL_CHAT_DOCK end
local function Selected() return FCFDock_GetSelectedWindow(Dock()) end
local function EachChatFrame(fn)
    for _, name in ipairs(CHAT_FRAMES) do
        if _G[name] then fn(_G[name], name) end
    end
end

---------------------------------------------------------------------------
-- Bronze box: a fill with the bronze line around it, optionally with the
-- copper copy that warms the line (selected tab, hovered button).
---------------------------------------------------------------------------
local function NewBox(host, lift)
    local box = { fill = host:CreateTexture(nil, "BACKGROUND"), rim = EUI.ForeverBorder(host, "BORDER", 0, nil, kind) }
    if lift then
        box.lift = EUI.ForeverBorder(host, "ARTWORK", 0, true, kind)
        EUI.ForeverBorderPaint(box.lift, 1, 0.75, 0.45, 0.6)
        EUI.ForeverBorderShown(box.lift, false)
    end
    return box
end

-- Top edge `ty` off the host's `point`, bottom edge `by` above its bottom, sides pulled in by `x`.
local function SeatBox(box, host, point, ty, by, x)
    x = x or 0
    local f = BORDER.fill
    EUI.ForeverBorderSeat(box.rim, host, point, x, ty, -x, by)
    if box.lift then EUI.ForeverBorderSeat(box.lift, host, point, x, ty, -x, by) end
    box.fill:ClearAllPoints()
    box.fill:SetPoint("TOPLEFT", host, point, x + f, ty - f)
    box.fill:SetPoint("BOTTOMRIGHT", host, "BOTTOMRIGHT", -x - f, by + f)
end

---------------------------------------------------------------------------
-- Input box: ours only while Prat attaches it below the chat; otherwise
-- Prat's own box shows as configured. Returns its height, or nil.
---------------------------------------------------------------------------
local function InputHeight()
    local m = Module("Editbox")
    if m and m.db.profile.attach == "BOTTOM" then
        return math.max(m.db.profile.height, m.db.profile.fontSize + 8)
    end
end

local function SeatInputs()
    local ours = InputHeight() ~= nil
    EachChatFrame(function(cf, name)
        local eb = _G[name .. "EditBox"]
        if not (eb and eb.pratFrame) then return end
        eb.pratFrame:SetAlpha(ours and 0 or 1)
        if ours then
            local y = -(MSG_B + GAP + IN_PAD)
            eb:ClearAllPoints()
            eb:SetPoint("TOPLEFT", cf, "BOTTOMLEFT", -EB_X, y)
            eb:SetPoint("TOPRIGHT", cf, "BOTTOMRIGHT", EB_X, y)
        end
    end)
    dirty = true
end

-- Prat makes a closed input box ignore the mouse; let it take the click that opens it again.
local function OpenInputs()
    if not InputHeight() then return end
    local active = ChatFrameUtil.GetActiveWindow()
    EachChatFrame(function(_, name)
        local eb = _G[name .. "EditBox"]
        if eb and eb ~= active and True(eb:IsShown()) then eb:EnableMouse(true) end
    end)
end

---------------------------------------------------------------------------
-- Panel
---------------------------------------------------------------------------
local function GetPanel(cf)
    local p = panels[cf]
    if p then return p end
    p = CreateFrame("Frame", nil, UIParent)
    p:SetFrameStrata("BACKGROUND")
    p.cf, p.alpha, p.wake = cf, 1, GetTime()
    p.msg, p.input = NewBox(p), CreateFrame("Frame", nil, p)
    p.input:SetAllPoints(p)
    p.inputBox = NewBox(p.input)
    -- Click the bar to type. Under a closed input box that is still there (IM style) the click
    -- lands on that box instead, which opens it without any addon code; see OpenInputs.
    p.click = CreateFrame("Button", nil, p.input)
    p.click:SetPoint("BOTTOMLEFT", p, "BOTTOMLEFT")
    p.click:SetPoint("BOTTOMRIGHT", p, "BOTTOMRIGHT")
    p.click:SetScript("OnClick", function()
        -- Chat opened by an addon in lockdown would have its message silently dropped: leave it to Enter.
        if C_ChatInfo.InChatMessagingLockdown() then return end
        ChatFrameUtil.OpenChat(nil, cf.isDocked and Selected() or cf)
    end)
    local r, g, b, a = old.bgR or 0.03, old.bgG or 0.045, old.bgB or 0.05, old.bgAlpha or 0.65
    p.msg.fill:SetColorTexture(r, g, b, a)
    p.inputBox.fill:SetColorTexture(r, g, b, a)
    p:Hide()
    panels[cf] = p
    return p
end

local function LayoutPanel(p)
    local h = InputHeight()
    p.drop = MSG_B
    p.input:SetShown(h ~= nil)
    if h then
        local tall = h + 2 * IN_PAD
        p.drop = MSG_B + GAP + tall
        p.click:SetHeight(tall)
        SeatBox(p.inputBox, p.input, "BOTTOMLEFT", tall, 0)
        SeatBox(p.msg, p, "TOPLEFT", 0, tall + GAP)
    else
        SeatBox(p.msg, p, "TOPLEFT", 0, 0)
    end
end

-- By numbers, so a secret rect in lockdown just leaves the panel where it was.
local function PlacePanel(p)
    local cf = p.cf
    local l, r, t, b, s = cf:GetLeft(), cf:GetRight(), cf:GetTop(), cf:GetBottom(), cf:GetEffectiveScale()
    if Secret(l) or Secret(r) or Secret(t) or Secret(b) or Secret(s) or not (l and r and t and b) then return end
    local k = s / UIParent:GetEffectiveScale()
    -- An undocked combat log keeps its filter bar above its own window.
    local top = TOP + ((cf == _G.ChatFrame2 and p ~= panels[_G.ChatFrame1]) and 24 or 0)
    l, r, t, b = l * k - X, r * k + X, t * k + top, b * k - (p.drop or MSG_B)
    if l == p.l and r == p.r and t == p.t and b == p.b then return end
    p.l, p.r, p.t, p.b = l, r, t, b
    p:ClearAllPoints()
    p:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", l, b)
    p:SetSize(r - l, t - b)
    if column and p == panels[_G.ChatFrame1] then
        -- Left of the panel; on its right when the chat sits too close to the screen edge.
        column:ClearAllPoints()
        if l >= GAP + BTN then
            column:SetPoint("TOPRIGHT", p, "TOPLEFT", -GAP, 0)
        else
            column:SetPoint("TOPLEFT", p, "TOPRIGHT", GAP, 0)
        end
    end
end

---------------------------------------------------------------------------
-- Stock art. Textures are emptied rather than hidden: Blizzard and Prat
-- keep fading and showing them, and an empty texture has nothing to draw.
---------------------------------------------------------------------------
local TAB_ART = { "Left", "Middle", "Right", "ActiveLeft", "ActiveMiddle", "ActiveRight",
    "HighlightLeft", "HighlightMiddle", "HighlightRight", "glow" }

local function HideTabText(tab)
    local fs = tab.GetFontString and tab:GetFontString()
    if fs then fs:SetAlpha(0) end
    if tab.conversationIcon then tab.conversationIcon:SetAlpha(0) end
end

local function StripFrame(cf, name)
    for _, part in ipairs(CHAT_FRAME_TEXTURES) do
        local t = _G[name .. part]
        if t and t.SetTexture then t:SetTexture("") end
    end
    for _, t in ipairs(cf.PratTextures or {}) do t:SetTexture("") end
    local tab = _G[name .. "Tab"]
    if tab then
        for _, part in ipairs(TAB_ART) do
            if tab[part] then tab[part]:SetTexture("") end
        end
        HideTabText(tab)
    end
end

---------------------------------------------------------------------------
-- Tabs: mouse-less pictures over Blizzard's own (emptied) tabs, which stay
-- the thing you click, drag and right-click.
---------------------------------------------------------------------------
local fills
local function NewGhost()
    local g = CreateFrame("Frame", nil, strip)
    -- The bottom line and lower corners run below the tab and are clipped, so the sides meet the panel.
    local clip = CreateFrame("Frame", nil, g)
    clip:SetAllPoints(g)
    clip:SetClipsChildren(true)
    local art = CreateFrame("Frame", nil, clip)
    art:SetAllPoints(clip)
    g.box = NewBox(art, true)
    g.box.fill:SetTexture("Interface\\Buttons\\WHITE8X8")
    SeatBox(g.box, art, "TOPLEFT", -BORDER.outer, -BORDER.corner, BORDER.outer)
    local top = CreateFrame("Frame", nil, g)
    top:SetAllPoints(g)
    top:SetFrameLevel(art:GetFrameLevel() + 1)
    g.text = top:CreateFontString(nil, "OVERLAY")
    g.text:SetFont(fontPath, old.tabFontSize or 11, fontFlag)
    g.text:SetWordWrap(false)
    g.text:SetPoint("LEFT", g, "LEFT", 12, -2)
    g.text:SetPoint("RIGHT", g, "RIGHT", -12, -2)
    g.glow = top:CreateTexture(nil, "ARTWORK")
    g.glow:SetTexture("Interface\\ChatFrame\\ChatFrameTab-NewMessage")
    g.glow:SetBlendMode("ADD")
    g.glow:SetPoint("TOPLEFT", g, "TOPLEFT", 8, -11)
    g.glow:SetPoint("BOTTOMRIGHT", g, "BOTTOMRIGHT", -8, 0)
    g.glow:Hide()
    g.flash = g.glow:CreateAnimationGroup()
    g.flash:SetLooping("BOUNCE")
    local a = g.flash:CreateAnimation("Alpha")
    a:SetFromAlpha(0.25); a:SetToAlpha(0.75); a:SetDuration(0.5)
    if not fills then
        fills = { [true] = { CreateColor(0.17, 0.09, 0.035, 0.95), CreateColor(0.12, 0.063, 0.024, 0.95) },
            [false] = { CreateColor(0.08, 0.08, 0.085, 0.92), CreateColor(0.10, 0.10, 0.105, 0.92) } }
    end
    return g
end

local function Alerting(tab)
    local anim = tab.glow and tab.glow.FlashAnim
    return anim and True(anim:IsPlaying())
end

local function PaintGhost(g, cf, tab, active)
    local shade = active and 1 or 0.85
    EUI.ForeverBorderPaint(g.box.rim, shade, shade, shade, 1, not active)
    EUI.ForeverBorderShown(g.box.lift, active)
    g.box.fill:SetGradient("VERTICAL", fills[active][1], fills[active][2])
    if cf.isTemporary then
        -- A whisper's name can be secret: it may only be handed to SetText, never compared.
        local label = cf.chatTarget
        if Secret(label) or label ~= nil then g.text:SetText(label) else g.text:SetText("...") end
        local c = ChatTypeInfo[cf.chatType == "BN_WHISPER" and "BN_WHISPER" or "WHISPER"]
        g.text:SetTextColor(c.r, c.g, c.b, 1)
    else
        g.text:SetText((GetChatWindowInfo(cf:GetID())) or cf:GetName())
        g.text:SetTextColor(1, 1, 1, active and 1 or 0.65)
    end
    local flash = not active and Alerting(tab)
    g.glow:SetShown(flash)
    if flash then g.flash:Play() else g.flash:Stop() end
end

local function RefreshTabs()
    local shown, sel = {}, Selected()
    local scroll = Dock().scrollFrame
    local child = scroll and scroll:GetScrollChild()
    local pinned
    for i, cf in ipairs(Dock().DOCKED_CHAT_FRAMES) do
        local tab = _G[cf:GetName() .. "Tab"]
        local g = ghosts[cf] or NewGhost()
        ghosts[cf], shown[cf] = g, true
        local scrolling = tab:GetParent() == child
        if not scrolling then pinned = pinned or tab end
        g:SetParent(scrolling and scrollClip or strip)
        g:ClearAllPoints()
        -- The first tab reaches left, so the row starts TAB_X in from the panel's edge.
        g:SetPoint("LEFT", tab, "LEFT", i == 1 and (TAB_X + 2 - X) or 0, 0)
        g:SetPoint("RIGHT", tab, "RIGHT", 0, 0)
        g:SetPoint("BOTTOM", scrolling and pinned or tab, "BOTTOM", 0, 0)
        g:SetHeight(TAB_H)
        PaintGhost(g, cf, tab, cf == sel)
        g:Show()
    end
    EachChatFrame(function(cf, name)
        if cf.isDocked or not True(cf:IsShown()) then return end
        local tab, g = _G[name .. "Tab"], ghosts[cf] or NewGhost()
        ghosts[cf], shown[cf] = g, true
        g:SetParent(GetPanel(cf))
        g:SetFrameStrata("LOW")
        g:ClearAllPoints()
        g:SetPoint("BOTTOMLEFT", tab, "BOTTOMLEFT")
        g:SetPoint("BOTTOMRIGHT", tab, "BOTTOMRIGHT")
        g:SetHeight(TAB_H)
        PaintGhost(g, cf, tab, true)
        g:Show()
    end)
    for cf, g in pairs(ghosts) do
        if not shown[cf] then g.flash:Stop(); g:Hide() end
    end
end

---------------------------------------------------------------------------
-- Button column. Friends, Copy and Settings are our own buttons; Chat Menu
-- and Channels are Blizzard's, made invisible and seated over our picture.
---------------------------------------------------------------------------
local function Dress(btn, icon, y)
    local host = CreateFrame("Frame", nil, btn)
    host:SetAllPoints(btn)
    local box = NewBox(host, true)
    box.fill:SetColorTexture(0.06, 0.06, 0.065, 0.92)
    SeatBox(box, host, "TOPLEFT", 0, 0)
    local t = host:CreateTexture(nil, "OVERLAY")
    t:SetPoint("CENTER", btn, "CENTER", 0, y or 0)
    t:SetDesaturated(true)
    if icon.atlas then
        t:SetAtlas(icon.atlas)
        t:SetSize(20, 20)
        t:SetVertexColor(1, 0.86, 0.63)
    else
        t:SetTexture(icon.file)
        t:SetSize(18, 18)
        t:SetVertexColor(TAN[1], TAN[2], TAN[3])
    end
    btn.host = host
    btn.enter = function() EUI.ForeverBorderShown(box.lift, true) end
    btn.leave = function() EUI.ForeverBorderShown(box.lift, false) end
end

local function OwnButton(file, tip, click, y)
    local b = CreateFrame("Button", nil, column)
    b:SetSize(BTN, BTN)
    Dress(b, { file = file }, y)
    b:SetScript("OnEnter", function(self)
        self.enter()
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText(tip)
        GameTooltip:Show()
    end)
    b:SetScript("OnLeave", function(self) self.leave(); GameTooltip:Hide() end)
    b:SetScript("OnClick", click)
    return b
end

local function StockButton(real, icon)
    if not real then return end
    local b = CreateFrame("Frame", nil, column)
    b:SetSize(BTN, BTN)
    Dress(b, icon)
    b.real = real
    real:SetAlpha(0)
    real:ClearAllPoints()
    real:SetAllPoints(b)
    real:HookScript("OnEnter", b.enter)
    real:HookScript("OnLeave", b.leave)
    return b
end

local function BuildColumn()
    column = CreateFrame("Frame", nil, strip)
    column:SetSize(BTN, BTN)
    column:SetFrameLevel(50)   -- over the edge of Blizzard's button frame, which would take the clicks
    local friends = OwnButton(ICONS .. "chat_friends.png", FRIENDS or "Friends", function()
        if InCombatLockdown() then
            UIErrorsFrame:AddMessage(ERR_NOT_IN_COMBAT, 1, 0.3, 0.3)
        else
            ToggleFriendsFrame()
        end
    end, 5)
    local quick = _G.QuickJoinToastButton
    if quick then quick:SetAlpha(0); quick:EnableMouse(false) end
    local count = friends.host:CreateFontString(nil, "OVERLAY")
    count:SetFont(fontPath, 9, "")
    count:SetTextColor(TAN[1], TAN[2], TAN[3])
    count:SetPoint("BOTTOM", friends, "BOTTOM", 0, 5)
    friends.wanted = function()
        local m = Module("Buttons")
        return not m or m.db.profile.showBnet
    end
    local ev = CreateFrame("Frame")
    for _, e in ipairs({ "BN_FRIEND_LIST_SIZE_CHANGED", "BN_FRIEND_ACCOUNT_ONLINE", "BN_FRIEND_ACCOUNT_OFFLINE",
        "FRIENDLIST_UPDATE", "PLAYER_ENTERING_WORLD", "BN_CONNECTED", "BN_DISCONNECTED", "PLAYER_REGEN_ENABLED" }) do
        ev:RegisterEvent(e)
    end
    local function Count()
        if InCombatLockdown() then return end
        local _, bn = BNGetNumFriends()
        count:SetText((bn or 0) + (C_FriendList.GetNumOnlineFriends() or 0))
    end
    ev:SetScript("OnEvent", Count)
    Count()

    local copy = OwnButton(ICONS .. "chat_copy.png", "Copy Chat", function()
        local m = Module("CopyChat")
        if m then m:DoCopyChat(Selected()) end
    end)
    copy.wanted = function() return Module("CopyChat") ~= nil end
    local settings = OwnButton(ICONS .. "chat_settings.png", "Prat Settings", function() Prat_ToggleOptionsWindow() end)
    local menu = StockButton(_G.ChatFrameMenuButton, { file = "Interface\\AddOns\\EllesmereUI\\media\\micromenu\\menu-options.png" })
    -- Last: Blizzard hangs the voice mute/deafen buttons under this one.
    local channels = StockButton(_G.ChatFrameChannelButton, { atlas = "chatframe-button-icon-voicechat" })
    column.buttons = {}
    for _, b in ipairs({ friends, copy, settings, menu or false, channels or false }) do
        if b then column.buttons[#column.buttons + 1] = b end
    end
end

local function RefreshColumn()
    local y = 0
    for _, b in ipairs(column.buttons) do
        local on = not b.wanted or b.wanted()
        if b.real then
            on = True(b.real:IsShown())
            -- Blizzard's buttons live on the General window, so they are gone while another tab is up.
            b:SetAlpha(True(b.real:IsVisible()) and 1 or 0.35)
        end
        on = on and true or false
        b:SetShown(on)
        if on and b.y ~= y then
            b.y = y
            b:ClearAllPoints()
            b:SetPoint("TOP", column, "TOP", 0, -y)
        end
        if on then y = y + BTN + BTN_GAP end
    end
    column:SetHeight(math.max(y - BTN_GAP, 1))
end

---------------------------------------------------------------------------
-- Keeping up: what is shown, where, and whether it has faded with the text
---------------------------------------------------------------------------
-- Prat's own text fade time, or nil when that window's text never fades.
local function FadeAfter(cf)
    local m = Module("Fading")
    if m and m.db.profile.textfade[cf:GetName()] then return m.db.profile.duration end
end

-- Our own frames, tab row included. Blizzard's flag for this waits for the mouse to stop moving
-- and only covers the text area.
local function Hovered(p, cf)
    return True(p:IsMouseOver(TAB_H, 0, 0, 0)) or (cf.isDocked and True(column:IsMouseOver()))
end

local function Busy(p, cf)
    -- Position in the message buffer: moves on every line, whoever printed it.
    local head = cf.historyBuffer and cf.historyBuffer.headIndex
    head = head and head:GetValue()
    if not Secret(head) and (head ~= p.head or cf ~= p.shownCf) then
        p.head, p.shownCf = head, cf
        return true
    end
    local eb = ChatFrameUtil.GetActiveWindow()
    return Hovered(p, cf)
        or not True(cf:AtBottom())   -- scrolled up, reading
        or (eb and (eb.chatFrame == cf or (cf.isDocked and eb.chatFrame and eb.chatFrame.isDocked)))
        or _G.MOVING_CHATFRAME == cf
        or (EditModeManagerFrame and EditModeManagerFrame:IsEditModeActive())
end

local function Refresh()
    dirty = false
    EachChatFrame(StripFrame)
    local bar = _G.CombatLogQuickButtonFrame_CustomTexture
    if bar then bar:SetAlpha(0) end
    -- Prat's corner copy button gives way to the column's on docked windows.
    local copy = Module("CopyChat")
    for _, b in pairs(copy and copy.buttons or {}) do
        local docked = b:GetParent().isDocked and true or false
        b:SetAlpha(docked and 0 or copy.db.profile.inactivealpha)
        b:EnableMouse(not docked)
    end
    RefreshTabs()
    for _, p in pairs(panels) do LayoutPanel(p) end
end

-- The text fades with the box instead of line by line, so it is there whenever the box is.
-- Alpha on the frame that holds the lines: Blizzard and Prat only write the lines' own.
local function FadeText(p)
    EachChatFrame(function(cf)
        local text = cf.FontStringContainer
        if text and (cf == p.cf or (cf.isDocked and p.cf == _G.ChatFrame1)) then text:SetAlpha(p.alpha) end
    end)
end

local function KeepLines(cf) cf:SetFading(false) end

local function UpdatePanel(p, cf, shown)
    p:SetShown(shown)
    if not shown then return end
    PlacePanel(p)
    local now, after = GetTime(), FadeAfter(cf)
    if Busy(p, cf) then p.wake = now end
    for ghostCf, g in pairs(ghosts) do   -- a flashing whisper tab must stay in sight
        if g.glow:IsShown() and ghostCf.isDocked and cf.isDocked then p.wake = now end
    end
    p.target = (not after or now - p.wake < after) and 1 or 0
    FadeText(p)   -- a window docked or opened since the last fade takes the current one
end

local poll = 0
local function OnUpdate(_, elapsed)
    if dirty then Refresh(); poll = 0 end
    poll = poll - elapsed
    if poll <= 0 or _G.MOVING_CHATFRAME then
        poll = 0.1
        local main, sel = _G.ChatFrame1, Selected() or _G.ChatFrame1
        UpdatePanel(GetPanel(main), sel, True(sel:IsShown()))
        EachChatFrame(function(cf)
            if cf == main then return end
            local floating = not cf.isDocked and True(cf:IsShown())
            if floating and not panels[cf] then LayoutPanel(GetPanel(cf)); dirty = true end
            if panels[cf] then UpdatePanel(panels[cf], cf, floating) end
        end)
        RefreshColumn()
        OpenInputs()
    end
    for _, p in pairs(panels) do
        local target = p.target or 1
        if p.alpha ~= target then
            local step = elapsed / (target > p.alpha and FADE_IN or FADE_OUT)
            p.alpha = target > p.alpha and math.min(target, p.alpha + step) or math.max(target, p.alpha - step)
            p:SetAlpha(p.alpha)
            FadeText(p)
        end
    end
end

-- Once ever: carry the old chat text size over to Prat. After that Prat's Font page owns it.
local function SeedFontSize()
    PratEllesmereSkinDB = PratEllesmereSkinDB or {}
    local m = Module("Font")
    if PratEllesmereSkinDB.fontSeeded or not (m and old.chatFontSize) then return end
    PratEllesmereSkinDB.fontSeeded = true
    for name in pairs(Prat.Frames) do m.db.profile.size[name] = old.chatFontSize end
    m.db.profile.size.WhisperTabs = old.chatFontSize
    m:ConfigureAllChatFrames()
end

local function Start()
    local db = _G.EllesmereUIDB or {}
    local profile = db.profiles and db.profiles[db.activeProfile]
    local chat = profile and profile.addons and profile.addons.EllesmereUIChat
    old = chat and chat.chat or {}
    kind = EUI.ForeverBorderKind(old.foreverBorder)
    if kind == "heavy" then kind = "textured" end
    fontPath, fontFlag = EUI.GetFontPath("chat") or STANDARD_TEXT_FONT, EUI.GetFontOutlineFlag("chat") or ""

    SeedFontSize()
    local main = GetPanel(_G.ChatFrame1)
    strip = CreateFrame("Frame", nil, main)
    strip:SetFrameStrata("LOW")
    strip:SetAllPoints(main)
    -- Tabs scrolled out of the dock are cut off where Blizzard cuts them.
    scrollClip = CreateFrame("Frame", nil, strip)
    scrollClip:SetClipsChildren(true)
    local scroll = Dock().scrollFrame
    scrollClip:SetPoint("LEFT", scroll, "LEFT")
    scrollClip:SetPoint("RIGHT", scroll, "RIGHT")
    scrollClip:SetPoint("BOTTOM", main, "TOP", 0, -TAB_H)
    scrollClip:SetPoint("TOP", main, "TOP", 0, 2 * TAB_H)
    BuildColumn()

    local editbox = Prat:GetModule("Editbox", true)
    if editbox then
        for _, method in ipairs({ "SetAttach", "UpdateHeight" }) do hooksecurefunc(editbox, method, SeatInputs) end
    end
    SeatInputs()
    local fading = Prat:GetModule("Fading", true)
    if fading then hooksecurefunc(fading, "Fade", function(_, cf) KeepLines(cf) end) end
    EachChatFrame(KeepLines)

    local function Dirty() dirty = true end
    hooksecurefunc("FCFTab_UpdateColors", function(tab) HideTabText(tab); dirty = true end)
    for _, fn in ipairs({ "FCF_SetWindowName", "FCF_StartAlertFlash", "FCF_StopAlertFlash", "FCF_UnDockFrame", "FCF_Close" }) do
        if _G[fn] then hooksecurefunc(fn, Dirty) end
    end
    Prat.RegisterChatEvent("PratEllesmereSkin", "Prat_FramesUpdated", Dirty)
    CreateFrame("Frame"):SetScript("OnUpdate", OnUpdate)
end

EUI.RegisterSkin("Prat-3.0", function()
    -- With EllesmereUI's own chat module on, two addons would be drawing the same windows.
    if C_AddOns.IsAddOnLoaded("EllesmereUIChat") then return end
    -- A tick after login, once Prat's modules are up; moving Blizzard's buttons waits for combat to end.
    C_Timer.After(0.5, function()
        if not InCombatLockdown() then return Start() end
        local f = CreateFrame("Frame")
        f:RegisterEvent("PLAYER_REGEN_ENABLED")
        f:SetScript("OnEvent", function(self) self:UnregisterAllEvents(); Start() end)
    end)
end)

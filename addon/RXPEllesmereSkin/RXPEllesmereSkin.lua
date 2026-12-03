-- RXPEllesmereSkin: skins RestedXP Guides windows to match EllesmereUI
-- using EllesmereUI's public Skinning API (EllesmereUI.RegisterSkin).

local _G = _G
local ipairs = ipairs
local pairs = pairs
local hooksecurefunc = hooksecurefunc

if not (_G.EllesmereUI and _G.EllesmereUI.RegisterSkin) then
    return
end

local function GetRXPAddon()
    if _G.LibStub then
        local ace = _G.LibStub("AceAddon-3.0", true)
        if ace and ace.GetAddon then
            return ace:GetAddon("RXPGuides", true)
        end
    end
    return nil
end

local function ClearBackdropSafe(frame)
    if not frame or (frame.IsForbidden and frame:IsForbidden()) then return end
    if frame.ClearBackdrop then
        frame:ClearBackdrop()
    elseif frame.SetBackdrop then
        frame:SetBackdrop(nil)
    end
end

local function FadeTexture(tex)
    if tex and tex.SetAlpha then
        tex:SetAlpha(0)
    end
end

local function MakeEdgeStrip(parent, r, g, b, a)
    local t = parent:CreateTexture(nil, "BORDER", nil, 1)
    t:SetColorTexture(r, g, b, a)
    return t
end

_G.EllesmereUI.RegisterSkin("RXPGuides", function(S)
    local hooked = false
    local skinnedCheckboxes = {}
    local rowBgs = {}
    local rowHookedEnter = {}

    local function GetAccent()
        local r, g, b = S.GetAccentColor()
        return r or 0.047, g or 0.824, b or 0.616
    end

    local function SkinCheckbox(btn)
        if not btn or (btn.IsForbidden and btn:IsForbidden()) then return end

        -- Strip RXP's purple textures every time (RXP re-applies on theme change)
        if btn.SetNormalTexture then btn:SetNormalTexture("") end
        if btn.SetPushedTexture then btn:SetPushedTexture("") end
        if btn.SetHighlightTexture then btn:SetHighlightTexture("") end

        local state = skinnedCheckboxes[btn]
        if not state then
            state = {}
            local bg = btn:CreateTexture(nil, "BACKGROUND", nil, -2)
            bg:SetColorTexture(0.03, 0.03, 0.03, 0.94)
            bg:SetAllPoints(btn)
            state.bg = bg

            local br, bgc, bb, ba = 0.28, 0.28, 0.30, 1
            local top = MakeEdgeStrip(btn, br, bgc, bb, ba)
            top:SetPoint("TOPLEFT", btn, "TOPLEFT", 0, 0)
            top:SetPoint("TOPRIGHT", btn, "TOPRIGHT", 0, 0)
            top:SetHeight(1)

            local bot = MakeEdgeStrip(btn, br, bgc, bb, ba)
            bot:SetPoint("BOTTOMLEFT", btn, "BOTTOMLEFT", 0, 0)
            bot:SetPoint("BOTTOMRIGHT", btn, "BOTTOMRIGHT", 0, 0)
            bot:SetHeight(1)

            local left = MakeEdgeStrip(btn, br, bgc, bb, ba)
            left:SetPoint("TOPLEFT", btn, "TOPLEFT", 0, 0)
            left:SetPoint("BOTTOMLEFT", btn, "BOTTOMLEFT", 0, 0)
            left:SetWidth(1)

            local right = MakeEdgeStrip(btn, br, bgc, bb, ba)
            right:SetPoint("TOPRIGHT", btn, "TOPRIGHT", 0, 0)
            right:SetPoint("BOTTOMRIGHT", btn, "BOTTOMRIGHT", 0, 0)
            right:SetWidth(1)

            local hover = btn:CreateTexture(nil, "HIGHLIGHT")
            hover:SetColorTexture(1, 1, 1, 0.14)
            hover:SetPoint("TOPLEFT", btn, "TOPLEFT", 1, -1)
            hover:SetPoint("BOTTOMRIGHT", btn, "BOTTOMRIGHT", -1, 1)

            state.borders = { top, bot, left, right }
            skinnedCheckboxes[btn] = state
        end

        local ar, ag, ab = GetAccent()
        if btn.SetCheckedTexture then
            btn:SetCheckedTexture("Interface\\Buttons\\UI-CheckBox-Check")
        end
        if btn.SetDisabledCheckedTexture then
            btn:SetDisabledCheckedTexture("Interface\\Buttons\\UI-CheckBox-Check")
        end
        local checked = btn.GetCheckedTexture and btn:GetCheckedTexture()
        if checked then
            checked:SetVertexColor(ar, ag, ab, 1)
            checked:ClearAllPoints()
            checked:SetPoint("TOPLEFT", btn, "TOPLEFT", -2, 2)
            checked:SetPoint("BOTTOMRIGHT", btn, "BOTTOMRIGHT", 2, -2)
        end
        local dchecked = btn.GetDisabledCheckedTexture and btn:GetDisabledCheckedTexture()
        if dchecked then
            dchecked:SetVertexColor(ar, ag, ab, 0.55)
            dchecked:ClearAllPoints()
            dchecked:SetPoint("TOPLEFT", btn, "TOPLEFT", -2, 2)
            dchecked:SetPoint("BOTTOMRIGHT", btn, "BOTTOMRIGHT", 2, -2)
        end
    end

    local function SkinScrollBar()
        local RXPFrame = _G.RXPFrame
        local sf = RXPFrame and RXPFrame.ScrollFrame
        local sb = sf and sf.ScrollBar
        if not sb or (sb.IsForbidden and sb:IsForbidden()) then return end

        local buttons = { sb.ScrollUpButton, sb.ScrollDownButton }
        for _, b in ipairs(buttons) do
            if b then
                FadeTexture(b.Normal)
                FadeTexture(b.Highlight)
                FadeTexture(b.Pushed)
                FadeTexture(b.Disabled)
                if b.GetNormalTexture then FadeTexture(b:GetNormalTexture()) end
                if b.GetHighlightTexture then FadeTexture(b:GetHighlightTexture()) end
                if b.GetPushedTexture then FadeTexture(b:GetPushedTexture()) end
                if b.GetDisabledTexture then FadeTexture(b:GetDisabledTexture()) end
            end
        end

        local thumb = sb.GetThumbTexture and sb:GetThumbTexture()
        if thumb then
            thumb:SetColorTexture(1, 1, 1, 0.28)
            thumb:SetWidth(4)
        end
    end

    local function SkinMainWindow()
        local RXPFrame = _G.RXPFrame
        if not RXPFrame then return end

        local BottomFrame = RXPFrame.BottomFrame
        local GuideName = RXPFrame.GuideName
        local Footer = RXPFrame.Footer

        local baseLevel = 2
        if BottomFrame then
            ClearBackdropSafe(BottomFrame)
            S.Shell(BottomFrame, { noTopBar = true })
            baseLevel = BottomFrame:GetFrameLevel() or 2
        end

        if GuideName then
            ClearBackdropSafe(GuideName)
            S.Panel(GuideName, { inset = true })
            -- Sit above BottomFrame's AtlasBorder (+6) and above Footer (+8)
            -- because RXP parents Footer.text to GuideName.
            GuideName:SetFrameLevel(baseLevel + 9)
            FadeTexture(GuideName.bg)
            FadeTexture(GuideName.icon)
            FadeTexture(GuideName.classIcon)
            if GuideName.text then
                GuideName.text:ClearAllPoints()
                GuideName.text:SetPoint("LEFT", GuideName, "LEFT", 8, 0)
                GuideName.text:SetPoint("RIGHT", GuideName, "RIGHT", -8, 0)
                S.Font(GuideName.text, 1, 1, 1)
            end
        end

        if Footer then
            ClearBackdropSafe(Footer)
            S.Panel(Footer, { inset = true })
            Footer:SetFrameLevel(baseLevel + 8)
            FadeTexture(Footer.bg)
            if Footer.text then
                Footer.text:ClearAllPoints()
                Footer.text:SetPoint("LEFT", Footer, "LEFT", 24, 0)
                Footer.text:SetPoint("RIGHT", Footer, "RIGHT", -18, 0)
                S.Font(Footer.text, 0.72, 0.72, 0.76)
            end
            if Footer.cog then
                Footer.cog:SetFrameLevel(baseLevel + 10)
                local nt = Footer.cog.GetNormalTexture and Footer.cog:GetNormalTexture()
                if nt then
                    if nt.SetDesaturated then nt:SetDesaturated(true) end
                    nt:SetVertexColor(0.80, 0.80, 0.84, 0.9)
                end
            end
            if Footer.icon then
                Footer.icon:SetFrameLevel(baseLevel + 10)
                Footer.icon:SetAlpha(0.55)
            end
        end

        SkinScrollBar()
    end

    local function SkinActiveSteps()
        local RXPFrame = _G.RXPFrame
        local csf = RXPFrame and RXPFrame.CurrentStepFrame
        if not (csf and csf.framePool) then return end

        local ar, ag, ab = GetAccent()
        for _, stepframe in ipairs(csf.framePool) do
            if stepframe then
                ClearBackdropSafe(stepframe)
                S.Panel(stepframe)

                if stepframe.number then
                    ClearBackdropSafe(stepframe.number)
                    S.Panel(stepframe.number, { inset = true })
                    if stepframe.number.text then
                        S.Font(stepframe.number.text, ar, ag, ab)
                        local w = stepframe.number.text.GetStringWidth and stepframe.number.text:GetStringWidth() or 0
                        if w > 0 then
                            stepframe.number:SetSize(w + 12, 17)
                        end
                    end
                end

                if stepframe.elements then
                    for _, el in ipairs(stepframe.elements) do
                        if el then
                            if el.text then
                                S.Font(el.text, 0.94, 0.94, 0.96)
                            end
                            if el.button then
                                SkinCheckbox(el.button)
                            end
                        end
                    end
                end
            end
        end
    end

    local function SkinUpcomingSteps()
        local RXPFrame = _G.RXPFrame
        local sc = RXPFrame and RXPFrame.ScrollChild
        if not (sc and sc.framePool) then return end

        for _, row in ipairs(sc.framePool) do
            if row then
                ClearBackdropSafe(row)
                local bg = rowBgs[row]
                if not bg then
                    bg = row:CreateTexture(nil, "BACKGROUND", nil, -6)
                    bg:SetAllPoints(row)
                    rowBgs[row] = bg
                end
                bg:SetColorTexture(0.04, 0.04, 0.05, 0.45)

                local curEnter = row:GetScript("OnEnter")
                if rowHookedEnter[row] ~= curEnter then
                    row:HookScript("OnEnter", function(self)
                        local rbg = rowBgs[self]
                        if rbg then
                            local ar, ag, ab = GetAccent()
                            rbg:SetColorTexture(ar, ag, ab, 0.18)
                        end
                    end)
                    row:HookScript("OnLeave", function(self)
                        local rbg = rowBgs[self]
                        if rbg then
                            rbg:SetColorTexture(0.04, 0.04, 0.05, 0.45)
                        end
                    end)
                    rowHookedEnter[row] = row:GetScript("OnEnter")
                end

                if row.text then
                    S.Font(row.text, 0.88, 0.88, 0.92)
                end
                if row.number and row.number.text then
                    S.Font(row.number.text, 0.58, 0.58, 0.64)
                end
            end
        end
    end

    local function SkinAuxWindows()
        local RXP = GetRXPAddon()
        if not RXP then return end

        local itemWin = RXP.activeItemWindow and RXP.activeItemWindow.frame
        if itemWin then
            ClearBackdropSafe(itemWin)
            S.Panel(itemWin)
        end
        local tgtWin = RXP.targeting and RXP.targeting.activeTargetWindow
            and RXP.targeting.activeTargetWindow.frame
        if tgtWin then
            ClearBackdropSafe(tgtWin)
            S.Panel(tgtWin)
        end
    end

    local function SkinAll()
        SkinMainWindow()
        SkinActiveSteps()
        SkinUpcomingSteps()
        SkinAuxWindows()
    end

    local function InstallHooks()
        if hooked then return end
        hooked = true

        local RXPFrame = _G.RXPFrame
        if RXPFrame then
            if RXPFrame.UpdateSubTheme then
                hooksecurefunc(RXPFrame, "UpdateSubTheme", SkinAll)
            end
            if RXPFrame.UpdateScrollBar then
                hooksecurefunc(RXPFrame, "UpdateScrollBar", SkinScrollBar)
            end
        end

        local RXP = GetRXPAddon()
        if RXP then
            if RXP.SetupGuideWindow then
                hooksecurefunc(RXP, "SetupGuideWindow", SkinAll)
            end
            if RXP.SetStep then
                hooksecurefunc(RXP, "SetStep", SkinActiveSteps)
            end
            if RXP.LoadGuide then
                hooksecurefunc(RXP, "LoadGuide", function()
                    SkinMainWindow()
                    SkinUpcomingSteps()
                    SkinActiveSteps()
                end)
            end
            if RXP.UpdateTheme then
                hooksecurefunc(RXP, "UpdateTheme", SkinAll)
            end
        end

        if S.OnLooksChanged then
            S.OnLooksChanged(SkinAll)
        end
    end

    InstallHooks()
    SkinAll()

    -- Catch async guide load/layout that RXP finishes right after PLAYER_LOGIN.
    if _G.C_Timer and _G.C_Timer.After then
        _G.C_Timer.After(0.25, SkinAll)
        _G.C_Timer.After(1.5, SkinAll)
    end
end)

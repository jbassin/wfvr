-- Usage: lua5.3 tools/test_pratskin.lua   (luajit on the Mac)
-- Smoke test for addon/PratEllesmereSkin against a stubbed WoW API.
local now, timers, frames, hooks, combat, secretRect = 0, {}, {}, {}, false, false
local SECRET = setmetatable({}, { __eq = function() error("compared a secret") end, __mul = function() error("math on a secret") end })
function issecretvalue(v) return rawequal(v, SECRET) end
function GetTime() return now end
function InCombatLockdown() return combat end
function hooksecurefunc(t, k, fn)
  if type(t) == "string" then t, k, fn = _G, t, k end
  local orig = assert(t[k], "hook target exists: " .. tostring(k))
  t[k] = function(...) local r = orig(...) fn(...) return r end
end
-- A widget that records what is set on it; unknown methods are errors, so typos show up.
local M = {}
for _, n in ipairs({ "SetFrameStrata", "SetClipsChildren", "SetGradient", "SetBlendMode", "SetWordWrap", "SetFont",
  "SetDesaturated", "SetAtlas", "SetVertexColor", "SetColorTexture", "SetTextColor", "SetLooping", "SetFromAlpha",
  "SetToAlpha", "SetDuration", "EnableMouse", "SetOwner", "RegisterEvent", "UnregisterAllEvents" }) do
  M[n] = function(s, ...) s["_" .. n] = { ... } end
end
local function widget(name, parent)
  local w = setmetatable({ _shown = true, _points = {}, _scripts = {}, _alpha = 1, _parent = parent, _level = 1, _name = name }, { __index = M })
  frames[#frames + 1] = w
  if name then _G[name] = w end
  return w
end
function M:GetName() return self._name end
function M:GetParent() return self._parent end
function M:SetParent(p) self._parent = assert(p) end
function M:Show() self._shown = true end
function M:Hide() self._shown = false end
function M:SetShown(v) self._shown = v and true or false end
function M:IsShown() return self._shown end
function M:IsVisible() return self._shown and (not self._parent or self._parent:IsVisible()) end
function M:SetAlpha(a) self._alpha = assert(tonumber(a)) end
function M:SetTexture(t) self._tex = t end
function M:SetText(t) self._text = t end
function M:SetFrameLevel(l) self._level = l end
function M:GetFrameLevel() return self._level end
function M:SetHeight(h) self._h = h end
function M:SetSize(w, h) self._w, self._h = w, h end
function M:ClearAllPoints() self._points = {} end
function M:SetPoint(...) self._points[#self._points + 1] = { ... } end
function M:SetAllPoints(o) self._points = { { "ALL", o } } end
function M:SetScript(k, f) self._scripts[k] = f end
M.HookScript = M.SetScript
function M:GetEffectiveScale() return 1 end
function M:IsMouseOver() return self._mouse or false end
function M:CreateTexture() return widget(nil, self) end
M.CreateFontString, M.CreateAnimationGroup, M.CreateAnimation = M.CreateTexture, M.CreateTexture, M.CreateTexture
function M:Play() self._playing = true end
function M:Stop() self._playing = false end
function M:IsPlaying() return self._playing or false end
function M:GetFontString() return self.fs end
function CreateFrame(_, name, parent) return widget(name, parent) end
function CreateColor(...) return { ... } end
C_Timer = { After = function(_, f) timers[#timers + 1] = f end }
C_AddOns = { IsAddOnLoaded = function() return false end }
C_FriendList = { GetNumOnlineFriends = function() return 2 end }
function BNGetNumFriends() return 9, 3 end
STANDARD_TEXT_FONT = "font"
ChatTypeInfo = { WHISPER = { r = 1, g = 0.5, b = 1 }, BN_WHISPER = { r = 0, g = 1, b = 1 } }
local activeBox, seen, opened
local lockdown = false
C_ChatInfo = { InChatMessagingLockdown = function() return lockdown end }
ChatFrameUtil = { GetActiveWindow = function() return activeBox end, OpenChat = function(t, f) assert(t == nil) opened = f end }
EditModeManagerFrame = { IsEditModeActive = function() return false end }
widget("UIParent")
CHAT_FRAME_TEXTURES = { "Background", "ButtonFrameBackground" }

local PARTS = { "Left", "Middle", "Right", "ActiveLeft", "ActiveMiddle", "ActiveRight", "HighlightLeft", "HighlightMiddle", "HighlightRight", "glow" }
local rect = { 100, 512, 273, 100 }   -- left right top bottom
local dock = widget("GeneralDockManager", UIParent)
local function chatFrame(i, docked)
  local name = "ChatFrame" .. i
  local cf = widget(name, UIParent)
  cf.id, cf.isDocked, cf.head = i, docked and 1 or nil, 0
  cf.GetID = function() return i end
  for k, n in ipairs({ "GetLeft", "GetRight", "GetTop", "GetBottom" }) do
    cf[n] = function() if secretRect then return SECRET end return rect[k] end
  end
  cf.historyBuffer = { headIndex = { GetValue = function() return cf.head end } }
  cf.FontStringContainer = widget(nil, cf)
  cf.fading, cf.atBottom = true, true
  cf.SetFading = function(s, v) s.fading = v end
  cf.AtBottom = function(s) return s.atBottom end
  for _, t in ipairs(CHAT_FRAME_TEXTURES) do widget(name .. t, cf)._tex = "stock" end
  cf.PratTextures = { widget(nil, cf) }
  cf.PratTextures[1]._tex = "stock"
  local tab = widget(name .. "Tab", dock)
  for _, p in ipairs(PARTS) do tab[p] = widget(nil, tab); tab[p]._tex = "stock" end
  tab.glow.FlashAnim = widget()
  tab.fs = widget(nil, tab)
  local eb = widget(name .. "EditBox", cf)
  eb.chatFrame, eb.pratFrame = cf, widget(nil, eb)
  CHAT_FRAMES[#CHAT_FRAMES + 1] = name
  return cf
end
CHAT_FRAMES = {}
local general, log, float, whisper = chatFrame(1, true), chatFrame(2, true), chatFrame(3, false), chatFrame(11, true)
whisper.isTemporary, whisper.chatType, whisper.chatTarget = true, "WHISPER", SECRET
float._shown, log._shown, whisper._shown = false, false, false
local child = widget(nil, dock)
dock.scrollFrame = widget(nil, dock)
dock.scrollFrame.GetScrollChild = function() return child end
ChatFrame11Tab._parent = child
dock.DOCKED_CHAT_FRAMES, dock.selected = { general, log, whisper }, general
GENERAL_CHAT_DOCK = dock
function FCFDock_GetSelectedWindow(d) return d.selected end
function GetChatWindowInfo(i) return ({ "General", "Combat Log", "Loot" })[i] end
function FCFTab_UpdateColors(tab) tab.fs:SetAlpha(1) end
FCF_SetWindowName, FCF_StartAlertFlash, FCF_StopAlertFlash, FCF_UnDockFrame, FCF_Close =
  function() end, function() end, function() end, function() end, function() end
widget("ChatFrame1ButtonFrame", general)
widget("ChatFrameMenuButton", ChatFrame1ButtonFrame)
widget("ChatFrameChannelButton", ChatFrame1ButtonFrame)
widget("QuickJoinToastButton", UIParent)

local function module(profile) return { db = { profile = profile }, IsEnabled = function() return true end } end
local sizes = 0
local mods = {
  Editbox = module({ attach = "BOTTOM", height = 22, fontSize = 14 }),
  Fading = module({ duration = 8, textfade = setmetatable({}, { __index = function() return true end }) }),
  Font = module({ size = {} }), Buttons = module({ showBnet = true }), CopyChat = module({ inactivealpha = 0.2 }),
}
mods.Editbox.SetAttach, mods.Editbox.UpdateHeight = function() end, function() end
mods.Fading.Fade = function(_, cf) cf:SetFading(true) end
mods.Font.ConfigureAllChatFrames = function() sizes = sizes + 1 end
mods.CopyChat.buttons = { ChatFrame1 = widget(nil, general), ChatFrame3 = widget(nil, float) }
mods.CopyChat.DoCopyChat = function(_, f) seen = f end
Prat = { GetModule = function(_, n) return mods[n] end, RegisterChatEvent = function() end, Frames = { ChatFrame1 = general, ChatFrame2 = log } }

local apply
local lifts = {}
EllesmereUI = {
  IS_FOREVER = true, FOREVER_BORDER = { fill = 2.75, outer = 1.5, corner = 9 },
  RegisterSkin = function(n, f) assert(n == "Prat-3.0") apply = f end,
  ForeverBorder = function(host, _, _, add) return { host = assert(host), add = add } end,
  ForeverBorderSeat = function(r, rel) assert(r and rel) end,
  ForeverBorderPaint = function(r) assert(r) end,
  ForeverBorderShown = function(r, on) lifts[r] = on end,
  ForeverBorderKind = function() return "textured" end,
  GetFontPath = function() return "font" end, GetFontOutlineFlag = function() return "" end,
}
EllesmereUIDB = { activeProfile = "P", profiles = { P = { addons = { EllesmereUIChat = { chat = { chatFontSize = 14 } } } } } }

combat = true
dofile("addon/PratEllesmereSkin/PratEllesmereSkin.lua")
apply({})
local before = #frames
table.remove(timers)()
assert(#frames == before + 1, "in combat only the waiting frame is made")
combat = false
frames[#frames]._scripts.OnEvent(frames[#frames])

local driver
for _, f in ipairs(frames) do driver = f._scripts.OnUpdate and f or driver end
local function run(seconds) for _ = 1, seconds * 20 do now = now + 0.05 driver._scripts.OnUpdate(driver, 0.05) end end
local function find(text) for _, f in ipairs(frames) do if rawequal(f._text, text) then return f end end end
run(0.5)

-- font size carried over once, into Prat's own setting
assert(mods.Font.db.profile.size.ChatFrame1 == 14 and sizes == 1 and PratEllesmereSkinDB.fontSeeded)
-- stock art emptied, input seated, Prat's input backdrop out of sight
assert(ChatFrame1Background._tex == "" and general.PratTextures[1]._tex == "" and ChatFrame1Tab.Left._tex == "")
assert(ChatFrame1EditBox.pratFrame._alpha == 0 and ChatFrame1EditBox._points[1][4] == -15)
-- panel: 20 past the text each side, 3 above, 11 + 4 + (22 + 10) below
local panel
for _, f in ipairs(frames) do if f._w == 452 then panel = f end end
assert(panel and panel._h == 173 + 3 + 47, "panel size")
assert(panel._points[1][4] == 80 and panel._points[1][5] == 53, "panel place")
-- tabs, including a whisper whose name is secret
assert(find("General")._shown and find("Combat Log") and find(SECRET), "tab labels")
FCFTab_UpdateColors(ChatFrame1Tab)
assert(ChatFrame1Tab.fs._alpha == 0, "stock label stays hidden after a recolour")
-- column: Blizzard's buttons over ours, dimmed while the General window is hidden
assert(ChatFrameMenuButton._alpha == 0 and find(5), "column and friend count")
local copyHost
for _, f in ipairs(frames) do if f._tex and f._tex:find("chat_copy") then copyHost = f._parent._parent end end
copyHost._scripts.OnClick(copyHost)
assert(seen == general, "copy button copies the selected window")
assert(mods.CopyChat.buttons.ChatFrame1._alpha == 0 and mods.CopyChat.buttons.ChatFrame3._alpha == 0.2)

-- fades with the text, wakes on a new line, on hover, and while typing
local text = general.FontStringContainer
assert(not general.fading); mods.Fading:Fade(general); assert(not general.fading, "lines never fade on their own")
run(11); assert(panel._alpha == 0 and text._alpha == 0 and log.FontStringContainer._alpha == 0, "faded out, text too")
general.head = 1; run(0.6); assert(panel._alpha == 1, "new line wakes it")
run(11); assert(panel._alpha == 0)
panel._mouse = true; run(0.6); assert(panel._alpha == 1 and text._alpha == 1, "hover wakes box and text")
run(20); assert(panel._alpha == 1, "stays while hovered")
panel._mouse = nil; run(11); assert(panel._alpha == 0)
copyHost._parent._mouse = true; run(0.6); assert(panel._alpha == 1, "the button column counts as hovering")
copyHost._parent._mouse, general.atBottom = nil, false; run(20); assert(panel._alpha == 1, "stays while scrolled up")
general.atBottom, activeBox = true, ChatFrame1EditBox; run(20); assert(panel._alpha == 1, "stays while typing")
activeBox = nil
-- clicking the bar: a closed box that is still shown takes the click itself, else our button opens chat
ChatFrame1EditBox:EnableMouse(false); run(0.2); assert(ChatFrame1EditBox._EnableMouse[1] == true)
local click
for _, f in ipairs(frames) do if f._parent and f._parent._parent == panel and f._scripts.OnClick and f._h == 32 then click = f end end
click._scripts.OnClick(click); assert(opened == general, "bar opens the selected window's input")
opened, lockdown = nil, true; click._scripts.OnClick(click); assert(not opened, "not in chat lockdown"); lockdown = false
-- a whisper alert keeps the tabs in sight
ChatFrame11Tab.glow.FlashAnim._playing = true; FCF_StartAlertFlash(whisper); run(20)
assert(panel._alpha == 1, "whisper alert holds it")
ChatFrame11Tab.glow.FlashAnim._playing = false; FCF_StopAlertFlash(whisper)

-- lockdown: a secret rect leaves the panel alone; a real move is followed
secretRect = true; run(0.3); assert(panel._points[1][4] == 80)
secretRect = false; rect = { 30, 442, 273, 100 }; run(0.3); assert(panel._points[1][4] == 10, "follows a move")
-- an undocked window gets its own panel, and loses it when closed
float._shown = true; FCF_UnDockFrame(float); run(0.3)
local loot = find("Loot"); assert(loot._parent._parent._shown and loot._parent._parent._parent ~= panel)
float._shown = false; FCF_Close(float); run(0.3); assert(not loot._parent._parent._shown)
-- Prat's box moved elsewhere: hand it back
mods.Editbox.db.profile.attach = "TOP"; mods.Editbox:SetAttach(); run(0.3)
assert(ChatFrame1EditBox.pratFrame._alpha == 1 and panel._h == 173 + 3 + 11, "input handed back to Prat")
print("PratEllesmereSkin tests passed")

# Macros

## How macros work: look it up, don't reason it out
Sources, in order:
1. **Forever's own UI code**: `tools/uisrc.py grep <regex>` (Blizzard's Lua for build 1.60.1 (71037), the same as the client). Slash commands: `Blizzard_ChatFrameBase/Shared/SlashCommands.lua`. Cast sequences: `CastSequenceManager.lua`.
2. **warcraft.wiki.gg** for what's implemented in C (conditional parsing, `!`, TargetUnit): `/wiki/MACRO_<command>` (e.g. `MACRO_cast`, `MACRO_castsequence`), `/wiki/Macro_conditionals`, `/wiki/Secure_command_options`. Retail-centric and says nothing about Forever.
3. If it's still unclear and the user can test it in seconds, hand over the macro marked untested.

Rules, with source:
- `;` separates clauses, and the first clause whose condition matches wins. `[a,b]` = a AND b; `[a][b]` = a OR b; `[]` always matches. If nothing matches, the command does nothing. (wiki Secure_command_options)
- **There is no buff/aura conditional.** A macro can't ask "is Aspect X on?" `[form:N]`/`[stance:N]` use GetShapeshiftForm. Forever has a StanceBar (Bindings_Camelot.xml). Whether aspects are on it shows in `tools/char.py buffs` after a /snap with the current addon. (wiki Macro_conditionals)
- `/cast !Spell`: "prefixed by an exclamation mark to prevent toggling an ability off" (wiki MACRO_cast, since 2.3.2). The user confirmed in Forever that `!` stops a recast of an already-active aspect.
- `/castsequence`: a step moves on only when that step's spell fires UNIT_SPELLCAST_SUCCEEDED. Otherwise it retries the same step. `reset=` takes N seconds since last press / `target` / `combat` / `shift` / `ctrl` / `alt`, separated by `/`. The sequence also resets on death. `!` is passed through to the cast. (Forever CastSequenceManager.lua; wiki MACRO_castsequence)
- `/target X` = `TargetUnit(X)`. `/focus` with no argument focuses your target. `/focus [cond] X` = `FocusUnit(X)` if a clause matches. (Forever SlashCommands.lua)
- Forever has the modern FocusFrame (Blizzard_UnitFrame Mainline TargetFrame.xml), so a set focus shows as its own unit frame.

## Client support (verified in Forever)
- `/focus` and the focus unit exist in Forever (user confirmed in game, 2026-11-18).
- Other conditionals (`[nopet]`, `[mod:shift]`, `[@focus,harm,nodead]`, `/petautocasttoggle`) are standard Classic Era syntax. They haven't been confirmed individually in Forever yet; note any that fail here.
- The call-pet spell is named after the pet: the spellbook shows **"Call Missy"**, not "Call Pet". Update macros if the pet changes or is renamed.

## Hunter pet macros (Jubal, set up at level 15)

Pet maintenance (call / mend / shift = revive):
```
#showtooltip
/cast [mod:shift] Revive Pet; [nopet] Call Missy; Mend Pet
```
Revive is on Shift because a dead pet usually reads as `[nopet]`.

Pet attack (account macro `P}A`). Focuses the live enemy under the mouse if there is one, then attacks the focus, or the target if there's no living hostile focus. Hovering a friendly or a corpse leaves the focus alone:
```
#showtooltip
/focus [@mouseover,harm,nodead]
/petattack [@focus,harm,nodead][]
```

Opener:
```
#showtooltip Hunter's Mark
/cast Hunter's Mark
/petattack
```

Pet attack that also puts the pet back on Defensive (untested, 2026-11-24). It makes sure Summon Hawk's hawks stay on their target (see `notes/pets.md`, "Summon Hawk"). `/petdefensive` is the standard Classic command, not tested separately in Forever:
```
#showtooltip
/focus [@mouseover,harm,nodead]
/petdefensive
/petattack [@focus,harm,nodead][]
```

Recall. **This leaves the pet on Passive, and on Passive Summon Hawk's hawks hit once and fly back.** Switch back to Defensive afterwards:
```
/petfollow
/petpassive
```

Growl toggle, turned off in dungeons:
```
#showtooltip Growl
/petautocasttoggle Growl
```

Feed (change the food line as needed; cats eat meat and fish):
```
#showtooltip Feed Pet
/cast Feed Pet
/use Haunch of Meat
```

Hunter's Mark on mouseover/focus, without targeting. Right-clicking an enemy starts Auto Shot, and this avoids that. Hover the mob and press it: the mob becomes focus and gets marked, and the target doesn't change. With no hostile under the mouse it marks the existing focus, else the target:
```
#showtooltip Hunter's Mark
/focus [@mouseover,harm,nodead]
/cast [@focus,harm,nodead][] Hunter's Mark
```
Add `/petattack [@focus,harm,nodead][]` as a last line to make it the opener.

Target the focus (a macro target change doesn't start Auto Shot, unlike right-click). It does nothing if no focus is set, and the mark macro only sets one when the mouse is over a live enemy:
```
/target focus
```

Shoot the focus: targets it (if it's a live enemy) and starts Auto Shot. The `!` stops a second press from turning Auto Shot off. **Verified in Forever 2026-11-21** (user tested). This also confirms that `/cast !Spell` gets through Forever's `C_Spell.DoesSpellExist` check.
```
#showtooltip Auto Shot
/target [@focus,harm,nodead] focus
/cast !Auto Shot
```
Not `/startattack`: it calls StartAttack (melee auto-attack), and whether that starts Auto Shot happens inside the game program, so it's unknown.

Aspect toggle, Cheetah <-> Hawk. **Verified in Forever 2026-11-21** (user tested; it toggles):
```
#showtooltip
/castsequence !Aspect of the Cheetah, !Aspect of the Hawk
```
Per the rules above, if an aspect is switched some other way (e.g. a bar button) and the next step's aspect is already on, `!` skips it, the step doesn't move on, and presses do nothing until the other aspect is cast.

Alternative: Cheetah out of combat, Hawk in combat or with Shift held:
```
#showtooltip
/cast [combat][mod:shift] !Aspect of the Hawk; !Aspect of the Cheetah
```
If Forever puts aspects on a stance bar, `[form:N]` would make a true toggle. ClaudeSnapshot now records the stance bar (`tools/char.py buffs`). Check it after the next /snap and record the result here.

## Priest macros (Calliope, set up at level 4, 2026-11-24)

What the sources say (warcraft.wiki.gg, read 2026-11-24; none of it confirmed in Forever yet):
- **No macro conditional tests range** (Macro_conditionals lists none), so a macro can't pick wand vs. melee by distance. A modifier has to choose.
- Wands "can be used at both ranged and melee distance" (Wand); Shoot is 30 yd (Wowhead Forever tooltip says the same). Shoot costs no mana. At level 4 the wand (4 dps) beats the mace (1.05 dps) at any distance.
- Stopping the wand: the Shoot page says `/stopattack` toggles Shoot off; the Wand page says `/stopcasting` does. StopAttack's own pages only mention melee auto-attack. Shoot is also cancelled by moving or casting a spell (Shoot).
- The Shoot page says right-click and `/startattack` start Shoot, but the Wand page says right-click puts you back into melee. The first is probably modern (wand as main hand since 5.0.4); Forever keeps wands in the ranged slot. Unknown in Forever.
- `C_Spell.CancelAutoRepeatSpell()` exists in Forever's client (`char.py api`) and Blizzard's gamepad bar uses it to stop a wand, but its docs say `HasRestrictions = true`, so a `/run` macro may be blocked. Not used.

Attack (untested): targets the live enemy under the mouse, else keeps the current target; wand by default, Shift = melee. `harm,nodead` keeps it quiet on a friendly or dead target:
```
#showtooltip Shoot
/target [@mouseover,harm,nodead]
/startattack [mod:shift,harm,nodead]
/cast [nomod:shift,harm,nodead] !Shoot
```
`!` keeps a second press from toggling Shoot off (same as `!Auto Shot`, verified for the hunter). Whether `/startattack` stops a running wand, or Shoot stops melee, happens inside the game program: check in game.

Stop (untested): both lines, since the wiki pages disagree on which one stops a wand. `/stopcasting` also cancels a spell you're in the middle of casting:
```
/stopattack
/stopcasting
```

## Druid tank macros (Sylvie, 2026-12-24; untested in game)
Bear bar (slots 97-104) on 2026-12-24: Q Growl, E Maul, R Demoralizing Roar, F Swipe, C Enrage, G Bash, 2 Faerie Fire, 3 Nature's Grasp; 1 and 4 empty. Shift + same keys = Action Bar 2, which doesn't change with form and was empty. Middle mouse = ATK macro.
Growl is melee range, 8 s; Faerie Fire is 30 yd (Wowhead Forever tooltips).
```
#showtooltip Growl
/cast [@mouseover,harm,nodead][] Growl
```
```
#showtooltip Faerie Fire
/cast [@mouseover,harm,nodead][] Faerie Fire
```
```
#showtooltip Bear Form
/cast [noform:1] Bear Form
```
```
/tm [@mouseover,harm,nodead][] !8
```
`/tm` takes conditions, `!` stops a second press clearing the mark, `~` skips units already marked (Forever SlashCommands.lua:1451). `[noform:1]` stops a second press leaving Bear.

**Targeting by threat isn't possible** (checked 2026-12-24): no macro condition tests threat or who a mob is attacking (warcraft.wiki.gg Macro_conditionals), and TargetUnit / TargetNearestEnemy can only be called from secure code, so an addon can't pick the target. Use the nameplates instead: Sylvie's EllesmereUI profile colours them by threat and shows threat %, and the ATK macro (middle mouse) targets the plate under the mouse.
Default colours are useless for this: "not on you" (1.00, 0.22, 0.17) looks the same as an ordinary enemy in combat (0.80, 0.14, 0.14). Fix: `/enp` > Colors > Classic Tank Aggro on, which paints every mob on her teal (0.05, 0.82, 0.62; neutral mobs are nearly the same colour). Off in her profile on 2026-12-24.

**Nameplate palette (2026-12-24; user reports the first `/run` command worked on Sylvie, given all three).** Rule: red/yellow/teal only ever mean threat, mob types use other colours. Smallest colour difference went from 0 (mini-boss = boss) to 36 (CIE76); caster and mini-boss are hard to tell apart with red-green colour blindness.
- Enemies B98B66, Spell Casters 3B82F6, Mini-Bosses A855F7, Bosses FF5FD2, Neutral F2EBCB, tapped 5A5A5A, Losing Aggro FFD500, No Aggro FF2020, on her 0DD19E (unchanged).
- Reusable as two macros for whichever EllesmereUI profile is active (press 1, then 2; tested outside the game only). Made for Calliope, so the threat part is the non-tank one: red = the mob is on her, yellow = close.
```
/run function EC(s)local d=EllesmereUIDB for k,h in s:gmatch("(%a+)=(%x+)")do local c=CreateColorFromRGBHexString(h)d.profiles[d.activeProfile].addons.EllesmereUINameplates[k]={r=c.r,g=c.g,b=c.b}end _ENP_RefreshAllSettings()end
```
```
/run EC"enemyInCombat=B98B66 caster=3B82F6 miniboss=A855F7 boss=FF5FD2 neutral=F2EBCB tapped=5A5A5A dpsHasAggro=FF2020 dpsNearAggro=FFD500"
```
- Old values, to undo: enemyInCombat CC2323, caster E48000, miniboss and boss FFFE00, neutral 1CDB8E, tapped 808080, tankLosingAggro CFB830, tankNoAggro FF382B.
- EllesmereUI's "Mini-Boss" is an elite 1 level above you and "Boss" an elite 2+ above or a skull; elites at your level or below count as plain Enemies. Casters are anything with mana. One bar shows one colour: Classic Tank Aggro replaces the type colour in Bear Form during the fight. Out of combat the colours are dimmed.
- The colour picker takes hex codes. While the game runs don't edit EllesmereUI.lua (overwritten on exit); a `/run` that writes `EllesmereUIDB.profiles.Sylvie.addons.EllesmereUINameplates[key]={r=,g=,b=}` and calls `_ENP_RefreshAllSettings()` should apply live (from the addon's code, untested; 255 characters per line).

## Enchanting spam macro (verified in Forever, 2026-12-13)
Forever uses the modern `C_TradeSkillUI.CraftEnchant` API (Enchanting window open). Checking `StaticPopup_Visible` for `REPLACE_ENCHANT` / `REPLACE_TRADESKILL_ENCHANT` safely confirms only the overwrite dialog without clicking unrelated popups:
```
/run C_TradeSkillUI.CraftEnchant(13637,1,nil,ItemLocation:CreateFromEquipmentSlot(8))
/run local f=StaticPopup_Visible local _,d=f("REPLACE_ENCHANT") if not d then _,d=f("REPLACE_TRADESKILL_ENCHANT") end if d then d:GetButton1():Click() end
```
Common spell IDs / slots (`INVSLOT_CHEST = 5`, `INVSLOT_FEET = 8`, `INVSLOT_WRIST = 9`, `INVSLOT_HAND = 10`, `INVSLOT_BACK = 15`):
- `7863`, slot `8`: Enchant Boots - Minor Stamina
- `13637`, slot `8`: Enchant Boots - Lesser Agility
- `13661`, slot `9`: Enchant Bracer - Strength
- `13746`, slot `15`: Enchant Cloak - Greater Defense
- `13815`, slot `10`: Enchant Gloves - Agility

## Settings
ClaudeSnapshot records combat CVars (`tools/char.py cvars`). `autoRangedCombat` controls whether spells also start Auto Shot. Whether Forever has it is unverified (2026-11-21).

## Switch talent spec (dual spec; from Forever's UI code, untested in game 2026-12-22)
The talent window's activate button calls `C_SpecializationInfo.SetActiveSpecGroup(1|2)` (1 = Primary, 2 = Secondary). It's a cast, and refused in combat. EllesmereUI's Data Bars "Dual Spec" block does the same on Shift + left / right click. Calliope: 1 = Shadow, 2 = Holy.
```
/run local s=C_SpecializationInfo s.SetActiveSpecGroup(3-s.GetActiveSpecGroup())
```
Specific spec: `/run C_SpecializationInfo.SetActiveSpecGroup(1)` (or `2`). Bars are per spec, so the button has to go on both specs' bars.

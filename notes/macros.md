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

Summon Hawk + send pet (untested, 2026-11-24). Summon Hawk is a guardian that attacks on its own, but it doesn't send the main pet. `/petattack` with no unit attacks your target, the same enemy Summon Hawk hits:
```
#showtooltip Summon Hawk
/cast Summon Hawk
/petattack
```
Alternative: the **Assist** pet stance (it's on Forever's pet bar; the client has `C_PetInfo.PetAssistMode`). In the modern client Assist makes the pet attack whatever you attack. Whether a Forever Summon Hawk cast counts as attacking is unverified. ClaudeSnapshot now marks the active stance in `tools/char.py pet` (ACTIVE).

Recall (switch back to Defensive afterwards):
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

## Settings
ClaudeSnapshot records combat CVars (`tools/char.py cvars`). `autoRangedCombat` controls whether spells also start Auto Shot. Whether Forever has it is unverified (2026-11-21).

# Macros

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

Target the focus (a macro target change doesn't start Auto Shot, unlike right-click):
```
/target focus
```

Aspect toggle, Cheetah <-> Hawk (2026-11-21). Classic macros have no aura check, so this is a cast sequence. It gets out of step if an aspect is cast some other way (e.g. the bar button); one extra press fixes that:
```
#showtooltip
/castsequence Aspect of the Hawk, Aspect of the Cheetah
```
Version that can't get out of step: Cheetah out of combat, Hawk in combat or with Shift held (pre-pull):
```
#showtooltip
/cast [combat][mod:shift] Aspect of the Hawk; Aspect of the Cheetah
```
Don't put `!` in the cast-sequence version. `!` skips a spell that's already active, and a cast sequence only moves on after a successful cast. When it's out of step, `!` would leave it stuck on the aspect you already have. `!` does fit the `/cast` version (`!Aspect of the Hawk; !Aspect of the Cheetah`) if recasting an active aspect turns it off in Forever (unverified: press an aspect button twice and see if the buff drops).
If Forever puts aspects on a stance bar, `[form:N]` would make a true toggle. ClaudeSnapshot now records the stance bar (`tools/char.py buffs`). Check it after the next /snap and record the result here.

## Settings
ClaudeSnapshot records combat CVars (`tools/char.py cvars`). `autoRangedCombat` controls whether spells also start Auto Shot. Whether Forever has it is unverified (2026-11-21).

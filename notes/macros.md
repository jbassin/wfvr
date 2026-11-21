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

## Auto Shot from other spells (2026-11-21, unresolved)
The user sees Hunter's Mark start Auto Shot. In Classic-based clients the CVar `autoRangedCombat` controls whether casting a spell on a target also starts Auto Shot. Turning it off affects every shot, not just Mark. Whether Forever has this CVar is **unverified**. ClaudeSnapshot now records it (`tools/char.py cvars`). Fill in the result here.

Toggle macro (only works if the CVar exists):
```
/run local v=GetCVar("autoRangedCombat") if v then v=v=="1" and "0" or "1" SetCVar("autoRangedCombat",v) print("Auto Shot on cast: "..(v=="1" and "ON" or "OFF")) else print("no autoRangedCombat CVar") end
```

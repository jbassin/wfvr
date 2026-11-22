# Talents

## Resetting talents (respec), researched 2026-11-21
- **Where:** at a hunter trainer. You can't do it from the talent window. Forever's UI source confirms it (`tools/uisrc.py`): the reset is a trainer gossip option that fires `CONFIRM_TALENT_WIPE`, and the confirmation popup closes if you walk away from the trainer (`CheckTalentMasterDist`). The popup shows the gold cost before you accept.
- Ashenvale hunter trainers (both locations are Questie data): Alenndaar Lapidaar (18.0, 59.8), at a small hunters' camp in SW Ashenvale with Bolyun <Pet Trainer> and Harlown Darkweave <Leatherworking Supplies>; and Danlaar Nightstride, Silverwind Refuge (50.1, 68.0). Astranaar has none.
- Darnassus hunter trainers, Cenarion Enclave: Jocaste (40.4, 8.6), Jeen'ra Nightrunner (39.7, 5.4), Dorion (42.2, 7.3). Jocaste taught Hunter's Mark on 11-21.
- **Cost:** live servers charge **1g** for the first reset, and every reset after that costs more. Blizzard hasn't published the full price ladder (games.gg, 2026-11-16). The beta's 1s reset that dropped back after an hour was beta-only. Other guide sites mention a 50g cap or a weekly decay; neither is verified. Check the popup.
- Legacy talents are reset separately, at the same trainer.
- Dual spec ("Secondary Talents"): level 40, bought from the class trainer. CLAUDE.md says 50g; games.gg calls 50g the price "most players give".
- Sources: Forever UI source (GameDialogDefs.lua, Vanilla/EventImplementation.lua); games.gg/world-of-warcraft/guides/wow-forever-respec-cost-how-to-reset-talents-and-get-dual-spec/ (2026-11-16). Icy Veins' Forever respec articles return 403 to WebFetch.

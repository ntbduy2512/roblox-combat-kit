# Onboarding (once per game)

Output: `templates/game-profile.md` filled in, plus a style study saved as `style-profile.md` in the game profile.

## Game profile
Ask or detect, then write:
- Rig type: R15, R6 or both (standard Motor6D only).
- Where kits and moves live (paths come from here, never hard-coded).
- Rojo project or Studio-only.
- Remotes in use.
- Animation folder and VFX asset folder.
- `cueRadius` (default 300 studs).
- Reference kit and key layout.
- Palette and opacity rules.

## Style study
Feasibility: yes, with limits.

### Animations
1. In Studio, load each move's KeyframeSequence from the place.
   - For animation assets the user or their group owns, use `KeyframeSequenceProvider:GetKeyframeSequenceAsync`.
2. Measure per move:
   - Duration, keyframe count, easing styles.
   - Anticipation, active, recovery split.
   - Joint ranges, root motion, hold frames.
3. Play each in Play mode and capture a contact sheet.
- Limit: animations owned by other creators cannot be read. Work from the Play capture only.

### VFX
1. Per effect count emitters and parts.
2. Record colours, materials, transparency, lifetimes, sizes, light use.
3. Turn them into style tokens: palette with opacity rules, glow, scale, speed, linger.

### Output
- Write `style-profile.md` with the measured numbers and tokens.

## Modes
Ask the owner to pick one.
- Replicate: new moves match the measured style.
- Improve: run the critics on existing moves, propose fixes with numbers.
- Suggest: list what would raise quality (timing, impact sharpness, VFX layering). The user picks.

## Rules
- Run onboarding once. Re-run only when the owner changes the game's style.
- Read-only on the owner's place. Change nothing during the study.
- Show the profile and style tokens to the owner before the first grill.
- Never put place ids, DataStore names or secrets in repo files.

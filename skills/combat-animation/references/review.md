# Review

Never call a move finished until readability, weight, timing, silhouette and impact checks pass.

## Three-layer review
1. Numbers script: compare marker times and clip length to the spec. Run the critics from `docs/API.md` section 5.
2. Two-angle key-pose contact sheet.
3. Owner feel playtest.

## Checklist
Body
- [ ] Readable in silhouette from front and side.
- [ ] Anticipation before the strike. Overshoot and settle after.
- [ ] Hips lead. Spine, arm, fist follow in order.
- [ ] Wrists and fists on arcs.
- [ ] Planted feet do not move. Weight shift visible in the pelvis.
- [ ] Impact pose is the strongest silhouette.

Timing
- [ ] Clip length = startup + active + recovery, within 1 frame.
- [ ] Each marker at spec time within 1 frame. Impact = startup.
- [ ] End pose matches the next chain move's start pose, or guard.

Game
- [ ] Impact, hit-stop, sound and VFX land together.
- [ ] Recovery feels committed, not sluggish.
- [ ] Repeats, cancels and blends into locomotion without pops.
- [ ] Freeze the key pose: is the action readable in one frame?
- [ ] Inspect from front, side, 3/4 and the gameplay camera.
- [ ] Camera and feel: shake, hit-stop, flash, sound, damage-number timing, target reaction, attacker recoil, particle direction. Next action still readable.

## Scored report
Score each out of 10: silhouette, weight, timing, feet, clarity.
Then list fixes and ready for production yes or no.

## Closing format
End every review with:
1. The three biggest weaknesses.
2. The exact fix for each.
3. Ready for production: yes or no.
4. Open integration issues.

## Gate 4 look checklist
- [ ] Owner plays the move in Play, normal speed, then slowed.
- [ ] Console is clean.
- [ ] Leftover effect instances after 10 s: zero.
- [ ] No unexpected large part (> 6 studs within 4 s of the cue).
- [ ] Sustained moves: per-tick damage log read, not one total.
- [ ] Owner approved. Set `gates.look`.

## Test hygiene
- Read the damage log per tick (`StudioCritics.damageLog()`).
- Training dummy resets health about 2 s after damage. Read health inside that window.
- Clear leftover test props before Play tests. They block beam lanes.
- Freeze a frame or copy the old code before replacing a look the owner has seen.
- If blender-mcp is down, run Blender headless from the CLI. Do not wait on the owner.
- Use cheap subagents for routine mechanical steps.

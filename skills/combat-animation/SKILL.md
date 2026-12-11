---
name: combat-animation
description: Use when making or changing a Roblox combat move (attack, charge, projectile, dodge, block, super) for R15 or jointed R6 rigs - "make a move", "animate this attack", "new ability", "the punch looks stiff", "add a charged shot". Runs the full pipeline - grill, move spec, Blender rig/pose/bake pushed through Studio MCP, server-authoritative wiring, number critics and owner gates - and hands VFX to the vfx skill.
---

# combat-animation

Build combat moves that read, hit hard and pass number checks. The owner approves four gates; between gates you
prove quality with numbers, not with "looks good".

## Needs
- Roblox Studio with Studio MCP, Blender 4.x+ with blender-mcp. If either tool is missing, stop and tell the owner.
- Plugin root = two folders up from this skill's base directory. Helpers live in `<root>/lib`, critics in
  `<root>/critics`, the spec schema in `<root>/schemas/move-spec.schema.json`.
- Game files in the user's project, folder `.combat-kit/`:
  `game-profile.md`, `style-profile.md`, `moves/<move_id>.json`, `lessons.md` (game overlay), `log.md`.

## Hard rules
- Server decides hits and damage from spec timing and server positions. Clients play animations and draw effects.
- Never hard-code move numbers in handlers. Server and client read the move spec.
- Forward steps, lunges and knockback come from server code, never from animation root motion.
- One move per Blender script run. Reuse helpers already loaded in the Blender session.
- Prove with numbers first. Screenshot or contact sheet only at a gate.
- Before replacing a look the owner has seen, keep a copy (freeze the frame or duplicate the asset).
- Never re-try the same fix twice. If a critic fails twice for the same reason, change approach and say why.
- Read `.combat-kit/lessons.md` before step 2. Its rules override the defaults in this skill.

## Pipeline
0. **Onboarding** (only if `.combat-kit/game-profile.md` is missing). Follow `references/onboarding.md`:
   write the game profile, run the style study, ask which mode (replicate / improve / suggest).
1. **Grill.** Follow `references/grill.md`. AskUserQuestion rounds, recommended option first. For ranged or charge
   moves ask the core input mechanic first. Leave exact numbers for Gate 1.
2. **Move spec.** Follow `references/move-spec.md`. Write `.combat-kit/moves/<id>.json`, valid against the schema.
   Show the owner a frame table (startup / active / recovery, impact frame, hitbox, cancels, cues, damage).
   **Gate 1: owner approves the spec.**
3. **Rig.** Follow `references/rig-pose.md`. Run `ck_rig.dump_rig_luau()` through Studio MCP on each target rig,
   `build_rig()` in Blender, then `check_rest()`. Stop unless it prints `0.00000`.
4. **Pose.** Block full-body keys with CONSTANT interpolation, hips first. Plant feet with `plant()`
   (residual: R15 both feet <= 0.001; R6 one foot per frame range <= 0.001, or <= 0.005 for a two-foot plant;
   see `references/rig-pose.md`). Then BEZIER, `overlap()`, `head_follow()`. Run the animation critics.
   Render `contact_sheet()` of the key poses, front and side.
   **Gate 2: owner approves the contact sheet** (show critic numbers beside it).
5. **Bake and push.** Follow `references/bake-push.md`. `bake()`, `emit_chunks()`, one Studio MCP `run_code` per
   chunk, commit as one undo step. Check keyframe count, duration (+-1 frame) and markers against the spec.
   Repeat for each rig in the spec.
6. **Wire.** Follow `references/runtime.md`. Server validates, times, sweeps the hitbox, applies damage and fires
   VFX cues. Client predicts the animation and listens to markers for cosmetic feedback only.
7. **VFX.** Load the `vfx` skill. It owns Gate 3.
8. **Verify in Play.** Follow `references/review.md`. Per-tick damage log, VFX budget and leftovers via
   `StudioCritics`, console clean, each target rig plays the move. Clear test props first; read dummy health
   within 2 s of the hit.
   **Gate 4: owner tests the look and feel in Play.**
9. **Learn.** Append new generic rules to `.combat-kit/lessons.md` (symptom -> fix, one line each).
   Append to `.combat-kit/log.md`: move id, date, attempts per gate, owner fixes, minutes, critic results.

## Gate format
Every gate message has: what you made, the numbers (critics, frame table), the artefact (spec table, contact sheet,
Play instructions), and one AskUserQuestion: approve / change (with the likely changes as options).
Count attempts per gate in the move spec `gates` block.

## Animation critics
Run `critics/blender_critics.py` `run_all()` before Gate 2 and after every change to a posed action.
Thresholds come from `critics/thresholds.json`.

| Critic | Pass |
|---|---|
| Foot slide on planted frames | <= 0.05 studs |
| Ground penetration | <= 0.02 studs |
| Joint limit violations | 0 |
| Largest frame-to-frame joint jump | <= 35 deg |
| Impact sharpness (last anticipation key to impact) | <= 3 frames |
| Clip length vs startup + active + recovery | +-1 frame |
| Marker times vs spec | +-1 frame |

## When things break
- blender-mcp not responding: run Blender headless from the command line with the same script, then continue.
- `check_rest()` not zero: re-dump the rig; the in-game rig differs from what you built. Never pose on a bad rig.
- Bake chunk fails: nothing is visible yet (staging folder). Fix the chunk and re-run from chunk 1.
- R6 leg rolls during plant: R6 hips skip IK; use `plant()` defaults, do not key leg angles by hand.

## References
`references/grill.md`, `move-spec.md`, `rig-pose.md`, `bake-push.md`, `runtime.md`, `review.md`,
`onboarding.md`, `lessons.md`. API: `<root>/docs/API.md`. Worked example: `<root>/examples/heavy-punch/` (a different move from the A/B brief).

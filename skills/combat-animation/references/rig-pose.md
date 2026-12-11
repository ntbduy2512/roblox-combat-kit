# Rig and pose

Helpers live in `lib/blender/ck_rig.py`. Run them through blender-mcp `execute_blender_code`.

## Rig
1. Dump the rig from the real model with `dump_rig_luau()`. Run the snippet in Studio MCP.
   - Data: each joint name, both parts, joint offsets, each part's size, placement, colour, transparency, owner part.
2. Build with `build_rig(rig_json, name, rig_type)`. It deletes the factory Cube.
3. Run `check_rest(name)`. It must print `0.00000`. Stop and fix if not.
- Rig faces -Y, Z up. Convert Roblox and Blender axes in one helper only.
- Start a clip with `new_action(name, action, frames)`.

## Pose
- Pose each move as full-body keys with `key(name, frame, **joints)`.
  - Aliases: root, waist, neck, rs, ls, re, le, rh, lh, rk, lk, rw, lw, ra, la.
  - Values are (x, y, z) degrees. Root also takes `pos=(x, y, z)`.
  - Bones not listed return to guard.
- Never key leg angles. Solve each foot onto a target every frame.
- Skip IK on R6 hips. It rolls the leg blocks.
- Lift a foot by giving its target z > 0.
- Plant with `plant(name, f0, f1, foot="both")`. Residual must be <= 0.001 on R15 (both feet).
  Plant every foot that shares frames in ONE call: a second call that drops the root pushes the first foot under the floor.
- Rear foot of a punch, lunge or throw: `heel="right"` (or `"left"`). The heel lifts and the toe stays planted, so the
  ankle and hip stay inside joint limits while the hips drive. A flat rear foot is the usual cause of ankle x < -45 and
  hip x > 30 critic fails. Spec: `"heel": true` on that `plantedFeet` range.
- R6: plant one foot per frame range, e.g. `plant(name, 0, 8, "right")` then `plant(name, 9, 16, "left")`, residual <= 0.001.
  An R6 two-foot plant is accepted at <= 0.005.
- Block with CONSTANT interpolation. Switch to BEZIER with `set_interp` only after blocking review.
- Add follow-through with `overlap(name, impact, pre=2, post=4)`.
- Add head lag with `head_follow(name, impact, lead=2)`.

## Layers
Animate in this order: pelvis and root, spine, arms, head, secondary last.

## Hierarchy
- Whole-body event, never "the arm moves".
- Order: hips lead, torso coils, legs balance and plant, shoulder, arm, fist arrives after the body, head follows.
- Secondary pieces (straps, coat, pistons) settle last.

## Silhouette
- Clear and asymmetric at key poses. No T-pose energy, no mirrored arms, no vertical spine during action.
- Impact frame is the strongest silhouette. Hold it 2-4 frames.
- Avoid equal key spacing. Avoid linear interpolation on primary motion.
- Wrists and fists travel on arcs.
- Limb armour must not clip the body or head at key poses.

## Head rules
- Head locks onto the target during windup and leads the strike by 2-4 frames.
- Torso counter-rotates 10-30 degrees during windup while the head holds the target.
- Head lags impacts by 2-3 frames, overshoots 5-12 degrees, settles in 4-8 frames.
- Peak neck velocity never shares a frame with peak torso velocity.
- Idles and holds breathe. No neck curve flat longer than about 8 frames. Add 1-3 degrees of drift.
- Attack clips: head peak 1-4 f before torso. Hit reactions: 1-3 f after.

## Contact sheet
- Run `contact_sheet(name, frames, out_png, size=256)`. Two angles, Standard view transform, front camera at -Y looks toward +Y at the face (rig faces -Y), side camera at +X.
- Use small renders and contact sheets, not per-frame images.
- One move per Blender script run. Reuse helpers already in the session.

## Gate 2 checklist
- [ ] Rest error 0.00000.
- [ ] Readable in silhouette from front and side.
- [ ] Anticipation, overshoot, settle all present.
- [ ] Hips lead; spine, arm, fist follow in order.
- [ ] Impact pose is the strongest silhouette.
- [ ] `plant()` residual on every planted range: R15 <= 0.001; R6 <= 0.001 per single foot, <= 0.005 for a two-foot plant.
- [ ] Head rules met. No armour clipping.
- [ ] Contact sheet shown to the owner.
- [ ] Owner approved. Set `gates.pose`.

## Map to ck_rig
dump_rig_luau (dump), build_rig + check_rest (build), new_action + key (pose), set_interp (blocking, smoothing), overlap + head_follow (secondary), plant (feet), contact_sheet (Gate 2).

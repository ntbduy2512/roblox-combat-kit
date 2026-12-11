# Bake and push

Bake in Blender, push into Studio through MCP. No local file server, no HTTP, no allowlist, no Studio restart.

## Flow
1. Finish the clip: Bezier keys, then foot-plant solve. Re-review after finishing.
2. Run a head-follow pass on every clip.
3. Bake: `bake(name, action, step=1)` in `lib/blender/ck_bake.py`.
   - Returns rig, fps, frames, markers, per-joint quaternion tracks, root positions. Roblox space, Y up, studs.
   - Each joint stores a flat list of quaternions per frame. Root also stores xyz.
4. Emit: `emit_chunks(bake, move_id, anim_id, max_chars=45000, writer_path=...)`. Each chunk is Luau source under the MCP payload limit.
   - blender-mcp runs code through `exec()`, so there is no `__file__`. Always pass `writer_path=`: the absolute path to the kit's `lib/luau/BakeWriter.luau`.
     Without it (and with the default `inline_writer=True`) `emit_chunks` raises an error.
   - Example: `chunks = emit_chunks(bake, "heavy_punch", "swing", writer_path=r"<kit root>/lib/luau/BakeWriter.luau")`.
   - Optional: `target="ReplicatedStorage.CombatKitAnimations"` (default; dotted path from a service, created if missing), `loop=`, `priority=`.
5. Send chunks to Studio MCP `run_code` in Edit mode, in order.
   - Chunk 1 creates a staging KeyframeSequence under ServerStorage `__CombatKitStaging`.
   - Middle chunks append Keyframe and Pose trees and KeyframeMarkers. Nothing visible changes.
   - Last chunk moves the sequence to the profile's animation folder (replacing an older one of the same name) in one ChangeHistory recording. One undo reverts the bake.
6. Read the last chunk's return: `{keyframes, markers, durationSec}`.

## Verify against the spec
- Keyframe count equals the `BakeData` count.
- Duration within 1 frame of the spec.
- Marker names and frame times match the spec (within 1 frame). Impact marker = startup.
- Mismatch is a bug. Fix and re-bake. Do not accept it.
- Check part positions in root space (forward -Z, right +X). Screenshot only for a final look.
- Test in Play: pin a frame (0 to 1 progress value) and slow playback speed.

## Blender 5
- Actions are layered. Read fcurves through the helper. Never use `action.fcurves`.
- One move per script run. Reuse helpers already in the session.

## Checks before wiring
- Animation id on the server and client matches the spec `animations[].id`.
- Priority matches the spec.
- Wire into the kit server authoritative. See `runtime.md`.

## FBX route (mesh props only)
Use it for mesh props attached to limbs, not for animation.
- Model at real scale. Export mesh FBX. Weld to the limb part.
- One material per object, named by look. Keep a name-to-material map beside the FBX.
- Unhide every collection before export. Hidden objects export at the wrong place.
- Apply unit scale, bake animation on, simplify 0, embed textures.
- Do a 1-second round-trip test first.
- FBX carries no keyframe markers. Add them by script after import.
- After import, check the part count. The importer sometimes inserts nothing.
- Import scale can be far off. Measure one known part, then `ScaleTo(scale * known / measured)`.
- The importer may mirror X. Read positions in the engine, not in Blender.
- Anchor every imported part. Decor non-collide. Floors and steps solid.
- Never insert third-party models that contain scripts.

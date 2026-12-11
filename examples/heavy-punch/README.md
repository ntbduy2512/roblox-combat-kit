# Heavy punch example

STATUS: UNTESTED in Studio and Blender. Written against the lib sources only.

A heavy punch on a stock R15/R6 dummy (not the A/B move). Press R: 18 frame startup, 4 active, 24 recovery
at 30 fps, impact on f18. The server owns timing, hits and cues. The client predicts the animation and draws effects.

## Files

- `heavy_punch.spec.json`: the move spec (validates against `schemas/move-spec.schema.json`).
- `pose_heavy_punch.py`: Blender pose script on `lib/blender/ck_rig.py`.
- `HeavyPunch.server.luau`: input validation, hitbox window, damage, cues.
- `HeavyPunch.client.luau`: input, prediction, bespoke effects on CombatKitFx.

## Order

1. Build the rig with `ck_rig.build_rig` (R15 or R6) in Blender.
2. Run `pose_heavy_punch.py` through blender-mcp. Set `KIT_ROOT` (plugin root, absolute) and `RIG` (armature name) first.
3. Bake: `ck_bake.bake(RIG, "heavy_punch")`, then `ck_bake.emit_chunks(...)` with `writer_path=` the absolute
   path of `lib/luau/BakeWriter.luau` (exec has no `__file__`).
4. Run the emitted chunks in Studio through the Studio MCP. Publish the animation and put its id in `ANIM_ID` in the client script.
5. Store the spec JSON as a StringValue: `ReplicatedStorage.CombatKitSpecs.heavy_punch`.
6. Install `lib/luau/CombatKitFx` as `ReplicatedStorage.CombatKitFx`.
7. Put `HeavyPunch.server.luau` in ServerScriptService and `HeavyPunch.client.luau` in StarterPlayerScripts.
8. Add a `workspace.Enemies` folder with a dummy (Humanoid + HumanoidRootPart). The hitbox only queries that folder.
9. Run the critics in `critics/` (see `critics/README.md`).

## Known lib gaps

- Shards use `Fx.shatter` `dir` (caster facing) with `spread = 0.5`.
- `Fx.setStyle` token `light` is a boolean, not a brightness.

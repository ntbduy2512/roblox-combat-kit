# roblox-combat-kit API (v0.1 draft)

Three layers. The skills call these; per-move code is written bespoke on top.

| Layer | Where | Runs in |
|---|---|---|
| Blender helpers | `lib/blender/ck_rig.py`, `ck_vfx_mesh.py`, `ck_bake.py` | Blender via blender-mcp `execute_blender_code` |
| Bake writer | `lib/blender/ck_bake.py` (emit) + `lib/luau/BakeWriter.luau` (apply) | Blender, then Studio MCP `run_code` in Edit mode |
| VFX helper lib | `lib/luau/CombatKitFx/` (ModuleScript tree) | Roblox server + client |
| Critics | `critics/blender_critics.py`, `critics/StudioCritics.luau` | Blender / Studio Play |

Paths in a user's game come from the game profile (`templates/game-profile.md`), never hard-coded.
Rig names: `R15`, `R6` (standard Motor6D only). Frames are integers at the move spec's `fps` (default 30; frame-count rules in the skills assume 30).

---

## 1. Blender helpers (`ck_rig.py`)

| Function | Purpose | Check |
|---|---|---|
| `dump_rig_luau() -> str` | Luau snippet for Studio MCP: dumps every Motor6D (`Part0`, `Part1`, `C0`, `C1`) and part sizes of a rig to JSON. Also reads `AnimationConstraint` joints (Avatar Joint Upgrade; new Studio builds stock dummies this way): Attachment0/1 CFrames stand in for C0/C1. | - |
| `build_rig(rig_json: dict, name: str, rig_type: "R15"\|"R6") -> Armature` | Armature, one bone per Motor6D, proxy box per part. Deletes Blender's factory `Cube`. | `check_rest` |
| `check_rest(name) -> float` | Max rest-pose error vs the Studio dump. Must be `0.00000`; stop otherwise. | == 0.0 |
| `new_action(name, action, frames, fps=30)` | Create and select an action of `frames` length (keys 0..frames); sets scene fps (default 30, matches the move spec). | - |
| `key(name, frame, **joints)` | Full or partial pose key. Joint keys are rig-neutral aliases: `root, waist, neck, rs, ls, re, le, rh, lh, rk, lk, rw, lw, ra, la`. R6 ignores aliases it lacks (`waist, re, le, rk, lk, rw, lw, ra, la`). Values: `(x, y, z)` degrees, root also `pos=(x, y, z)`. Partial poses are fine: unmentioned joints are not keyed; an unknown alias raises `ValueError`. `pos` is studs in rig axes (Blender axes, 1 stud = 1 unit, rig faces -Y, +X is the character's left, +Z up; e.g. `(0, 0, -0.3)` crouches), not Roblox axes. | - |
| `set_interp(name, interp="BEZIER", easing=None)` | Interpolation for the action. | - |
| `overlap(name, impact, pre=2, post=4)` | Follow-through offsets on arms/head around the impact frame. | - |
| `head_follow(name, impact, lead=2, omega=18.0, zeta=0.55)` | Damped-spring head lag. | - |
| `plant(name, f0, f1, foot="both", ground=True, heel=None, heel_ankle=-40, heel_hip=27, heel_max=50)` | Lock foot world position over `[f0, f1]` (IK-free solve on hip/knee or R6 leg); keys the root every frame. `ground=True`: lock point snapped to the floor, foot keeps yaw only. `heel` (R15): `"left"`/`"right"`/`"both"` may lift the heel and pivot on the toe, pitching the least that keeps ankle x >= `heel_ankle`, hip x <= `heel_hip` and the leg in reach (rear foot of a punch/lunge). Plant all feet sharing frames in ONE call. Returns residual. | R15 <= 0.001; R6 one foot per range <= 0.001, R6 two feet <= 0.005 |
| `snap_in(name, frame, aliases=("rs","re","rw"))` | LINEAR segment from the key at `frame` for those joints: the limb hits the next key (impact) at full speed and the arc spreads evenly (keeps `max_jump` down). Run after `set_interp` and `overlap`. | - |
| `contact_sheet(name, frames, out_png, size=256)` | Ortho front (top row) + side (bottom row) renders of listed frames, Standard view transform, one stitched PNG. Near-black parts render grey for the sheet (Left* blue-grey, Right* warm). The rig faces -Y, so the front camera sits at -Y looking toward +Y at the face; the side camera sits at +X. Gate 2 artefact. | - |

## 2. Bake writer (`ck_bake.py` + `BakeWriter.luau`)

No HTTP server, no allowlist, no Studio restart.

**Blender side**
- `bake(name, action, step=1) -> BakeData` — `{rig, fps, frames, markers[{name, frame}], tracks{alias: [[qx,qy,qz,qw]...]}, root_pos[[x,y,z]...], joints, rootPart}`, in Roblox space (Y up, studs). `frames` is a list of the sampled frame numbers (ascending, last frame always included), not a count; time = frame / fps. `joints` is `[{alias, part, parent}]`, parents first, root joint first. `rootPart` is the Part0 of the root joint (e.g. `HumanoidRootPart`). `tracks` and `root_pos` have one entry per sampled frame.
- `emit_chunks(bake, move_id, anim_id, max_chars=45000, loop=False, priority="Action", target="ReplicatedStorage.CombatKitAnimations", inline_writer=True, writer_path=None) -> list[str]` — Luau source strings, each under the MCP payload limit. `target` is a dotted path whose first segment is a service; missing folders are created. With `inline_writer=True` chunk 1 installs `ServerStorage.BakeWriter` from `lib/luau/BakeWriter.luau`; under blender-mcp `exec()` there is no `__file__`, so pass `writer_path=` (absolute path to that file) or the call raises.

**Studio side** (each chunk is one `run_code` call, in order)
1. Chunk 1 creates `ServerStorage.__CombatKitStaging/<move_id>_<anim_id>` (a `KeyframeSequence`, `Loop`, `Priority`).
2. Middle chunks append `Keyframe` + `Pose` trees and `KeyframeMarker`s to the staging sequence. Nothing visible changes.
3. Last chunk: `ChangeHistoryService:TryBeginRecording("CombatKit bake <move_id>")`, moves the sequence to `target` (the profile's animation folder; replacing an older one of the same name), `FinishRecording`. One undo step reverts the whole bake.
4. Return value of the last chunk: `{keyframes, markers, durationSec, path}` (`path` = full name of the committed sequence); the skill compares it to `BakeData` (count equal, duration within 1 frame).

`BakeWriter.luau` exposes the same steps as functions (`begin(moveId, animId, meta)`, `append(path, keyframes)`, `commit(path, targetFolder: Instance | dotted path) -> summary`) so the chunks stay small.

## 3. VFX helper lib (`CombatKitFx`)

Server authoritative: the server decides hits and fires cues; clients only draw.

```
CombatKitFx/
  init.luau        -- require entry, returns { Cue, Attach, Pool, Clean, Fx }
  Cue.luau         -- one RemoteEvent "CombatKitFxCue" under ReplicatedStorage
  Attach.luau
  Pool.luau
  Clean.luau
  Fx.luau          -- small building blocks: dress, stop, ring, pop, shatter, flash, trail
```

### Cue (server + client)
| Call | Side | Notes |
|---|---|---|
| `Cue.fire(moveId, cueId, payload)` | server | To all clients in range (`payload.origin`, profile `cueRadius`, default 300 studs). |
| `Cue.fireTo(player, moveId, cueId, payload)` | server | One client. |
| `Cue.on(moveId, cueId, handler(payload, scope)) -> disconnect` | client | Register a bespoke effect. `scope` is the shared per-cast `Clean` scope (`Cue.slot(payload)`); returns a disconnect function. |
| `Cue.slot(payload) -> Scope` | client | Effect scope keyed by `payload.caster` + `payload.seed`; shared by all cues of one cast, auto-cleaned after 15 s. |
| `Cue.endSlot(payload)` | client | Finish and drop that slot's scope now. |
| `Cue.setDefaultRadius(r)` | server | Default cue radius (300 studs) when `payload.cueRadius` is absent. |
| `payload` | - | `{ caster: Model, origin: Vector3?, cf: CFrame?, target: Model?, charge: number?, seed: number, t: number }`. `t` = server `workspace:GetServerTimeNow()`; handler skips work older than 0.5 s. |

Rule: client effect slots are keyed by `caster` + `seed`, never by a global server counter.

### Attach
| Call | Returns |
|---|---|
| `Attach.get(character, point)` | `Attachment` on the right part for R15 or R6. `point`: `RightHand, LeftHand, Root, Head, Torso, Feet, RightFoot, LeftFoot`. R6 maps hands to `Right Arm`/`Left Arm` bottom, feet to leg bottom. Creates `CK_<point>` attachments once, cached. |
| `Attach.ground(origin: Vector3, ignore: {Instance}) -> (Vector3, Vector3)?` | Ground hit position + normal, raycast down 20 studs from the real cast origin. |

### Pool
| Call | Notes |
|---|---|
| `Pool.new(template: Instance, size: number) -> Pool` | Pre-clones into the hidden folder `workspace.CurrentCamera.CK_Pool` (client only). |
| `pool:take() -> Instance` / `pool:give(inst)` | `give` untracks, resets CFrame, transparency, emitters off, and parks the instance. `take` grows the pool if empty. |
| `pool:destroy()` | Destroys every pooled instance. |

### Clean
| Call | Notes |
|---|---|
| `Clean.track(inst, maxLifetime?, release?)` | Registers an effect instance; at `maxLifetime` (default 20 s) it is force-destroyed, or handed to `release(inst)` (e.g. pool give). Already-tracked instances keep their first lifetime. |
| `Clean.untrack(inst)` | Stops tracking without destroying. |
| `Clean.isTracked(inst) -> boolean` | - |
| `Clean.force(inst)` | Immediate cleanup of one tracked instance (`release` if given, else `Destroy`). |
| `Clean.scope() -> Scope` | `scope:add(inst or conn or fn)`, `scope:done()` cleans all (reverse order), `scope:isDone()`. Every effect handler uses one scope. |
| `Clean.count() -> number` | Live tracked instances. Critic "leftovers after 10 s" reads this plus a Workspace scan. |

### Fx building blocks
All take a `scope` first (except config calls and `dress`, where it may be `nil`). Core transparency is capped at `coreMaxTransparency` (0.1) when `enforce` is on. Every live instance Fx creates sits under `workspace.CK_FxLive`, has CollectionService tag `CKFx` and attribute `CKStyle` = `core` | `edge` | `glow` (read by `StudioCritics`). `Fx.ring` parts are tagged `glow` (translucent by design). Parts get attribute `CKFading = true` while a Transparency tween runs on them (cleared on completion and by `Pool`); the opacity critic skips them and any part at Transparency >= 0.999. Style token `light` is `true` (PointLight, brightness 1.5) or a number (brightness); `lightRange` sets the range (default 10).
| Call | Does |
|---|---|
| `Fx.setStyle(tokens)` / `Fx.getStyle()` | Set / read the style tokens `{core, edge, glow}`, each `{color, transparency, material, light?}`. |
| `Fx.setAssets(folder?)` | Folder of MeshParts (`Ring`, `Ring_Edge`, `Shard`, ...); without it Fx falls back to primitive parts. |
| `Fx.configure{enforce?, coreMaxTransparency?}` | Opacity rule; defaults `enforce = true`, `coreMaxTransparency = 0.1`. |
| `Fx.dress(scope?, target, tokens?)` | Apply material, colour, transparency, light from style tokens to a part or every part under `target`. Kind by name: `*_Edge` / `Edge` = edge, contains `Glow` = glow, else core. Tags `CKFx` + `CKStyle`. |
| `Fx.stop(scope, emitterOrModel, fade=0.15)` | Stop emitters, fade parts, then clean. |
| `Fx.ring(scope, cf, opts)` | Ground shockwave: mesh ring scaling `opts.r0 -> opts.r1` over `opts.time`, fades out. One ring per cue (stacked rings turn into a pale oval). |
| `Fx.pop(scope, cf, opts)` | Short scale-up + fade burst (miss / small hit). |
| `Fx.shatter(scope, cf, opts)` | `opts.count` shard meshes thrown with gravity, fade and clean by `opts.life`. `opts.dir` (world Vector3) throws them along a direction in a cone set by `opts.spread` (0 tight, 1 wide, default 0.5); without `dir` they fly up and outward. |
| `Fx.flash(scope, cf, opts)` | Soft light + billboard flash, never an opaque ball. |
| `Fx.trail(scope, a0, a1, opts)` | Trail with length rule: `lifetime * speed <= opts.maxLen` (default 8 studs). |

Meshes used by Fx (`ring`, `shard`, `spike`, `crystal`, `column`, `orb`, `crescent`) come from `ck_vfx_mesh.py` and live in the profile's VFX asset folder.

## 4. Blender VFX meshes (`ck_vfx_mesh.py`)
`make(shape, name, **params) -> Object` with `shape` in `shard, crystal, spike, ring, column, orb, crescent`. Returns the core object only; the edge object is `bpy.data.objects[name + "_Edge"]`. `export_fbx` exports the `<Name>` and `<Name>_Edge` pair with a shared origin, so Studio recolours core and edge separately. `export_fbx(objects, out_path)`; import via Studio MCP, then `Fx.dress`.

## 5. Critics
Return numbers; skills compare to thresholds in `docs/ab/scoring-sheet.md` (same thresholds ship in the skills).

| Function | Side | Returns |
|---|---|---|
| `foot_slide(name, action, planted)` | Blender | max studs per planted range (drift of the foot-box corners touching the floor, so a toe pivot counts as planted) |
| `ground_penetration(name, action, split=False)` | Blender | max studs below floor; `run_all` splits feet (`ground_penetration`, 0.02) from other boxes (`ground_penetration_body`, 0.2: coarse lower-leg boxes poke past the sole at knee bends) |
| `joint_limits(name, action, rig_type)` | Blender | list of violations |
| `max_jump(name, action)` | Blender | largest frame-to-frame joint change, degrees |
| `impact_sharpness(name, action, impact, anticipation=None)` | Blender | frames from last anticipation key to impact; auto mode skips location curves and curves keyed on most frames (`plant`, `head_follow`) |
| `StudioCritics.vfxBudget(durationSec)` | Studio Play | peak parts / emitters / particles |
| `StudioCritics.leftovers(afterSec=10)` | Studio Play | effect instances still alive |
| `StudioCritics.bigParts(cueTime, window=4, maxSize=6)` | Studio Play | list of parts over size |
| `StudioCritics.damageLog()` | Studio Play | per-tick `{t, target, amount, attacker, charge}`; `attacker`/`charge` read from victim Humanoid attributes `CKLastAttacker` / `CKCharge` set by server move code before damage |

## Install helper
`tools/emit_install.py` turns kit files into Luau snippets for Studio MCP `execute_luau` (Edit datamodel). It normalises CRLF to LF, creates missing Folders, updates an existing instance in place (keeps references), and returns a status string with a length check.
- `python tools/emit_install.py` emits group `core` (CombatKitFx tree, BakeWriter) to stdout; add `--groups core,critics,example-heavy-punch`.
- `--only <repo path>...` emits just those manifest files; `--out DIR` writes `install_001.luau`, ...
- Sources over `--max-chars` (default 20000) split across snippets via `ServerStorage.__CKInstall`; run them in order.
- `--normalize` rewrites repo `*.luau/*.json/*.md/*.py` from CRLF to LF.

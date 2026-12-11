---
name: vfx
description: Use when building or changing visual effects for a Roblox combat move or ability - "add VFX", "make the impact pop", "the effect looks cheap / like shapes", "projectile trail", "shockwave", "the explosion is too big". Builds bespoke effects from Blender meshes on the CombatKitFx helper lib, timed to the move spec's cues, checked by number critics and the 14-point report. Runs inside combat-animation step 7 or on its own for an existing move.
---

# vfx

Effects are written bespoke per move. `CombatKitFx` only gives plumbing (cues, attach points, pooling, cleanup)
and small building blocks. The look comes from authored Blender meshes, layered timing and the game's palette.

## Needs
- An approved move spec (`.combat-kit/moves/<id>.json`, Gate 1). No spec: run combat-animation first, or write a
  minimal spec with `vfxCues` and the impact frame and get it approved.
- `.combat-kit/game-profile.md` (VFX asset folder, cue radius) and `.combat-kit/style-profile.md` (palette tokens).
- Plugin root = two folders up from this skill's base directory. Lib: `<root>/lib/luau/CombatKitFx`,
  meshes: `<root>/lib/blender/ck_vfx_mesh.py`, critics: `<root>/critics`.
- Install `CombatKitFx` into ReplicatedStorage once per game (Studio MCP), if the profile says it is missing.

## Hard rules
- Server fires cues (`Cue.fire`) after it decides the hit. Clients only draw. Never let a client effect decide damage.
- Client effect slots keyed by `caster` + `seed`. Never by a global server counter.
- Every handler uses one `Clean.scope()` and a `lifetimeSec` cap from the spec. 0 leftovers at 10 s.
- Layers: core / accent / atmosphere / ground. Never a single emitter.
- Impact is the visual peak. Launch never brighter than impact unless the launch is the payoff.
- Fades: in over 1-3 frames, out over 4-12 frames. Only the contact flash may appear in one frame.
- Elemental bodies opaque (transparency 0-0.1). Glow only on edges and at impact. Soft flash, never an opaque ball.
- One ring per cue (stacked rings read as a pale oval). No scaled-copy shells. Trail lifetime x speed <= 8 studs.
- Palette from the style tokens, never hard-coded per effect. Keep one visual family per game.
- Ground position from a raycast at the real cast origin (`Attach.ground`).
- Before replacing a look the owner has seen, keep a copy.
- Read `.combat-kit/lessons.md` first. Its rules override defaults here.

## Steps
1. Read the spec cues. List per cue: trigger (`impact`, `hit`, `miss`, `marker:<name>`), attach point, layers,
   peak frame, lifetime. Check against `references/look-rules.md`.
2. Pick the style mode from the profile (replicate / improve). Write the palette tokens into `Fx.setStyle`.
3. Hero shapes in Blender: follow `references/meshes.md`. `ck_vfx_mesh.make()` for core + edge pairs, export FBX,
   import via Studio MCP into the profile's VFX asset folder. Check imported count, scale and mirror in Studio.
4. Write the client handler per cue on top of `Fx` blocks plus bespoke tweens and emitters. Register with `Cue.on`.
5. Fire the cues from the server move code at the spec trigger.
6. Run the VFX critics in Play (below). Fix until all pass.
7. Fill `references/report.md` (14 points) with numbers.
   **Gate 3: owner approves the look** (short Play capture or frozen frames at the peak, plus the report).

## VFX critics
Run `critics/StudioCritics.luau` through Studio MCP in Play, firing each cue at least 3 times.
Thresholds from `critics/thresholds.json`.

| Critic | Pass |
|---|---|
| Trail length (lifetime x speed) | <= 8 studs |
| Peak parts / emitters / particles | <= 40 / 12 / 400 |
| Effect instances left 10 s after the cue | 0 |
| New parts > 6 studs within 4 s of the cue | 0 (unless the spec names it) |
| Core parts over the palette opacity limit | 0 |
| Console errors or warnings from effect code | 0 |

## When things break
- Mesh import inserts nothing or wrong scale: re-export with all collections visible; measure one known part and
  rescale (`references/meshes.md`).
- Effect at the wrong spot: log positions in root space; check the attach point for that rig (R6 has no hands).
- Owner says "looks like shapes put together": the authored mesh must lead; parts only as accents.

## References
`references/look-rules.md`, `report.md`, `meshes.md`, `lessons.md`. API: `<root>/docs/API.md` sections 3-5.
Worked example: `<root>/examples/heavy-punch/` (a different move from the A/B brief).

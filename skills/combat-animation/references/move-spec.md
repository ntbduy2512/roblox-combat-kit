# Move spec

One spec file per move. Fill `schemas/move-spec.schema.json`. Server and client both read it.
Never hard-code numbers in handlers. Write the spec before animating.

## Field guide
- `id`: lowercase, digits, underscore. Used for remotes, asset names, cue ids.
- `fps`: 30 (default) or 60. All frame rules below assume 30.
- `rigs`: R15, R6 or both.
- `input`: `kind` press, hold_release or combo. `key` is an Enum.KeyCode name.
  - Charge moves add `minChargeSec`, `fullChargeSec`, `autoReleaseSec`. Add `cooldownSec`.
- `animations[]`: `id`, `frames`, `loop`, `priority`, optional `plantedFeet` and `markers`.
- `phases`: startup, active, recovery in frames.
- `impactFrame`: animation id plus frame. VFX cues at `impact` fire here.
- `hitbox`: `kind`, `size`, `offset` (studs from the root, local space), `window` [from, to], `maxHitsPerTarget` (default 1).
  - Projectile: `speed`, `range`, `radius` [min charge, full charge], `spawnAttach`.
- `damage`: `min`, `max`, `scale` (none or charge_linear), `knockback` in studs/s.
- `cancelWindows[]`: animation, from, to, into (move ids, `dash`, `block`, `any`).
- `vfxCues[]`: id, at, effect, attach, `lifetimeSec` hard cap, params.
- `style`: palette and family from the game profile style tokens.
- `gates`: spec, pose, vfx, look. Each has status, attempts, notes.
- Keep HUD fields (`label`, `keyLabel`, `cost`, `cooldown`) when editing an existing entry.

## Timing rules
- Times are seconds from move start: frame / 30.
- Total length = startup + active + recovery. Clip length must match within 1 frame.
- Markers must exist in the clip at the same times as the spec. Impact marker = startup.
- `cancelWindows` set the earliest allowed start of the next chain hit or a dodge.
- Charge moves: hold extends startup. Store min, max, damage multiplier, poise multiplier.

## Frame tables (30 fps)
| Move | Startup | Active | Recovery | Other |
|---|---|---|---|---|
| Light | 7-10 f | 2-4 f | 12-18 f | - |
| Heavy | 16-24 f | 3-5 f | 20-28 f | - |
| Dodge | - | - | total 16-20 f | i-frames f3-f13 |
| Parry | - | window 5-6 f | whiff recovery 18 f | riposte window on success |
| Enemy attack | windup >= 14 f (0.45 s) | 3-5 f | 15-25 f | - |

## Commitment and input
- Once windup starts, cancel only in windows the spec names.
- Input buffer: accept the next input about 0.2 s before the cancel window opens.
- Stamina gates every action. At 0 the action is refused, never half-played.
- Every hit deals poise damage. Enemies flinch only when poise breaks.

## Feel numbers
- Hit-stop: light 0.04-0.06 s, heavy 0.08-0.12 s, parry or finisher about 0.15 s. Client-only.
- Rotation lock: free before windup, tracking only during windup, none in active and recovery.
- Forward step: from code on the server timeline, never from root motion.
- Hitbox is stored relative to the root part. One hit per target per move.
- No pose held more than about 8 frames unless it is a deliberate freeze. Add settle drift.
- Design priority, fix higher first: readability, weight and timing contrast, anticipation, grounded feet, arcs, polish and VFX.

## Gate 1 checklist
- [ ] Names and ids confirmed with the owner.
- [ ] Every input from the grill is listed, including late additions.
- [ ] Phases sum to the animation frame count.
- [ ] Impact frame, hitbox window and markers agree.
- [ ] Numbers sit inside the tables above, or the owner approved the exception.
- [ ] Numbers compared with the live reference kit.
- [ ] Cancel windows, buffer, cooldown, stamina cost set.
- [ ] Hit-stop, rotation lock, forward step set.
- [ ] VFX cues listed with hard `lifetimeSec`.
- [ ] Style palette filled from the profile.
- [ ] Owner approved. Set `gates.spec` to approved.

# Lessons (animation and workflow)

Format: Symptom -> Fix.

## Planning
- Handoff names drifted from what exists -> Confirm names with the owner before grilling.
- Owner adds moves after the first sheet -> Re-check the spec input list before Gate 1.
- Numbers grill dragged on -> Defer numbers to Gate 1. One approval.
- Drafted numbers felt off -> Balance against live reference-kit numbers.
- Charge hero had a spammable primary -> Ask the core input first. Use hold-to-beam with min-hold fizzle.
- Every move got a full director plan -> Only signature moves do. Normal move = spec + 6-8 row key-pose table.

## Posing
- Legs rolled on R6 -> No IK on R6 hips.
- Feet slid -> Never key leg angles. Solve foot targets every frame with `plant()`.
- Pose looked like "the arm moves" -> Hips first, torso coils, arm arrives after the body.
- Head snapped with the torso -> Head leads the strike 2-4 f in windup, lags impacts 2-3 f.
- Idle looked dead -> No neck curve flat longer than about 8 f. Add 1-3 degrees of drift.
- Blocking looked mushy -> Block with CONSTANT. Smooth with Bezier after review.
- Armour clipped the body -> Check limb armour at key poses.
- Blender factory Cube survived -> Delete it when building the rig.

## Bake and Blender
- `action.fcurves` failed on Blender 5 -> Read fcurves through the helper (layered actions).
- Imported mesh far off scale -> Measure one known part, `ScaleTo(scale * known / measured)`.
- Positions looked mirrored -> Read positions in the engine, not in Blender.
- Importer inserted nothing -> Check part count after import.
- Hidden collections exported at the wrong place -> Unhide every collection first.
- Blender MCP down -> Run Blender headless from the CLI.
- Bake chat paste failed -> Push chunks through Studio MCP `run_code`. No chat paste.

## Runtime
- Per-tick knockback threw anchored dummies out of a beam -> No knock on anchored roots.
- Client effect slots never matched -> They were keyed off a global server counter. Key by caster + seed.
- Multi-shot fan scattered -> Converge on one aim point. Light homing inside a cone.
- Owner lifted a cooldown and allowed multiple instances -> Add a safety cap per player. Oldest removed.
- New character missing from the game's order list -> Register each new character there.

## Verification and process
- One total hid a bad beam -> Verify sustained moves with a per-tick damage log.
- Leftover test props blocked the lane -> Clear the lane before Play tests.
- Dummy health read as full -> It resets about 2 s after damage. Read inside that window.
- Approved look overwritten, old code lost -> Freeze a frame or copy before replacing a seen look.
- Routine steps ran on the main model -> Use cheap subagents for trivial work.

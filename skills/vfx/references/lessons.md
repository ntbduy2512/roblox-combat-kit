# VFX lessons

Format: Symptom -> Fix.

## Look
- Elemental colour read as glass instead of the real thing -> Opaque palette, transparency 0-0.1. No Glass or Glacier material. SmoothPlastic.
- Effects read as shapes put together -> Authored mesh and textured particles lead. Parts only accent.
- Body glowed all over -> Glow on edges and impacts only.
- Smooth dome pads read flat -> Jagged rims, layered lames, rivets, cracks.
- Stacked identical rings read as a pale oval -> One ring per cue. Thinner bars. Start transparency about 0.55.
- Orange looked peach in preview -> Preview in the Standard view transform, not AgX.
- Palette drifted between effects -> Derive colours from the style tokens, not per effect.
- Scaled-copy shell z-fought -> Drop scaled-copy shells. Model a real second mesh.
- Flash looked like an opaque ball -> Soft light plus billboard flash.
- Phase change popped -> Overlap or crossfade layers. Never hard-destroy. Ease every ramp.

## Timing and motion
- Ribbon trail at high speed (0.15 s x 140 studs/s) -> Trail 0.05 s and narrower. Length <= 8 studs.
- Launch outshone impact -> Impact is the peak. Launch dimmer unless it is the payoff.
- Impact lingered -> Short lifetime, high speed, strong drag, limited count.
- Shuffled fan with ignored pitch scattered shots -> Converge on one aim point. Light homing inside a cone.

## Runtime and cleanup
- Unexpected large shape at the wrong spot -> Log every new part > 6 studs for 4 s after the cue. Compute ground from the real cast origin.
- Client effect slots never matched -> They were keyed off a global server counter. Key by caster + seed. Confirm counter scope.
- Leftovers after the move -> Every cue has a hard `lifetimeSec`. Check zero leftovers after 10 s.
- Leftover test props blocked the beam lane -> Clear the lane before Play tests.
- Sustained effect hid a bad tick -> Verify with a per-tick damage log, not one total.
- Per-tick knockback threw anchored dummies out of the beam -> No knock on anchored roots.

## Process
- Overwrote an approved look and lost old code -> Freeze a frame or copy before replacing a seen look.
- Blender factory Cube survived -> Delete it in `clear()`.
- Blender MCP down -> Run Blender headless from the CLI.
- Effect called done too early -> Compare side by side with the best existing game FX first.
- Reused a shared family where a new piece was needed -> Share one visual family per game, but model new face or limb pieces fresh.

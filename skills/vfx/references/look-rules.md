# VFX look rules

## Layering
- Every effect has four layers: core, accent, atmosphere, ground. Never one emitter.
- Core: main readable shape at gameplay distance.
- Accent: small, fast, high-contrast.
- Atmosphere: large and soft.
- Ground: only when the action touches the ground.
- Lead with an authored mesh that has shape language (shards, jagged rims, tapered crystals) plus textured particle layers.
- Parts are accents only. Effects built from parts read as "shapes put together".
- Add ambient layers around the main mesh: motes, dust off tips, rim mist, falling flakes.

## Timing
- Impact is the visual peak. Main flash exactly at contact. Debris and smoke a few frames later.
- Launch or cast is never brighter than impact, unless the launch is the payoff.
- Every effect fades in over 1-3 frames and out over 4-12 frames, via NumberSequence keys.
- Only the contact flash may appear in one frame.
- Phase changes: overlap or crossfade layers. Never hard-destroy. Ease every scale, rise and spin ramp.

## Particles
- Set Lifetime, Speed, SpreadAngle, Drag, Acceleration on purpose.
- Use Rate for continuous, Emit for bursts.
- Punchy impact: short life, high speed, strong drag, limited count, fast fade. No long lifetimes on impacts.
- Atmosphere: long life, low speed, low opacity.
- Combo aura: low Rate, short Lifetime on striking hands or feet. Stops 0.2 s after the last hit.

## Smear, arc, flash
- Swing smear on the striking limb from late anticipation to end of follow-through. Lifetime 0.12-0.25 s. Width tapers to 0.
- Lingering arc on medium and heavy hits: swirl or ring fades over 0.3-0.5 s.
- Contact flash: white fill about 0.06 s plus a spike star at the contact point, not the root.
  - Star: 4-8 spikes, 0.06-0.10 s.
- Flash and glow stay soft: low-emission edges plus a brief bloom pulse at impact. Never an opaque ball.
- Bright or hot glow only on edges and impacts, not the whole body.

## Showcase tier
Heavy, finisher and super only. Light hits never use it.
- Core flash <= 0.12 s.
- Nothing opaque covers the body for more than 2 frames.
- Max one showcase per attacker per 0.1 s.

## Trails and projectiles
- Trail length = speed x Lifetime. Keep it <= 8 studs. Example: 140 studs/s -> 0.05 s.
- Projectile trail: tapered, bright core plus soft outer trail. Shows direction and speed only. Never implies a bigger hitbox.
- Stacked identical rings read as a pale oval. One ring per cue, thinner bars, start transparency about 0.55.

## Palette and opacity
- Derive the palette from the game's style tokens. Never hard-code per effect.
- Elemental bodies are opaque: transparency 0-0.1. Never pale glassy colour.
- Never use Glass or Glacier material on elemental bodies, client or server. Use SmoothPlastic.
- Materials: Neon for glow, ForceField for holograms, Glass plus transparency for real glass.
- Shinier: Reflectance 0.1-0.25 on SmoothPlastic cores, brighter colours, still opaque.
- Layered translucent beam sleeve is a one-beam exception. It does not apply to other bodies.
- Preview colours in the Standard view transform. AgX shifts orange toward peach.

## Element preset example: ice
One example only. Make a preset like this per element from the game's tokens.
- SmoothPlastic in deep #0B4F63 and teal #1F7F96.
- Frost caps #D9ECF2. White crack lines.
- Edges glow softly. Body does not.

## Done check
- Compare the new effect side by side with the best existing game FX before calling it done.

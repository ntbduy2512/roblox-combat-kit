# Runtime rules

## Authority
- Server decides hits from spec timing and server-side positions.
- Never trust client markers or client-reported hits.
- Markers drive cosmetic feedback only.
- Client starts the animation on press (prediction) and never reports hits. Accept the latency shift.

## Server validation order
1. Type.
2. State: not staggered. Mid-move only inside a combo or dodge window.
3. Stamina.
4. Cooldown.
5. Rate.
- On accept: spend stamina, mark state, start the move clock.
- During startup apply the forward step and the turn limit.
- At startup, sweep the hitbox each heartbeat for the active window.
- Limit the overlap query to the enemy folder.
- On hit: damage, poise damage, stagger if poise breaks, tell clients. Clear state after recovery.
- One hit per target per move.
- Server move code must set these attributes on the victim Humanoid before applying damage (read by `StudioCritics.damageLog`):
  `CKLastAttacker` (attacker name as a string, or UserId number) and `CKCharge` (number 0-1; 0 for uncharged moves).

## Hit-stop
- Client-only. `AdjustSpeed(0)` on attacker and victim tracks. Restore after the duration.
- Never pause anything on the server.
- Share one HitStop value on both characters. Both animators honour it.
- Damage number pops on hit-stop release, not on contact.
- Target reacts within 1 frame of contact, from the hit direction.

## Priorities and fades
- Priorities: Movement (locomotion), Idle, Action (attack, dodge, block), Action2 (hit reactions), Action3 (super, finisher).
- Fade 0.05-0.08 s into attacks. Fade 0.15-0.2 s out of recovery.
- Load tracks once per character, keyed by spec animation id.
- Disconnect marker signals on stop. Clean up when the character is removed.
- Procedural locomotion must stand down on upper-body joints or compose over the action track. Verify update order first.
- Look layer: client adds a look-at over the clip. Weight drops to about 0.2 in active frames. Critically damped spring, half-life 0.06-0.08 s.

## Defence
- Dodge: incoming damage inside the i-frame interval is ignored.
- Block: frontal hits drain stamina. At 0, guard break staggers the blocker.
- Parry: a hit inside the window is cancelled, the attacker staggers, a riposte window opens.

## Knockback
- Push per connected hit: 1.0-2.5 studs over 0.10-0.15 s, eased Out.
- Use server velocity, not an animation root offset.
- Never knock anchored roots. Per-tick knockback throws anchored dummies out of a beam.
- Heavy or finisher: launch, tumble, ground slide 4-10 studs with dust, get-up clip. Victim is stunned until get-up ends.

## Instances and cues
- Cap instances per player when a cooldown is lifted or multiple instances are allowed. Remove the oldest first.
- Key client effect slots by caster plus seed, never by a global server counter. Confirm counter scope before keying.
- Converge multi-shot fans on one aim point. Use light homing inside a cone. Ignored pitch scatters shots.
- Get ground from the real cast origin: raycast down from position, not position minus height guesses.
- Register each new character or kit in any order list the game uses.

# VFX report (14 points)

Fill every point. Short answers. Use numbers and frames. Show it at Gate 3.

## Template
1. Action intent: what the move says in one sentence.
2. Target game feel: weight and tone, with the reference from the style profile.
3. Anticipation timing: frames, from the move spec.
4. Main action timing: frames.
5. Impact timing: frame, equal to `impactFrame`.
6. Follow-through timing: frames.
7. Recovery timing: frames.
8. Primary silhouette: the shape that reads at gameplay distance.
9. Weight-transfer plan: hips, torso, limb, and what the effect shows of it.
10. VFX layers: core, accent, atmosphere, ground. Also smear, lingering arc, aura. One line each.
11. VFX peak frame: the frame of the brightest moment. Must be contact unless launch is the payoff.
12. Camera readability result: seen from the gameplay camera. Include target reaction and the measured neck check.
13. Remaining weaknesses: honest list.
14. Recommended next revision: the one change with the most gain.

## Gate 3 checklist
- [ ] All 14 points filled.
- [ ] Core mesh leads. Parts are accents only.
- [ ] Palette comes from the style tokens. Opacity rule holds (0-0.1 for elemental bodies).
- [ ] Every effect fades in 1-3 frames and out 4-12 frames.
- [ ] Trail length (lifetime x speed) <= 8 studs.
- [ ] Contact flash exactly at contact. Soft, not an opaque ball.
- [ ] Showcase tier only on heavy, finisher, super.
- [ ] One ring per cue.
- [ ] Every cue has a hard `lifetimeSec`.
- [ ] Peak parts, emitters, particles read from `StudioCritics.vfxBudget` and inside the mobile budget.
- [ ] Leftovers after 10 s: zero.
- [ ] Compared side by side with the best existing game FX.
- [ ] Owner approved. Set `gates.vfx`.

# critics

Numbers only; thresholds live in `thresholds.json` (mirrors `docs/ab/scoring-sheet.md`).

## Blender (`blender_critics.py`)
- Skill calls blender-mcp `execute_blender_code`: put `critics/` on `sys.path`, `import blender_critics as bc`.
- `bc.run_all(name, action, {"rig_type": "R15", "planted": [(f0, f1, "r")], "impact": 18})` (`anticipation` optional: auto-detects the last hand-placed rotation key)
- Returns `{critic: {value, threshold, pass}}` for foot_slide, ground_penetration, joint_violations (detail = list), max_jump_deg, impact_sharpness_frames (only if `impact` given).
- Single critics: `bc.foot_slide/ground_penetration/joint_limits/max_jump/impact_sharpness`.
- Optional `plant_residuals=[("right", 0.0004), ...]` in the spec (values returned by `ck_rig.plant`) adds `plant_residual`: R15 <= 0.001; R6 one foot <= 0.001, R6 two feet <= 0.005 (`bc.plant_limit`).
- Joint aliases and foot proxies match `ck_rig.build_rig`: proxies are bone-parented to the Motor6D whose Part1 they are (foot box on `RightAnkle`/`LeftAnkle` for R15, `Right Hip`/`Left Hip` for R6).
- Assumes 1 BU = 1 stud, floor z=0, proxy meshes parented to the armature `name`.

## Studio (`StudioCritics.luau`)
- Paste the module into a ModuleScript (or inline it), then Studio MCP `run_code` in Play mode.
- `C.configure{roots=..}`; `C.start()`; fire the cue; `C.vfxBudget(4)`; `C.leftovers(10)`; `C.report(thresholds, {cueTime=0, styleTokens={core={maxTransparency=0.1}}})`.
- `thresholds` = decoded `thresholds.json`. Report is a plain table (HttpService:JSONEncode safe).
- Parts mid-fade carry attribute `CKFading=true` (set by `Fx` while a Transparency tween runs); the opacity critic skips them, and skips fully invisible parts (Transparency >= 0.999).
- Effects = instances tagged `CKFx` or named `CK_*` (or under one). Parts carry attribute `CKStyle="core"|"edge"|"glow"` (set by `Fx`). Core transparency limit 0.1 (`core_max_transparency` in `thresholds.json`, also the default when no `styleTokens` are given).
- `C.damageLog()` hooks all Humanoids; entries `{t, target, amount, attacker, charge}`. `attacker`/`charge` are read from
  attributes on the victim Humanoid (fallback: its Model) at the moment health changes: `CKLastAttacker` (string name or
  number UserId; logged as a string) and `CKCharge` (number 0-1). Server move code must set both before applying damage
  (see `skills/combat-animation/references/runtime.md`); missing attributes log `nil`.

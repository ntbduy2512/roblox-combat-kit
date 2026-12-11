"""Worked example: pose the heavy punch on a rig built with ck_rig.build_rig.

Run through blender-mcp `execute_blender_code`. blender-mcp exec() has no __file__, so the skill sets
KIT_ROOT (absolute path to the plugin root) and RIG (armature name) before this code.
Spec: examples/heavy-punch/heavy_punch.spec.json (46 frames at 30 fps, impact f18, window f18-21).

Axis cheat sheet (ck_rig): rig faces -Y, +X is the character's left, +Z up.
Torso/waist/neck: +X lean forward, +Z turn left. Shoulder: -X swings forward/up.
Elbow: -X bends the forearm up. Hip: -X thigh forward. Knee: +X shin back.
"""
import sys

KIT_ROOT = globals().get("KIT_ROOT")  # set by the skill
RIG = globals().get("RIG", "Dummy")
if not KIT_ROOT:
    raise ValueError("Set KIT_ROOT to the plugin root before running this script.")
sys.path.insert(0, KIT_ROOT + "/lib/blender")
import ck_rig  # noqa: E402

LAST = 45  # keys 0..45 = 46 frames
IMPACT = 18

ck_rig.new_action(RIG, "heavy_punch", LAST, fps=30)

# Guard stance, left foot forward. Same pose at 0 and LAST so the clip blends back to idle.
GUARD = dict(
    root=(0, 0, 0), pos=(0, 0, -0.2),
    waist=(4, 0, 10), neck=(-2, 0, -8),
    rs=(-35, 0, 10), re=(-95, 0, 0), rw=(0, 0, 0),
    ls=(-55, 0, -10), le=(-85, 0, 0), lw=(0, 0, 0),
    rh=(12, 0, 8), rk=(15, 0, 0), ra=(-8, 0, 0),
    lh=(-22, 0, -5), lk=(18, 0, 0), la=(4, 0, 0),
)
ck_rig.key(RIG, 0, **GUARD)

# f12 windup peak (marker windup_peak): coil right, crouch, fist cocked back by the ear.
ck_rig.key(RIG, 12,
           root=(0, 0, -15), pos=(0, 0.15, -0.4),
           waist=(-4, 0, -17), neck=(-6, 0, 26),
           rs=(18, 0, 25), re=(-118, 0, 0), rw=(0, 0, 10),
           ls=(-70, 0, -20), le=(-70, 0, 0),
           rh=(4, 0, 10), rk=(28, 0, 0), ra=(-14, 0, 0),
           lh=(-30, 0, -5), lk=(30, 0, 0), la=(2, 0, 0))

# f15 drive: hips fire first, arm still behind (anticipation -> speed contrast).
ck_rig.key(RIG, 15,
           root=(0, 0, 5), pos=(0, -0.1, -0.34),
           waist=(6, 0, -1), neck=(-4, 0, 6),
           rs=(-45, 0, 15), re=(-75, 0, 0),
           ls=(-30, 0, -15), le=(-95, 0, 0),
           rh=(-6, 0, 6), rk=(22, 0, 0), ra=(4, 0, 0))

# f18 impact (marker impact): full extension, weight over the front foot, off hand chambered.
ck_rig.key(RIG, IMPACT,
           root=(0, 0, 25), pos=(0, -0.3, -0.3),
           waist=(15, 0, 15), neck=(-10, 0, -26),
           rs=(-92, 0, 4), re=(-4, 0, 0), rw=(0, 0, 0),
           ls=(14, 0, -25), le=(-112, 0, 0),
           rh=(10, 0, 4), rk=(10, 0, 0), ra=(10, 0, 0),
           lh=(-34, 0, -5), lk=(26, 0, 0), la=(8, 0, 0))

# f21 end of active: tiny overshoot so the impact frame reads as the peak, not a held pose.
ck_rig.key(RIG, 21,
           root=(0, 0, 27), pos=(0, -0.33, -0.31),
           waist=(18, 0, 17), neck=(-11, 0, -28),
           rs=(-94, 0, 2), re=(-2, 0, 0))

# f26 recoil (marker recover at 22 is between 21 and 26).
ck_rig.key(RIG, 26,
           root=(0, 0, 15), pos=(0, -0.2, -0.27),
           waist=(10, 0, 9), neck=(-6, 0, -16),
           rs=(-65, 0, 8), re=(-55, 0, 0),
           ls=(-25, 0, -15), le=(-95, 0, 0))

# f34 settle drift (cancel window opens here): near guard, slightly low.
ck_rig.key(RIG, 34,
           root=(0, 0, 5), pos=(0, -0.1, -0.24),
           waist=(6, 0, 9), neck=(-3, 0, -10),
           rs=(-40, 0, 10), re=(-90, 0, 0),
           ls=(-50, 0, -10), le=(-88, 0, 0))

ck_rig.key(RIG, LAST, **GUARD)

# Spec markers become timeline markers; ck_bake.bake copies them into the KeyframeSequence.
import bpy  # noqa: E402
_tm = bpy.context.scene.timeline_markers
for _name, _frame in (("windup_peak", 12), ("impact", IMPACT), ("recover", 22)):
    _old = _tm.get(_name)
    if _old is not None:
        _tm.remove(_old)
    _tm.new(_name, frame=_frame)

# Order matters: interp -> overlap -> head_follow -> plant (see ck_rig docstrings).
ck_rig.set_interp(RIG, "BEZIER", "AUTO")
moved = ck_rig.overlap(RIG, IMPACT, pre=2, post=4)
# Punching arm: linear 15 -> 18 so the fist arrives at full speed and the arc spreads evenly (max_jump critic).
ck_rig.snap_in(RIG, 15, ("rs", "re", "rw"))
head_dev = ck_rig.head_follow(RIG, IMPACT, lead=2)

# Both feet in ONE call (a second call that drops the root would push the first foot under the floor).
# The rear (right) foot lifts its heel and pivots on the toe while the hips drive, like a real cross.
res = {
    "both_0_45": ck_rig.plant(RIG, 0, LAST, "both", heel="right"),
}

# Gate 2: R15 <= 0.001 per range. On R6 the overlapping left+right ranges count as two-foot plants (<= 0.005).
print({"overlap_keys_moved": moved, "head_follow_peak_deg": round(head_dev, 2),
       "plant_residuals": {k: round(v, 6) for k, v in res.items()}})

ck_rig.contact_sheet(RIG, [0, 12, 15, 18, 21, 26, 34, LAST], KIT_ROOT + "/examples/heavy-punch/contact_sheet.png")

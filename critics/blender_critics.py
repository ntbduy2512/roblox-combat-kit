"""Blender critics for roblox-combat-kit. Run inside Blender (bpy), e.g. via blender-mcp.

Assumptions (see README): 1 Blender unit = 1 stud, Z up, floor z = 0; armature object is
named `name`; proxy boxes are mesh objects bone-parented to the armature (or children of it);
joint limits are in the same euler convention as ck_rig.key() values (matrix_basis, XYZ).
"""
import json
import math
import os

import bpy
from mathutils import Vector

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
THRESHOLDS_PATH = os.path.join(_HERE, "thresholds.json")

# alias -> candidate bone (Motor6D) names, first match wins
ALIAS_BONES = {
    "R15": {
        "root": ["RootJoint", "Root"], "waist": ["Waist"], "neck": ["Neck"],
        "rs": ["RightShoulder"], "ls": ["LeftShoulder"], "re": ["RightElbow"], "le": ["LeftElbow"],
        "rw": ["RightWrist"], "lw": ["LeftWrist"], "rh": ["RightHip"], "lh": ["LeftHip"],
        "rk": ["RightKnee"], "lk": ["LeftKnee"], "ra": ["RightAnkle"], "la": ["LeftAnkle"],
    },
    "R6": {
        "root": ["RootJoint", "Root"], "neck": ["Neck"],
        "rs": ["Right Shoulder", "RightShoulder"], "ls": ["Left Shoulder", "LeftShoulder"],
        "rh": ["Right Hip", "RightHip"], "lh": ["Left Hip", "LeftHip"],
    },
}

# per-joint (min, max) degrees per axis x, y, z
_L = lambda x, y, z: {"x": x, "y": y, "z": z}
JOINT_LIMITS = {
    "R15": {
        "root": _L((-60, 60), (-180, 180), (-60, 60)),
        "waist": _L((-45, 60), (-50, 50), (-35, 35)),
        "neck": _L((-50, 50), (-70, 70), (-35, 35)),
        "rs": _L((-180, 90), (-90, 90), (-180, 70)),
        "ls": _L((-180, 90), (-90, 90), (-70, 180)),
        "re": _L((-150, 5), (-20, 20), (-10, 10)),  # ck_rig: elbow -X bends the forearm up
        "le": _L((-150, 5), (-20, 20), (-10, 10)),
        "rw": _L((-70, 70), (-30, 30), (-80, 80)),
        "lw": _L((-70, 70), (-30, 30), (-80, 80)),
        "rh": _L((-120, 30), (-45, 45), (-50, 20)),
        "lh": _L((-120, 30), (-45, 45), (-20, 50)),
        "rk": _L((-5, 150), (-10, 10), (-10, 10)),
        "lk": _L((-5, 150), (-10, 10), (-10, 10)),
        "ra": _L((-45, 50), (-20, 20), (-25, 25)),
        "la": _L((-45, 50), (-20, 20), (-25, 25)),
    },
    "R6": {
        "root": _L((-60, 60), (-180, 180), (-60, 60)),
        "neck": _L((-50, 50), (-70, 70), (-35, 35)),
        "rs": _L((-180, 90), (-90, 90), (-180, 70)),
        "ls": _L((-180, 90), (-90, 90), (-70, 180)),
        "rh": _L((-120, 30), (-45, 45), (-50, 20)),
        "lh": _L((-120, 30), (-45, 45), (-20, 50)),
    },
}

# Foot proxy lookup. ck_rig.build_rig bone-parents each proxy box to the Motor6D bone whose Part1 it is, so
# the foot box hangs on the ankle bone (R15 RightFoot part) or the hip bone (R6 "Right Leg" part).
FOOT_BONES = {
    "R15": {"r": ["RightAnkle", "RightFoot"], "l": ["LeftAnkle", "LeftFoot"]},
    "R6": {"r": ["Right Hip", "RightHip", "Right Leg"], "l": ["Left Hip", "LeftHip", "Left Leg"]},
}


def load_thresholds():
    with open(THRESHOLDS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- helpers
def _arm(name):
    obj = bpy.data.objects.get(name)
    if obj is None or obj.type != "ARMATURE":
        raise ValueError("armature not found: %s" % name)
    return obj


def _set_action(arm, action):
    act = bpy.data.actions.get(action)
    if act is None:
        raise ValueError("action not found: %s" % action)
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    return act


def _fcurves(act):
    fcs = getattr(act, "fcurves", None)  # removed in Blender 5: layered actions only
    if fcs is not None:
        return list(fcs)
    return [fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]


def _frames(act):
    return range(int(round(act.frame_range[0])), int(round(act.frame_range[1])) + 1)


def _goto(frame):
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def _rig_type(spec, arm):
    rt = (spec or {}).get("rig_type") or arm.get("ck_type")
    if rt in ALIAS_BONES:
        return rt
    return "R15" if "RightKnee" in arm.pose.bones else "R6"


def _bone(arm, rig_type, alias):
    for n in ALIAS_BONES[rig_type].get(alias, []):
        if n in arm.pose.bones:
            return arm.pose.bones[n]
    return None


def _proxies(arm):
    """mesh objects attached to the armature -> {bone_name or obj.name: obj}"""
    out = {}
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        if o.parent is arm:
            out[o.parent_bone if o.parent_type == "BONE" and o.parent_bone else o.name] = o
    return out


def _find_proxy(proxies, candidates):
    for c in candidates:
        if c in proxies:
            return proxies[c]
    for k, o in proxies.items():  # loose match on bone or object name
        kk = k.replace(" ", "").lower()
        if any(kk.endswith(c.replace(" ", "").lower()) or c.replace(" ", "").lower() in kk for c in candidates):
            return o
    return None


def _corners(obj, dg):
    oe = obj.evaluated_get(dg)
    mw = oe.matrix_world
    return [mw @ Vector(c) for c in oe.bound_box]


def _foot_objs(arm, rig_type, proxies, which):
    sides = ["r", "l"] if which in (None, "both") else [which[0].lower()]
    res = {}
    for s in sides:
        o = _find_proxy(proxies, FOOT_BONES[rig_type][s])
        if o is not None:
            res[s] = o
    return res


def _bottom_center(corners):
    low = sorted(corners, key=lambda v: v.z)[:4]
    return Vector((sum(v.x for v in low) / 4, sum(v.y for v in low) / 4, sum(v.z for v in low) / 4))


def _local_euler_deg(pb):
    e = pb.matrix_basis.to_euler("XYZ")
    return (math.degrees(e.x), math.degrees(e.y), math.degrees(e.z))


# ---------------------------------------------------------------- critics
def foot_slide(name, action, planted, rig_type=None):
    """planted: list of (f0, f1) or (f0, f1, 'r'|'l'|'both'). Returns max studs of foot drift, world XY, over all
    planted ranges. Per frame a foot's drift is the smallest XY move (from f0) among its box corners that touch the
    floor (within 0.02 of its lowest corner), so a lifted heel pivoting on a still toe counts as planted."""
    arm = _arm(name)
    act = _set_action(arm, action)
    rt = rig_type or _rig_type(None, arm)
    proxies = _proxies(arm)
    worst = 0.0
    for rng in planted or []:
        f0, f1 = int(rng[0]), int(rng[1])
        foot = rng[2] if len(rng) > 2 else "both"
        feet = _foot_objs(arm, rt, proxies, foot)
        base = {}
        for f in range(f0, f1 + 1):
            _goto(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for s, o in feet.items():
                cs = _corners(o, dg)
                if s not in base:
                    base[s] = cs
                low = min(c.z for c in cs)
                d = min(math.hypot(c.x - b.x, c.y - b.y) for c, b in zip(cs, base[s]) if c.z <= low + 0.02)
                worst = max(worst, d)
    return worst


def ground_penetration(name, action, rig_type=None, split=False):
    """Max studs a proxy box dips below z=0. split=False: one number over all proxies.
    split=True: (feet, body) - foot proxies vs every other proxy. Body boxes are coarse (a lower-leg box corner
    pokes past the sole at a knee bend while the real mesh does not), so run_all gives them a looser limit."""
    arm = _arm(name)
    act = _set_action(arm, action)
    rt = rig_type or _rig_type(None, arm)
    proxies = _proxies(arm)
    feet = set(id(o) for o in _foot_objs(arm, rt, proxies, "both").values())
    wf = wb = 0.0
    for f in _frames(act):
        _goto(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for o in proxies.values():
            low = -min(c.z for c in _corners(o, dg))
            if id(o) in feet:
                wf = max(wf, low)
            else:
                wb = max(wb, low)
    wf, wb = max(0.0, wf), max(0.0, wb)
    return (wf, wb) if split else max(wf, wb)


def joint_limits(name, action, rig_type=None):
    """List of violations {frame, joint, axis, value, min, max} against JOINT_LIMITS."""
    arm = _arm(name)
    act = _set_action(arm, action)
    rt = rig_type or _rig_type(None, arm)
    table = JOINT_LIMITS[rt]
    viol = []
    for f in _frames(act):
        _goto(f)
        for alias, lim in table.items():
            pb = _bone(arm, rt, alias)
            if pb is None:
                continue
            vals = dict(zip("xyz", _local_euler_deg(pb)))
            for ax in "xyz":
                lo, hi = lim[ax]
                v = vals[ax]
                if v < lo - 1e-3 or v > hi + 1e-3:
                    viol.append({"frame": f, "joint": alias, "axis": ax,
                                 "value": round(v, 2), "min": lo, "max": hi})
    return viol


def max_jump(name, action, rig_type=None):
    """Largest frame-to-frame rotation change of any limit-table joint, degrees."""
    arm = _arm(name)
    act = _set_action(arm, action)
    rt = rig_type or _rig_type(None, arm)
    bones = [(a, _bone(arm, rt, a)) for a in JOINT_LIMITS[rt]]
    bones = [(a, b) for a, b in bones if b is not None]
    prev = {}
    worst = 0.0
    for f in _frames(act):
        _goto(f)
        for a, pb in bones:
            q = pb.matrix_basis.to_quaternion()
            if a in prev:
                d = abs(prev[a].dot(q))
                worst = max(worst, math.degrees(2 * math.acos(min(1.0, d))))
            prev[a] = q
    return worst


def impact_sharpness(name, action, impact, anticipation=None):
    """Frames from last anticipation key to impact. anticipation = frame given by the move spec;
    else the last hand-placed keyframe strictly before `impact`. Curves keyed on (nearly) every frame - written by
    plant() or head_follow() - are skipped, they are not anticipation keys."""
    arm = _arm(name)
    act = _set_action(arm, action)
    if anticipation is None:
        keys = set()
        span = max(1, len(_frames(act)))
        for fc in _fcurves(act):
            if len(fc.keyframe_points) > span * 0.5 or "rotation" not in fc.data_path:
                continue  # plant() also keys root location on the frames where a leg cannot reach
            for kp in fc.keyframe_points:
                f = int(round(kp.co[0]))
                if f < impact:
                    keys.add(f)
        if not keys:
            return float("inf")
        anticipation = max(keys)
    return impact - anticipation


def plant_limit(rig_type, foot="both"):
    """Allowed plant() residual, studs: R15 any foot 0.001; R6 one foot 0.001, R6 two feet 0.005."""
    pr = load_thresholds()["plant_residual"]
    if rig_type == "R6":
        return pr["R6_two_feet"] if foot in (None, "both") else pr["R6_one_foot"]
    return pr["R15"]


def run_all(name, action, spec_dict):
    """spec_dict: rig_type, planted, impact, anticipation, plant_residuals (all optional);
    plant_residuals = [(foot, residual)] as returned by ck_rig.plant(). Returns {critic: {value, threshold, pass}}."""
    th = load_thresholds()
    spec = spec_dict or {}
    arm = _arm(name)
    rt = _rig_type(spec, arm)
    out = {}

    def put(k, v, t, extra=None):
        out[k] = {"value": v, "threshold": t, "pass": bool(v <= t)}
        if extra is not None:
            out[k]["detail"] = extra

    put("foot_slide", foot_slide(name, action, spec.get("planted", []), rt), th["foot_slide"])
    gf, gb = ground_penetration(name, action, rt, split=True)
    put("ground_penetration", gf, th["ground_penetration"])
    put("ground_penetration_body", gb, th["ground_penetration_body"])
    v = joint_limits(name, action, rt)
    put("joint_violations", len(v), th["joint_violations"], v[:50])
    put("max_jump_deg", max_jump(name, action, rt), th["max_jump_deg"])
    pres = spec.get("plant_residuals")
    if pres:
        worst = max(pres, key=lambda r: r[1] / plant_limit(rt, r[0]))
        lim = plant_limit(rt, worst[0])
        put("plant_residual", worst[1], lim, [{"foot": f, "residual": r, "limit": plant_limit(rt, f)} for f, r in pres])
    if spec.get("impact") is not None:
        put("impact_sharpness_frames",
            impact_sharpness(name, action, spec["impact"], spec.get("anticipation")),
            th["impact_sharpness_frames"])
    return out

"""Rig-neutral Roblox Motor6D rig helpers for Blender 4.x (run through execute_blender_code).

Load with exec(open(path).read()) or import. API contract: docs/API.md section 1.

Conventions (Blender axes, 1 stud = 1 Blender unit, armature object at the origin, identity transform):
  rig faces -Y, +X is the character's left, +Z is up, feet rest on Z = 0.
  Joint values are (x, y, z) degrees, XYZ Euler about those rig axes, relative to the parent part.
  Torso/waist/neck: +X lean or nod forward, +Z turn left. Shoulder: -X swings forward/up.
  Elbow: -X bends the forearm up. Hip: -X thigh forward. Knee: +X shin back.
  root pos=(x, y, z): studs in the same rig axes, e.g. (0, 0, -0.3) crouches.
"""
import json
import math
import os
import shutil
import tempfile

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

M = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Roblox <-> Blender axes (own inverse)

ALIASES = ("root", "waist", "neck", "rs", "ls", "re", "le", "rh", "lh", "rk", "lk", "rw", "lw", "ra", "la")

# Standard Motor6D names per rig type: alias -> Motor6D.Name. R6 has no waist, elbows, knees, wrists, ankles.
JOINTS = {
    "R15": {
        "root": "Root", "waist": "Waist", "neck": "Neck",
        "rs": "RightShoulder", "ls": "LeftShoulder", "re": "RightElbow", "le": "LeftElbow",
        "rw": "RightWrist", "lw": "LeftWrist",
        "rh": "RightHip", "lh": "LeftHip", "rk": "RightKnee", "lk": "LeftKnee",
        "ra": "RightAnkle", "la": "LeftAnkle",
    },
    "R6": {
        "root": "RootJoint", "neck": "Neck",
        "rs": "Right Shoulder", "ls": "Left Shoulder", "rh": "Right Hip", "lh": "Left Hip",
    },
}

_DUMP_LUAU = """local HttpService = game:GetService("HttpService")
local model = game:GetService("Selection"):Get()[1]
if not (model and model:IsA("Model")) then
	for _, d in workspace:GetDescendants() do
		if d:IsA("Humanoid") and d.Parent and d.Parent:IsA("Model") then
			model = d.Parent
			break
		end
	end
end
assert(model and model:IsA("Model"), "select the rig Model first")
local parts, joints = {}, {}
local function addPart(p)
	if not parts[p.Name] then
		parts[p.Name] = {
			cf = { p.CFrame:GetComponents() },
			size = { p.Size.X, p.Size.Y, p.Size.Z },
			color = { p.Color.R, p.Color.G, p.Color.B },
			transp = p.Transparency,
		}
	end
end
-- Motor6D rigs, or AnimationConstraint rigs (Avatar Joint Upgrade): Attachment0/1 CFrames play C0/C1.
for _, m in model:GetDescendants() do
	local p0, p1, c0, c1
	if m:IsA("Motor6D") and m.Part0 and m.Part1 then
		p0, p1, c0, c1 = m.Part0, m.Part1, m.C0, m.C1
	elseif m:IsA("AnimationConstraint") and m.Attachment0 and m.Attachment1 then
		p0, p1 = m.Attachment0.Parent, m.Attachment1.Parent
		c0, c1 = m.Attachment0.CFrame, m.Attachment1.CFrame
	end
	if p0 and p1 and p0:IsA("BasePart") and p1:IsA("BasePart") then
		addPart(p0)
		addPart(p1)
		table.insert(joints, {
			name = m.Name, p0 = p0.Name, p1 = p1.Name,
			c0 = { c0:GetComponents() }, c1 = { c1:GetComponents() },
		})
	end
end
local isChild, root = {}, nil
for _, j in joints do isChild[j.p1] = true end
for _, j in joints do
	if not isChild[j.p0] then root = j.p0 break end
end
return HttpService:JSONEncode({ root = root, parts = parts, joints = joints })
"""


def dump_rig_luau():
    """Luau for Studio MCP run_code: JSON of every Motor6D (p0, p1, C0, C1) and part sizes of the selected rig."""
    return _DUMP_LUAU


# ---------------------------------------------------------------- internals

def _cf(c):
    x, y, z, r00, r01, r02, r10, r11, r12, r20, r21, r22 = c
    return Matrix(((r00, r01, r02, x), (r10, r11, r12, y), (r20, r21, r22, z), (0, 0, 0, 1)))


def _aff(height):
    return Matrix.Translation((0, 0, height)) @ M


def _arm(name):
    arm = bpy.data.objects[name]
    return arm, json.loads(arm["ck_map"])


def _bone(arm, amap, alias):
    return arm.pose.bones[amap[alias][0]]


def _object_mode():
    ob = bpy.context.object
    if ob is not None and ob.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def _fcurves(act):
    fcs = getattr(act, "fcurves", None)  # removed in Blender 5: layered actions only
    if fcs is not None:
        return list(fcs)
    return [fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]


def _range(act):
    if "ck_frames" in act:
        return 0, int(act["ck_frames"])
    return int(act.frame_range[0]), int(act.frame_range[1])


def _set_rest_rot(pb, q):
    """Set pose rotation from a rotation expressed about the rig axes at rest."""
    rest = pb.bone.matrix_local.to_3x3()
    pb.rotation_quaternion = (rest.inverted() @ q.to_matrix() @ rest).to_quaternion()


def _world(name, d):
    """Part world matrices in Roblox space at the current pose."""
    arm = bpy.data.objects[name]
    Ai = _aff(arm["ck_height"]).inverted()
    bpy.context.view_layer.update()
    return {n: Ai @ bpy.data.objects[f"{name}:{n}"].matrix_world @ M for n in d["parts"]}


def _mdiff(a, b):
    return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb))


def transforms(name):
    """Motor6D.Transform per joint name at the current frame: C0^-1 * Part0^-1 * Part1 * C1."""
    d = json.loads(bpy.data.objects[name]["ck_rig"])
    W = _world(name, d)
    return {j["name"]: _cf(j["c0"]).inverted() @ W[j["p0"]].inverted() @ W[j["p1"]] @ _cf(j["c1"]) for j in d["joints"]}


# ---------------------------------------------------------------- rig build

def build_rig(rig_json, name, rig_type="R15"):
    """Armature (one bone per Motor6D, named by Motor6D) plus a proxy box per part. Returns the armature."""
    if rig_type not in JOINTS:
        raise ValueError(f"rig_type must be R15 or R6, got {rig_type!r}")
    parts, joints, root = rig_json["parts"], rig_json["joints"], rig_json["root"]
    amap = {}
    for alias, jn in JOINTS[rig_type].items():
        j = next((j for j in joints if j["name"] == jn), None)
        if j is None:
            raise ValueError(f"{rig_type} rig has no Motor6D '{jn}' (alias {alias})")
        amap[alias] = [jn, j["p1"], j["p0"]]

    _object_mode()
    cube = bpy.data.objects.get("Cube")
    if cube is not None and cube.type == "MESH" and len(cube.data.vertices) == 8 and not cube.get("ck_rig_name"):
        bpy.data.objects.remove(cube, do_unlink=True)  # Blender's factory cube
    for o in list(bpy.data.objects):
        if o.get("ck_rig_name") == name:
            bpy.data.objects.remove(o, do_unlink=True)

    height = -min(p["cf"][1] - p["size"][1] / 2 for p in parts.values())
    A = _aff(height)
    Wr = {n: _cf(p["cf"]) for n, p in parts.items()}
    owner = {root: root}  # part -> name of the bone that carries it
    for j in joints:
        owner.setdefault(j["p1"], j["name"])

    arm = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    arm["ck_rig_name"], arm["ck_type"], arm["ck_height"] = name, rig_type, height
    arm["ck_rig"], arm["ck_map"] = json.dumps(rig_json), json.dumps(amap)
    arm.data.display_type = "STICK"
    arm.show_in_front = True
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.selected_objects:
        o.select_set(False)
    arm.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    rb = eb.new(root)
    rb.head = A @ Wr[root].translation
    rb.tail = rb.head + Vector((0, -0.6, 0))
    drives = {j["p0"] for j in joints}
    for j in joints:
        b = eb.new(j["name"])
        b.head = A @ (Wr[j["p0"]] @ _cf(j["c0"])).translation
        to = A @ Wr[j["p1"]].translation - b.head
        if j["p1"] not in drives and to.length > 0.05:
            to = to * 2  # leaf limb: tail at the far end (sole, fist)
        b.tail = b.head + (to.normalized() * max(0.5, to.length) if to.length > 0.05 else Vector((0, 0, 0.8)))
    for j in joints:
        eb[j["name"]].parent = eb[owner[j["p0"]]]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"

    for n, p in parts.items():
        sx, sy, sz = p["size"]
        hx, hy, hz = sx / 2, sz / 2, sy / 2  # Roblox (x, y, z) size -> Blender (x, z, y)
        me = bpy.data.meshes.new(f"{name}:{n}")
        me.from_pydata(
            [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], [],
            [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        ob = bpy.data.objects.new(f"{name}:{n}", me)
        ob["ck_rig_name"] = name
        bpy.context.scene.collection.objects.link(ob)
        mat = bpy.data.materials.get(f"{name}:{n}") or bpy.data.materials.new(f"{name}:{n}")
        mat.diffuse_color = (*p["color"], 1)
        ob.data.materials.append(mat)
        ob.color = (*p["color"], 1)
        if p["transp"] >= 0.99:
            ob.display_type, ob.hide_render = "WIRE", True
        ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", owner[n]
        bpy.context.view_layer.update()
        ob.matrix_world = A @ Wr[n] @ M
    return arm


def check_rest(name):
    """Largest rest-pose error vs the Studio dump (Motor6D transforms and part placement). Must be 0.0."""
    arm = bpy.data.objects[name]
    d = json.loads(arm["ck_rig"])
    saved = arm.animation_data.action if arm.animation_data else None
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion, pb.location = Quaternion(), Vector()
    W = _world(name, d)
    err = max(_mdiff(_cf(d["parts"][n]["cf"]), W[n]) for n in d["parts"])
    for j in d["joints"]:
        T = _cf(j["c0"]).inverted() @ W[j["p0"]].inverted() @ W[j["p1"]] @ _cf(j["c1"])
        err = max(err, _mdiff(T, Matrix.Identity(4)))
    if saved:
        arm.animation_data.action = saved
    return round(err, 5)


# ---------------------------------------------------------------- keying

def new_action(name, action, frames, fps=30):
    """Create and select an action; keys run over frames 0..frames, scene fps = fps."""
    arm = bpy.data.objects[name]
    arm.animation_data_create()
    old = bpy.data.actions.get(action)
    if old is not None:
        arm.animation_data.action = None
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(action)
    act.use_fake_user = True
    act["ck_frames"] = int(frames)
    arm.animation_data.action = act
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 0, int(frames)
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion, pb.location = Quaternion(), Vector()
    return act


def key(name, frame, **joints):
    """Key joints at `frame`. Aliases: root waist neck rs ls re le rh lh rk lk rw lw ra la, values (x, y, z) degrees.
    root also takes pos=(x, y, z) studs. Unmentioned joints are not keyed; aliases the rig lacks are ignored."""
    arm, amap = _arm(name)
    pos = joints.pop("pos", None)
    for alias, val in joints.items():
        if alias not in ALIASES:
            raise ValueError(f"unknown joint alias {alias!r}")
        if alias not in amap:
            continue
        pb = _bone(arm, amap, alias)
        _set_rest_rot(pb, Euler([math.radians(a) for a in val], "XYZ").to_quaternion())
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    if pos is not None:
        pb = _bone(arm, amap, "root")
        pb.location = pb.bone.matrix_local.to_3x3().inverted() @ Vector(pos)
        pb.keyframe_insert("location", frame=frame)


def set_interp(name, interp="BEZIER", easing=None):
    """Interpolation for every key of the active action. easing: AUTO, EASE_IN, EASE_OUT, EASE_IN_OUT or None."""
    act = bpy.data.objects[name].animation_data.action
    for fc in _fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == "BEZIER":
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
            if easing:
                kp.easing = easing
        fc.update()


def snap_in(name, frame, aliases=("rs", "re", "rw")):
    """Make the segment that starts at the key on `frame` LINEAR for `aliases` (rotation curves only), so the limb
    arrives at the next key (usually impact) at full speed instead of easing in. Spreads a big arc evenly over the
    segment, which also keeps the per-frame jump low. Run after set_interp and overlap. Returns keys changed."""
    arm, amap = _arm(name)
    act = arm.animation_data.action
    bones = {_bone(arm, amap, a).name for a in aliases if a in amap}
    n = 0
    for fc in _fcurves(act):
        if not fc.data_path.endswith("rotation_quaternion") or fc.data_path.split('"')[1] not in bones:
            continue
        for kp in fc.keyframe_points:
            if abs(kp.co.x - frame) < 0.5:
                kp.interpolation = "LINEAR"
                n += 1
        fc.update()
    return n


_LAG = {"rs": 0.25, "ls": 0.25, "re": 0.5, "le": 0.5, "rw": 0.75, "lw": 0.75, "neck": 0.5}  # fraction of `post`


def overlap(name, impact, pre=2, post=4):
    """Follow-through. Keys after `impact` shift later: shoulders post*.25, elbows post*.5, wrists post*.75, neck
    post*.5 frames. Keys before it: root and waist lead by pre*.5 frames, neck trails by pre*.5. First, last and impact
    keys never move. Run after set_interp, before head_follow and plant. Returns number of keys moved."""
    arm, amap = _arm(name)
    act = arm.animation_data.action
    by_bone = {v[0]: a for a, v in amap.items()}
    half = int(pre * 0.5 + 0.5)
    moved = 0
    for fc in _fcurves(act):
        if not fc.data_path.endswith("rotation_quaternion") or '"' not in fc.data_path:
            continue
        alias = by_bone.get(fc.data_path.split('"')[1])
        kps = sorted(fc.keyframe_points, key=lambda k: k.co.x)
        if alias is None or len(kps) < 3:
            continue
        f0, f1 = kps[0].co.x, kps[-1].co.x
        want = []
        for kp in kps:
            f = kp.co.x
            if f in (f0, f1, impact):
                off = 0
            elif f < impact:
                off = -half if alias in ("root", "waist") else (half if alias == "neck" else 0)
            else:
                off = int(post * _LAG.get(alias, 0) + 0.5)
            want.append(f + off)
        for i in range(1, len(want) - 1):
            want[i] = max(want[i], want[i - 1] + 1)
        for i in range(len(want) - 2, 0, -1):
            want[i] = min(want[i], want[i + 1] - 1)
        for kp, w in zip(kps, want):
            dx = w - kp.co.x
            if dx:
                kp.co.x += dx
                kp.handle_left.x += dx
                kp.handle_right.x += dx
                moved += 1
        fc.update()
    return moved


def head_follow(name, impact, lead=2, omega=18.0, zeta=0.55, settle=4):
    """Damped-spring head lag. Head aims `lead` frames ahead until `impact`, then lags and overshoots (underdamped
    spring, omega rad/s, zeta) in rig space; rewrites the neck keys on every frame, blending back over the last
    `settle` frames. Returns max deviation from the original head rotation, degrees."""
    arm, amap = _arm(name)
    sc = bpy.context.scene
    act = arm.animation_data.action
    f0, f1 = _range(act)
    pb = _bone(arm, amap, "neck")
    Q, T = [], []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        Q.append(pb.matrix.to_quaternion())
        T.append(pb.matrix.translation.copy())
    n = len(Q)
    imp = min(max(impact - f0, 0), n)
    tgt = [Q[min(i + lead, imp, n - 1)] if i < imp else Q[i] for i in range(n)]
    cur, w, sub, dt = Q[0].copy(), Vector((0, 0, 0)), 8, 1.0 / sc.render.fps
    out = [cur.copy()]
    for i in range(1, n):
        for _ in range(sub):
            err = tgt[i] @ cur.inverted()
            if err.w < 0:
                err.negate()
            ax, ang = err.to_axis_angle()
            w += (ax * ang * omega * omega - w * 2 * zeta * omega) * (dt / sub)
            step = w * (dt / sub)
            if step.length > 1e-9:
                cur = Quaternion(step.normalized(), step.length) @ cur
        k = max(0.0, (i - (n - 1 - settle)) / settle) if settle else 0.0
        out.append(cur.slerp(Q[i], k * k) if k > 0 else cur.copy())
    for fc in _fcurves(act):
        if fc.data_path == f'pose.bones["{pb.name}"].rotation_quaternion':
            fc.keyframe_points.clear()
    peak = 0.0
    for i, f in enumerate(range(f0, f1 + 1)):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        pb.matrix = Matrix.Translation(T[i]) @ out[i].to_matrix().to_4x4()
        bpy.context.view_layer.update()
        pb.keyframe_insert("rotation_quaternion", frame=f)
        peak = max(peak, math.degrees(Q[i].rotation_difference(out[i]).angle))
    sc.frame_set(f0)
    return peak


# ---------------------------------------------------------------- foot plant

_LEGS = {"left": ("lh", "lk", "la"), "right": ("rh", "rk", "ra")}


def _rot_delta(pb):
    """Posed rotation of a bone relative to its rest, in rig axes."""
    return (pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted()).to_quaternion()


def _aim_leg(thigh, shin, foot, target, fwd):
    """Pose the leg so the contact point lands on `target` (rig space). R15: thigh + knee hinge (rig X axis) and the
    foot keeps its captured rotation. R6 (shin None): rigid leg aimed so its tail lands on target. `fwd` = forward
    direction the knee / leg should face."""
    parent = thigh.parent
    Rt = _rot_delta(parent)
    _set_rest_rot(thigh, Quaternion())
    if shin is not None:
        _set_rest_rot(shin, Quaternion())
    bpy.context.view_layer.update()
    D = Vector(target) - thigh.head
    th = None
    if shin is None:
        s = thigh.bone.tail_local - thigh.bone.head_local
    else:
        a = shin.bone.head_local - thigh.bone.head_local
        b = foot.bone.head_local - shin.bone.head_local

        def S(t):
            return a + Quaternion((1, 0, 0), t) @ b

        lo, hi = 0.0, 2.6  # |S| shrinks as the knee bends
        if S(lo).length <= D.length:
            th = 0.0
        else:
            for _ in range(40):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if S(mid).length > D.length else (lo, mid)
            th = (lo + hi) / 2
        s = S(th)
    R0 = s.normalized().rotation_difference(D.normalized())
    axis = D.normalized()
    f, fd = R0 @ Vector((0, -1, 0)), Vector(fwd)
    f -= axis * f.dot(axis)
    fd -= axis * fd.dot(axis)
    tw = f.angle(fd) if f.length > 1e-4 and fd.length > 1e-4 else 0.0
    if f.cross(fd).dot(axis) < 0:
        tw = -tw
    R = Quaternion(axis, tw) @ R0
    _set_rest_rot(thigh, Rt.inverted() @ R)
    if shin is not None:
        _set_rest_rot(shin, Quaternion((1, 0, 0), th))
    bpy.context.view_layer.update()


def _yaw_only(q):
    """Twist part of q about rig Z (drops pitch/roll so a planted foot stays flat)."""
    t = Quaternion((q.w, 0.0, 0.0, q.z))
    return t.normalized() if t.magnitude > 1e-8 else Quaternion()


def _toe_rest(arm, ft):
    """Ankle -> toe contact (front-bottom centre of the foot proxy box) in the foot's rest orientation, rig axes.
    Corners are picked in the rest frame, so a foot that is tilted at the current frame still gives the sole's toe."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    obs = [o for o in arm.children if o.type == "MESH" and o.parent_type == "BONE" and o.parent_bone == ft.name]
    if not obs:
        raise ValueError(f"heel lift needs a foot proxy box parented to bone {ft.name!r}")
    oe = obs[0].evaluated_get(dg)
    inv = _rot_delta(ft).inverted()
    cs = [inv @ (oe.matrix_world @ Vector(c) - ft.head) for c in oe.bound_box]
    low = sorted(cs, key=lambda v: v.z)[:4]  # sole (rest: Z up)
    front = sorted(low, key=lambda v: v.y)[:2]  # toe (rest: rig faces -Y)
    return (front[0] + front[1]) / 2


def plant(name, f0, f1, foot="both", ground=True, heel=None, heel_ankle=-40.0, heel_hip=27.0, heel_max=50.0):
    """Lock the foot's world position (and, on R15, rotation) over frames f0..f1 as posed at f0.
    ground=True (default): the lock point is snapped onto the floor (rest contact height, sole on z=0) and the foot
    keeps only its yaw, so a crouched pose cannot leave the foot under the floor. ground=False locks it as posed.
    foot: "left", "right" or "both". Solves hip/knee (R15) or the rigid leg (R6) every frame and keys them; where
    a leg cannot reach, the root drops (R6: always, to fit the rigid leg). Run after all body keys, set_interp and
    overlap. Returns the largest remaining distance from the locked point, studs.
    Plant every foot that shares frames in ONE call: a later call that drops the root pushes an earlier planted
    foot under the floor.
    heel (R15 only): "left", "right" or "both" - those feet may lift the heel and pivot on the toe (rear foot of a
    punch or lunge). Per frame the foot pitches the least (steps of 2 deg, up to heel_max) that keeps the ankle
    x >= heel_ankle, the hip x <= heel_hip (thigh extension) and the leg in reach; the toe point stays locked.
    Target: R15 <= 0.001 (both feet fine). R6 both feet in one call can leave more; plant one foot per frame range
    (plant(n, 0, 8, "right"); plant(n, 9, 16, "left")) for <= 0.001, or accept <= 0.005 for an R6 two-foot plant."""
    arm, amap = _arm(name)
    sc = bpy.context.scene
    jointed = "rk" in amap
    sides = ("left", "right") if foot == "both" else (foot,)
    heels = set() if not (heel and jointed) else ({"left", "right"} if heel == "both" else {heel})
    root = _bone(arm, amap, "root")
    rest_t = root.bone.matrix_local.to_3x3()
    legs = []
    sc.frame_set(f0)
    bpy.context.view_layer.update()
    for s in sides:
        h, k, a = _LEGS[s]
        thigh = _bone(arm, amap, h)
        shin, ft = (_bone(arm, amap, k), _bone(arm, amap, a)) if jointed else (None, None)
        if jointed:
            tgt, cap = ft.head.copy(), _rot_delta(ft)
            reach = (shin.bone.head_local - thigh.bone.head_local).length + (ft.bone.head_local - shin.bone.head_local).length
        else:
            tgt, cap = thigh.tail.copy(), _rot_delta(thigh)
            reach = (thigh.bone.tail_local - thigh.bone.head_local).length
        toe = None
        if s in heels:
            toe = _toe_rest(arm, ft)  # ankle -> toe in rest orientation
        if ground:
            tgt.z = (ft.bone.head_local if jointed else thigh.bone.tail_local).z
            cap = _yaw_only(cap)
        if toe is not None:
            toe = (tgt + cap @ toe, toe)  # (locked toe point, ankle -> toe at rest)
        legs.append((thigh, shin, ft, tgt, cap, reach, toe))
    orig = {}
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        orig[f] = rest_t @ root.location

    def pitched(cap, toe, deg):
        q = Quaternion(cap @ Vector((1, 0, 0)), math.radians(deg)) @ cap  # +deg about the foot's X lifts the heel
        return q, toe[0] - q @ toe[1]

    worst = 0.0
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        root.location = rest_t.inverted() @ orig[f]
        bpy.context.view_layer.update()
        dz = None
        for thigh, shin, ft, tgt, cap, reach, toe in legs:
            t = pitched(cap, toe, heel_max)[1] if toe else tgt
            piv = thigh.head
            hz = (t.xy - piv.xy).length
            need = (piv.z - t.z) - math.sqrt(max((reach * (0.999 if jointed else 1.0)) ** 2 - hz * hz, 0.0))
            if jointed:
                need = max(need, 0.0)
            dz = need if dz is None else max(dz, need)
        if dz:
            tw = orig[f].copy()
            tw.z -= dz
            root.location = rest_t.inverted() @ tw
            bpy.context.view_layer.update()
        # Key the root on every frame: a key only where it drops would reshape the curve on frames already solved.
        root.keyframe_insert("location", frame=f)
        for thigh, shin, ft, tgt, cap, reach, toe in legs:
            knee_fwd = cap @ Vector((0, -1, 0))
            if toe is None:
                _aim_leg(thigh, shin, ft, tgt, knee_fwd)
                if jointed:
                    _set_rest_rot(ft, _rot_delta(shin).inverted() @ cap)
                    bpy.context.view_layer.update()
                end, goal = (ft.head if jointed else thigh.tail), tgt
            else:
                deg = 0.0
                while True:
                    q, a_tgt = pitched(cap, toe, deg)
                    if (a_tgt - thigh.head).length <= reach * 0.999 or deg >= heel_max:
                        _aim_leg(thigh, shin, ft, a_tgt, knee_fwd)
                        _set_rest_rot(ft, _rot_delta(shin).inverted() @ q)
                        bpy.context.view_layer.update()
                        ok_a = math.degrees(ft.matrix_basis.to_euler("XYZ").x) >= heel_ankle
                        ok_h = math.degrees(thigh.matrix_basis.to_euler("XYZ").x) <= heel_hip
                        if (ok_a and ok_h) or deg >= heel_max:
                            break
                    deg = min(heel_max, deg + 2.0)
                end, goal = ft.head + q @ toe[1], toe[0]
            for pb in (thigh, shin, ft):
                if pb is not None:
                    pb.keyframe_insert("rotation_quaternion", frame=f)
            worst = max(worst, (end - goal).length)
    return round(worst, 5)


# ---------------------------------------------------------------- contact sheet

def contact_sheet(name, frames, out_png, size=256):
    """Ortho front (top row, camera at -Y looking +Y at the face) and side (bottom row, camera at +X) renders of
    `frames`, Standard view transform, stitched into one PNG. Returns out_png.
    Near-black parts (stock dummies) render grey for the sheet only: Left* parts cool blue-grey, Right* parts warm,
    the rest neutral, so the striking side reads at a glance. Object colours are restored afterwards."""
    import numpy as np

    sc = bpy.context.scene
    arm = bpy.data.objects[name]
    meshes = [o for o in arm.children_recursive if o.type == "MESH"] or [arm]
    r, shading = sc.render, sc.display.shading
    saved = (sc.camera, sc.frame_current, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage,
             r.filepath, sc.view_settings.view_transform, shading.color_type)
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.view_settings.view_transform = "Standard"
    shading.color_type = "OBJECT"
    r.resolution_x = r.resolution_y = size
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    old_cols = {o.name: tuple(o.color) for o in meshes}
    for o in meshes:
        c = o.color
        if 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] < 0.15:
            n = o.name.split(":")[-1].replace(" ", "").lower()
            o.color = ((0.55, 0.62, 0.78, 1) if n.startswith("left") else
                       (0.80, 0.60, 0.48, 1) if n.startswith("right") else (0.66, 0.66, 0.66, 1))

    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        for o in meshes:
            for c in o.bound_box:
                p = o.matrix_world @ Vector(c)
                lo = Vector(map(min, lo, p))
                hi = Vector(map(max, hi, p))
    centre = (lo + hi) / 2
    ortho = max(hi.z - lo.z, hi.x - lo.x, hi.y - lo.y) * 1.6
    dist = ortho * 4
    cams = []
    for cname, loc, rot in (("CK_CS_Front", (0, -dist, 0), (math.pi / 2, 0, 0)),
                            ("CK_CS_Side", (dist, 0, 0), (math.pi / 2, 0, math.pi / 2))):
        cam = bpy.data.objects.new(cname, bpy.data.cameras.new(cname))
        sc.collection.objects.link(cam)
        cam.data.type, cam.data.ortho_scale = "ORTHO", ortho
        cam.location, cam.rotation_euler = centre + Vector(loc), rot
        cams.append(cam)

    tmp = tempfile.mkdtemp()
    sheet = np.zeros((size * len(cams), size * len(frames), 4), dtype=np.float32)
    try:
        for row, cam in enumerate(cams):
            sc.camera = cam
            for col, f in enumerate(frames):
                sc.frame_set(f)
                path = os.path.join(tmp, f"{row}_{col}.png")
                r.filepath = path
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(path)
                img.colorspace_settings.name = "Non-Color"  # raw round trip
                px = np.empty(size * size * 4, dtype=np.float32)
                img.pixels.foreach_get(px)
                bpy.data.images.remove(img)
                y = (len(cams) - 1 - row) * size  # image rows start at the bottom
                sheet[y:y + size, col * size:(col + 1) * size] = px.reshape(size, size, 4)
        out = bpy.data.images.new("CK_Sheet", sheet.shape[1], sheet.shape[0], alpha=True)
        out.colorspace_settings.name = "Non-Color"
        out.pixels.foreach_set(sheet.ravel())
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        out.filepath_raw, out.file_format = out_png, "PNG"
        out.save()
        bpy.data.images.remove(out)
    finally:
        for cam in cams:
            data = cam.data
            bpy.data.objects.remove(cam, do_unlink=True)
            bpy.data.cameras.remove(data)
        shutil.rmtree(tmp, ignore_errors=True)
        for o in meshes:
            o.color = old_cols[o.name]
        (sc.camera, frame, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage,
         r.filepath, sc.view_settings.view_transform, shading.color_type) = saved
        sc.frame_set(frame)
    return out_png

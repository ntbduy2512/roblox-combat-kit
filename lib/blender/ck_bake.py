"""Bake a ck_rig action to Roblox-space pose data and emit Luau chunks for Studio MCP run_code.

Self-contained (reads everything from the armature built by ck_rig.build_rig). API contract: docs/API.md section 2.
Roblox space: Y up, studs, Motor6D.Transform per joint. Apply with lib/luau/BakeWriter.luau.
"""
import json
import os
import re
from typing import TypedDict

import bpy
from mathutils import Matrix

M = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Roblox <-> Blender axes (own inverse)


class BakeData(TypedDict):
    rig: str  # "R15" | "R6"
    fps: int
    frames: list  # sampled frame numbers, ascending; time = frame / fps
    markers: list  # [{"name", "frame"}]
    tracks: dict  # alias -> [[qx, qy, qz, qw]] per sampled frame (Motor6D.Transform rotation)
    root_pos: list  # [[x, y, z]] per sampled frame (root Transform translation, studs)
    joints: list  # [{"alias", "part", "parent"}], parents first; the root alias is first
    rootPart: str  # Part0 of the root joint, e.g. HumanoidRootPart


def _cf(c):
    x, y, z, r00, r01, r02, r10, r11, r12, r20, r21, r22 = c
    return Matrix(((r00, r01, r02, x), (r10, r11, r12, y), (r20, r21, r22, z), (0, 0, 0, 1)))


def bake(name, action, step=1):
    """Sample `action` on armature `name` every `step` frames (last frame always included) into BakeData."""
    arm = bpy.data.objects[name]
    act = bpy.data.actions[action]
    arm.animation_data_create()
    arm.animation_data.action = act
    sc = bpy.context.scene
    first, last = (0, int(act["ck_frames"])) if "ck_frames" in act else (int(act.frame_range[0]), int(act.frame_range[1]))
    frames = list(range(first, last + 1, max(1, step)))
    if frames[-1] != last:
        frames.append(last)

    rig, amap = json.loads(arm["ck_rig"]), json.loads(arm["ck_map"])
    jd = {j["name"]: j for j in rig["joints"]}
    Ai = (Matrix.Translation((0, 0, arm["ck_height"])) @ M).inverted()
    objs = {n: bpy.data.objects[f"{name}:{n}"] for n in rig["parts"]}

    placed, joints, todo = {rig["root"]}, [], dict(amap)
    while todo:  # parents first
        ready = [a for a, v in todo.items() if v[2] in placed]
        if not ready:
            raise ValueError("joint hierarchy does not reach the root part")
        for a in ready:
            joints.append({"alias": a, "part": todo[a][1], "parent": todo[a][2]})
            placed.add(todo[a][1])
            del todo[a]
    root_alias = next(j["alias"] for j in joints if j["parent"] == rig["root"])
    joints.sort(key=lambda j: j["alias"] != root_alias)  # stable: root first, rest keep parents-first order

    tracks, root_pos, prev = {j["alias"]: [] for j in joints}, [], {}
    saved = sc.frame_current
    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        W = {n: Ai @ o.matrix_world @ M for n, o in objs.items()}
        for j in joints:
            a = j["alias"]
            jj = jd[amap[a][0]]
            T = _cf(jj["c0"]).inverted() @ W[jj["p0"]].inverted() @ W[jj["p1"]] @ _cf(jj["c1"])
            q = T.to_quaternion()
            q.normalize()
            if a in prev and prev[a].dot(q) < 0:
                q.negate()  # same hemisphere as the previous frame
            prev[a] = q
            tracks[a].append([round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)])
            if a == root_alias:
                t = T.translation
                root_pos.append([round(t.x, 5), round(t.y, 5), round(t.z, 5)])
    sc.frame_set(saved)

    seen, markers = set(), []
    for mk in list(sc.timeline_markers) + list(getattr(act, "pose_markers", [])):
        if first <= mk.frame <= last and (mk.name, mk.frame) not in seen:
            seen.add((mk.name, mk.frame))
            markers.append({"name": mk.name, "frame": int(mk.frame)})
    markers.sort(key=lambda m: m["frame"])
    return {"rig": arm["ck_type"], "fps": int(sc.render.fps), "frames": frames, "markers": markers,
            "tracks": tracks, "root_pos": root_pos, "joints": joints, "rootPart": rig["root"]}


# ---------------------------------------------------------------- Luau emit

def _n(v):
    s = f"{v:.5f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return _n(v)
    if isinstance(v, str):
        return _str(v)
    if isinstance(v, dict):
        return "{" + ",".join(f"{k}={_lua(x)}" for k, x in v.items()) + "}"
    return "{" + ",".join(_lua(x) for x in v) + "}"


def _writer_source(writer_path):
    cands = [writer_path] if writer_path else []
    here = globals().get("__file__")  # absent under exec(); then pass writer_path
    if here:
        cands.append(os.path.join(os.path.dirname(os.path.abspath(here)), "..", "luau", "BakeWriter.luau"))
    for p in cands:
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            src = "\n".join(l for l in lines if l.strip() and (not l.lstrip().startswith("--") or l.startswith("--!")))
            if "]==]" in src:
                raise ValueError("BakeWriter.luau contains ]==]")
            return src
    raise FileNotFoundError("BakeWriter.luau not found: pass writer_path= or inline_writer=False")


def emit_chunks(bake, move_id, anim_id, max_chars=45000, loop=False, priority="Action",
                target="ReplicatedStorage.CombatKitAnimations", inline_writer=True, writer_path=None):
    """Luau source strings, each <= max_chars, to run in order via Studio MCP run_code (Edit mode).
    Chunk 1 installs ServerStorage.BakeWriter if missing (inline_writer) and starts the staged KeyframeSequence;
    the last chunk commits it into `target` (dotted path, created if missing) and returns
    {keyframes, markers, durationSec, path}. Under exec() (blender-mcp) pass writer_path=: there is no __file__."""
    for s in (move_id, anim_id):
        if not re.fullmatch(r"[A-Za-z0-9_]+", s):
            raise ValueError(f"bad id {s!r}")
    if inline_writer and not writer_path and not globals().get("__file__"):
        # blender-mcp runs code via exec(): no __file__, so the writer cannot be located on its own
        raise ValueError("emit_chunks: __file__ is undefined (exec); pass writer_path= (absolute path to "
                         "lib/luau/BakeWriter.luau) or inline_writer=False")
    fps, frames, joints = bake["fps"], bake["frames"], bake["joints"]
    path = f"{move_id}_{anim_id}"
    meta = {"rig": bake["rig"], "fps": fps, "rootPart": bake["rootPart"], "loop": bool(loop), "priority": priority,
            "joints": [[j["part"], j["parent"]] for j in joints],
            "markers": [{"name": m["name"], "time": round(m["frame"] / fps, 5)} for m in bake["markers"]]}
    kfs = []
    for i, f in enumerate(frames):
        q = ",".join(_n(v) for j in joints for v in bake["tracks"][j["alias"]][i])
        p = ",".join(_n(v) for v in bake["root_pos"][i])
        kfs.append(f"{{t={_n(round(f / fps, 5))},p={{{p}}},q={{{q}}}}}")

    use = 'local BakeWriter = require(game:GetService("ServerStorage"):WaitForChild("BakeWriter"))\n'
    if inline_writer:
        use = ('local ServerStorage = game:GetService("ServerStorage")\n'
               'local mod = ServerStorage:FindFirstChild("BakeWriter")\n'
               'if not mod then\n\tmod = Instance.new("ModuleScript")\n\tmod.Name = "BakeWriter"\n'
               f'\tmod.Source = [==[\n{_writer_source(writer_path)}\n]==]\n\tmod.Parent = ServerStorage\nend\n'
               'local BakeWriter = require(mod)\n')
    first_head = f'{use}BakeWriter.begin({_str(move_id)}, {_str(anim_id)}, {_lua(meta)})\nlocal P = {_str(path)}\n'
    head = f'local BakeWriter = require(game:GetService("ServerStorage"):WaitForChild("BakeWriter"))\nlocal P = {_str(path)}\n'
    tail = f'return BakeWriter.commit(P, {_str(target)})\n'

    chunks, i, is_first = [], 0, True
    while True:
        pre = first_head if is_first else head
        room = max_chars - len(pre) - len(tail) - 64
        take = []
        while i + len(take) < len(kfs) and sum(len(k) + 2 for k in take) + len(kfs[i + len(take)]) <= room:
            take.append(kfs[i + len(take)])
        if not take and i < len(kfs) and not is_first:
            raise ValueError("max_chars too small for one keyframe")
        i += len(take)
        rows = ",\n".join(take)
        call = "BakeWriter.append(P, {\n" + rows + "\n})\n" if take else ""
        if i >= len(kfs):
            chunks.append(pre + call + tail)
            break
        chunks.append(pre + ("return " + call if take else "return P\n"))
        is_first = False
    assert all(len(c) <= max_chars for c in chunks)
    return chunks

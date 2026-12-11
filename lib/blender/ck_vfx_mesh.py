"""ck_vfx_mesh: stylised VFX meshes for Roblox. Uses bpy + bmesh (and mathutils, shipped with Blender).

make(shape, name, **params) builds two objects sharing the origin (0, 0, 0):
    <name>        core mesh
    <name>_Edge   separate rim / ridge geometry (tubes, beads) - never a scaled copy of the core
export_fbx(objects, out_path) exports with Roblox axes (forward -Z, up Y), 1 Blender unit = 1 stud.

Modelling convention: Blender Z-up. Tall shapes point along +Z, the ring lies in the XY plane.
After export the FBX axis conversion makes them Y-up in Studio.
"""

import math

import bmesh
import bpy
from mathutils import Vector

SHAPES = ("shard", "crystal", "spike", "ring", "column", "orb", "crescent")


# --------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------

def _loft(bm, rings, cap_first=False, cap_last=False):
    """Connect consecutive vertex rings (each a list of Vectors, closed loops, CCW seen from +Z).
    A ring of length 1 is a tip (triangle fan)."""
    vert_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    for a, b in zip(vert_rings[:-1], vert_rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for i in range(len(b)):
                bm.faces.new((a[0], b[(i + 1) % len(b)], b[i]))
            continue
        if len(b) == 1:
            for i in range(len(a)):
                bm.faces.new((a[i], a[(i + 1) % len(a)], b[0]))
            continue
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_first and len(vert_rings[0]) > 2:
        bm.faces.new(list(reversed(vert_rings[0])))
    if cap_last and len(vert_rings[-1]) > 2:
        bm.faces.new(vert_rings[-1])
    return vert_rings


def _circle(radius, z, sides, phase=0.0):
    return [
        Vector((radius * math.cos(phase + 2 * math.pi * i / sides),
                radius * math.sin(phase + 2 * math.pi * i / sides), z))
        for i in range(sides)
    ]


def _tube(bm, p, q, r, sides=4):
    """Thin prism along p->q. Rim / ridge geometry for the edge object."""
    d = Vector(q) - Vector(p)
    if d.length < 1e-6:
        return
    d.normalize()
    helper = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(helper).normalized()
    v = d.cross(u).normalized()
    ring_a, ring_b = [], []
    for i in range(sides):
        ang = 2 * math.pi * i / sides + math.pi / sides
        off = (u * math.cos(ang) + v * math.sin(ang)) * r
        ring_a.append(Vector(p) + off)
        ring_b.append(Vector(q) + off)
    _loft(bm, [ring_a, ring_b], cap_first=True, cap_last=True)


def _torus(bm, big_r, small_r, z, seg=32, minor=6):
    """Bead running around a circle of radius big_r at height z."""
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c = Vector((math.cos(a), math.sin(a), 0))
        ring = []
        for k in range(minor):
            b = 2 * math.pi * k / minor
            pos = c * (big_r + small_r * math.cos(b)) + Vector((0, 0, z + small_r * math.sin(b)))
            ring.append(pos)
        rings.append(ring)
    verts = [[bm.verts.new(p) for p in ring] for ring in rings]
    for i in range(seg):
        a, b = verts[i], verts[(i + 1) % seg]
        for k in range(minor):
            k2 = (k + 1) % minor
            bm.faces.new((a[k], b[k], b[k2], a[k2]))


def _finish(bm, name):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (0.0, 0.0, 0.0)
    coll = bpy.context.collection or bpy.context.scene.collection
    coll.objects.link(obj)
    return obj


def _remove_existing(name):
    old = bpy.data.objects.get(name)
    if old:
        mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if mesh and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def _delete_factory_cube():
    cube = bpy.data.objects.get("Cube")
    if cube and cube.type == "MESH":
        mesh = cube.data
        bpy.data.objects.remove(cube, do_unlink=True)
        if mesh and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


# --------------------------------------------------------------------------
# shape builders: each returns (core_bmesh, edge_bmesh)
# --------------------------------------------------------------------------

def _shard(length=3.0, width=0.6, thick=0.2, edge=0.05):
    core, rim = bmesh.new(), bmesh.new()
    mid = length * 0.3
    ring_mid = [Vector((width, 0, mid)), Vector((0, thick, mid)),
                Vector((-width, 0, mid)), Vector((0, -thick, mid))]
    ring_base = [Vector((width * 0.4, 0, 0)), Vector((0, thick * 0.5, 0)),
                 Vector((-width * 0.4, 0, 0)), Vector((0, -thick * 0.5, 0))]
    tip = Vector((0, 0, length))
    _loft(core, [ring_base, ring_mid, [tip]], cap_first=True)
    # ridge lines along the two sharp silhouette edges
    for s in (0, 2):
        _tube(rim, ring_base[s], ring_mid[s], edge)
        _tube(rim, ring_mid[s], tip, edge)
    return core, rim


def _crystal(radius=0.6, height=3.0, sides=6, edge=0.04):
    core, rim = bmesh.new(), bmesh.new()
    z1, z2 = height * 0.2, height * 0.7
    r_low = _circle(radius, z1, sides)
    r_high = _circle(radius, z2, sides)
    bottom, top = Vector((0, 0, 0)), Vector((0, 0, height))
    _loft(core, [[bottom], r_low, r_high, [top]])
    for i in range(sides):
        _tube(rim, r_low[i], r_high[i], edge)
        _tube(rim, bottom, r_low[i], edge * 0.8)
        _tube(rim, r_high[i], top, edge * 0.8)
    return core, rim


def _spike(radius=0.4, height=3.0, sides=5, edge=0.04):
    core, rim = bmesh.new(), bmesh.new()
    base = _circle(radius, 0.0, sides)
    tip = Vector((0, 0, height))
    _loft(core, [base, [tip]], cap_first=True)
    for i in range(sides):
        _tube(rim, base[i], base[(i + 1) % sides], edge)
    return core, rim


def _ring(r_out=1.0, r_in=0.8, height=0.15, segments=32, edge=0.04):
    core, rim = bmesh.new(), bmesh.new()
    h = height / 2
    n = segments
    # closed section loop: outer-top, outer-bottom, inner-bottom, inner-top
    sections = [
        _circle(r_out, h, n), _circle(r_out, -h, n),
        _circle(r_in, -h, n), _circle(r_in, h, n),
    ]
    verts = [[core.verts.new(p) for p in ring] for ring in sections]
    for k in range(4):
        a, b = verts[k], verts[(k + 1) % 4]
        for i in range(n):
            j = (i + 1) % n
            core.faces.new((a[i], a[j], b[j], b[i]))
    _torus(rim, r_out, edge, 0.0, seg=n)
    return core, rim


def _column(radius=0.5, height=4.0, sides=12, edge=0.04):
    core, rim = bmesh.new(), bmesh.new()
    _loft(core, [_circle(radius, 0.0, sides), _circle(radius, height, sides)],
          cap_first=True, cap_last=True)
    _torus(rim, radius, edge, 0.0, seg=sides * 2)
    _torus(rim, radius, edge, height, seg=sides * 2)
    return core, rim


def _orb(radius=0.5, segments=16, rings=8, edge=0.03):
    core, rim = bmesh.new(), bmesh.new()
    levels = [[Vector((0, 0, -radius))]]
    for i in range(1, rings):
        phi = -math.pi / 2 + math.pi * i / rings
        levels.append(_circle(radius * math.cos(phi), radius * math.sin(phi), segments))
    levels.append([Vector((0, 0, radius))])
    _loft(core, levels)
    _torus(rim, radius, edge, 0.0, seg=segments * 2)
    return core, rim


def _crescent(radius=1.0, width=0.5, thick=0.2, arc=240.0, segments=24, edge=0.04):
    core, rim = bmesh.new(), bmesh.new()
    a0 = -math.radians(arc) / 2
    sections = []
    outer = []
    for i in range(segments + 1):
        t = i / segments
        taper = math.sin(math.pi * t)
        a = a0 + math.radians(arc) * t
        c = Vector((math.cos(a), math.sin(a), 0))
        r_out = radius
        r_in = radius - width * taper
        r_mid = (r_out + r_in) / 2
        sections.append([
            c * r_out,
            c * r_mid + Vector((0, 0, thick * taper)),
            c * r_in,
            c * r_mid - Vector((0, 0, thick * taper)),
        ])
        outer.append((c * r_out, taper))
    verts = [[core.verts.new(p) for p in s] for s in sections]
    for a, b in zip(verts[:-1], verts[1:]):
        for k in range(4):
            k2 = (k + 1) % 4
            core.faces.new((a[k], b[k], b[k2], a[k2]))
    # (end sections collapse to points; remove_doubles in _finish merges them)
    for (p, tp), (q, tq) in zip(outer[:-1], outer[1:]):
        _tube(rim, p, q, edge * (0.4 + 0.6 * (tp + tq) / 2))
    return core, rim


_BUILDERS = {
    "shard": _shard, "crystal": _crystal, "spike": _spike, "ring": _ring,
    "column": _column, "orb": _orb, "crescent": _crescent,
}


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

def make(shape, name, **params):
    """Build <name> and <name>_Edge (shared origin). Returns the core object; edge is bpy.data.objects[name + '_Edge'].

    Params per shape (stud units):
      shard    length, width, thick, edge
      crystal  radius, height, sides, edge
      spike    radius, height, sides, edge
      ring     r_out, r_in, height, segments, edge   (Roblox outer diameter = 2 * r_out)
      column   radius, height, sides, edge
      orb      radius, segments, rings, edge
      crescent radius, width, thick, arc (degrees), segments, edge
    """
    if shape not in _BUILDERS:
        raise ValueError("unknown shape %r, expected one of %s" % (shape, ", ".join(SHAPES)))
    _delete_factory_cube()
    core_bm, edge_bm = _BUILDERS[shape](**params)
    edge_name = name + "_Edge"
    _remove_existing(name)
    _remove_existing(edge_name)
    core = _finish(core_bm, name)
    _finish(edge_bm, edge_name)
    return core


def export_fbx(objects, out_path, studs_per_unit=1.0):
    """Export objects (plus their <Name>_Edge siblings) to FBX: forward -Z, up Y, 1 Blender unit = 1 stud."""
    if isinstance(objects, bpy.types.Object):
        objects = [objects]
    chosen = []
    for obj in objects:
        if obj not in chosen:
            chosen.append(obj)
        sibling = bpy.data.objects.get(obj.name + "_Edge")
        if sibling and sibling not in chosen:
            chosen.append(sibling)

    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in chosen:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = chosen[0]

    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Z",
        axis_up="Y",
        global_scale=studs_per_unit,
        apply_unit_scale=False,
        apply_scalings="FBX_SCALE_NONE",
        bake_space_transform=True,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    return out_path

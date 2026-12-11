# VFX meshes

Helper: `lib/blender/ck_vfx_mesh.py`, run through blender-mcp.

## When to make a mesh
- Make one for every hero shape: the main readable form of the effect.
- Parts are accents only. A part-built effect reads as "shapes put together".
- Plain flat shapes (quads, simple rings) can stay as parts or particles.
- Smooth dome pads read flat. Add jagged rims, layered lames, rivets, cracks.

## Make
- `make(shape, name, **params)` with `shape` in shard, crystal, spike, ring, column, orb, crescent.
- Each call gives a `<Name>` and `<Name>_Edge` pair with a shared origin.
  - Studio recolours core and edge separately. Use `Fx.dress` with `core`, `edge`, `glow` tokens.
- Never make a shell by scaling a copy of the body. Scaled-copy shells z-fight. Model a real second mesh.
- Delete Blender's factory Cube. `build_rig` does it for rigs. Do it in `clear()` for mesh scripts.
- Export with `export_fbx(objects, out_path)`.

## Import checklist
- Unhide every collection before export. Hidden objects export at the wrong place.
- One material per object, named by look. Keep a name-to-material map beside the FBX.
- Check the part count after import. The importer sometimes inserts nothing.
- Scale: even with stud units the import can be far off.
  - Measure one known part.
  - Call `ScaleTo(scale * known / measured)`.
- Mirror: the importer may mirror X. Read positions in the engine, not in Blender.
- Anchor every imported part. Decor non-collide. Floors and steps solid.
- Anchor effect meshes to attachments from `Attach.get`, not to guessed offsets.
- Never insert third-party models that contain scripts.

## Use
- Put meshes in the profile's VFX asset folder.
- Names used by the helper lib: ring, shard, spike, crystal, column.
- Preview in Blender with the Standard view transform, front = +Y.
- Freeze a frame or copy the old mesh before replacing a look the owner has seen.

## Checks
- [ ] Core and edge pair present for each hero shape.
- [ ] No scaled-copy shells. No z-fighting.
- [ ] Factory Cube gone.
- [ ] Part count after import matches the export.
- [ ] Scale measured on one known part.
- [ ] Positions checked in the engine.
- [ ] Everything anchored. No scripts inside.

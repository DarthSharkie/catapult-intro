# Catapult arm mesh

Cup variants of the catapult arm. This folder is outside the Rojo project, so nothing here reaches the experience.

**Chosen for now (29 November 2026): depth 1.2, flush.** Imported as mesh `139547713821798` (model
`95924414575435`), applied to the arm with `Att_Reload` at (0, 2.10, -8.85), and saved to
`src/ServerStorage/CatapultPlatform.rbxm`. Mesh `119249394790427` was an earlier, turned import and is unused.

## Variants

Depth is measured from the rim top to the bowl floor, in studs. "Flush" bowls curve all the way to the rim. All
variants close the hole in the original cup and keep the mesh's bounding box.

| Depth | File | `Att_Reload` position | Status |
| --- | --- | --- | --- |
| 1.2 flush | `ArmatureDeepCup_1.2_flush.obj` | (0, 2.10, -8.85) | **Chosen** |
| 1.0 flush | `ArmatureDeepCup_1.0_flush.obj` | (0, 2.25, -8.85) | Future option |
| 1.4 flush | `ArmatureDeepCup_1.4_flush.obj` | (0, 1.85, -8.85) | Future option |
| 1.0, 1.2, 1.4 with a rim wall | `ArmatureDeepCup.obj`, `_1.2.obj`, `_1.4.obj` | As above | Superseded |

The attachment heights are calculated from the visible mesh. In game, the 1.2 collision surface sits slightly higher
and a loose ball rested at y 2.12; the other depths have not been checked. The original arm has
its attachment at about (0, 2.59, -8.85).

The 1.0 underside has straighter sides than the 1.2 and 1.4 undersides.

## Files

- `original/`: the arm as exported from Studio. The build script reads from here.
- `build_cup.py`: regenerates a variant, for example `python3 build_cup.py --depth 1.2 --flush` from this folder.
- `obj_to_glb.py`: converts a variant for upload or import, including the half turn the 3D Importer needs.
- `render_views.py`: redraws the pictures in `images/`. Needs numpy, pillow and matplotlib.

## Importing a variant

1. Run `python3 obj_to_glb.py <variant>.obj`, then import the GLB with the 3D Importer, scale unit **Studs**. This
   uploads a mesh to the account. Check that the bowl is at the `Att_Reload` end.
2. Apply the new mesh to the existing `Armature` in `CatapultPlatform` rather than replacing the part, so that its
   attachments, constraints and `SurfaceAppearance` stay.
3. Set `CollisionFidelity` to `PreciseConvexDecomposition` and inspect it with the collision fidelity view.
4. Move `Att_Reload` to the position above.
5. Save the model over `src/ServerStorage/CatapultPlatform.rbxm`.
6. Run `tests/launch_smoke.luau` in a playtest and compare throw distances.

## Cup depth as an in-game option

Not designed or tested. Notes for later:

- Scripts cannot assign `MeshPart.MeshId`. The documented route is `AssetService:CreateMeshPartAsync()` followed by
  `MeshPart:ApplyMesh()` on the arm
  ([MeshPart](https://create.roblox.com/docs/reference/engine/classes/MeshPart)).
- Each depth needs its own uploaded mesh and its own `Att_Reload` position.
- Throw distance may differ between depths, which matters if depth is offered as an upgrade or choice.

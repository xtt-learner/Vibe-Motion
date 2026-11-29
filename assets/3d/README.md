# Shared 3D assets

Store reusable, licensed meshes and modular kitbash parts here (for example `.blend`, `.glb`, `.obj`). Keep each asset's author, source URL and license beside it. No automatic downloads or paid services are used.

Episode-specific meshes belong in `episodes/<id>/blender/`. Declare files read by a CG scene using repeatable `blender-render --dependency <path>` flags so edits invalidate its render cache. A `.blend` may be loaded with `bpy.data.libraries.load`; imported components should use applied scale, local Z up and an origin at the base before instancing.

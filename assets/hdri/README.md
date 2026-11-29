# Shared HDRI environments

Place local, licensed `.hdr` or `.exr` panoramic maps here and keep source/author/license information alongside each file. This directory ships without external imagery; the smoke scene uses a procedural Nishita sky.

Use `setup_hdri_world(scene, absolute_path, strength=1.0, rotation_z_deg=0.0)` inside Blender and add `--dependency assets/hdri/<file>.exr` to the render command. Never place API keys here. Episode-specific maps belong inside that episode.

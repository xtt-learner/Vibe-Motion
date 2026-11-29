---
name: blender-animation
description: >-
  Executes Stage 7 (Blender Animation) to generate headless 3D scenes, Gaussian
  ellipsoids, point clouds, lighting setups, and smooth 3D camera animations at
  1920x1080 30fps using Blender Python (bpy).
---

# Blender 3D Animation Skill

Authors deterministic `bpy` Python scripts in `episodes/<episode_id>/blender/` and renders headless 3D shot MP4s into `episodes/<episode_id>/blender/renders/<shot_id>.mp4`.

## Rendering route (read before authoring)

Read [the Blender CG rules](../../rules/blender-cg-pipeline.md) and [CG usage guide](../../../docs/blender-cg.md).

- For **new cinematic/procedural CG scenes**, follow [produce-blender-cg](../produce-blender-cg/SKILL.md): export `build_scene(config)`, reuse `studio/blender_cg/`, then use Stage 7 automatic scheduling or single-preset authoring runs (`run-stage <id> --stage 7 --preset still|draft|cg_final`) for `still` → `draft` → `cg_final`. The standalone `blender-render` command remains available. The runner controls Cycles GPU/CPU selection, AgX, OIDN, resumable PNGs and local encoding. Keep the hashed CG outputs; Stage 7 automatically publishes the final 1080p/30fps `<shot_id>.mp4` for downstream compositing. Previews remain incomplete stage work.
- For **existing standalone self-rendering scripts**, follow the compatibility steps below. These scripts retain the original `--output`, `--frames`, `--fps` contract. Stage 7 detects builders separately without importing them; `blender_mode: legacy` can explicitly preserve a self-rendering script that also has a helper named `build_scene`. Do not apply presets or rewrite cached scientific scenes merely because the CG pipeline is available.

## Inputs & Outputs (existing standalone scripts)

- **Inputs**:
  - `episodes/<episode_id>/storyboard.yaml` (all shots with `engine: blender`)
  - `episodes/<episode_id>/storyboard/asset_plan.json`
- **Outputs**:
  - `episodes/<episode_id>/blender/<shot_id>_blender.py` (standalone headless `bpy` script)
  - `episodes/<episode_id>/blender/renders/<shot_id>.mp4` (1920×1080, 30 FPS, H.264 MP4)

## Execution Steps (existing standalone scripts)

1. **Reset & Configure Studio 3D Stage**:
   - For this compatibility path, invoke Blender with `--background --factory-startup --python <script> -- --output <mp4_path> --frames <N>`.
   - Reference [blender_studio_rig.py](./references/blender_studio_rig.py) to set world background to linear RGB matching `#0B0F19`, configure `BLENDER_EEVEE_NEXT` (Blender 4.2+) or `BLENDER_EEVEE` with bloom/glare compositing, `1920x1080` at `30` FPS, and `FFMPEG` (`H264`) output.
2. **Model Scientific 3D Primitives**:
   - **3D Coordinate Grid & Axes**: Thin emissive cylinders/cones in `#FB7185` (X), `#34D399` (Y), `#38BDF8` (Z) plus subtle floor grid `#1E293B`.
   - **3D Gaussian Ellipsoids**: Smooth UV/Ico spheres deformed by scale vector $\mathbf{s} = (s_x, s_y, s_z)$, rotated by quaternion/Euler $\mathbf{R}$, positioned at $\boldsymbol{\mu}$, shaded with a custom **Gaussian Falloff Shader** (Fresnel / Layer Weight + Emission + Alpha Blended Principled BSDF driven by animated `opacity` $\alpha$) so ellipsoids look genuinely soft, volumetric, and translucent!
3. **Render & Verify (Stage 7)**:
   - Execute `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 7` (note: on Windows, if the terminal sandbox restricts Blender's GPU driver initialization with `0xC0000022`, run the Blender render command with `BypassSandbox: true`).
   - Verify output MP4 resolution, frame count, and non-black luminance.

## Quality Checklist

- [ ] Runs completely headless (`-b --factory-startup`) with zero GUI prompts.
- [ ] Soft translucent 3D Gaussian shaders accurately reflect position $\mu$, anisotropic scale $S$, rotation $R$, and opacity $\alpha$.
- [ ] Camera keyframes use smooth Bezier interpolation without jerky cuts.
- [ ] Focal 3D action stays centered above the bottom `160px` subtitle band.

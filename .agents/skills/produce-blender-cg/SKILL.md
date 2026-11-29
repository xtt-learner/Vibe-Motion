---
name: produce-blender-cg
description: Use when building procedural megastructures, cinematic Blender 4.4 scenes, kitbash cities, volumetric environments or Cycles CG shots in PaperVideoStudio.
---

# Produce Blender CG

Read `AGENTS.md`, `.agents/rules/`, and `docs/blender-cg.md`. This is the CG shot workflow, not a replacement for the 14-stage episode pipeline. Follow research and fact-check gates before making scientific claims.

## Required production order

1. **Episode and shot contract.** Keep scripts and generated files inside `episodes/<id>/`. Define subject, scale, silhouette, camera path, frame count and safe subtitle band before modeling. Preserve existing episode scripts and caches. Use Blender 4.4 and deterministic bpy/Geometry Nodes; no generative video.
2. **Modular kitbash.** Build reusable hard-surface parts using `studio.blender_cg.geometry_helpers`. Apply scale, put the mesh base at local origin and use local Z up. Add bevels and weighted normals. Store shared licensed meshes in `assets/3d/`, with provenance; put shot-specific assets in the episode.
3. **Geometry Nodes instancing.** Keep kitbash source collections unlinked from the scene. Use `scatter_collection_with_geonodes` with explicit density, scale range and deterministic seed. Keep instances unrealized for memory efficiency; use authored hero structures for focal composition. The default helper is for upright city modules; design slope alignment separately if needed.
4. **Procedural PBR.** Use `make_weathered_stone`, `make_worn_metal`, `make_wet_ground` and `make_procedural_windows`. Supply linear RGB(A) colors. Make roughness, scale and edge highlights legible; Pointiness edge wear requires Cycles and detailed geometry. Use Object/Generated coordinates rather than relying on manually authored UVs.
5. **Atmosphere, light and AgX.** Use Nishita sky or a local licensed HDRI in `assets/hdri/`. Add bounded, low-density volume boxes and motivated key/rim lights. Use AgX Medium High Contrast and restrained glow/vignette. Keep the channel's deep blue-black environment and cyan/amber/violet accents; avoid flat white backgrounds and effects that obscure the subject.
6. **Still acceptance FIRST.** Render selected composition/lighting checkpoints with `--preset still --frames 1,30,60`. Inspect actual PNGs for silhouette, scale, materials, highlight clipping, haze and subtitle-safe framing. Adjust the scene and repeat only changed jobs. Never promise seconds: GPU kernel compilation and volumes can be slow.
7. **Draft motion acceptance SECOND.** Use `--preset draft --frame-count 60` for a 2-second 30fps preview. Use eased dolly/orbit, tracked focus and subtle seeded drift from `camera_rig`. Inspect the video for pacing, collisions, focus, flicker and motion continuity. EEVEE is a motion preview; verify final lighting in Cycles stills.
8. **Final sequence LAST.** After still and draft acceptance, use `--preset cg_final`, normally 1080p/30fps with 128–256 samples, adaptive sampling, OIDN albedo/normal and motion blur. Use 4K/24fps only when requested; conform assets before channel packaging. Preserve `frames/frame_####.png` for crash recovery; FFmpeg assembles silent H.264/yuv420p CRF 16 only after every PNG validates.

## Stage 7 integration

For `engine: blender`, Stage 7 statically detects a top-level `build_scene` and schedules all three presets by default. Use `blender_mode: cg` for a re-exported builder or `blender_mode: legacy` to preserve a standalone script. Optional `blender_cg` declares `preset: all|still|draft|cg_final`, `overrides` keyed by each preset and a `dependencies` list. See `docs/blender-cg.md` for the exact schema; frame count is derived from shot duration/source fps.

Use `run-stage <id> --stage 7 --preset still`, then `draft`, then `cg_final` during visual authoring; omit `--preset` for automatic scheduling. Stage 7 validates and publishes the final as `blender/renders/<shot_id>.mp4` at 1080p/30fps while retaining the original frames/native MP4. Only final readiness completes the stage: previews set `preview_ready`, block Stage 10 and stop `run-pipeline`. A single-shot final rechecks all current Blender assets before clearing a prior preview status. Automatic technical checks do not claim artistic approval.

Stage 7 dependency paths are episode-relative except workspace-relative `assets/...`; pass them in the recipe. The standalone commands below instead accept workspace-relative/absolute scripts and repeatable `--dependency` flags, and do not publish a stage alias or complete the entire stage.

## Scene and command contract

Export `build_scene(config)`; build geometry, lighting, camera and optional compositor there. Do not parse legacy CLI arguments or call `bpy.ops.render.render` from the scene. The runner owns preset application and rendering; it injects the repository import path and passes a validated JSON job via `-- --cg-config <file>`.

```powershell
.venv/Scripts/python.exe -m studio.cli blender-probe <id>
.venv/Scripts/python.exe -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset still --frames 1,30,60
.venv/Scripts/python.exe -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset draft --frame-count 60
.venv/Scripts/python.exe -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset cg_final --frame-count 60 --samples 128
```

Pass repeatable `--dependency <path>` for each imported helper/mesh/HDRI outside `studio/blender_cg`; otherwise asset changes cannot invalidate the cache. Re-run the same command to resume; never mix different hash directories or run the same job concurrently. Use `--force` only when explicitly rerendering. `STUDIO_CG_CONFIG` is a JSON object, overridden by CLI options; neither it nor `STUDIO_CG_PRESET` changes legacy episode rendering.

## Evidence and safety

- Record actual Blender version, GPU name/backend (OPTIX → CUDA → HIP → METAL → CPU), elapsed time and output paths. CPU fallback must be visible in logs. Preserve error logs and complete frames after failures.
- Inspect final FFprobe results plus representative frames; do not claim a completed render from file existence alone. Keep `production_log.md`, `quality_report.md` and `state.json` honest. A silent shot is not a packaged episode.
- All smoke media is local procedural content. Any downloaded asset needs a recorded license. No paid API, account login, unresolved scientific contradiction or external publishing without the explicit approval required by repository rules.

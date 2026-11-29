---
trigger: always_on
---

# Blender 4.4 CG Rendering Rules

These rules apply to Blender work throughout the repository. Read [the CG guide](../../docs/blender-cg.md); for new cinematic/procedural CG, follow [produce-blender-cg](../skills/produce-blender-cg/SKILL.md). They extend Stage 7 without changing the 14-stage dependency gates.

## Choose the correct entry point

- **New CG scenes:** export `build_scene(config)` in `episodes/<id>/blender/<shot>.py`; reuse `studio/blender_cg/`. The runner owns render settings, frame output and encoding. Do not render at import time or parse legacy `--output/--frames` arguments in these builders.
- **Existing self-rendering scenes:** keep their original `run-stage`, `render-shot` and `render_blender_shot(..., preset=None)` behavior, output paths and caches. CG environment variables do not opt legacy scripts into presets. Do not migrate or rerender existing episodes without a task that requires it.
- Stage 7 statically detects a top-level `build_scene` and automatically schedules still → draft → cg_final. `blender_mode: cg|legacy` overrides detection; optional `blender_cg` declares a preset (`all` by default), per-preset `overrides` and `dependencies`. `run-stage <id> --stage 7 --preset <all|still|draft|cg_final>` overrides the recipe. `blender-render` remains a standalone debug command. See the guide for the validated storyboard schema.
- Stage 7 derives frame counts from shot duration/source fps, retains native hash directories, and atomically publishes the validated final to `blender/renders/<shot_id>.mp4` at 1080p/30fps for the existing Remotion path. Previews never overwrite that alias: they set `preview_ready`, block Stage 10 and stop `run-pipeline` at Stage 7. Final failures preserve previews/frames. Targeted final rerenders verify every current Blender artifact before marking the whole stage complete.

## Required CG workflow

1. Establish the episode, shot purpose, scale, framing, camera path and subtitle-safe area. Infrastructure checks use minimal geometry; concrete scene design is a separate task when requested.
2. Build modular kitbash parts with applied scale, Z up, base-at-origin geometry, bevels and weighted normals. Scatter through Geometry Nodes with a fixed seed; keep source collections unlinked and instances unrealized where possible.
3. Use procedural PBR materials and object/generated coordinates from `studio/blender_cg/materials.py`. Use motivated sky/HDRI lighting, bounded low-density volumes, cinematic cameras and restrained composition effects from the shared helpers. Apply AgX.
4. Run **still** first and inspect actual images for composition, light, material scale, clipping and haze.
5. Run **draft** next and inspect actual motion, focus, collisions and timing. An EEVEE preview does not establish final Cycles lighting quality.
6. Run **cg_final** after those checks pass. Authoring can run each preset separately for visual inspection; the automatic three-preset workflow performs technical checks and does not claim artistic approval. Retain frame checkpoints and verify the final shot before downstream compositing. Check the measured runtime; initial GPU kernels can take minutes to load.

| Preset | Default rendering | Intended output |
| --- | --- | --- |
| `still` | 1280×720, Cycles 32 + OpenImageDenoise | Selected PNGs with `--frames 1,30,60` |
| `draft` | 1280×720, 30fps, EEVEE Next 16; Cycles 16 + OIDN fallback | Motion preview; `--frame-count 60` is 2 seconds at 30fps |
| `cg_final` | 1920×1080, 30fps, Cycles 128; normally 128–256 samples, adaptive sampling, OIDN albedo/normal, motion blur | Resumable PNG sequence and silent H.264/yuv420p CRF 16 MP4 |

Final CG settings may explicitly use 3840×2160 or 24fps when requested; Stage 7 automatically conforms its published alias to the episode's 1920×1080/30fps timeline while retaining the original native asset. CRF 16 applies to CG shot intermediates, not a replacement of the channel's CRF 18 final-master contract. Shots remain silent; the existing downstream pipeline provides intro/outro, bilingual subtitles and mastered audio.

## Devices, assets and recovery

- Run `python -m studio.cli blender-probe <id>` when establishing hardware capability. Select actual Cycles devices in order `OPTIX > CUDA > HIP > METAL > CPU`, with an explicit CPU fallback log. Never hardcode the current workstation's GPU or assume a selected GPU rendered successfully without checking logs.
- Use `python -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset <still|draft|cg_final>`. `--frames` selects stills; `--frame-count` sets animation length. CG CLI options override `STUDIO_CG_CONFIG` JSON, then preset defaults; `STUDIO_CG_PRESET` selects only the standalone `blender-render` default. Stage 7 uses CLI preset > shot recipe > all, and per-preset recipe settings override environment JSON; its frame count always follows shot duration.
- Keep shared licensed meshes/HDRIs in `assets/3d/` and `assets/hdri/` with provenance; keep episode-specific assets in their episode. Pass repeatable `--dependency <path>` for every local asset or imported helper outside the shared CG library.
- Preserve `episodes/<id>/blender/renders/<script>/<preset>/<hash>/frames/frame_####.png`. Reuse unchanged complete frames; recover empty/truncated placeholders and invalid metadata by retrying the same command. Never mix hash directories, delete complete sequences to recover a failed encode, or run the same job concurrently. Use `--force` only for an explicitly required rerender.
- Blender uses `use_overwrite=False` and `use_placeholder=True`; the runner validates PNGs and all expected frames before local FFmpeg assembly, validates the partial MP4 with FFprobe, then promotes it atomically. If the MP4 is missing but PNGs are valid, rebuild from the sequence.
- Record actual Blender version, device/backend, elapsed time, outputs and limitations in episode logs/QA. Failed GPU renders retain completed frames; do not silently switch a failed long job to a full CPU rerender. Existing budget/account/publication approval rules remain in force.

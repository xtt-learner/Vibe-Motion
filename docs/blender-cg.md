# Blender 4.4 cinematic CG pipeline

Stage 7 automatically routes new scene builders through the CG presets. Existing self-rendering scripts retain their original `run-stage`, `render-shot`, command arguments, 1080p/30fps validation and caches. CG environment variables never change legacy execution. `studio/episode.py`, `001_3dgs` and `002_sushi_biography` require no migration.

## Stage 7 automatic scheduling

For `engine: blender`, the runner statically detects a top-level `def build_scene(config)` without importing the script. Builders default to **still → draft → cg_final**, reusing valid frames at each step. Scripts without a builder keep the legacy route. Optional `blender_mode: cg` forces the builder contract (useful for an imported/re-exported builder); `blender_mode: legacy` explicitly preserves a standalone script even if it has a helper named `build_scene`.

```powershell
# Automatic three-preset workflow, respecting the existing Stage 5 prerequisite
.venv/Scripts/python.exe -m studio.cli run-stage <id> --stage 7
# Authoring: inspect a preset before proceeding to a full render
.venv/Scripts/python.exe -m studio.cli run-stage <id> --stage 7 --preset still
.venv/Scripts/python.exe -m studio.cli run-stage <id> --stage 7 --preset draft
.venv/Scripts/python.exe -m studio.cli run-stage <id> --stage 7 --preset cg_final
# Targeted explicit rerender; --preset is for CG shots only
.venv/Scripts/python.exe -m studio.cli render-shot <id> --shot s01 --preset cg_final
```

Stage 7 `--preset` overrides the shot recipe, which defaults to `all`. `blender-render` remains available for standalone debugging. A minimal optional storyboard recipe is:

```yaml
shots:
  - shot_id: s01
    chapter: Environment
    engine: blender
    script_path: blender/s01.py
    duration_sec: 2.0
    narration: A short explanation.
    visual_goal: A simple cube for pipeline validation.
    # No blender_mode or blender_cg is needed for an ordinary builder.
    blender_cg:
      preset: all
      dependencies: [blender/local_module.py, assets/hdri/example.exr]
      overrides:
        still: {frames: [1, 30, 60]}
        draft: {engine: eevee}
        cg_final: {samples: 128}
```

Declare only files actually used; the example dependency files must exist or be removed. Relative dependency paths are episode-relative except `assets/...`, which is workspace-relative; permitted absolute episode/shared-asset paths work too. Unknown recipe keys/preset names/settings are rejected. `blender_cg` is only valid on Blender shots and conflicts with `blender_mode: legacy`.

Frame count always comes from `round(duration_sec * source_fps)` in Stage 7, including per-preset 24fps sources. Do not set `frame_count` in recipe overrides. Default still checkpoints are first/middle/last frame, all inside the shot; override with a valid `still.frames` list. Per-preset recipe overrides take precedence over `STUDIO_CG_CONFIG`, then preset defaults. `STUDIO_CG_PRESET` selects only the standalone `blender-render` default, never the Stage 7 workflow or a legacy renderer.

Only a validated final publishes `blender/renders/<shot_id>.mp4`, preserving all native/hash-frame artifacts. Stage 7 copies a matching 1080p/30fps native MP4 or conforms another supported source with local FFmpeg. It validates exact target frame count, dimensions, fps, H.264/yuv420p and silence before atomic publication and records the normal shot `blender` artifact. The publication fingerprint includes native video bytes, so forced same-config renders update the alias. Downstream Remotion uses its existing path unchanged.

`still`/`draft` runs set Stage 7 to `preview_ready`, preserve final aliases and block Stage 10. A mixed episode defers legacy shots during explicit CG preview runs. `run-pipeline` stops after a preview-only Stage 7; it does not silently advance. Final failures mark the stage failed and preserve completed previews/frames. Successful targeted final renders recheck **every** current Blender shot before clearing a prior preview/failed status; stale/missing other shots leave Stage 7 pending. The automatic workflow performs technical checks; it does not claim artistic approval. Use separate authoring presets for visual review before expensive final rendering, and retain independent episode QA.

Initialize an isolated test workspace and probe actual Cycles devices:

```powershell
.venv/Scripts/python.exe -m studio.cli init-episode --id 003_cg_pipeline_smoke --title "CG pipeline smoke test" --mode short_test --min-sec 2 --max-sec 2
.venv/Scripts/python.exe -m studio.cli blender-probe 003_cg_pipeline_smoke
.venv/Scripts/python.exe -m studio.cli blender-render 003_cg_pipeline_smoke --script studio/blender_cg/smoke_test_scene.py --preset still --frames 1
.venv/Scripts/python.exe -m studio.cli blender-render 003_cg_pipeline_smoke --script studio/blender_cg/smoke_test_scene.py --preset draft --frame-count 60
.venv/Scripts/python.exe -m studio.cli blender-render 003_cg_pipeline_smoke --script studio/blender_cg/smoke_test_scene.py --preset cg_final --frame-count 60
```

| Preset | Defaults | Output |
| --- | --- | --- |
| `still` | 1280×720, Cycles 32, OIDN, no motion blur | Selected PNGs (`--frames 1,45,90`) |
| `draft` | 1280×720, 30fps, EEVEE Next 16; Cycles fallback | Resumable PNGs + silent MP4 |
| `cg_final` | 1920×1080, 30fps, Cycles 128, adaptive sampling, OIDN, motion blur | Resumable PNGs + silent MP4 |

Final options include `--resolution 3840x2160`, `--fps 24`, `--samples 256`. Draft may use `--engine cycles` (Cycles 16 + OIDN by default). `--backend CPU` forces CPU; automatic preference is OPTIX → CUDA → HIP → METAL → CPU. Available hardware is logged; CPU fallback is explicit. Device discovery cannot guarantee a GPU won't fail later from a driver error or out-of-memory condition; those errors preserve completed PNGs and the Blender log. First-run GPU kernel compilation can take minutes. A complex still or 60-frame volume preview is not guaranteed to finish in seconds.

The standalone `blender-render` command reads `STUDIO_CG_PRESET` (defaults to `still`) and `STUDIO_CG_CONFIG` (a JSON **object**, e.g. `{"samples":64,"backend":"CPU"}`). CLI options override environment JSON; JSON overrides the preset. Stage 7 also reads CG configuration for builders, with its recipe and derived shot duration taking precedence. The effective configuration is written to `cg_config.json` and passed to bpy via `-- --cg-config <path>`. Standalone animation length uses `--frame-count`; `--frames` selects stills only. Every preset applies AgX Medium High Contrast. Helpers require Blender's Python, not pip `bpy`.

New scenes must export this function; they must not render at import time:

```python
import bpy
from studio.blender_cg.camera_rig import create_cinematic_camera, animate_camera_dolly

def build_scene(config):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.mesh.primitive_cube_add()
    camera = create_cinematic_camera("Camera", focus_target=(0, 0, 0))
    animate_camera_dolly(camera, (5, -8, 4), (3, -6, 3),
                         frame_end=max(2, config["frame_count"]))
```

Put scene scripts in `episodes/<id>/blender/`, and pass their workspace-relative or absolute path as `--script`. Only that episode or the shared `studio/blender_cg` library is accepted. The runner adds the repository to Blender's import path, calls `build_scene(config)`, then applies the render preset. Scene builders may set their own compositor using the supplied helper. Renderer-owned resolution, fps, samples and AgX are applied after scene construction.

Reusable helpers cover weathered stone, brushed worn metal (Pointiness is Cycles-only), puddled ground, random window grids, Nishita/HDRI worlds, bounded fog, tracked DoF cameras, eased dollies/orbits and seeded drift. Color tuples are linear RGB(A). Use unlinked kitbash collections with base-at-origin mesh geometry; scatter returns actual Geometry Nodes instances without realization. Density is instances per surface unit squared. Kitbash sources and emitter transforms determine scale; apply scale before beveling. The scatter helper generates world-Z upright modules with random yaw, appropriate for city foundations. For slope-aligned vegetation, extend the rotation field explicitly.

Each job writes `episodes/<id>/blender/renders/<script>/<preset>/<hash>/frames/frame_####.png`. The hash includes settings, scene source, CG library, runner, Blender binary identity and declared asset/helper dependencies. Always pass `--dependency <path>` for local meshes, HDRIs or imported helpers outside the CG library. Changing inputs creates a new directory; do not manually mix frame directories. Re-running the exact command reuses valid frames; damaged or empty placeholders are removed before Blender runs with `use_overwrite=False`, `use_placeholder=True`. `--force` explicitly rerenders that job's frames. Run a given job in one process at a time.

After checking all expected PNGs (dimensions, chunk CRCs and zlib completeness), local FFmpeg writes `render.partial.mp4` using libx264, yuv420p, CRF 16, CFR and no audio. FFprobe verifies codec, dimensions, frame count, fps and absence of audio, then the runner atomically renames it to `render.mp4`. A valid cached MP4 skips rendering; a missing MP4 can be rebuilt entirely from the existing sequence. These are silent shot assets; normal Remotion/FFmpeg episode packaging supplies subtitles, intro/outro and audio mastering. Stage 7 automatically conforms 4K/24fps CG sources when publishing the standard 1080p/30fps alias; standalone debug assets retain their selected format.

Tests:

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
E:/Blender/blender.exe --background --factory-startup --python-exit-code 1 --python tests/blender_cg_integration.py
```

Blender 4.4 Glare uses socket controls ([official API](https://docs.blender.org/api/4.4/bpy.types.CompositorNodeGlare.html)); implementation is verified against the installed 4.4.0 API. All media is local procedural test content. No external service or paid API is called.

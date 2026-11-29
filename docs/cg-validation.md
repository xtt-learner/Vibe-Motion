# CG pipeline validation

The CG upgrade and Stage 7 integration were verified locally on Blender 4.4.0 with an RTX 4060 Laptop GPU (8188 MiB), using Cycles OPTIX. CPU selection and unavailable-backend fallback were also checked. All assets were generated locally; no paid API or external publishing service was used.

The source tree includes regression tests and reproducible minimal fixtures. Rendered videos, frame sequences, local absolute-path manifests and machine-specific runtime logs remain local and are ignored by Git. Earlier detailed reports under `episodes/003_cg_pipeline_smoke/` and `episodes/004_stage7_cg_smoke/` refer to that local evidence.

## Checks

- `python -m unittest discover -s tests -v`: 20 regression tests passed before publication. The publication checks use real local FFmpeg/FFprobe when installed; other tests avoid requiring a Blender render.
- `tests/blender_cg_integration.py`: actual Blender API checks cover materials, compositor, sky/HDRI, volume, camera controls, 200 Geometry Nodes instances with valid scales, and CPU fallback.
- `python -m tests.verify_cg_resume`: a three-frame cube sequence checks empty PNG/truncated JSON recovery, reuse of complete frames, MP4 reconstruction without another render and cache skipping.
- `python -m tests.verify_stage7_cg`: a 1.1-second cube with explicit 1-sample overrides checks automatic still/draft/final scheduling, preview status, duration/fps, 720p24-to-1080p30 publication, cached aliases, frame recovery, targeted rerender state, pipeline preview stop and downstream shot staging. It does not render a full Remotion episode.
- `python -m tests.check_existing_episodes`: read-only checks of available local episodes. During development, all three original `001_3dgs` Blender shots reused their original caches; local `002_sushi_biography` remained on its existing Remotion path. An optional episode absent from a fresh checkout is reported as skipped.

The recorded Stage 7 cube run took about 153 seconds for automatic scheduling after an initial still preview; the unchanged cached retry took 2.6 seconds, and repairing one damaged frame while reusing 25 complete frames took 7 seconds. These are infrastructure checks with test overrides, not production-quality benchmarks. Default production sample counts remain 32/16/128 for still/draft/final.

See [usage and storyboard schema](blender-cg.md). Initialize an episode before direct tests when appropriate; `verify_stage7_cg` sets up its own synthetic episode and honestly marks research stages skipped. Blender/FFmpeg paths are discovered through the existing configuration. No generated episode media is needed for the normal regression suite.

---
name: produce-blender-cg
description: Use when designing, rendering, critiquing or improving Blender 4.4 cinematic CG, procedural environments, kitbash cities or Cycles stills, including feedback that an image looks ugly, artificial, flat, repetitive or off-brief (画面丑、塑料感、缺乏压迫感、静帧精修).
---

# Produce Blender CG

Read `AGENTS.md`, the [CG rules](../../rules/blender-cg-pipeline.md) and [usage guide](../../../docs/blender-cg.md). Preserve the research gates for scientific claims, legacy scripts, episode boundaries and valid caches.

## Direct the shot

For cinematic work read [art direction and still review](references/art-direction.md) before planning or assessing frames. Skip look development for an infrastructure smoke test.

- **Existing image or negative feedback.** Open the actual frame first. Describe the first read, locate the most damaging visible mismatch and protect what already works. For critique only, return a decision and a test. For a revision, compare the original to one controlled change at the same frame. Never silently expand a review into a render.
- **New work.** Establish the event and what should read first and second at each beat. Preserve requested shot duration, close-up action, frame list, model checks and subtitle needs. If the staging is undecided, compare two different blocked compositions at the same decisive instant before refining detail. Two test images can cover those alternatives. Prioritize any explicit frame list.
- **Acceptance.** Check small color, grayscale and native detail, using the [inspection helper](scripts/inspect_stills.py) when useful. Report the visual verdict separately from readiness. Include frame-specific evidence, protected detail, one next test and what would make it pass. Only describe views actually opened. A color image alone supports a color review. Phrase a grayscale or crop check as a proposed test until you see it. Missing visual evidence means unverified. A failed primary reading means revise. Stop at any user-specified phase or iteration limit.

## Build and render within scope

1. Use deterministic bpy or Geometry Nodes. Work in `episodes/<id>/`. Apply scale and keep Z up. Use bevels and weighted normals for appropriate hard surfaces. Keep key silhouettes and contact points individually controllable.
2. For repeated forms use unlinked source collections and seeded unrealized instances. The shared `scatter_collection_with_geonodes` assumes upright modules. Design slope alignment and large-scale variation for the shot.
3. Choose procedural PBR helpers for the actual material, with linear RGB(A), Object/Generated coordinates and sizes in scene units. Motivate key and rim lights from the environment. Use AgX Medium High Contrast. Check bounded haze, glare and vignette against the unobscured image. Document licensed assets under `assets/3d/` or `assets/hdri/`.
4. **Still.** Pick frames at reveals, contacts and scale changes. Inspect the real PNGs, fix defects in the source and recheck affected views. Respect requested quality for acceptance. Record cheaper exploratory images as tests.
5. **Draft, when requested or in scope.** Inspect actual playback for timing, collisions, focus, camera drift and flicker. Use `camera_rig` helpers where appropriate. Verify final lighting in Cycles if previewing in EEVEE.
6. **Final, when in scope.** After visual checks use `cg_final`, normally 1080p/30fps with 128–256 samples, adaptive sampling, OIDN albedo/normal and motion blur. Keep PNG checkpoints. Use 4K or 24fps only on request.

## Stage 7 integration

For `engine: blender`, Stage 7 statically detects a top-level `build_scene` and schedules all three presets by default. Use `blender_mode: cg` for a re-exported builder or `blender_mode: legacy` to preserve a standalone script. Optional `blender_cg` declares `preset: all|still|draft|cg_final`, `overrides` keyed by each preset and a `dependencies` list. See `docs/blender-cg.md` for the exact schema. Frame count is derived from shot duration/source fps.

For still-only work explicitly pass `run-stage <id> --stage 7 --preset still`. Omission follows the recipe and may run all passes. Stage 7 validates and publishes the final as `blender/renders/<shot_id>.mp4` at 1080p/30fps while retaining the original frames/native MP4. Only final readiness completes the stage: previews set `preview_ready`, block Stage 10 and stop `run-pipeline`. A single-shot final rechecks all current Blender assets before clearing a prior preview status. Automatic technical checks do not claim artistic approval.

Stage 7 dependency paths are episode-relative except workspace-relative `assets/...`; pass them in the recipe. The standalone commands below (choose only the authorized preset in the project environment) instead accept workspace-relative/absolute scripts and repeatable `--dependency` flags, and do not publish a stage alias or complete the entire stage.

## Scene and command contract

Export `build_scene(config)`; build geometry, lighting, camera and optional compositor there. Keep legacy CLI parsing and render calls out of the builder. The runner applies presets after construction, injects the repository import path and passes a validated JSON job via `-- --cg-config <file>`.

```sh
python -m studio.cli blender-probe <id>
python -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset still --frames 1,30,60
python -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset draft --frame-count 60
python -m studio.cli blender-render <id> --script episodes/<id>/blender/<shot>.py --preset cg_final --frame-count 60 --samples 128
```

Pass repeatable `--dependency <path>` for each imported helper, mesh or HDRI outside `studio/blender_cg` to invalidate stale caches. Re-run the same command to resume; never mix different hash directories or run the same job concurrently. Use `--force` only when explicitly rerendering. `STUDIO_CG_CONFIG` is a JSON object, overridden by CLI options; neither it nor `STUDIO_CG_PRESET` changes legacy episode rendering.

## Evidence and safety

- Record actual Blender version, GPU name/backend (OPTIX → CUDA → HIP → METAL → CPU), elapsed time and output paths. CPU fallback must be visible in logs. Preserve error logs and complete frames after failures.
- For full renders inspect FFprobe results and representative frames before reporting completion. Keep `production_log.md`, `quality_report.md` and `state.json` honest. A silent shot is not a packaged episode.
- All smoke media is local procedural content. Any downloaded asset needs a recorded license. No paid API, account login, unresolved scientific contradiction or external publishing without the explicit approval required by repository rules.

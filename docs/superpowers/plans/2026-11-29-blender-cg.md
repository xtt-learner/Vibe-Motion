# Blender CG Implementation Plan

**Goal:** Add an opt-in Blender 4.4 cinematic CG pipeline without changing legacy episode execution.

**Architecture:** Keep `render_blender_shot`'s default branch unchanged. Add a scene-builder bootstrap and validated JSON presets, episode-local content-addressed PNG checkpoints, local FFmpeg assembly and reusable bpy helpers. New scripts export `build_scene(config)` and never render themselves.

**Tech stack:** Python standard library, Blender 4.4 bpy, existing local FFmpeg/FFprobe, unittest.

**Spec:** User's infrastructure upgrade request; `AGENTS.md` and `.agents/rules/`.

## Constraints and review focus

- Do not modify either existing episode or unrelated working changes. No paid APIs or downloads.
- No preset means original command, dimensions, cache and renderer behavior.
- Keep all generated media and diagnostics inside an explicitly selected Episode.
- Reject traversal, cross-episode scripts, invalid frames/settings and incomplete PNG sequences.
- Hash source, helper library, declared dependencies and effective settings; never mix frames from different inputs.
- Recover empty/truncated placeholders; never encode missing frames or publish partial MP4s.
- Probe real devices; report CPU fallback and actual timing honestly.

## Work

- [x] Add regression tests for legacy commands/cache, preset validation, episode isolation and resumable PNG integrity; run to observe missing functionality.
- [x] Implement `studio/cg_config.py`, `studio/blender_cg/bootstrap.py`, opt-in runner and `blender-render` / `blender-probe` CLI commands.
- [x] Implement render setup, atmosphere, materials, camera and Geometry Nodes helpers; 47-line smoke scene and bpy integration checks.
- [x] Add asset directory READMEs, CG production skill and usage documentation.
- [x] Run unittest suite and actual Blender device probe, still PNG, 60-frame draft, small final sequence/resume check. Inspect image, FFprobe metadata and existing CLI compatibility. Record evidence in isolated test Episode.

## Completion evidence and rulings

- 7 unittest contracts, actual Blender 4.4 integration, GPU/CPU fallback, real PNG/JSON repair and MP4 remux passed; see `episodes/003_cg_pipeline_smoke/quality_report.md`.
- Independent review identified four issues; each is fixed and reviewer-confirmed. No outstanding findings.
- Ruling: Keep the selected dirty checkout and preserve all pre-existing user changes; no worktree or commit was requested.
- Ruling: Follow the detailed supplied specification directly; no extra design approval gate is needed for this authorized infrastructure change.
- User narrowed follow-up scope to infrastructure and deferred scene design; no further scene art or production episode rendering was done. Final recovery checks use only a cube.

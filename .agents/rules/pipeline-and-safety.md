---
trigger: always_on
---

# Pipeline, Episode Isolation, Provider & Budget Safety Rules

1. **Episode Isolation**: Every episode lives exclusively under `episodes/<episode_id>/` with subdirectories `research/`, `script/`, `storyboard/`, `manim/`, `blender/`, `audio/`, `remotion/`, `preview/`, `output/`, `reports/`, and required root artifacts `episode_config.yaml`, `research_report.md`, `narration.md`, `storyboard.yaml`, `production_log.md`, `quality_report.md`.
2. **Idempotency & Checkpointing**:
   - Track stage completion and per-shot input hashes in `episodes/<episode_id>/state.json`.
   - Do not re-render completed Manim/Blender/TTS shots whose script/prompt hash and output file are valid unless explicitly requested (`--force` or single-shot fix).
3. **Secrets & `.env`**:
   - Read API keys exclusively from `.env` via `studio.config`. Never hardcode keys or commit `.env` to version control.
4. **Mandatory Pause Conditions**:
   - Pause and ask the user before: (a) incurring any unapproved paid API charge (`ALLOW_PAID_APIS` defaults to `false`), (b) requiring external login/OAuth, (c) proceeding past unresolved core scientific contradictions in the paper, or (d) publishing/uploading to external platforms.
   - Any automatic fix in Stage 13 must re-run Stage 12 verification checks before Stage 14 delivery.
5. **Blender CG Routing**: Before Blender work, read [blender-cg-pipeline.md](blender-cg-pipeline.md). Stage 7 automatically detects new CG builders, schedules presets, resumes hashed PNG checkpoints and publishes validated final shot aliases for downstream compositing. Existing self-rendering scripts retain their original entry points and caches. Still/draft results remain preview_ready and block Stage 10; only final-asset readiness completes Stage 7. Standalone CG debug renders do not mark an entire pipeline stage complete.

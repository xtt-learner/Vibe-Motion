---
name: produce-paper-video
description: >-
  Master end-to-end orchestrator skill for PaperVideoStudio. Activate whenever
  the user provides a research paper title, arXiv URL/ID, PDF, or video concept
  and wants to produce an automated popular-science explainer video across
  Stages 1–14.
---

# Produce Paper Video — Master Studio Orchestrator

This is the **top-level entry skill** (`/produce-paper-video`) of **PaperVideoStudio**. Acting as the **Producer Agent**, coordinate Custom Subagents, Specialized Skills, and the `studio.cli` engine through all 14 stages.

## Accepted User Inputs

The user only needs to supply:
- **Paper identifier**: Paper title, arXiv URL/ID, local PDF path, or topic concept.
- **Optional preferences**: Target duration (defaults to `300–480s` full episode, or `20–30s` if a short test is requested), focus angle, or custom audio preferences.

## 14-Stage End-to-End Execution Protocol

See [pipeline_stages.md](./references/pipeline_stages.md) for exact stage I/O contracts.

### Phase A: Episode Initialization & Research (Stages 1–2)
1. **Initialize Episode**:
   - Determine next sequential slug (e.g. `002_nerf`) and run:
     `.\.venv\Scripts\python.exe -m studio.cli init-episode --id <episode_id> --title "<title>" --paper "<url_or_query>" --min-sec <min> --max-sec <max>`
2. **Stage 1 (`Paper Research`)**:
   - Delegate to `paper-researcher` subagent (following `paper-research` skill) to gather primary paper facts, equations, benchmarks, and write `research_report.md` + `research/claims_ledger.yaml`.
3. **Stage 2 (`Scientific Fact Checking`)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 2`.
   - **Gate**: Pause and consult the user if irreconcilable scientific contradictions exist.

### Phase B: Narrative, Storyboard & Asset Planning (Stages 3–5)
4. **Stage 3 (`Story & Script`) & Stage 4 (`Storyboard Design`)**:
   - Delegate to `script-storyboard-writer` subagent (following `science-script` and `storyboard-design` skills) to produce `narration.md` and `storyboard.yaml` (strictly Manim + Blender, zero AI text-to-video).
5. **Stage 5 (`Visual Asset Planning`)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 5` to validate `storyboard.yaml` and emit `storyboard/asset_plan.json`.

### Phase C: Animation & Audio Production (Stages 6–9)
6. **Stage 6 (`Manim Animation`) & Stage 7 (`Blender Animation`)**:
   - Before Blender authoring, read [the CG pipeline rules](../../rules/blender-cg-pipeline.md). New cinematic/procedural CG shots follow [produce-blender-cg](../produce-blender-cg/SKILL.md) and automatic Stage 7 routing: `build_scene(config)` → still → draft → cg_final, with resumable PNGs and validated standard shot publication. Authoring can inspect each preset with `run-stage <id> --stage 7 --preset still|draft|cg_final`; a preview sets `preview_ready` and blocks compositing. `run-pipeline` stops at preview-only recipes. Only all ready final assets complete Stage 7; standalone `blender-render` remains available for debugging.
   - For Manim and existing standalone Blender scripts, delegate authoring of `manim/<shot_id>_scene.py` and `blender/<shot_id>_blender.py` to `animation-director` (or author directly via `manim-animation` and `blender-animation` skills), then execute:
     - `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 6`
     - `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 7` (use `BypassSandbox: true` on Windows if Blender GPU init hits `0xC0000022`).
7. **Stage 8 (`Voice Generation`) & Stage 9 (`Background Music & SFX`)**:
   - Verify `.env` budget guard (`ALLOW_PAID_APIS=false` by default — pause if paid APIs are requested).
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 8` and `--stage 9` to generate TTS WAVs, BGM, SFX, and frame-locked `audio/timeline.json` + `remotion/subtitles.srt`.

### Phase D: Compositing, Mastering & Independent QA (Stages 10–14)
8. **Stage 10 (`Remotion Editing`) & Stage 11 (`FFmpeg Rendering`)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 10` (with `BypassSandbox: true` if headless Chromium requires it) and `--stage 11` to produce `output/<episode_id>_final.mp4`.
9. **Stage 12 (`Independent Quality Review`)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 12` to compute `reports/qa_metrics.json` and keyframe sheets.
   - Invoke `independent-reviewer` subagent to inspect frames, verify scientific/audio/subtitle fidelity, and write `quality_report.md`.
10. **Stage 13 (`Automatic Fix & Re-render`)**:
    - If `quality_report.md` or `qa_metrics.json` reports any issue, fix the specific shot/script/mix, re-render only affected components, and re-run Stage 12 until `PASS`.
11. **Stage 14 (`Final Delivery`)**:
    - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 14` to finalize `production_log.md` and present deliverables to the user.

## Quality Checklist

- [ ] All 14 stages recorded as `completed` in `episodes/<episode_id>/state.json`.
- [ ] All 6 mandatory documents present (`episode_config.yaml`, `research_report.md`, `narration.md`, `storyboard.yaml`, `production_log.md`, `quality_report.md`).
- [ ] Final MP4 verified by `independent-reviewer` with status `PASS`.

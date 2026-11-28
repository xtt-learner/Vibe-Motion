---
name: video-quality-review
description: >-
  Executes Stage 12 (Independent Quality Review) and Stage 13 (Automatic Fix &
  Re-render) to run FFprobe/FFmpeg technical diagnostics, extract keyframe
  contact sheets, delegate independent scientific & visual review to the
  independent-reviewer subagent, and verify fixes.
---

# Video Quality Review & Auto-Fix Skill

Performs rigorous automated + independent agentic quality assurance on `episodes/<episode_id>/output/<episode_id>_final.mp4` (**Stage 12**) and coordinates targeted remediation (**Stage 13**).

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/output/<episode_id>_final.mp4`
  - `episodes/<episode_id>/research_report.md`, `narration.md`, `storyboard.yaml`, `audio/timeline.json`, `audio/audio_manifest.json`
- **Outputs**:
  - `episodes/<episode_id>/reports/qa_metrics.json` (FFprobe stream parameters, black-frame scan, FFmpeg `astats`/`ebur128` loudness & peak clipping metrics)
  - `episodes/<episode_id>/preview/frames/*.png` & `episodes/<episode_id>/preview/contact_sheet.png` (sampled keyframes across Intro, all Shots, and Outro)
  - `episodes/<episode_id>/quality_report.md` (and `reports/quality_report.md`)

## Execution Steps

1. **Run Automated Technical & A/V Inspector**:
   - Execute `.\.venv\Scripts\python.exe -m studio.cli qa-check <episode_id>` to generate `reports/qa_metrics.json`, extract representative PNG frames per shot, and build `preview/contact_sheet.png`.
2. **Invoke `independent-reviewer` Subagent**:
   - Launch `invoke_subagent(TypeName="independent-reviewer", ...)` to audit all 7 dimensions in [review_checklist.md](./references/review_checklist.md), visually inspecting `preview/frames/*.png` via `read_file` and writing `quality_report.md`.
3. **Auto-Fix & Re-Verify Loop (Stage 13)**:
   - If `quality_report.md` or `qa_metrics.json` flags any defect (e.g., clipped audio, occluded text, scientific imprecision, black frame, duration mismatch):
     - Fix only the affected script/shot/mix configuration.
     - Re-render only the impacted shot (`render-shot`) and re-run Stages 10–12 until every check passes!

## Quality Checklist

- [ ] `qa_metrics.json` confirms `1920x1080`, `30 fps`, `H.264`, `AAC`, zero black-frame defects, peak `< -0.2 dBFS`, and duration within spec.
- [ ] `independent-reviewer` visually inspected extracted keyframes and verified scientific accuracy, subtitle legibility, and shot continuity.
- [ ] `quality_report.md` records an explicit `PASS` verdict and honest provider usage summary.

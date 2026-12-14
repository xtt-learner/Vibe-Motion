---
name: video-quality-review
description: Use when reviewing Blender CG stills, assessing visual quality after negative feedback, or checking a completed PaperVideoStudio video at Stages 12 and 13.
---

# Video Quality Review & Auto-Fix Skill

## Stage 7 stills or critique only

Read the brief and [CG art direction guide](../produce-blender-cg/references/art-direction.md). Inspect actual frames before consulting the previous verdict. Use the [offline helper](../produce-blender-cg/scripts/inspect_stills.py) for a small view, grayscale and native detail where writes are permitted. Only claim the views inspected.

For each disputed beat give an **art decision** (works, revise, unverified), file or frame, first read, localized visual evidence and what must survive a change. If a fix is needed, propose one same-frame test and name the visible condition for accepting it. Technical state such as `preview_ready` stays separate. For example, a correctly sampled shot still needs revision when the supposed scale cue attracts all attention and hides the action.

For still-only work stop here. Keep motion, sound and any unseen revision unverified. No `qa-check`, automatic rerender, final verdict or stage mutation. Return a critique in chat for a read-only request. For a commissioned production record, use the episode's existing review notes, clearly labeled Stage 7.

## Finished video only

Use the following procedure for independent review of the assembled master and authorized remediation.

### Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/output/<episode_id>_final.mp4`
  - `episodes/<episode_id>/research_report.md`, `narration.md`, `storyboard.yaml`, `audio/timeline.json`, `audio/audio_manifest.json`
- **Outputs**:
  - `episodes/<episode_id>/reports/qa_metrics.json` (FFprobe stream parameters, sampled frame checks, mix peak and FFmpeg loudness measurements)
  - `episodes/<episode_id>/preview/frames/*.png` & `episodes/<episode_id>/preview/contact_sheet.png` (sampled keyframes across Intro, all Shots, and Outro)
  - `episodes/<episode_id>/quality_report.md` (and `reports/quality_report.md`)

### Execution Steps

1. **Run Automated Technical & A/V Inspector**:
   - Execute `python -m studio.cli qa-check <episode_id>` to generate `reports/qa_metrics.json`, extract representative PNG frames per shot, and build `preview/contact_sheet.png`.
2. **Invoke `independent-reviewer` Subagent**:
   - Have `independent-reviewer` audit all 7 dimensions in [review_checklist.md](./references/review_checklist.md), open the extracted frames visually and write `quality_report.md`. For cinematic shots revisit the storyboard’s decisive beats in the assembled video. A single sample per shot can miss the reveal or impact. If independent review is unavailable, label the work a self-check.
3. **Auto-Fix & Re-Verify Loop (Stage 13)**:
   - If `quality_report.md` or `qa_metrics.json` flags any defect (e.g., clipped audio, occluded text, scientific imprecision, black frame, duration mismatch):
     - Fix only the affected script/shot/mix configuration.
     - Re-render only the impacted shot (`render-shot`) and re-run Stages 10–12 until every check passes!

### Quality Checklist

- [ ] `qa_metrics.json` confirms `1920x1080`, `30 fps`, `H.264`, `AAC`, no blank samples, no clipping in the mix, and duration within spec.
- [ ] `independent-reviewer` visually inspected extracted keyframes and verified scientific accuracy, subtitle legibility, and shot continuity.
- [ ] `quality_report.md` records the actual independent verdict, evidence, open defects and provider usage. A failed review identifies the affected shot and how to verify its repair.

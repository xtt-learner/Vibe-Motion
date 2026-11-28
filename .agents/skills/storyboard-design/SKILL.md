---
name: storyboard-design
description: >-
  Executes Stage 4 (Storyboard Design) and Stage 5 (Visual Asset Planning) to
  split Chinese narration into deterministic Manim and Blender shots with exact
  visual specs, camera choreography, formulas, and storyboard.yaml validation.
---

# Storyboard Design & Asset Planning Skill

Converts `narration.md` into a validated `storyboard.yaml` (**Stage 4**) and concrete per-engine asset manifest `storyboard/asset_plan.json` (**Stage 5**).

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/episode_config.yaml`
  - `episodes/<episode_id>/narration.md`
  - `episodes/<episode_id>/research/claims_ledger.yaml`
- **Outputs**:
  - `episodes/<episode_id>/storyboard.yaml` (canonical shot list validated by Pydantic schema `StoryboardSpec`)
  - `episodes/<episode_id>/storyboard/asset_plan.json` (Stage 5 resolved script paths, render outputs, formulas, and dependencies)

## Execution Steps

1. **Split Narration into Cohesive Visual Shots**:
   - Keep each shot between **4.0s and 12.0s** (for short 20–30s tests: 4–5 shots of 4.5s–6.5s each).
   - Assign `engine: manim` for 2D coordinate frames, vector/matrix algebra, equations, and schematic diagrams.
   - Assign `engine: blender` for 3D Gaussian ellipsoids, volumetric translucency, point clouds, meshes, and 3D orbital camera motion.
   - **Never** assign generative AI video models.
2. **Author `storyboard.yaml`**:
   - Follow [storyboard_schema.yaml](./references/storyboard_schema.yaml) strictly.
   - Specify `shot_id`, `chapter`, `engine`, `duration_sec`, `narration`, `claim_ids`, `visual_goal`, `elements`, `camera`, `formula_latex` (optional), `callout_label` (optional), and `sfx_cue` (optional).
3. **Validate & Generate Asset Plan (Stage 5)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 5` to validate `storyboard.yaml` against `studio.models.StoryboardSpec` and emit `storyboard/asset_plan.json`.

## Quality Checklist

- [ ] `storyboard.yaml` passes `StoryboardSpec` schema validation with zero errors.
- [ ] Total shot duration + intro/outro falls within the episode's target duration window.
- [ ] Every formula variable color matches the visual design system (`#38BDF8`, `#F59E0B`, `#A78BFA`, `#34D399`).
- [ ] Bottom `160px` of the 1920×1080 frame is kept clear for synchronized Chinese subtitles.

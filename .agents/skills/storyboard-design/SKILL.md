---
name: storyboard-design
description: Use when planning Stage 4 storyboards or Stage 5 assets for Manim and Blender, including narrated explainers, silent CG studies and continuous camera moves.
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

## Cinematic Blender shots

Follow [CG art direction](../produce-blender-cg/references/art-direction.md) at the planning step. Put the primary event, reading order, protected detail and a visible failure in `visual_goal`. Put changes in framing and the reason for each move in `camera`. Use the existing [ShotSpec fields](../../../studio/models.py). Put checkpoints in `blender_cg.overrides.still.frames` at the key actions, within the shot's source frame count.

For an explicitly silent continuous take, preserve the requested length as one shot within schema limits. Use `narration: ""` and document the silent intent in the required `narration.md`. For an explicitly unwrapped shot set `intro.enabled` and `outro.enabled` to false in the storyboard and retain their required text fields. Set `video.subtitle_mode: none` in the episode config when subtitles are excluded. A silent Stage 7 asset can stop before the audio and master stages. Example shot entry for an 18 second take at 30 fps with a still-only review:

```yaml
- shot_id: s01
  chapter: Crossing
  engine: blender
  script_path: blender/s01.py
  duration_sec: 18
  narration: ""
  claim_ids: []
  visual_goal: The sand wall reads first. A bent walker gives scale. Losing the figure before the wall reaches the ridge spoils the reveal.
  camera: Hold the ridge line wide at 28 mm, drift sideways to separate the walker from the rocks, then let the advancing edge cover the lens.
  blender_cg:
    preset: still
    overrides:
      still: {frames: [68, 310, 497]}
```

## Execution Steps

1. **Split Narration into Cohesive Visual Shots**:
   - For narrated explainers, typically allow **4–12 seconds** per shot. Honor requested continuous takes.
   - Assign `engine: manim` for 2D coordinate frames, vector/matrix algebra, equations, and schematic diagrams.
   - Assign `engine: blender` for 3D Gaussian ellipsoids, volumetric translucency, point clouds, meshes, and 3D orbital camera motion.
   - **Never** assign generative AI video models.
2. **Author `storyboard.yaml`**:
   - Use the [narrated example](./references/storyboard_schema.yaml) and validate with `studio.models.StoryboardSpec`.
   - Specify `shot_id`, `chapter`, `engine`, `script_path`, `duration_sec`, `narration`, `claim_ids`, `visual_goal`, `camera`, `formula_latex` (optional), `callout_label` (optional), and `sfx_cue` (optional).
3. **Validate & Generate Asset Plan (Stage 5)**:
   - After Stage 3, run `python -m studio.cli run-stage <episode_id> --stage 4` followed by `python -m studio.cli run-stage <episode_id> --stage 5` to validate `storyboard.yaml` against `studio.models.StoryboardSpec` and emit `storyboard/asset_plan.json`.

## Quality Checklist

- [ ] `storyboard.yaml` passes `StoryboardSpec` schema validation with zero errors.
- [ ] Total shot duration + intro/outro falls within the episode's target duration window.
- [ ] Every formula variable color matches the visual design system (`#38BDF8`, `#F59E0B`, `#A78BFA`, `#34D399`).
- [ ] For subtitled work, keep critical action clear of the bottom `160px` at 1080p.

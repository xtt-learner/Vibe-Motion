---
name: manim-animation
description: >-
  Executes Stage 6 (Manim Animation) to author and render 2D/2.5D mathematical
  visualizations, coordinate frames, dynamic equations, and geometric diagrams
  at 1920x1080 30fps using Manim Community Edition.
---

# Manim Animation Skill

Authors deterministic Manim scripts in `episodes/<episode_id>/manim/` and renders verified per-shot MP4 clips into `episodes/<episode_id>/manim/renders/<shot_id>.mp4`.

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/storyboard.yaml` (all shots with `engine: manim`)
  - `episodes/<episode_id>/storyboard/asset_plan.json`
- **Outputs**:
  - `episodes/<episode_id>/manim/<shot_id>_scene.py` (Manim Community Edition source code)
  - `episodes/<episode_id>/manim/renders/<shot_id>.mp4` (1920×1080, 30 FPS, H.264 video clip)

## Execution Steps

1. **Import Studio Visual Theme**:
   - Reference [manim_studio_theme.py](./references/manim_studio_theme.py) or `from studio.manim_theme import *` so background `#0B0F19`, axis colors, typography, and safe-margin helpers are consistent across every episode.
2. **Write Shot Scene Class**:
   - Name the class exactly as `scene_name` in `storyboard.yaml`.
   - Ensure total animation `run_time` + `self.wait(...)` equals or slightly exceeds `shot.duration_sec` (exact trimming/hold is reconciled with TTS duration in Stage 10).
   - Keep all critical equations and diagrams above `y = -2.6` in Manim coordinates (`[-7.1, 7.1] x [-4.0, 4.0]`) so the bottom `160px` subtitle zone stays clean.
   - For Chinese text inside Manim, use `Text(..., font="Microsoft YaHei")` and for math use `MathTex(...)` (powered by TeX Live `pdflatex` + `dvisvgm`).
3. **Render & Auto-Verify (Stage 6)**:
   - Render all dirty/unrendered Manim shots via:
     `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 6`
   - Or re-render a single shot during iteration:
     `.\.venv\Scripts\python.exe -m studio.cli render-shot <episode_id> --shot <shot_id>`

## Quality Checklist

- [ ] Background color is `#0B0F19` (`STUDIO_BG`).
- [ ] Zero LaTeX compilation errors or overlapping labels.
- [ ] Rendered MP4 is `1920x1080` at `30` FPS and passes non-black frame check.
- [ ] Completed shots with unchanged script hashes are automatically skipped on re-runs.

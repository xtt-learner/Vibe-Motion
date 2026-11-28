---
name: remotion-editing
description: >-
  Executes Stage 10 (Remotion Editing) and Stage 11 (FFmpeg Rendering) to
  composite Intro, Chapter Pills, Manim/Blender shot videos, formula callouts,
  synced Chinese subtitles, and Outro, followed by FFmpeg audio mixing and MP4
  mastering.
---

# Remotion Editing & FFmpeg Mastering Skill

Composites all rendered shots and typography overlays in the standalone `remotion/` Node.js project (**Stage 10**) and mixes narration, BGM, and SFX into the broadcast-ready MP4 via FFmpeg (**Stage 11**).

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/storyboard.yaml`
  - `episodes/<episode_id>/audio/timeline.json`
  - `episodes/<episode_id>/manim/renders/*.mp4` & `episodes/<episode_id>/blender/renders/*.mp4`
  - `episodes/<episode_id>/audio/tts/*.wav`, `bgm.wav`, `sfx/*.wav`
- **Outputs**:
  - `episodes/<episode_id>/remotion/props.json` (serialized Remotion input props)
  - `episodes/<episode_id>/remotion/visual_master.mp4` (1920×1080 @ 30fps composited visual track)
  - `episodes/<episode_id>/audio/master_mix.wav` (ducked & loudness-normalized stereo mix)
  - `episodes/<episode_id>/output/<episode_id>_final.mp4` (final deliverable H.264 + AAC MP4)

## Execution Steps

1. **Stage Assets & Build Remotion Props**:
   - Follow [timeline_contract.md](./references/timeline_contract.md).
   - Stage 10 copies/stages per-shot MP4s into `remotion/public/episodes/<episode_id>/` (cleanly isolated per episode) and writes `episodes/<episode_id>/remotion/props.json`.
2. **Render Visual Master in Remotion (Stage 10)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 10` (if Windows sandbox blocks headless Chromium launch, invoke with `BypassSandbox: true`).
3. **Mix Audio & Export Final MP4 in FFmpeg (Stage 11)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 11`

## Quality Checklist

- [ ] Unified Intro Sting and Outro Citation Card rendered cleanly.
- [ ] Shot transitions never clip spoken syllables (`shot_frames >= ceil(tts_duration * 30)`).
- [ ] Bilingual stacked subtitles (English transcript on top, Simplified Chinese translation underneath) are legible, centered at the bottom with dark translucent pill backdrop, and frame-synced to English speech.
- [ ] Final MP4 plays smoothly in standard media players (`yuv420p`, `H.264`, `AAC`, `+faststart`).

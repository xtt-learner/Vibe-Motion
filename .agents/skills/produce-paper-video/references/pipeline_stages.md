# 14-Stage Production Pipeline Reference

| Stage | Name | Primary Owner | Required Inputs | Verified Outputs |
| :---: | :--- | :--- | :--- | :--- |
| 1 | Paper Research | `paper-researcher` | `episode_config.yaml` | `research_report.md`, `research/claims_ledger.yaml` |
| 2 | Scientific Fact Checking | `studio.factcheck` | `research_report.md`, `claims_ledger.yaml` | `reports/factcheck_report.json` |
| 3 | Story & Script Generation | `script-storyboard-writer` | `research_report.md`, `claims_ledger.yaml` | `narration.md` |
| 4 | Storyboard Design | `script-storyboard-writer` | `narration.md` | `storyboard.yaml` |
| 5 | Visual Asset Planning | `studio.assets_planner` | `storyboard.yaml` | `storyboard/asset_plan.json` |
| 6 | Manim Animation | `animation-director` | `storyboard.yaml`, `manim/*.py` | `manim/renders/<shot_id>.mp4` |
| 7 | Blender Animation | `animation-director` | `storyboard.yaml`, `blender/*.py` | `blender/renders/<shot_id>.mp4` |
| 8 | Voice Generation | `audio-video-editor` | `storyboard.yaml`, `.env` | `audio/tts/<shot_id>.wav` |
| 9 | Background Music & SFX | `audio-video-editor` | `storyboard.yaml`, `audio/tts/*.wav` | `audio/bgm.wav`, `audio/sfx/*.wav`, `audio/timeline.json`, `remotion/subtitles.srt` |
| 10 | Remotion Editing | `audio-video-editor` | Shot MP4s, `timeline.json` | `remotion/props.json`, `remotion/visual_master.mp4` |
| 11 | FFmpeg Rendering | `audio-video-editor` | `visual_master.mp4`, audio tracks | `audio/master_mix.wav`, `output/<id>_final.mp4` |
| 12 | Independent Quality Review | `independent-reviewer` | `<id>_final.mp4`, all episode docs | `reports/qa_metrics.json`, `preview/frames/*.png`, `quality_report.md` |
| 13 | Automatic Fix & Re-render | `producer-agent` | `quality_report.md` | Updated shot/mix + refreshed `quality_report.md` |
| 14 | Final Delivery | `producer-agent` | Verified `PASS` report & MP4 | `reports/delivery_manifest.json`, finalized `production_log.md` |

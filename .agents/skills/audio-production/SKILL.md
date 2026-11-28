---
name: audio-production
description: >-
  Executes Stage 8 (Voice Generation) and Stage 9 (Background Music & SFX) via
  swappable Provider Adapters, enforcing API budget guardrails and computing
  frame-accurate audio & subtitle timelines.
---

# Audio Production Skill

Generates English narration (`TTSProvider`), licensed background music (`MusicProvider`), and sound effects (`SFXProvider`) for `episodes/<episode_id>/`, producing frame-accurate bilingual (EN top + ZH bottom) timing cues.

## Inputs & Outputs

- **Inputs**:
  - `episodes/<episode_id>/storyboard.yaml`
  - `.env` (provider selection, API keys, `ALLOW_PAID_APIS`, `MAX_EPISODE_BUDGET_USD`)
- **Outputs**:
  - `episodes/<episode_id>/audio/tts/<shot_id>.wav` (mono/stereo 48kHz WAV per shot)
  - `episodes/<episode_id>/audio/bgm.wav` (licensed or synthesized ambient score)
  - `episodes/<episode_id>/audio/sfx/<cue_name>.wav` (transition/callout SFX)
  - `episodes/<episode_id>/audio/audio_manifest.json` (provider metadata, exact durations, cost audit, local-fallback disclosure)
  - `episodes/<episode_id>/audio/timeline.json` & `episodes/<episode_id>/remotion/subtitles.srt`

## Execution Steps

1. **Check Provider & Budget Configuration**:
   - Inspect `.env` and [audio_spec.md](./references/audio_spec.md).
   - Default safe offline/free stack (`ALLOW_PAID_APIS=false`):
     - `TTS_PROVIDER=windows_sapi` (offline Chinese SAPI5 voice) or `edge_tts` (free neural Chinese voice when network enabled)
     - `MUSIC_PROVIDER=procedural_ambient` or `local_library` (`assets/music_library/`)
     - `SFX_PROVIDER=procedural_sfx` or `local_library` (`assets/sfx_library/`)
   - Paid cloud providers (`openai`, `elevenlabs`, `azure`) automatically trigger `BudgetGuard` and require explicit user confirmation (`ALLOW_PAID_APIS=true`).
2. **Synthesize Voiceover (Stage 8)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 8`
3. **Generate/Select BGM & SFX and Lock Timeline (Stage 9)**:
   - Run `.\.venv\Scripts\python.exe -m studio.cli run-stage <episode_id> --stage 9`

## Quality Checklist

- [ ] Zero unapproved paid API calls executed.
- [ ] Every shot in `storyboard.yaml` has a clean, non-silent `.wav` narration file.
- [ ] `audio_manifest.json` truthfully records whether each asset came from an external API or local test/offline synthesis.
- [ ] `timeline.json` and `subtitles.srt` match actual WAV durations to millisecond/frame precision.

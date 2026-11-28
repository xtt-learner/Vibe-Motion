# Audio Provider & Mastering Specification

## Supported Providers

| Modality | Provider Key | Type | Cost / Auth | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **TTS** | `windows_sapi` | Local Offline | Free / Built-in | Uses Windows SAPI5 Chinese voice (`Microsoft Huihui Desktop`). Works 100% offline. |
| **TTS** | `edge_tts` | Online Free | Free / No Key | Microsoft Edge neural `zh-CN-YunxiNeural` / `zh-CN-XiaoxiaoNeural`. Requires network. |
| **TTS** | `openai` | Official API | Paid (`OPENAI_API_KEY`) | Guarded by `ALLOW_PAID_APIS=true` & `MAX_EPISODE_BUDGET_USD`. |
| **TTS** | `elevenlabs` | Official API | Paid (`ELEVENLABS_API_KEY`) | Guarded by `ALLOW_PAID_APIS=true` & `MAX_EPISODE_BUDGET_USD`. |
| **Music** | `local_library` | Local Licensed | Free / Studio CC0 | Selects from `assets/music_library/` with verified license manifest. |
| **Music** | `procedural_ambient` | Local Synth | Free / 100% Original | Generates warm 3b1b-inspired harmonic pad & arpeggio score matched to episode duration. |
| **Music** | `custom_file` | User Supplied | User Licensed | Uses user-provided audio path (`CUSTOM_BGM_PATH`). |
| **SFX** | `procedural_sfx` | Local Synth | Free / 100% Original | Synthesizes clean geometric `whoosh_soft`, `chime_focus`, `pop_spawn`, `pulse_complete`. |
| **SFX** | `local_library` | Local Licensed | Free / Studio CC0 | Loads curated WAVs from `assets/sfx_library/`. |

## Loudness & Mix Targets (FFmpeg Stage 11)

- **Integrated Loudness**: `-16.0 LUFS` (±1.5 LU)
- **True Peak**: `<= -1.0 dBTP` (zero digital clipping)
- **BGM Ducking**: `-19 dB` relative gain under active speech, `1.2s` fade-in at episode start, `1.8s` fade-out at episode end.

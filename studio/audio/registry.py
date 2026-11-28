"""Audio Provider Registry & Stage 8 (TTS) / Stage 9 (Music, SFX & Timeline) runners."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import yaml

from studio.audio.base import BudgetGuard, MusicProvider, SFXProvider, TTSProvider, wav_duration_and_rate
from studio.audio.music_providers import (
    CustomFileMusicProvider,
    LocalLibraryMusicProvider,
    ProceduralAmbientMusicProvider,
)
from studio.audio.sfx_providers import LocalLibrarySFXProvider, ProceduralSFXProvider
from studio.audio.tts_providers import (
    AzureSpeechTTSProvider,
    EdgeTTSProvider,
    ElevenLabsTTSProvider,
    OpenAITTSProvider,
    WindowsSAPITTSProvider,
)
from studio.config import StudioConfig, get_config
from studio.episode import EpisodeWorkspace
from studio.models import StoryboardSpec
from studio.subtitles import build_cues_for_shot, write_srt


def create_tts_provider(cfg: StudioConfig) -> TTSProvider:
    key = cfg.tts_provider.lower()
    if key == "windows_sapi":
        return WindowsSAPITTSProvider(preferred_voice=cfg.tts_voice_en, ffmpeg_bin=cfg.ffmpeg_bin)
    if key == "edge_tts":
        return EdgeTTSProvider(voice=cfg.edge_tts_voice_en, ffmpeg_bin=cfg.ffmpeg_bin)
    if key == "openai":
        return OpenAITTSProvider(ffmpeg_bin=cfg.ffmpeg_bin)
    if key == "elevenlabs":
        return ElevenLabsTTSProvider(ffmpeg_bin=cfg.ffmpeg_bin)
    if key == "azure":
        return AzureSpeechTTSProvider(ffmpeg_bin=cfg.ffmpeg_bin)
    raise ValueError(f"Unsupported TTS_PROVIDER='{cfg.tts_provider}'")


def create_music_provider(cfg: StudioConfig) -> MusicProvider:
    key = cfg.music_provider.lower()
    if key == "local_library":
        return LocalLibraryMusicProvider(cfg.assets_dir / "music_library", ffmpeg_bin=cfg.ffmpeg_bin)
    if key == "procedural_ambient":
        return ProceduralAmbientMusicProvider()
    if key == "custom_file":
        return CustomFileMusicProvider(cfg.custom_bgm_path, ffmpeg_bin=cfg.ffmpeg_bin)
    raise ValueError(f"Unsupported MUSIC_PROVIDER='{cfg.music_provider}'")


def create_sfx_provider(cfg: StudioConfig) -> SFXProvider:
    key = cfg.sfx_provider.lower()
    if key == "local_library":
        return LocalLibrarySFXProvider(cfg.assets_dir / "sfx_library")
    if key == "procedural_sfx":
        return ProceduralSFXProvider()
    raise ValueError(f"Unsupported SFX_PROVIDER='{cfg.sfx_provider}'")


def run_voice_stage(ep: EpisodeWorkspace, force: bool = False, cfg: StudioConfig | None = None) -> dict:
    """Stage 8: Generate Chinese narration WAVs per shot."""
    cfg = cfg or ep.cfg
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    guard = BudgetGuard(cfg.allow_paid_apis, cfg.max_episode_budget_usd)
    tts = create_tts_provider(cfg)

    tts_records = []
    for shot in sb.shots:
        out_wav = ep.root / "audio" / "tts" / f"{shot.shot_id}.wav"
        text_hash = hashlib.sha256(f"{tts.name}:{shot.narration}".encode("utf-8")).hexdigest()

        if not force and ep.is_shot_up_to_date(shot.shot_id, "tts", text_hash, out_wav):
            dur, sr = wav_duration_and_rate(out_wav)
            rec = {
                "shot_id": shot.shot_id,
                "skipped": True,
                "provider_name": tts.name,
                "is_paid_external_api": tts.is_paid,
                "is_local_or_test_asset": not tts.is_paid,
                "output_path": str(out_wav),
                "duration_sec": round(dur, 3),
                "sample_rate": sr,
            }
        else:
            res = tts.synthesize(shot.narration, out_wav, guard)
            rec = {"shot_id": shot.shot_id, "skipped": False, **res.to_dict()}
            ep.record_shot_artifact(shot.shot_id, "tts", text_hash, out_wav, meta=rec)
        tts_records.append(rec)

    voice_summary = {
        "provider": tts.name,
        "spent_usd": round(guard.spent_usd, 4),
        "shots": tts_records,
    }
    (ep.root / "audio" / "tts_manifest.json").write_text(
        json.dumps(voice_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return voice_summary


def run_music_and_timeline_stage(ep: EpisodeWorkspace, cfg: StudioConfig | None = None) -> dict:
    """Stage 9: Lock exact shot & subtitle timeline from TTS durations, then generate BGM & SFX."""
    cfg = cfg or ep.cfg
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    guard = BudgetGuard(cfg.allow_paid_apis, cfg.max_episode_budget_usd)
    music_prov = create_music_provider(cfg)
    sfx_prov = create_sfx_provider(cfg)

    fps = sb.fps
    intro_frames = int(round(sb.intro.duration_sec * fps)) if sb.intro.enabled else 0
    outro_frames = int(round(sb.outro.duration_sec * fps)) if sb.outro.enabled else 0

    cursor_frame = intro_frames
    shot_timings = []
    sfx_events = []
    sfx_assets: dict[str, dict] = {}

    for shot in sb.shots:
        tts_wav = ep.root / "audio" / "tts" / f"{shot.shot_id}.wav"
        if not tts_wav.exists():
            raise FileNotFoundError(f"Missing TTS WAV for shot {shot.shot_id}: {tts_wav}. Run Stage 8 first.")
        tts_dur, _ = wav_duration_and_rate(tts_wav)

        # Ensure shot duration comfortably accommodates spoken audio + 0.20s breathing room
        effective_sec = max(shot.duration_sec, tts_dur + 0.20)
        shot_frames = int(math.ceil(effective_sec * fps))
        effective_sec = shot_frames / float(fps)

        cues = build_cues_for_shot(
            shot.narration,
            tts_dur,
            narration_zh=shot.narration_zh,
            fps=fps,
            lead_in_frames=3,
        )

        if shot.sfx_cue:
            sfx_wav = ep.root / "audio" / "sfx" / f"{shot.sfx_cue}.wav"
            if shot.sfx_cue not in sfx_assets:
                sfx_res = sfx_prov.provide_sfx(shot.sfx_cue, sfx_wav, guard)
                sfx_assets[shot.sfx_cue] = sfx_res.to_dict()
            sfx_events.append(
                {
                    "shot_id": shot.shot_id,
                    "cue_name": shot.sfx_cue,
                    "wav_path": str(sfx_wav),
                    "start_sec": round(cursor_frame / float(fps), 3),
                }
            )

        shot_timings.append(
            {
                "shot_id": shot.shot_id,
                "chapter": shot.chapter,
                "engine": shot.engine,
                "start_frame": cursor_frame,
                "duration_in_frames": shot_frames,
                "start_sec": round(cursor_frame / float(fps), 3),
                "duration_sec": round(effective_sec, 3),
                "tts_wav": str(tts_wav),
                "tts_duration_sec": round(tts_dur, 3),
                "voice_offset_sec": round((cursor_frame + 3) / float(fps), 3),
                "narration": shot.narration,
                "narration_zh": shot.narration_zh,
                "callout_label": shot.callout_label,
                "cues": cues,
            }
        )
        cursor_frame += shot_frames

    total_frames = cursor_frame + outro_frames
    total_duration_sec = total_frames / float(fps)

    bgm_wav = ep.root / "audio" / "bgm.wav"
    bgm_res = music_prov.provide_bgm(total_duration_sec, bgm_wav, guard)

    timeline = {
        "episode_id": ep.episode_id,
        "fps": fps,
        "width": sb.width,
        "height": sb.height,
        "intro_frames": intro_frames,
        "outro_frames": outro_frames,
        "total_frames": total_frames,
        "total_duration_sec": round(total_duration_sec, 3),
        "bgm_wav": str(bgm_wav),
        "shots": shot_timings,
        "sfx_events": sfx_events,
    }
    timeline_path = ep.root / "audio" / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    srt_path = ep.root / "remotion" / "subtitles.srt"
    write_srt(shot_timings, fps=fps, output_srt=srt_path)

    tts_manifest_path = ep.root / "audio" / "tts_manifest.json"
    tts_manifest = (
        json.loads(tts_manifest_path.read_text(encoding="utf-8"))
        if tts_manifest_path.exists()
        else {}
    )

    audio_manifest = {
        "episode_id": ep.episode_id,
        "paid_api_used": bool(bgm_res.is_paid_external_api or any(v.get("is_paid_external_api") for v in sfx_assets.values()) or any(s.get("is_paid_external_api") for s in tts_manifest.get("shots", []))),
        "disclosure": (
            "All audio tracks generated using local/offline/CC0 studio providers (zero paid external APIs invoked)."
            if not cfg.allow_paid_apis
            else "External APIs authorized per .env."
        ),
        "tts": tts_manifest,
        "bgm": bgm_res.to_dict(),
        "sfx": sfx_assets,
        "total_duration_sec": round(total_duration_sec, 3),
    }
    (ep.root / "audio" / "audio_manifest.json").write_text(
        json.dumps(audio_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"total_duration_sec": round(total_duration_sec, 3), "total_frames": total_frames, "bgm": bgm_res.provider_name}

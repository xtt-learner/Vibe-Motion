"""Stage 11: Deterministic multi-track audio mixing (ducking, LUFS loudness) & FFmpeg final export."""
from __future__ import annotations

import json
import subprocess
import wave
import numpy as np
from scipy.signal import fftconvolve
from pathlib import Path

from studio.config import StudioConfig
from studio.episode import EpisodeWorkspace
from studio.manim_runner import probe_video_stream


def _read_wav_stereo_48k(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        sw = wf.getsampwidth()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if sw != 2:
        raise ValueError(f"Expected 16-bit PCM WAV at {path}, got sampwidth={sw}")
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch == 1:
        arr = np.stack([arr, arr], axis=-1)
    else:
        arr = arr.reshape(-1, ch)[:, :2]
    if sr != 48000:
        # Linear resample fallback if needed
        target_len = int(round(arr.shape[0] * 48000.0 / sr))
        x_old = np.linspace(0.0, 1.0, arr.shape[0], endpoint=False)
        x_new = np.linspace(0.0, 1.0, target_len, endpoint=False)
        arr = np.stack(
            [np.interp(x_new, x_old, arr[:, 0]), np.interp(x_new, x_old, arr[:, 1])],
            axis=-1,
        )
    return arr


def _write_wav_stereo_48k(path: Path, stereo: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm16 = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        wf.writeframes(pcm16.tobytes())


def run_ffmpeg_stage(ep: EpisodeWorkspace, cfg: StudioConfig | None = None) -> dict:
    cfg = cfg or ep.cfg
    if not cfg.ffmpeg_bin:
        raise RuntimeError("FFmpeg not found. Set STUDIO_FFMPEG_BIN in .env.")

    timeline = json.loads((ep.root / "audio" / "timeline.json").read_text(encoding="utf-8"))
    visual_master = ep.root / "remotion" / "visual_master.mp4"
    if not visual_master.exists():
        raise FileNotFoundError(f"Missing {visual_master}. Complete Stage 10 first.")

    sr = 48000
    total_sec = float(timeline["total_duration_sec"])
    n_samples = int(round(total_sec * sr))

    voice_bus = np.zeros((n_samples, 2), dtype=np.float64)
    voice_envelope = np.zeros(n_samples, dtype=np.float64)

    for st in timeline["shots"]:
        wav_path = Path(st["tts_wav"])
        clip = _read_wav_stereo_48k(wav_path)
        # Normalize individual TTS utterance to consistent RMS (~ -18 dBFS) with soft peak ceiling
        rms = float(np.sqrt(np.mean(clip**2)) + 1e-8)
        clip = clip * min(2.8, 0.135 / rms)
        start_idx = int(round(float(st["voice_offset_sec"]) * sr))
        end_idx = min(n_samples, start_idx + clip.shape[0])
        if end_idx > start_idx:
            voice_bus[start_idx:end_idx] += clip[: end_idx - start_idx]
            # Mark active speech window (+0.25s smooth ducking ramp)
            duck_i0 = max(0, start_idx - int(0.18 * sr))
            duck_i1 = min(n_samples, end_idx + int(0.25 * sr))
            voice_envelope[duck_i0:duck_i1] = 1.0

    # Smooth ducking envelope via O(N log N) FFT convolution (milliseconds even on 10-min episodes)
    win = int(0.22 * sr)
    kernel = np.hanning(win)
    kernel /= kernel.sum()
    smooth_duck = fftconvolve(voice_envelope, kernel, mode="same")
    # BGM gain: 0.34 (-9.4 dB) in intro/outro, ducked to 0.11 (-19.2 dB) under Chinese narration
    bgm_gain = 0.34 - (0.34 - 0.11) * np.clip(smooth_duck, 0.0, 1.0)

    bgm_bus = np.zeros((n_samples, 2), dtype=np.float64)
    bgm_path = Path(timeline["bgm_wav"])
    if bgm_path.exists():
        bgm_clip = _read_wav_stereo_48k(bgm_path)
        usable = min(n_samples, bgm_clip.shape[0])
        bgm_bus[:usable] = bgm_clip[:usable] * bgm_gain[:usable, None]

    sfx_bus = np.zeros((n_samples, 2), dtype=np.float64)
    for ev in timeline.get("sfx_events", []):
        p = Path(ev["wav_path"])
        if p.exists():
            sfx_clip = _read_wav_stereo_48k(p) * 0.18  # subtle -15 dB accent
            i0 = int(round(float(ev["start_sec"]) * sr))
            i1 = min(n_samples, i0 + sfx_clip.shape[0])
            if i1 > i0:
                sfx_bus[i0:i1] += sfx_clip[: i1 - i0]

    premix = voice_bus + bgm_bus + sfx_bus
    # Soft-knee limiter safety ceiling before FFmpeg loudnorm
    peak = float(np.max(np.abs(premix)) + 1e-8)
    if peak > 0.85:
        premix = np.tanh(premix / 0.85) * 0.85

    premix_wav = ep.root / "audio" / "premix_raw.wav"
    master_wav = ep.root / "audio" / "master_mix.wav"
    _write_wav_stereo_48k(premix_wav, premix)

    # Broadcast EBU R128 loudness normalization (-16 LUFS, TP -1.5 dBTP) + master fades
    fade_out_st = max(0.5, total_sec - 1.2)
    norm_cmd = [
        cfg.ffmpeg_bin,
        "-nostdin",
        "-y",
        "-i",
        str(premix_wav),
        "-af",
        f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_st:.3f}:d=1.2",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(master_wav),
    ]
    subprocess.run(norm_cmd, check=True, stdin=subprocess.DEVNULL, capture_output=True)

    final_mp4 = ep.root / "output" / f"{ep.episode_id}_final.mp4"
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    mux_cmd = [
        cfg.ffmpeg_bin,
        "-nostdin",
        "-y",
        "-i",
        str(visual_master),
        "-i",
        str(master_wav),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-shortest",
        "-movflags",
        "+faststart",
        str(final_mp4),
    ]
    subprocess.run(mux_cmd, check=True, stdin=subprocess.DEVNULL, capture_output=True)

    meta = probe_video_stream(final_mp4, cfg)
    return {"final_mp4": str(final_mp4), "master_audio": str(master_wav), **meta}

"""Stage 12: Automated A/V Technical Inspector, Keyframe Extractor & Contact Sheet Builder."""
from __future__ import annotations

import json
import re
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path

from studio.config import StudioConfig
from studio.episode import EpisodeWorkspace


def _measure_wav_levels(wav_path: Path) -> dict:
    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        ch = wf.getnchannels()
        sr = wf.getframerate()
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    peak = float(np.max(np.abs(arr)) + 1e-12)
    rms = float(np.sqrt(np.mean(arr**2)) + 1e-12)
    clipped_samples = int(np.sum(np.abs(arr) >= 0.998))
    return {
        "sample_rate": sr,
        "channels": ch,
        "peak_dbfs": round(20.0 * float(np.log10(peak)), 2),
        "rms_dbfs": round(20.0 * float(np.log10(rms)), 2),
        "clipped_samples": clipped_samples,
        "has_clipping": clipped_samples > 0 or (20.0 * float(np.log10(peak)) > -0.2),
    }


def _measure_ebur128(mp4_path: Path, ffmpeg_bin: str) -> dict:
    cmd = [
        ffmpeg_bin,
        "-nostdin",
        "-nostats",
        "-i",
        str(mp4_path),
        "-filter_complex",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stderr = proc.stderr or ""
    m_i = re.findall(r"I:\s*(-?\d+\.\d+)\s*LUFS", stderr)
    m_tp = re.findall(r"Peak:\s*(-?\d+\.\d+)\s*dBFS", stderr)
    return {
        "integrated_lufs": float(m_i[-1]) if m_i else None,
        "true_peak_dbfs": float(m_tp[-1]) if m_tp else None,
    }


def run_qa_inspection(ep: EpisodeWorkspace, cfg: StudioConfig | None = None) -> dict:
    cfg = cfg or ep.cfg
    if not cfg.ffmpeg_bin or not cfg.ffprobe_bin:
        raise RuntimeError("FFmpeg and FFprobe are required for QA inspection.")

    final_mp4 = ep.root / "output" / f"{ep.episode_id}_final.mp4"
    if not final_mp4.exists():
        raise FileNotFoundError(f"Missing final deliverable: {final_mp4}")

    probe_cmd = [
        cfg.ffprobe_bin,
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(final_mp4),
    ]
    probe_data = json.loads(subprocess.run(probe_cmd, capture_output=True, text=True, check=True).stdout)
    streams = probe_data.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = probe_data.get("format", {})

    duration_sec = float(fmt.get("duration", 0.0) or 0.0)
    width = int(v_stream.get("width", 0))
    height = int(v_stream.get("height", 0))
    fps_str = v_stream.get("r_frame_rate", "0/1")
    num, den = (int(x) for x in fps_str.split("/")) if "/" in fps_str else (int(fps_str), 1)
    fps_val = round(num / float(max(1, den)), 2)

    timeline = json.loads((ep.root / "audio" / "timeline.json").read_text(encoding="utf-8"))
    ep_cfg = ep.load_config()

    # Extract representative frames: Intro midpoint, each shot midpoint, Outro midpoint
    frames_dir = ep.root / "preview" / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    sample_points: list[tuple[str, float]] = []

    if timeline.get("intro_frames", 0) > 0:
        sample_points.append(("00_intro", (timeline["intro_frames"] * 0.5) / 30.0))
    for st in timeline["shots"]:
        mid_sec = float(st["start_sec"]) + float(st["duration_sec"]) * 0.55
        sample_points.append((f"shot_{st['shot_id']}", min(duration_sec - 0.1, mid_sec)))
    if timeline.get("outro_frames", 0) > 0:
        outro_mid = duration_sec - (timeline["outro_frames"] * 0.5) / 30.0
        sample_points.append(("99_outro", max(0.1, outro_mid)))

    extracted_frames: list[dict] = []
    for label, ts in sample_points:
        out_png = frames_dir / f"{label}.png"
        subprocess.run(
            [
                cfg.ffmpeg_bin,
                "-nostdin",
                "-y",
                "-ss",
                f"{ts:.3f}",
                "-i",
                str(final_mp4),
                "-frames:v",
                "1",
                str(out_png),
            ],
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
        )
        img = Image.open(out_png).convert("RGB")
        mean_luma = float(np.mean(np.asarray(img, dtype=np.float32)))
        extracted_frames.append(
            {
                "label": label,
                "timestamp_sec": round(ts, 2),
                "path": str(out_png),
                "mean_rgb_intensity": round(mean_luma, 2),
                "is_blank_or_black": mean_luma < 3.0,
            }
        )

    # Build 2-column contact sheet for quick visual audit
    thumb_w, thumb_h = 640, 360
    cols = 2
    rows = (len(extracted_frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (11, 15, 25))
    draw = ImageDraw.Draw(sheet)
    for idx, fr in enumerate(extracted_frames):
        r, c = divmod(idx, cols)
        im = Image.open(fr["path"]).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        sheet.paste(im, (c * thumb_w, r * thumb_h))
        draw.rectangle([c * thumb_w + 8, r * thumb_h + 8, c * thumb_w + 250, r * thumb_h + 34], fill=(9, 13, 24))
        draw.text((c * thumb_w + 14, r * thumb_h + 13), f"{fr['label']} @ {fr['timestamp_sec']}s", fill=(56, 189, 248))
    contact_sheet_path = ep.root / "preview" / "contact_sheet.png"
    sheet.save(contact_sheet_path)

    wav_levels = _measure_wav_levels(ep.root / "audio" / "master_mix.wav")
    loudness = _measure_ebur128(final_mp4, cfg.ffmpeg_bin)

    checks = {
        "resolution_1920x1080": (width == 1920 and height == 1080),
        "fps_30": abs(fps_val - 30.0) < 0.1,
        "video_codec_h264": v_stream.get("codec_name") == "h264",
        "audio_codec_aac": a_stream.get("codec_name") == "aac",
        "duration_in_target_window": (
            ep_cfg.video.min_duration_sec <= duration_sec <= ep_cfg.video.max_duration_sec
        ),
        "no_audio_clipping": not wav_levels["has_clipping"],
        "no_black_frames": not any(f["is_blank_or_black"] for f in extracted_frames),
        "subtitles_present": (ep.root / "remotion" / "subtitles.srt").exists(),
    }

    report = {
        "episode_id": ep.episode_id,
        "final_mp4": str(final_mp4),
        "file_size_mb": round(final_mp4.stat().st_size / (1024 * 1024), 2),
        "video": {
            "codec": v_stream.get("codec_name"),
            "pix_fmt": v_stream.get("pix_fmt"),
            "width": width,
            "height": height,
            "fps": fps_val,
            "duration_sec": round(duration_sec, 3),
        },
        "audio": {
            "codec": a_stream.get("codec_name"),
            **wav_levels,
            **loudness,
        },
        "contact_sheet": str(contact_sheet_path),
        "extracted_frames": extracted_frames,
        "checks": checks,
        "technical_pass": all(checks.values()),
    }
    out_json = ep.root / "reports" / "qa_metrics.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report

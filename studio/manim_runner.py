"""Stage 6: Manim 2D/Mathematical scene runner with checkpointing & FFprobe validation."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
import yaml

from studio.config import StudioConfig, get_config
from studio.episode import EpisodeWorkspace, file_sha256
from studio.models import ShotSpec, StoryboardSpec


def probe_video_stream(mp4_path: Path, cfg: StudioConfig) -> dict:
    if not mp4_path.exists() or mp4_path.stat().st_size < 1024:
        raise RuntimeError(f"Rendered video missing or empty: {mp4_path}")
    if not cfg.ffprobe_bin:
        return {"path": str(mp4_path), "size_bytes": mp4_path.stat().st_size}
    cmd = [
        cfg.ffprobe_bin,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,nb_frames:format=duration",
        "-of",
        "json",
        str(mp4_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    info = json.loads(proc.stdout)
    stream = (info.get("streams") or [{}])[0]
    fmt = info.get("format") or {}
    width = int(stream.get("width", 0))
    height = int(stream.get("height", 0))
    duration = float(fmt.get("duration", 0.0) or 0.0)
    if width != 1920 or height != 1080:
        raise RuntimeError(f"Invalid resolution {width}x{height} for {mp4_path} (expected 1920x1080)")
    if duration <= 0.2:
        raise RuntimeError(f"Invalid duration {duration}s for {mp4_path}")
    return {
        "codec": stream.get("codec_name"),
        "width": width,
        "height": height,
        "r_frame_rate": stream.get("r_frame_rate"),
        "duration_sec": round(duration, 3),
    }


def render_manim_shot(
    ep: EpisodeWorkspace,
    shot: ShotSpec,
    force: bool = False,
    cfg: StudioConfig | None = None,
) -> dict:
    cfg = cfg or ep.cfg
    script_path = ep.root / shot.script_path
    if not script_path.exists():
        raise FileNotFoundError(f"Manim script missing for shot {shot.shot_id}: {script_path}")

    out_mp4 = ep.root / "manim" / "renders" / f"{shot.shot_id}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    src_hash = file_sha256(script_path)

    if not force and ep.is_shot_up_to_date(shot.shot_id, "manim", src_hash, out_mp4):
        meta = probe_video_stream(out_mp4, cfg)
        return {"shot_id": shot.shot_id, "skipped": True, "output": str(out_mp4), **meta}

    media_dir = ep.root / "manim" / "_media_build" / shot.shot_id
    media_dir.mkdir(parents=True, exist_ok=True)

    env = cfg.build_runtime_env()
    # Ensure workspace root is importable for `from studio.manim_theme import ...`
    existing_py_path = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{cfg.workspace_root}{(';' if existing_py_path else '')}{existing_py_path}"
    )

    cmd = [
        cfg.python_bin,
        "-m",
        "manim",
        "render",
        "-qh",
        "--fps",
        "30",
        "-r",
        "1920,1080",
        "--format",
        "mp4",
        "--media_dir",
        str(media_dir),
        "-o",
        f"{shot.shot_id}.mp4",
        str(script_path),
        shot.scene_name,
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(cfg.workspace_root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        log_path = ep.root / "reports" / f"manim_{shot.shot_id}_error.log"
        log_path.write_text((proc.stdout or "") + "\n" + (proc.stderr or ""), encoding="utf-8")
        raise RuntimeError(
            f"Manim render failed for shot {shot.shot_id} (code {proc.returncode}). See {log_path}"
        )

    candidates = [
        p
        for p in media_dir.rglob(f"{shot.shot_id}.mp4")
        if "partial_movie_files" not in p.parts
    ]
    if not candidates:
        raise FileNotFoundError(f"Manim succeeded but {shot.shot_id}.mp4 not found under {media_dir}")

    shutil.copy2(candidates[0], out_mp4)
    meta = probe_video_stream(out_mp4, cfg)
    ep.record_shot_artifact(shot.shot_id, "manim", src_hash, out_mp4, meta=meta)
    return {"shot_id": shot.shot_id, "skipped": False, "output": str(out_mp4), **meta}


def run_manim_stage(
    ep: EpisodeWorkspace,
    shot_filter: str | None = None,
    force: bool = False,
) -> dict:
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    manim_shots = [
        s for s in sb.shots if s.engine == "manim" and (shot_filter is None or s.shot_id == shot_filter)
    ]
    rendered = [render_manim_shot(ep, s, force=force) for s in manim_shots]
    return {"count": len(rendered), "shots": rendered}

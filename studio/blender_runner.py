"""Stage 7: Blender headless 3D animation runner with checkpointing & FFprobe validation."""
from __future__ import annotations

import subprocess
from pathlib import Path
import yaml

from studio.config import StudioConfig
from studio.episode import EpisodeWorkspace, file_sha256
from studio.manim_runner import probe_video_stream
from studio.models import ShotSpec, StoryboardSpec


def render_blender_shot(
    ep: EpisodeWorkspace,
    shot: ShotSpec,
    force: bool = False,
    cfg: StudioConfig | None = None,
) -> dict:
    cfg = cfg or ep.cfg
    if not cfg.blender_bin:
        raise RuntimeError("Blender executable not configured or found. Set STUDIO_BLENDER_BIN in .env.")

    script_path = ep.root / shot.script_path
    if not script_path.exists():
        raise FileNotFoundError(f"Blender script missing for shot {shot.shot_id}: {script_path}")

    out_mp4 = ep.root / "blender" / "renders" / f"{shot.shot_id}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    src_hash = file_sha256(script_path)

    if not force and ep.is_shot_up_to_date(shot.shot_id, "blender", src_hash, out_mp4):
        meta = probe_video_stream(out_mp4, cfg)
        return {"shot_id": shot.shot_id, "skipped": True, "output": str(out_mp4), **meta}

    total_frames = max(30, int(round(shot.duration_sec * 30)))
    env = cfg.build_runtime_env()

    cmd = [
        cfg.blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(script_path),
        "--",
        "--output",
        str(out_mp4),
        "--frames",
        str(total_frames),
        "--fps",
        "30",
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
        log_path = ep.root / "reports" / f"blender_{shot.shot_id}_error.log"
        log_path.write_text((proc.stdout or "") + "\n" + (proc.stderr or ""), encoding="utf-8")
        hint = ""
        if proc.returncode == -1073741790:
            hint = " (Windows sandbox blocked Blender GPU/DLL init 0xC0000022; re-run stage 7 outside sandbox)."
        raise RuntimeError(
            f"Blender render failed for shot {shot.shot_id} (code {proc.returncode}){hint}. See {log_path}"
        )

    meta = probe_video_stream(out_mp4, cfg)
    ep.record_shot_artifact(shot.shot_id, "blender", src_hash, out_mp4, meta=meta)
    return {"shot_id": shot.shot_id, "skipped": False, "output": str(out_mp4), **meta}


def run_blender_stage(
    ep: EpisodeWorkspace,
    shot_filter: str | None = None,
    force: bool = False,
) -> dict:
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    blender_shots = [
        s for s in sb.shots if s.engine == "blender" and (shot_filter is None or s.shot_id == shot_filter)
    ]
    rendered = [render_blender_shot(ep, s, force=force) for s in blender_shots]
    return {"count": len(rendered), "shots": rendered}

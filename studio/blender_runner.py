"""Stage 7: Blender headless 3D animation runner with checkpointing & FFprobe validation."""
from __future__ import annotations

import subprocess
import hashlib
import json
import re
import time
from fractions import Fraction
from pathlib import Path
import yaml

from studio.config import StudioConfig
from studio.episode import EpisodeWorkspace, file_sha256
from studio.manim_runner import probe_video_stream
from studio.models import ShotSpec, StoryboardSpec
from studio.cg_config import resolve_cg_config, valid_png


def _read_cg_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write_cg_json(path: Path, data: dict) -> None:
    temporary = path.with_suffix(".partial.json")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def _record_cg_result(ep: EpisodeWorkspace, script: Path, result: dict) -> None:
    if ep.state_path.exists():
        ep.record_shot_artifact(script.stem, "cg_" + result["preset"], result["source_hash"],
                                Path(result["output"]), meta=result)


def _cg_paths(ep: EpisodeWorkspace, script: Path | None = None) -> Path | None:
    """Validate only the new entry point; preserve legacy EpisodeWorkspace behavior."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", ep.episode_id):
        raise ValueError("Episode ID must be a single directory name")
    root = ep.root.resolve()
    if root != ep.cfg.episodes_dir.resolve() / ep.episode_id:
        raise ValueError("Episode path escapes episodes directory")
    if script is None:
        return None
    script = script.resolve()
    library = Path(__file__).resolve().parent / "blender_cg"
    if not script.is_relative_to(root) and not script.is_relative_to(library):
        raise ValueError("CG script must be inside the selected episode or studio/blender_cg")
    if not script.is_file() or script.suffix != ".py":
        raise ValueError(f"CG script is not a Python file: {script}")
    return script


def _run_cg_blender(ep: EpisodeWorkspace, job_path: Path, log_path: Path) -> None:
    if not ep.cfg.blender_bin:
        raise RuntimeError("Set STUDIO_BLENDER_BIN to a Blender 4.4 executable")
    cmd = [ep.cfg.blender_bin, "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(Path(__file__).parent / "blender_cg" / "bootstrap.py"),
           "--", "--cg-config", str(job_path)]
    # Stream logs to disk rather than retaining thousands of frame lines in memory.
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.run(cmd, cwd=str(ep.cfg.workspace_root), env=ep.cfg.build_runtime_env(),
                              stdout=log, stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError(f"CG Blender failed (code {proc.returncode}); see {log_path}")


def probe_blender_hardware(ep: EpisodeWorkspace) -> dict:
    _cg_paths(ep)
    ep.ensure_dirs()
    report = ep.root.resolve() / "reports" / "cg_hardware.json"
    job = report.with_suffix(".job.json")
    _write_cg_json(job, {"probe": True, "report": str(report)})
    _run_cg_blender(ep, job, report.with_suffix(".log"))
    return json.loads(report.read_text(encoding="utf-8"))


def _probe_cg_video(path: Path, cfg: StudioConfig, config: dict) -> dict:
    proc = subprocess.run([cfg.ffprobe_bin, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                          capture_output=True, text=True, check=True)
    data = json.loads(proc.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"), {})
    if (video.get("codec_name") != "h264" or video.get("pix_fmt") != "yuv420p"
            or [video.get("width"), video.get("height")] != config["resolution"]
            or Fraction(video.get("r_frame_rate", "0/1")) != config["fps"]
            or Fraction(video.get("avg_frame_rate", "0/1")) != config["fps"]
            or int(video.get("nb_frames", 0)) != config["frame_count"]
            or any(s["codec_type"] == "audio" for s in streams)):
        raise RuntimeError(f"CG video does not match expected codec/dimensions/fps/frame count: {path}")
    return {"codec": "h264", "width": video["width"], "height": video["height"],
            "fps": config["fps"], "frames": int(video["nb_frames"]),
            "duration_sec": float(data["format"]["duration"]), "audio": False}


def cg_source_hash(ep: EpisodeWorkspace, script: Path, config: dict,
                   dependencies: list[Path] | None = None) -> str:
    """Fingerprint actual renderer inputs without launching Blender or writing files."""
    library = Path(__file__).parent / "blender_cg"
    inputs = {script, Path(__file__).resolve(), Path(__file__).parent / "cg_config.py", *library.glob("*.py")}
    for dep in dependencies or []:
        dep = Path(dep).resolve()
        if not (dep.is_relative_to(ep.root.resolve()) or dep.is_relative_to(ep.cfg.assets_dir.resolve())):
            raise ValueError("CG dependencies must be inside this episode or shared assets")
        if not dep.is_file():
            raise FileNotFoundError(dep)
        inputs.add(dep)
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode())
    digest.update(str(script).encode())
    binary = Path(ep.cfg.blender_bin)
    if binary.is_file():
        digest.update(f"{binary.resolve()}:{binary.stat().st_size}:{binary.stat().st_mtime_ns}".encode())
    for path in sorted(inputs):
        digest.update(str(path.resolve()).encode())
        digest.update(file_sha256(path).encode())
    return digest.hexdigest()


def render_cg_script(ep: EpisodeWorkspace, script: Path, preset: str | None = None,
                     overrides: dict | None = None, force: bool = False,
                     dependencies: list[Path] | None = None) -> dict:
    """Render an opt-in scene builder to an episode-local, resumable PNG sequence.

    --force affects only this job's frames. Changed inputs get a fresh hash directory.
    Declare imported scene helpers/HDRIs/meshes as dependencies to invalidate cache.
    """
    script = _cg_paths(ep, Path(script))
    config = resolve_cg_config(preset, overrides)
    if not ep.cfg.blender_bin:
        raise RuntimeError("Blender executable is not configured")
    if config["preset"] != "still" and (not ep.cfg.ffmpeg_bin or not ep.cfg.ffprobe_bin):
        raise RuntimeError("CG animation requires local FFmpeg and FFprobe")
    source_hash = cg_source_hash(ep, script, config, dependencies)
    out_dir = ep.root.resolve() / "blender" / "renders" / script.stem / config["preset"] / source_hash[:16]
    if not out_dir.resolve().is_relative_to(ep.root.resolve()):
        raise ValueError("CG output path escapes selected episode (symlink/junction)")
    out_dir.mkdir(parents=True, exist_ok=True)
    frame_dir = out_dir / "frames"
    if not frame_dir.resolve().is_relative_to(ep.root.resolve()):
        raise ValueError("CG frames directory escapes selected episode")
    frame_dir.mkdir(exist_ok=True)
    result_path = out_dir / "result.json"
    wanted = config["frames"] if config["preset"] == "still" else range(1, config["frame_count"] + 1)
    complete = all(valid_png(frame_dir / f"frame_{f:04d}.png", config["resolution"]) for f in wanted)
    cached = _read_cg_json(result_path)
    if complete and cached and cached.get("source_hash") == source_hash and cached.get("config") == config and not force:
        result = cached
        if config["preset"] == "still":
            _record_cg_result(ep, script, result)
            return {**result, "skipped": True}
        try:
            meta = _probe_cg_video(out_dir / "render.mp4", ep.cfg, config)
            _record_cg_result(ep, script, result)
            return {**result, **meta, "skipped": True}
        except (RuntimeError, subprocess.CalledProcessError):
            pass  # valid PNGs can repair a damaged/missing MP4 without rendering
    started = time.monotonic()
    report_path = out_dir / "render_report.json"
    job_path = out_dir / "cg_config.json"
    _write_cg_json(job_path, {"script": str(script), "config": config, "frames_dir": str(frame_dir),
                            "report": str(report_path), "force": force})
    if not complete or force or not _read_cg_json(report_path):
        _run_cg_blender(ep, job_path, out_dir / "blender.log")
    if not all(valid_png(frame_dir / f"frame_{f:04d}.png", config["resolution"]) for f in wanted):
        raise RuntimeError(f"Incomplete PNG sequence; refusing FFmpeg assembly: {frame_dir}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    result = {"preset": config["preset"], "source_hash": source_hash, "config": config,
              "frames_dir": str(frame_dir), "skipped": False, **report}
    if config["preset"] == "still":
        result["outputs"] = [str(frame_dir / f"frame_{f:04d}.png") for f in wanted]
        result["output"] = result["outputs"][0]
    else:
        output = out_dir / "render.mp4"
        temporary = out_dir / "render.partial.mp4"
        cmd = [ep.cfg.ffmpeg_bin, "-y", "-v", "error", "-framerate", str(config["fps"]),
               "-start_number", "1", "-i", str(frame_dir / "frame_%04d.png"),
               "-frames:v", str(config["frame_count"]), "-c:v", "libx264", "-preset", "slow",
               "-crf", "16", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(temporary)]
        with (out_dir / "ffmpeg.log").open("w", encoding="utf-8") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, env=ep.cfg.build_runtime_env())
        result.update(_probe_cg_video(temporary, ep.cfg, config))
        temporary.replace(output)
        result["output"] = str(output)
    result["elapsed_sec"] = round(time.monotonic() - started, 3)
    _write_cg_json(result_path, result)
    _record_cg_result(ep, script, result)
    ep.append_log("Blender CG", f"{config['preset']}: {result['output']} ({result['elapsed_sec']}s), local rendering only")
    return result


def render_blender_shot(
    ep: EpisodeWorkspace,
    shot: ShotSpec,
    force: bool = False,
    cfg: StudioConfig | None = None,
    preset: str | None = None,
    cg_options: dict | None = None,
    stage_preset: str | None = None,
) -> dict:
    cfg = cfg or ep.cfg
    if preset is not None:
        options = resolve_cg_config(preset, cg_options)
        options.pop("preset")
        if not cg_options or "frame_count" not in cg_options:
            options["frame_count"] = max(1, round(shot.duration_sec * options["fps"]))
        return render_cg_script(EpisodeWorkspace(ep.episode_id, cfg), ep.root / shot.script_path,
                                preset, options, force)
    from studio.blender_stage import is_cg_shot, render_cg_shot
    if is_cg_shot(ep, shot):
        return render_cg_shot(EpisodeWorkspace(ep.episode_id, cfg), shot, force=force, preset=stage_preset)
    if stage_preset is not None:
        raise ValueError("Stage 7 preset selection requires a CG scene builder")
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
    preset: str | None = None,
) -> dict:
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    blender_shots = [
        s for s in sb.shots if s.engine == "blender" and (shot_filter is None or s.shot_id == shot_filter)
    ]
    from studio.blender_stage import is_cg_shot
    cg = {s.shot_id for s in blender_shots if is_cg_shot(ep, s)}
    if cg and (sb.width, sb.height, sb.fps) != (1920, 1080, 30):
        raise ValueError("Stage 7 CG episode output requires a 1920x1080/30fps storyboard")
    if preset is not None and not cg:
        raise ValueError("No CG scene builders found for Stage 7 preset selection")
    rendered = []
    for shot in blender_shots:
        if shot.shot_id in cg:
            rendered.append(render_blender_shot(ep, shot, force=force, stage_preset=preset))
        elif preset in ("still", "draft"):
            rendered.append({"shot_id": shot.shot_id, "skipped": True, "deferred": True,
                             "ready_for_compositing": False})
        else:
            rendered.append(render_blender_shot(ep, shot, force=force))
    result = {"count": len(rendered), "shots": rendered}
    if cg:
        result["ready_for_compositing"] = all(s.get("ready_for_compositing", True) for s in rendered)
    return result

"""Stage 7 adapter: scene-builder dispatch, preset scheduling and shot publication."""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from studio.cg_config import resolve_cg_config
from studio.episode import EpisodeWorkspace, file_sha256
from studio.models import BlenderCGSpec, ShotSpec

CG_PRESETS = ("still", "draft", "cg_final")


def is_cg_shot(ep: EpisodeWorkspace, shot: ShotSpec) -> bool:
    """Inspect syntax, never import/execute a scene to determine its contract."""
    mode = getattr(shot, "blender_mode", "auto")
    if mode != "auto":
        return mode == "cg"
    if getattr(shot, "blender_cg", None) is not None:
        return True
    path = ep.root / shot.script_path
    if not path.is_file():
        return False  # retain the original legacy missing-script diagnostic
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    return any(isinstance(node, ast.FunctionDef) and node.name == "build_scene" for node in tree.body)


def publish_cg_shot(ep: EpisodeWorkspace, shot: ShotSpec, final: dict) -> dict:
    """Publish a validated, atomic 1080p/30fps alias for unchanged Remotion inputs."""
    from studio.blender_runner import _cg_paths, _probe_cg_video
    _cg_paths(ep)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", shot.shot_id):
        raise ValueError("CG shot_id must be a single safe filename")
    source = Path(final["output"]).resolve()
    if not source.is_relative_to(ep.root.resolve()):
        raise ValueError("CG source escapes selected episode")
    output = ep.root.resolve() / "blender/renders" / f"{shot.shot_id}.mp4"
    if not output.resolve().is_relative_to(ep.root.resolve()):
        raise ValueError("CG published path escapes selected episode")
    target = {"resolution": [1920, 1080], "fps": 30, "frame_count": max(1, round(shot.duration_sec * 30))}
    native_sha256 = file_sha256(source)
    digest = hashlib.sha256(json.dumps({"cg_source_hash": final["source_hash"], "native_sha256": native_sha256, "target": target,
                                       "publication_version": 1}, sort_keys=True).encode()).hexdigest()
    state = ep.load_state() if ep.state_path.exists() else {}
    previous = state.get("shots", {}).get(shot.shot_id, {}).get("blender", {})
    if (output.is_file() and previous.get("source_hash") == digest and previous.get("output") == str(output)
            and previous.get("meta", {}).get("published_sha256") == file_sha256(output)):
        try:
            return {"output": str(output), "source_hash": digest, "skipped": True,
                    **_probe_cg_video(output, ep.cfg, target)}
        except (RuntimeError, ValueError, subprocess.CalledProcessError):
            pass
    _probe_cg_video(source, ep.cfg, final["config"])
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_suffix(".partial.mp4")
    if not partial.resolve().is_relative_to(ep.root.resolve()):
        raise ValueError("CG publication temporary path escapes selected episode")
    native = final["config"]
    same_format = all(native[key] == target[key] for key in target)
    if same_format:
        shutil.copyfile(source, partial)
    else:
        cmd = [ep.cfg.ffmpeg_bin, "-nostdin", "-y", "-v", "error", "-i", str(source),
               "-vf", "fps=30,scale=1920:1080:flags=lanczos,tpad=stop_mode=clone:stop_duration=0.1",
               "-frames:v", str(target["frame_count"]), "-r", "30", "-an", "-c:v", "libx264",
               "-pix_fmt", "yuv420p", "-crf", "16", "-movflags", "+faststart", str(partial)]
        log = ep.root / "reports" / f"cg_publish_{shot.shot_id}.log"
        with log.open("w", encoding="utf-8") as stream:
            subprocess.run(cmd, check=True, stdout=stream, stderr=subprocess.STDOUT, env=ep.cfg.build_runtime_env())
    metadata = _probe_cg_video(partial, ep.cfg, target)
    partial.replace(output)
    metadata.update({"cg_output": str(source), "cg_source_hash": final["source_hash"],
                     "native_sha256": native_sha256, "published_sha256": file_sha256(output), "conformed": not same_format})
    if ep.state_path.exists():
        ep.record_shot_artifact(shot.shot_id, "blender", digest, output, meta=metadata)
    ep.append_log("Stage 7 CG", f"Published `{shot.shot_id}` to `{output}` (1080p/30fps, silent)")
    return {"output": str(output), "source_hash": digest, "skipped": False, **metadata}


def prepare_cg_shot(ep: EpisodeWorkspace, shot: ShotSpec, preset: str | None = None) -> tuple:
    from studio.blender_runner import _cg_paths
    script = _cg_paths(ep, ep.root / shot.script_path)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", shot.shot_id):
        raise ValueError("CG shot_id must be a single safe filename")
    recipe = getattr(shot, "blender_cg", None) or BlenderCGSpec()
    selected = preset or recipe.preset
    if selected not in (*CG_PRESETS, "all"):
        raise ValueError(f"Invalid Stage 7 CG preset: {selected}")
    sequence = CG_PRESETS if selected == "all" else (selected,)
    dependencies = []
    for value in recipe.dependencies:
        path = Path(value)
        if not path.is_absolute():
            path = (ep.cfg.workspace_root if path.parts and path.parts[0] == "assets" else ep.root) / path
        path = path.resolve()
        if not (path.is_relative_to(ep.root.resolve()) or path.is_relative_to(ep.cfg.assets_dir.resolve())):
            raise ValueError("CG dependencies must be inside this episode or shared assets")
        if not path.is_file():
            raise FileNotFoundError(path)
        dependencies.append(path)
    # Resolve every selected job up front, before spending time rendering a preview.
    jobs = []
    for name in sequence:
        options = resolve_cg_config(name, recipe.overrides.get(name))
        options.pop("preset")
        count = max(1, round(shot.duration_sec * options["fps"]))
        options["frame_count"] = count
        if name == "still":
            if "frames" not in recipe.overrides.get(name, {}):
                options["frames"] = sorted({1, (count + 1) // 2, count})
            if max(options["frames"]) > count:
                raise ValueError(f"Still frame selection exceeds shot length ({count} frames)")
        jobs.append((name, options))
    return script, selected, jobs, dependencies


def render_cg_shot(ep: EpisodeWorkspace, shot: ShotSpec, force=False, preset: str | None = None) -> dict:
    from studio.blender_runner import render_cg_script
    script, selected, jobs, dependencies = prepare_cg_shot(ep, shot, preset)
    renders = []
    for name, options in jobs:
        result = render_cg_script(ep, script, name, options, force=force, dependencies=dependencies)
        renders.append(result)
        if ep.state_path.exists():
            ep.record_shot_artifact(shot.shot_id, "cg_" + name, result["source_hash"], Path(result["output"]), meta=result)
    final = next((r for r in renders if r["preset"] == "cg_final"), None)
    published = publish_cg_shot(ep, shot, final) if final else {}
    return {"shot_id": shot.shot_id, "pipeline": "cg", "preset": selected, "cg_renders": renders,
            "ready_for_compositing": final is not None, "output": published.get("output", renders[-1]["output"]),
            "skipped": all(r["skipped"] for r in renders) and (published.get("skipped", True)),
            **{k: v for k, v in published.items() if k not in ("output", "skipped")}}


def reconcile_blender_stage(ep: EpisodeWorkspace, storyboard) -> bool:
    """After a targeted final, complete Stage 7 only if EVERY current shot is ready.

    Compare current sources/config/dependencies and actual video bytes. This never
    renders another shot, and cannot bless stale artifacts after another edit.
    """
    from studio.blender_runner import _probe_cg_video, cg_source_hash
    from studio.manim_runner import probe_video_stream
    pending = []
    state = ep.load_state()
    for shot in storyboard.shots:
        if shot.engine != "blender":
            continue
        try:
            output = ep.root.resolve() / "blender/renders" / f"{shot.shot_id}.mp4"
            artifact = state.get("shots", {}).get(shot.shot_id, {}).get("blender", {})
            if is_cg_shot(ep, shot):
                script, _, jobs, dependencies = prepare_cg_shot(ep, shot, "cg_final")
                config = {**jobs[0][1], "preset": "cg_final"}
                expected = cg_source_hash(ep, script, config, dependencies)
                meta = artifact.get("meta", {})
                if (not output.resolve().is_relative_to(ep.root.resolve())
                        or not Path(meta.get("cg_output", "")).resolve().is_relative_to(ep.root.resolve())):
                    raise ValueError("CG artifact path escapes selected episode")
                if (meta.get("cg_source_hash") != expected or artifact.get("output") != str(output)
                        or meta.get("published_sha256") != file_sha256(output)
                        or meta.get("native_sha256") != file_sha256(Path(meta["cg_output"]))):
                    raise ValueError("CG artifact is absent or stale")
                _probe_cg_video(output, ep.cfg, {"resolution": [1920, 1080], "fps": 30,
                                                "frame_count": max(1, round(shot.duration_sec * 30))})
            else:
                if not ep.is_shot_up_to_date(shot.shot_id, "blender", file_sha256(ep.root / shot.script_path), output):
                    raise ValueError("Legacy artifact is absent or stale")
                probe_video_stream(output, ep.cfg)
        except (OSError, ValueError, RuntimeError, KeyError, SyntaxError, subprocess.CalledProcessError):
            pending.append(shot.shot_id)
    ep.mark_stage(7, "pending" if pending else "completed",
                  details={"summary": "awaiting final shots" if pending else "all current Blender shots verified",
                           "pending_shots": pending})
    return not pending

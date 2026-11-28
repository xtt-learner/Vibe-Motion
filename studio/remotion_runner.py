"""Stage 10: Remotion staging, frame-padding reconciliation, and headless composition render."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
import yaml

from studio.config import StudioConfig
from studio.episode import EpisodeWorkspace
from studio.manim_runner import probe_video_stream
from studio.models import StoryboardSpec


def _conform_shot_clip(
    src_mp4: Path,
    staged_mp4: Path,
    target_frames: int,
    fps: int,
    cfg: StudioConfig,
) -> None:
    """Ensure staged shot video covers at least `target_frames` cleanly using last-frame clone if needed."""
    staged_mp4.parent.mkdir(parents=True, exist_ok=True)
    meta = probe_video_stream(src_mp4, cfg)
    target_sec = target_frames / float(fps)

    if not cfg.ffmpeg_bin:
        shutil.copy2(src_mp4, staged_mp4)
        return

    extra_pad = max(0.25, (target_sec - meta["duration_sec"]) + 0.35)
    cmd = [
        cfg.ffmpeg_bin,
        "-nostdin",
        "-y",
        "-i",
        str(src_mp4),
        "-vf",
        f"fps={fps},scale=1920:1080:flags=lanczos,tpad=stop_mode=clone:stop_duration={extra_pad:.3f}",
        "-t",
        f"{target_sec:.3f}",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "17",
        "-preset",
        "fast",
        str(staged_mp4),
    ]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, capture_output=True)


def run_remotion_stage(ep: EpisodeWorkspace, cfg: StudioConfig | None = None) -> dict:
    cfg = cfg or ep.cfg
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    timeline_path = ep.root / "audio" / "timeline.json"
    if not timeline_path.exists():
        raise FileNotFoundError(f"Missing {timeline_path}. Run Stage 9 first.")
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))

    public_ep_dir = cfg.remotion_dir / "public" / "episodes" / ep.episode_id
    public_ep_dir.mkdir(parents=True, exist_ok=True)

    remotion_shots = []
    for st in timeline["shots"]:
        shot_id = st["shot_id"]
        engine = st["engine"]
        src_mp4 = (
            ep.root / "manim" / "renders" / f"{shot_id}.mp4"
            if engine == "manim"
            else ep.root / "blender" / "renders" / f"{shot_id}.mp4"
        )
        if not src_mp4.exists():
            raise FileNotFoundError(f"Missing rendered shot video for {shot_id}: {src_mp4}")

        staged_mp4 = public_ep_dir / f"{shot_id}.mp4"
        _conform_shot_clip(src_mp4, staged_mp4, int(st["duration_in_frames"]), sb.fps, cfg)

        remotion_shots.append(
            {
                "shotId": shot_id,
                "chapter": st["chapter"],
                "engine": engine,
                "videoSrc": f"episodes/{ep.episode_id}/{shot_id}.mp4",
                "startFrame": int(st["start_frame"]),
                "durationInFrames": int(st["duration_in_frames"]),
                "subtitle": st["narration"],
                "subtitleZh": st.get("narration_zh") or "",
                "cues": st.get("cues", []),
                "calloutLabel": st.get("callout_label") or "",
            }
        )

    props = {
        "episodeId": ep.episode_id,
        "fps": sb.fps,
        "width": sb.width,
        "height": sb.height,
        "totalFrames": int(timeline["total_frames"]),
        "intro": {
            "enabled": sb.intro.enabled,
            "durationInFrames": int(timeline["intro_frames"]),
            "badge": sb.intro.badge,
            "headline": sb.intro.headline,
            "subheadline": sb.intro.subheadline,
        },
        "shots": remotion_shots,
        "outro": {
            "enabled": sb.outro.enabled,
            "durationInFrames": int(timeline["outro_frames"]),
            "takeaway": sb.outro.takeaway,
            "citation": sb.outro.citation,
        },
    }

    props_path = ep.root / "remotion" / "props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    visual_master = ep.root / "remotion" / "visual_master.mp4"
    remotion_cli = cfg.remotion_dir / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if not cfg.node_bin or not remotion_cli.exists():
        raise RuntimeError(
            f"Remotion CLI missing at {remotion_cli}. Run `npm install` inside {cfg.remotion_dir}."
        )

    env = cfg.build_runtime_env()
    remotion_tmp = cfg.remotion_dir / ".tmp"
    remotion_tmp.mkdir(parents=True, exist_ok=True)
    env["TEMP"] = str(remotion_tmp)
    env["TMP"] = str(remotion_tmp)

    cmd = [
        cfg.node_bin,
        str(remotion_cli),
        "render",
        "src/index.ts",
        "PaperEpisode",
        str(visual_master),
        f"--props={props_path}",
        "--codec=h264",
        "--pixel-format=yuv420p",
        "--crf=18",
        "--concurrency=4",
        "--muted",
    ]
    if cfg.browser_bin:
        cmd.append(f"--browser-executable={cfg.browser_bin}")
    proc = subprocess.run(
        cmd,
        cwd=str(cfg.remotion_dir),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        err_log = ep.root / "reports" / "remotion_render_error.log"
        err_log.write_text((proc.stdout or "") + "\n" + (proc.stderr or ""), encoding="utf-8")
        raise RuntimeError(f"Remotion render failed (code {proc.returncode}). See {err_log}")

    meta = probe_video_stream(visual_master, cfg)
    return {"visual_master": str(visual_master), **meta}

"""Unified CLI for PaperVideoStudio (`python -m studio.cli ...` or `pvs ...`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from studio.config import get_config
from studio.env_check import run_environment_check
from studio.episode import EpisodeWorkspace
from studio.pipeline import execute_stage, rerender_single_shot
from studio.qa_inspector import run_qa_inspection


def main() -> None:
    parser = argparse.ArgumentParser(prog="studio.cli", description="PaperVideoStudio Automation Engine CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("env-check", help="Check Python, Manim, Blender, Remotion, FFmpeg, and LaTeX")

    p_init = sub.add_parser("init-episode", help="Initialize an isolated episode workspace")
    p_init.add_argument("--id", required=True, help="Episode ID, e.g. 001_3dgs")
    p_init.add_argument("--title", required=True, help="Paper title or video topic")
    p_init.add_argument("--paper", default="", help="arXiv URL/ID or reference")
    p_init.add_argument("--min-sec", type=float, default=300.0)
    p_init.add_argument("--max-sec", type=float, default=480.0)
    p_init.add_argument("--mode", choices=["full_episode", "short_test"], default="full_episode")
    p_init.add_argument("--notes", default="", help="Additional user requirements")

    p_stage = sub.add_parser("run-stage", help="Execute a specific pipeline stage (1..14)")
    p_stage.add_argument("episode_id")
    p_stage.add_argument("--stage", type=int, required=True, choices=range(1, 15))
    p_stage.add_argument("--force", action="store_true", help="Force re-render even if cached")
    p_stage.add_argument("--preset", choices=["all", "still", "draft", "cg_final"], default=None,
                         help="Stage 7 CG preset; builders default to still/draft/cg_final")

    p_range = sub.add_parser("run-pipeline", help="Run a contiguous range of stages")
    p_range.add_argument("episode_id")
    p_range.add_argument("--from-stage", type=int, default=1)
    p_range.add_argument("--to-stage", type=int, default=14)
    p_range.add_argument("--force", action="store_true")

    p_shot = sub.add_parser("render-shot", help="Re-render a single shot by shot_id")
    p_shot.add_argument("episode_id")
    p_shot.add_argument("--shot", required=True, help="Shot ID, e.g. s02")
    p_shot.add_argument("--preset", choices=["all", "still", "draft", "cg_final"], default=None,
                        help="CG preset for this shot; old scripts keep their original renderer")

    p_qa = sub.add_parser("qa-check", help="Run automated technical & keyframe QA inspection")
    p_qa.add_argument("episode_id")

    p_status = sub.add_parser("status", help="Show current checkpoint state of an episode")
    p_status.add_argument("episode_id")

    p_cg = sub.add_parser("blender-render", help="Render a CG build_scene(config) script inside one episode")
    p_cg.add_argument("episode_id")
    p_cg.add_argument("--script", required=True, type=Path, help="Workspace-relative or absolute scene builder path")
    p_cg.add_argument("--preset", choices=["still", "draft", "cg_final"], default=None)
    p_cg.add_argument("--frames", help="Still frame numbers, e.g. 1,45,90")
    p_cg.add_argument("--frame-count", type=int, default=None, help="Animation length in frames (default 60)")
    p_cg.add_argument("--fps", type=int, choices=[24, 30], default=None)
    p_cg.add_argument("--resolution", choices=["1280x720", "1920x1080", "3840x2160"], default=None)
    p_cg.add_argument("--samples", type=int, default=None)
    p_cg.add_argument("--engine", choices=["auto", "cycles", "eevee"], default=None)
    p_cg.add_argument("--backend", choices=["AUTO", "OPTIX", "CUDA", "HIP", "METAL", "CPU"], default=None)
    p_cg.add_argument("--dependency", type=Path, action="append", default=[], help="Imported helper or local asset to hash (repeatable)")
    p_cg.add_argument("--force", action="store_true")
    p_probe = sub.add_parser("blender-probe", help="Probe actual Cycles devices; save report inside episode")
    p_probe.add_argument("episode_id")

    args = parser.parse_args()
    cfg = get_config()

    if args.command == "env-check":
        res = run_environment_check(cfg, write_report=True)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.command == "blender-render":
        from studio.blender_runner import render_cg_script
        from studio.cg_config import parse_frames
        overrides = {key: getattr(args, key) for key in ("frame_count", "fps", "samples", "engine", "backend")}
        if args.frames is not None:
            overrides["frames"] = parse_frames(args.frames)
        if args.resolution:
            overrides["resolution"] = [int(x) for x in args.resolution.split("x")]
        script = args.script if args.script.is_absolute() else cfg.workspace_root / args.script
        dependencies = [p if p.is_absolute() else cfg.workspace_root / p for p in args.dependency]
        res = render_cg_script(EpisodeWorkspace(args.episode_id, cfg), script, args.preset, overrides, args.force, dependencies)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.command == "blender-probe":
        from studio.blender_runner import probe_blender_hardware
        print(json.dumps(probe_blender_hardware(EpisodeWorkspace(args.episode_id, cfg)), ensure_ascii=False, indent=2))
    elif args.command == "init-episode":
        ep = EpisodeWorkspace(args.id, cfg=cfg)
        ep_cfg = ep.init_episode(
            title=args.title,
            paper_query=args.paper,
            min_sec=args.min_sec,
            max_sec=args.max_sec,
            mode=args.mode,
            user_requirements=args.notes,
        )
        print(json.dumps(ep_cfg.model_dump(), ensure_ascii=False, indent=2))
    elif args.command == "run-stage":
        kwargs = {"blender_preset": args.preset} if args.preset is not None else {}
        res = execute_stage(args.episode_id, args.stage, force=args.force, cfg=cfg, **kwargs)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.command == "run-pipeline":
        summary = {}
        for st in range(args.from_stage, args.to_stage + 1):
            summary[str(st)] = execute_stage(args.episode_id, st, force=args.force, cfg=cfg)
            if st == 7 and summary[str(st)].get("ready_for_compositing") is False:
                break  # preview recipes must not advance downstream production
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    elif args.command == "render-shot":
        kwargs = {"blender_preset": args.preset} if args.preset is not None else {}
        res = rerender_single_shot(args.episode_id, args.shot, cfg=cfg, **kwargs)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.command == "qa-check":
        res = run_qa_inspection(EpisodeWorkspace(args.episode_id, cfg=cfg), cfg=cfg)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.command == "status":
        ep = EpisodeWorkspace(args.episode_id, cfg=cfg)
        print(json.dumps(ep.load_state(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

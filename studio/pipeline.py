"""14-Stage Production Pipeline State Machine with Checkpoint/Resume & Single-Shot Re-render."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
import yaml

from studio.assets_planner import build_asset_plan
from studio.audio.registry import run_music_and_timeline_stage, run_voice_stage
from studio.blender_runner import render_blender_shot, run_blender_stage
from studio.config import StudioConfig, get_config
from studio.episode import EpisodeWorkspace
from studio.factcheck import run_fact_check
from studio.ffmpeg_mixer import run_ffmpeg_stage
from studio.manim_runner import render_manim_shot, run_manim_stage
from studio.models import STAGE_NAMES, StoryboardSpec
from studio.qa_inspector import run_qa_inspection
from studio.remotion_runner import run_remotion_stage


STAGE_PREREQUISITES: dict[int, list[int]] = {
    1: [],
    2: [1],
    3: [2],
    4: [3],
    5: [4],
    6: [5],
    7: [5],
    8: [4],
    9: [8],
    10: [6, 7, 9],
    11: [10],
    12: [11],
    13: [12],
    14: [12],
}


def _assert_prerequisites(ep: EpisodeWorkspace, stage_num: int) -> None:
    state = ep.load_state()
    missing = [
        p
        for p in STAGE_PREREQUISITES.get(stage_num, [])
        if state["stages"].get(str(p), {}).get("status") not in {"completed", "skipped"}
    ]
    if missing:
        names = ", ".join(f"Stage {m} ({STAGE_NAMES[m]})" for m in missing)
        raise RuntimeError(f"Cannot start Stage {stage_num} ({STAGE_NAMES[stage_num]}); incomplete prerequisites: {names}")


def execute_stage(
    episode_id: str,
    stage_num: int,
    force: bool = False,
    cfg: StudioConfig | None = None,
    blender_preset: str | None = None,
) -> dict:
    if blender_preset is not None and stage_num != 7:
        raise ValueError("Blender presets apply only to Stage 7")
    cfg = cfg or get_config()
    ep = EpisodeWorkspace(episode_id, cfg=cfg)
    ep.ensure_dirs()
    _assert_prerequisites(ep, stage_num)
    ep.mark_stage(stage_num, "in_progress")

    try:
        if stage_num == 1:
            if not ep.research_report_path.exists() or not ep.claims_ledger_path.exists():
                raise FileNotFoundError(
                    "Stage 1 requires research_report.md and research/claims_ledger.yaml (authored by paper-researcher)."
                )
            res = {"research_report": str(ep.research_report_path), "claims_ledger": str(ep.claims_ledger_path)}
        elif stage_num == 2:
            res = run_fact_check(ep)
        elif stage_num == 3:
            if not ep.narration_path.exists():
                raise FileNotFoundError("Stage 3 requires narration.md (authored by script-storyboard-writer).")
            res = {"narration": str(ep.narration_path), "chars": len(ep.narration_path.read_text(encoding="utf-8"))}
        elif stage_num == 4:
            if not ep.storyboard_path.exists():
                raise FileNotFoundError("Stage 4 requires storyboard.yaml (authored by script-storyboard-writer).")
            sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
            res = {"storyboard": str(ep.storyboard_path), "shots_count": len(sb.shots)}
        elif stage_num == 5:
            res = build_asset_plan(ep)
        elif stage_num == 6:
            res = run_manim_stage(ep, force=force)
        elif stage_num == 7:
            res = (run_blender_stage(ep, force=force, preset=blender_preset) if blender_preset is not None
                   else run_blender_stage(ep, force=force))
        elif stage_num == 8:
            res = run_voice_stage(ep, force=force, cfg=cfg)
        elif stage_num == 9:
            res = run_music_and_timeline_stage(ep, cfg=cfg)
        elif stage_num == 10:
            res = run_remotion_stage(ep, cfg=cfg)
        elif stage_num == 11:
            res = run_ffmpeg_stage(ep, cfg=cfg)
        elif stage_num == 12:
            res = run_qa_inspection(ep, cfg=cfg)
        elif stage_num == 13:
            qa_path = ep.root / "reports" / "qa_metrics.json"
            qa = json.loads(qa_path.read_text(encoding="utf-8")) if qa_path.exists() else {}
            if qa.get("technical_pass") and ep.quality_report_path.exists():
                res = {"action": "no_fix_needed", "note": "Stage 12 passed all automated and independent checks."}
            else:
                res = {"action": "awaiting_targeted_fix", "technical_pass": qa.get("technical_pass")}
        elif stage_num == 14:
            if not ep.quality_report_path.exists():
                raise FileNotFoundError("Stage 14 requires quality_report.md from Independent Reviewer.")
            qr_text = ep.quality_report_path.read_text(encoding="utf-8")
            if "FAIL" in qr_text and "PASS" not in qr_text:
                raise RuntimeError("Cannot deliver episode while quality_report.md verdict is FAIL.")
            shutil.copy2(ep.quality_report_path, ep.root / "reports" / "quality_report.md")
            final_mp4 = ep.root / "output" / f"{ep.episode_id}_final.mp4"
            manifest = {
                "episode_id": ep.episode_id,
                "delivered_at": datetime.now(timezone.utc).isoformat(),
                "final_video": str(final_mp4),
                "artifacts": {
                    "episode_config": str(ep.config_path),
                    "research_report": str(ep.research_report_path),
                    "narration": str(ep.narration_path),
                    "storyboard": str(ep.storyboard_path),
                    "production_log": str(ep.production_log_path),
                    "quality_report": str(ep.quality_report_path),
                },
            }
            manifest_path = ep.root / "reports" / "delivery_manifest.json"
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            res = manifest
        else:
            raise ValueError(f"Invalid stage number: {stage_num} (expected 1..14)")

        if stage_num == 7 and "ready_for_compositing" in res:
            status = "completed" if res["ready_for_compositing"] else "preview_ready"
            ep.mark_stage(stage_num, status, details={"blender": res})
        else:
            ep.mark_stage(stage_num, "completed", details={"summary": "ok"})
        return res
    except Exception as exc:
        ep.mark_stage(stage_num, "failed", details={"error": str(exc)})
        raise


def rerender_single_shot(episode_id: str, shot_id: str, cfg: StudioConfig | None = None,
                         blender_preset: str | None = None) -> dict:
    """Re-render a single Manim or Blender shot without touching other completed shots."""
    cfg = cfg or get_config()
    ep = EpisodeWorkspace(episode_id, cfg=cfg)
    sb = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
    shot = next((s for s in sb.shots if s.shot_id == shot_id), None)
    if not shot:
        raise ValueError(f"Shot '{shot_id}' not found in {ep.storyboard_path}")
    from studio.blender_stage import is_cg_shot
    cg = shot.engine == "blender" and is_cg_shot(ep, shot)
    if blender_preset is not None and not cg:
        raise ValueError("Preset selection requires a Blender CG shot")
    if cg and (sb.width, sb.height, sb.fps) != (1920, 1080, 30):
        raise ValueError("Stage 7 CG episode output requires a 1920x1080/30fps storyboard")
    ep.append_log("SINGLE-SHOT-RERENDER", f"Re-rendering shot `{shot_id}` ({shot.engine})...")
    if shot.engine == "manim":
        return render_manim_shot(ep, shot, force=True, cfg=cfg)
    if cg:
        try:
            result = render_blender_shot(ep, shot, force=True, cfg=cfg, stage_preset=blender_preset)
            if not result["ready_for_compositing"]:
                ep.mark_stage(7, "preview_ready", details={"shot_id": shot_id, "blender": result})
            else:
                from studio.blender_stage import reconcile_blender_stage
                reconcile_blender_stage(ep, sb)
            return result
        except Exception as exc:
            ep.mark_stage(7, "failed", details={"shot_id": shot_id, "error": str(exc)})
            raise
    return render_blender_shot(ep, shot, force=True, cfg=cfg)

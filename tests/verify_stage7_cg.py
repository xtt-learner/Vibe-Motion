"""Real CLI Stage 7 integration and recovery check using one short cube shot."""
import json
from pathlib import Path
import subprocess
import time

import yaml

from studio.blender_runner import _probe_cg_video
from studio.cg_config import valid_png
from studio.config import get_config
from studio.episode import EpisodeWorkspace, file_sha256
from studio.pipeline import _assert_prerequisites
from studio.remotion_runner import _conform_shot_clip


def main():
    cfg = get_config()
    ep = EpisodeWorkspace("004_stage7_cg_smoke", cfg)
    ep.init_episode("Stage 7 CG scheduling infrastructure validation", mode="short_test", min_sec=1.1, max_sec=1.1)
    ep.research_report_path.write_text("# Synthetic infrastructure test\n\nNo paper or scientific claims. Locally generated cube; no external services.\n", encoding="utf-8")
    ep.narration_path.write_text("# Test narration\n\nLocal infrastructure validation. No voice generation requested.\n", encoding="utf-8")
    storyboard = {"episode_id": ep.episode_id, "title": "Stage 7 cube test", "fps": 30, "width": 1920, "height": 1080,
        "intro": {"enabled": False, "headline": "test", "subheadline": "test"},
        "outro": {"enabled": False, "takeaway": "test", "citation": "N/A: infrastructure fixture"},
        "shots": [{"shot_id": "s01", "chapter": "test", "engine": "blender", "duration_sec": 1.1,
            "script_path": "blender/cube.py", "narration": "Local infrastructure validation.", "visual_goal": "single cube",
            "blender_cg": {"dependencies": ["blender/cube.json"], "overrides": {
                "still": {"samples": 1, "frames": [1]}, "draft": {"samples": 1},
                "cg_final": {"samples": 1, "resolution": [1280, 720], "fps": 24}}}}]}
    def write_storyboard():
        ep.storyboard_path.write_text(yaml.safe_dump(storyboard, sort_keys=False), encoding="utf-8")
    write_storyboard()
    for number in (1, 2):
        ep.mark_stage(number, "skipped", details={"reason": "synthetic infrastructure test, no research claims"})
    evidence = {}
    def cli(label, *args):
        started = time.monotonic()
        process = subprocess.run([cfg.python_bin, "-m", "studio.cli", *args], cwd=cfg.workspace_root,
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
        (ep.root / "reports" / f"{label}.cli.log").write_text(process.stdout + process.stderr, encoding="utf-8")
        if process.returncode:
            raise RuntimeError(process.stderr)
        result = json.loads(process.stdout)
        evidence[label + "_elapsed_sec"] = round(time.monotonic() - started, 3)
        (ep.root / "reports" / f"{label}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(label + " passed", flush=True)
        return result
    for stage in (3, 4, 5):
        cli(f"stage_{stage}", "run-stage", ep.episode_id, "--stage", str(stage))
    alias = ep.root / "blender/renders/s01.mp4"
    before_preview = file_sha256(alias) if alias.exists() else None
    preview = cli("still_preview", "run-stage", ep.episode_id, "--stage", "7", "--preset", "still")
    assert preview["ready_for_compositing"] is False
    assert ep.load_state()["stages"]["7"]["status"] == "preview_ready"
    assert (file_sha256(alias) if alias.exists() else None) == before_preview
    for number in (6, 9):
        ep.mark_stage(number, "skipped", details={"reason": "test has no Manim/audio"})
    try:
        _assert_prerequisites(ep, 10)
    except RuntimeError as error:
        assert "Stage 7" in str(error)
    else:
        raise AssertionError("Preview incorrectly allowed Stage 10")
    evidence["preview_blocks_stage_10"] = True
    complete = cli("automatic_all", "run-stage", ep.episode_id, "--stage", "7")
    shot = complete["shots"][0]
    assert [r["preset"] for r in shot["cg_renders"]] == ["still", "draft", "cg_final"]
    assert shot["cg_renders"][0]["skipped"] is True
    assert shot["ready_for_compositing"] and ep.load_state()["stages"]["7"]["status"] == "completed"
    target = {"resolution": [1920, 1080], "fps": 30, "frame_count": 33}
    evidence["published_video"] = _probe_cg_video(alias, cfg, target)
    evidence["native_final_config"] = shot["cg_renders"][-1]["config"]
    evidence["automatic_preset_order"] = [r["preset"] for r in shot["cg_renders"]]
    before_cache = (file_sha256(alias), alias.stat().st_mtime_ns)
    cached = cli("cached_all", "run-stage", ep.episode_id, "--stage", "7")
    assert cached["shots"][0]["skipped"]
    assert before_cache == (file_sha256(alias), alias.stat().st_mtime_ns)
    evidence["cache_reuses_published_alias"] = True
    final = shot["cg_renders"][-1]
    directory = Path(final["frames_dir"])
    assert directory.resolve().is_relative_to(ep.root.resolve())
    total = final["config"]["frame_count"]
    first = directory / "frame_0001.png"
    preserved = (file_sha256(first), first.stat().st_mtime_ns)
    (directory / f"frame_{total:04d}.png").write_bytes(b"")
    (directory.parent / "result.json").write_text('{"interrupted', encoding="utf-8")
    resumed = cli("resumed_all", "run-stage", ep.episode_id, "--stage", "7")
    native = resumed["shots"][0]["cg_renders"][-1]
    assert native["frames_reused"] == total - 1
    assert (file_sha256(first), first.stat().st_mtime_ns) == preserved
    assert valid_png(directory / f"frame_{total:04d}.png", [1280, 720])
    assert all(r["skipped"] for r in resumed["shots"][0]["cg_renders"][:2])
    evidence["resumed_native_frames"] = {"reused": total - 1, "repaired": 1, "previews_cached": True}
    cli("targeted_preview", "render-shot", ep.episode_id, "--shot", "s01", "--preset", "still")
    assert ep.load_state()["stages"]["7"]["status"] == "preview_ready"
    cli("targeted_final", "render-shot", ep.episode_id, "--shot", "s01", "--preset", "cg_final")
    assert ep.load_state()["stages"]["7"]["status"] == "completed"
    evidence["targeted_preview_then_final_restores_completion"] = True
    storyboard["shots"][0]["blender_cg"]["preset"] = "still"
    write_storyboard()
    stopped = cli("pipeline_preview_stop", "run-pipeline", ep.episode_id, "--from-stage", "7", "--to-stage", "10")
    assert set(stopped) == {"7"}
    evidence["pipeline_stops_at_preview"] = True
    storyboard["shots"][0]["blender_cg"].pop("preset")
    write_storyboard()
    cli("final_ready", "run-stage", ep.episode_id, "--stage", "7")
    _assert_prerequisites(ep, 10)
    staged = ep.root / "preview/staged_s01.mp4"
    _conform_shot_clip(alias, staged, 33, 30, cfg)
    evidence["downstream_staged_video"] = _probe_cg_video(staged, cfg, target)
    evidence["published_output"] = str(alias)
    evidence["content"] = "one cube; 1-sample test overrides only; no complex scene or paid/external services"
    (ep.root / "reports/stage7_acceptance.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2), flush=True)


if __name__ == "__main__":
    main()

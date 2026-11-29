"""Real Blender/FFmpeg recovery check using only a cube (no complex scene)."""
import json
from pathlib import Path

from studio.blender_runner import render_cg_script
from studio.config import get_config
from studio.episode import EpisodeWorkspace, file_sha256
from studio.cg_config import valid_png


def main():
    cfg = get_config()
    ep = EpisodeWorkspace("003_cg_pipeline_smoke", cfg)
    ep.ensure_dirs()
    scene = ep.root / "blender/resume_fixture.py"
    options = {"frame_count": 3}
    first = render_cg_script(ep, scene, "cg_final", options)
    directory = Path(first["frames_dir"])
    assert directory.resolve().is_relative_to(ep.root.resolve())
    frames = [directory / f"frame_{f:04d}.png" for f in (1, 2, 3)]
    preserved = {str(p): (file_sha256(p), p.stat().st_mtime_ns) for p in (frames[0], frames[2])}
    # Simulate interrupted PNG and JSON writes inside this fixture's own job.
    frames[1].write_bytes(b"")
    (directory.parent / "result.json").write_text('{"interrupted', encoding="utf-8")
    (directory.parent / "render_report.json").write_text("", encoding="utf-8")
    resumed = render_cg_script(ep, scene, "cg_final", options)
    assert resumed["frames_reused"] == 2, resumed
    assert all(valid_png(path, [1920, 1080]) for path in frames)
    assert preserved == {str(p): (file_sha256(p), p.stat().st_mtime_ns) for p in (frames[0], frames[2])}
    log = directory.parent / "blender.log"
    log_mtime = log.stat().st_mtime_ns
    # A lost MP4 is remuxed from complete PNGs without launching Blender again.
    Path(resumed["output"]).unlink()
    rebuilt = render_cg_script(ep, scene, "cg_final", options)
    assert log.stat().st_mtime_ns == log_mtime
    assert rebuilt["frames"] == 3 and not rebuilt["audio"]
    cached = render_cg_script(ep, scene, "cg_final", options)
    assert cached["skipped"]
    result = {"first_render_sec": first["elapsed_sec"], "repair_sec": resumed["elapsed_sec"],
              "unmodified_frames_reused": 2, "empty_placeholder_repaired": True,
              "partial_json_recovered": True, "mp4_rebuilt_without_blender": True,
              "cache_skipped": cached["skipped"], "output": rebuilt["output"], "config": first["config"]}
    (ep.root / "reports/resume_verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

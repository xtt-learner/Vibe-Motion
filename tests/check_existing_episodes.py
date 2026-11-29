"""Read-only compatibility checks against the two existing episode artifacts."""
import json
from pathlib import Path
import subprocess
from unittest.mock import patch
import yaml

from studio.config import get_config
from studio.episode import EpisodeWorkspace, file_sha256
from studio.blender_runner import run_blender_stage
from studio.models import StoryboardSpec


def main():
    cfg = get_config()
    results = {}
    for episode_id in ("001_3dgs", "002_sushi_biography"):
        ep = EpisodeWorkspace(episode_id, cfg)
        if not ep.config_path.exists():
            results[episode_id] = {"skipped": True, "reason": "Optional local episode is not present in this checkout"}
            continue
        paths = [p for p in ep.root.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        before = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in paths}
        storyboard_hash = file_sha256(ep.storyboard_path)
        storyboard = StoryboardSpec.model_validate(yaml.safe_load(ep.storyboard_path.read_text(encoding="utf-8")))
        # Any render attempt is an error: untouched, completed old shots must reuse cache.
        original_run = subprocess.run
        def only_probe(cmd, *args, **kwargs):
            assert str(cmd[0]) == cfg.ffprobe_bin, f"Unexpected render attempt: {cmd[0]}"
            return original_run(cmd, *args, **kwargs)
        with patch("studio.blender_runner.subprocess.run", side_effect=only_probe):
            stage = run_blender_stage(ep)
        assert all(shot["skipped"] for shot in stage["shots"]), stage
        status = original_run([cfg.python_bin, "-m", "studio.cli", "status", episode_id], capture_output=True, text=True, check=True)
        assert json.loads(status.stdout)["episode_id"] == episode_id
        for command in ("run-stage", "render-shot"):
            original_run([cfg.python_bin, "-m", "studio.cli", command, "--help"], capture_output=True, check=True)
        assert file_sha256(ep.storyboard_path) == storyboard_hash
        after = {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in paths}
        assert before == after, "Existing episode was modified"
        results[episode_id] = {"shots": len(storyboard.shots), "engines": sorted({s.engine for s in storyboard.shots}),
                               "blender_stage": stage, "cli_status": "passed", "cli_help": "passed",
                               "existing_files_unchanged": len(paths)}
    out = cfg.episodes_dir / "003_cg_pipeline_smoke/reports/legacy_compatibility.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

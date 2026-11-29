"""Stage 7 scheduling contracts; Blender itself is covered by the smoke verifier."""
import json
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml

from studio.config import get_config
from studio.episode import EpisodeWorkspace, file_sha256
from studio.models import ShotSpec, StoryboardSpec
from studio import blender_runner, pipeline


def make_shot(**overrides):
    return ShotSpec.model_validate({"shot_id": "s01", "chapter": "test", "engine": "blender",
        "duration_sec": 2, "script_path": "blender/scene.py", "narration": "test", "visual_goal": "cube", **overrides})


class Stage7CG(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cfg = replace(get_config(), workspace_root=Path(self.temp.name), episodes_dir=Path(self.temp.name) / "episodes")
        self.ep = EpisodeWorkspace("004_stage7_test", self.cfg)
        self.ep.init_episode("test")
        self.script = self.ep.root / "blender/scene.py"
        self.script.write_text("def build_scene(config):\n    pass\n", encoding="utf-8")

    def storyboard(self, **shot_overrides):
        shot = make_shot(**shot_overrides)
        sb = StoryboardSpec.model_validate({"episode_id": self.ep.episode_id, "title": "test",
            "intro": {"headline": "test", "subheadline": "test"},
            "outro": {"takeaway": "test", "citation": "test"}, "shots": [shot.model_dump()]})
        self.ep.storyboard_path.write_text(yaml.safe_dump(sb.model_dump()), encoding="utf-8")
        return shot

    def test_model_rejects_typos_and_cg_config_on_other_engines(self):
        for values in ({"blender_mode": "mistyped"}, {"blender_cg": {"presett": "draft"}},
                       {"blender_cg": {"overrides": {"invalid": {}}}},
                       {"blender_cg": {}, "engine": "remotion_native"},
                       {"blender_mode": "legacy", "blender_cg": {}}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                make_shot(**values)

    def test_detects_builders_without_executing_and_respects_legacy_override(self):
        from studio.blender_stage import is_cg_shot
        self.script.write_text("raise RuntimeError('must not import')\ndef build_scene(config):\n    pass\n", encoding="utf-8")
        self.assertTrue(is_cg_shot(self.ep, make_shot()))
        self.assertFalse(is_cg_shot(self.ep, make_shot(blender_mode="legacy")))
        self.script.write_text("# build_scene(config) in a comment\ndef main():\n    pass\n", encoding="utf-8")
        self.assertFalse(is_cg_shot(self.ep, make_shot()))
        self.assertTrue(is_cg_shot(self.ep, make_shot(blender_mode="cg")))

    def test_default_builder_schedules_three_presets_and_publishes_final(self):
        from studio import blender_stage
        calls = []
        def render(ep, script, preset, overrides, force=False, dependencies=None):
            calls.append((preset, overrides, force, dependencies))
            return {"preset": preset, "output": f"{preset}.mp4", "source_hash": preset,
                    "config": overrides, "skipped": False}
        with patch.object(blender_runner, "render_cg_script", side_effect=render), patch.object(blender_stage, "publish_cg_shot", return_value={"output": "s01.mp4", "skipped": False}) as publish:
            result = blender_runner.render_blender_shot(self.ep, make_shot())
        self.assertEqual([c[0] for c in calls], ["still", "draft", "cg_final"])
        self.assertTrue(all(c[1]["frame_count"] == 60 for c in calls))
        self.assertEqual(calls[0][1]["frames"], [1, 30, 60])
        self.assertEqual(publish.call_count, 1)
        self.assertTrue(result["ready_for_compositing"])
        self.assertEqual(result["output"], "s01.mp4")

    def test_preview_does_not_publish_and_final_fps_controls_duration(self):
        from studio import blender_stage
        shot = make_shot(blender_cg={"preset": "draft", "overrides": {"draft": {"fps": 24}}})
        with patch.object(blender_runner, "render_cg_script", return_value={"preset": "draft", "output": "draft.mp4", "source_hash": "draft", "skipped": False}) as render, patch.object(blender_stage, "publish_cg_shot") as publish:
            result = blender_runner.render_blender_shot(self.ep, shot)
        self.assertEqual(render.call_args.args[2], "draft")
        self.assertEqual(render.call_args.args[3]["frame_count"], 48)
        self.assertFalse(result["ready_for_compositing"])
        publish.assert_not_called()

    def test_preview_stage_stays_incomplete_and_blocks_compositing(self):
        self.storyboard()
        self.ep.mark_stage(5, "completed")
        with patch.object(pipeline, "run_blender_stage", return_value={"count": 1, "shots": [], "ready_for_compositing": False}):
            pipeline.execute_stage(self.ep.episode_id, 7, cfg=self.cfg, blender_preset="still")
        self.assertEqual(self.ep.load_state()["stages"]["7"]["status"], "preview_ready")
        self.ep.mark_stage(6, "completed")
        self.ep.mark_stage(9, "completed")
        with self.assertRaisesRegex(RuntimeError, "Stage 7"):
            pipeline._assert_prerequisites(self.ep, 10)

    def test_dependencies_are_resolved_relative_to_episode(self):
        from studio import blender_stage
        asset = self.ep.root / "blender/module.py"
        asset.write_text("# dependency", encoding="utf-8")
        shot = make_shot(blender_cg={"preset": "still", "dependencies": ["blender/module.py"]})
        with patch.object(blender_runner, "render_cg_script", return_value={"preset": "still", "output": "still.png", "source_hash": "still", "skipped": False}) as render:
            blender_stage.render_cg_shot(self.ep, shot)
        self.assertEqual(render.call_args.kwargs["dependencies"], [asset])

    def video_final(self, resolution=(1920, 1080), fps=30, color="blue"):
        if not self.cfg.ffmpeg_bin or not self.cfg.ffprobe_bin:
            self.skipTest("Local FFmpeg/FFprobe required for video publication contracts")
        source = self.ep.root / "blender/renders/native.mp4"
        subprocess.run([self.cfg.ffmpeg_bin, "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i",
            f"color=c={color}:s={resolution[0]}x{resolution[1]}:r={fps}", "-frames:v", str(fps * 2),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p", "-an", str(source)],
            capture_output=True, check=True)
        return {"output": str(source), "source_hash": file_sha256(source),
                "config": {"resolution": list(resolution), "fps": fps, "frame_count": fps * 2}}

    def test_native_publication_is_atomic_cached_and_recovers_missing_state(self):
        from studio.blender_stage import publish_cg_shot
        final = self.video_final()
        first = publish_cg_shot(self.ep, make_shot(), final)
        output = Path(first["output"])
        self.assertEqual(output.read_bytes(), Path(final["output"]).read_bytes())
        before = output.stat().st_mtime_ns
        self.assertTrue(publish_cg_shot(self.ep, make_shot(), final)["skipped"])
        self.assertEqual(output.stat().st_mtime_ns, before)
        state = self.ep.load_state()
        state["shots"] = {}
        self.ep.save_state(state)
        publish_cg_shot(self.ep, make_shot(), final)
        self.assertIn("blender", self.ep.load_state()["shots"]["s01"])
        output.write_bytes(b"damaged alias")
        repaired = publish_cg_shot(self.ep, make_shot(), final)
        self.assertFalse(repaired["skipped"])
        self.assertEqual(output.read_bytes(), Path(final["output"]).read_bytes())
        self.assertFalse(output.with_suffix(".partial.mp4").exists())

    def test_publication_conforms_720p24_to_1080p30(self):
        from studio.blender_stage import publish_cg_shot
        final = self.video_final((1280, 720), 24)
        before = file_sha256(Path(final["output"]))
        result = publish_cg_shot(self.ep, make_shot(), final)
        self.assertTrue(result["conformed"])
        self.assertEqual((result["width"], result["height"], result["fps"], result["frames"]), (1920, 1080, 30, 60))
        self.assertFalse(result["audio"])
        self.assertEqual(file_sha256(Path(final["output"])), before)

    def test_forced_same_configuration_rerender_replaces_published_bytes(self):
        from studio.blender_stage import publish_cg_shot
        final = self.video_final()
        first = publish_cg_shot(self.ep, make_shot(), final)
        before = file_sha256(Path(first["output"]))
        updated = self.video_final(color="red")
        updated["source_hash"] = final["source_hash"]  # same scene/config, new actual output
        result = publish_cg_shot(self.ep, make_shot(), updated)
        self.assertFalse(result["skipped"])
        self.assertNotEqual(file_sha256(Path(result["output"])), before)
        self.assertEqual(Path(result["output"]).read_bytes(), Path(updated["output"]).read_bytes())

    def test_final_failure_preserves_preview_records_and_fails_stage(self):
        self.storyboard()
        self.ep.mark_stage(5, "completed")
        def renderer(ep, script, preset, overrides, **kwargs):
            if preset == "cg_final":
                raise RuntimeError("simulated interruption")
            return {"preset": preset, "output": str(ep.root / f"{preset}.mp4"),
                    "source_hash": preset, "config": overrides, "skipped": False}
        from studio import blender_stage
        with patch.object(blender_runner, "render_cg_script", side_effect=renderer), patch.object(blender_stage, "publish_cg_shot") as publish:
            with self.assertRaisesRegex(RuntimeError, "interruption"):
                pipeline.execute_stage(self.ep.episode_id, 7, cfg=self.cfg)
            publish.assert_not_called()
        state = self.ep.load_state()
        self.assertEqual(state["stages"]["7"]["status"], "failed")
        self.assertIn("cg_still", state["shots"]["s01"])
        self.assertIn("cg_draft", state["shots"]["s01"])
        self.assertNotIn("blender", state["shots"]["s01"])

    def test_single_shot_preview_invalidates_completed_stage(self):
        self.storyboard()
        self.ep.mark_stage(7, "completed")
        with patch.object(blender_runner, "render_cg_script", return_value={"preset": "still", "output": "frame.png", "source_hash": "still", "skipped": False}):
            pipeline.rerender_single_shot(self.ep.episode_id, "s01", cfg=self.cfg, blender_preset="still")
        self.assertEqual(self.ep.load_state()["stages"]["7"]["status"], "preview_ready")

    def test_single_final_reconciles_all_shots_without_accepting_stale_others(self):
        from studio.blender_stage import render_cg_shot
        shot = self.storyboard()
        final = self.video_final()
        def renderer(ep, script, preset, options, **kwargs):
            config = {**options, "preset": preset}
            return {**final, "config": config, "preset": preset, "skipped": False,
                    "source_hash": blender_runner.cg_source_hash(ep, script, config, kwargs.get("dependencies"))}
        self.ep.mark_stage(7, "preview_ready")
        with patch.object(blender_runner, "render_cg_script", side_effect=renderer):
            pipeline.rerender_single_shot(self.ep.episode_id, "s01", cfg=self.cfg, blender_preset="cg_final")
        self.assertEqual(self.ep.load_state()["stages"]["7"]["status"], "completed")
        second_script = self.ep.root / "blender/second.py"
        second_script.write_text(self.script.read_text(encoding="utf-8"), encoding="utf-8")
        second = make_shot(shot_id="s02", script_path="blender/second.py")
        sb = yaml.safe_load(self.ep.storyboard_path.read_text(encoding="utf-8"))
        sb["shots"].append(second.model_dump())
        self.ep.storyboard_path.write_text(yaml.safe_dump(sb), encoding="utf-8")
        with patch.object(blender_runner, "render_cg_script", side_effect=renderer):
            render_cg_shot(self.ep, second, preset="cg_final")
            second_script.write_text("# changed other shot\n" + second_script.read_text(encoding="utf-8"), encoding="utf-8")
            pipeline.rerender_single_shot(self.ep.episode_id, "s01", cfg=self.cfg, blender_preset="cg_final")
        state = self.ep.load_state()["stages"]["7"]
        self.assertEqual(state["status"], "pending")
        self.assertEqual(state["details"]["pending_shots"], ["s02"])

    def test_invalid_dependency_or_settings_fail_before_any_render(self):
        from studio.blender_stage import render_cg_shot
        for recipe in ({"dependencies": ["../other/asset.exr"]}, {"overrides": {"still": {"frames": [61]}}}):
            with patch.object(blender_runner, "render_cg_script") as render, self.assertRaises((ValueError, FileNotFoundError)):
                render_cg_shot(self.ep, make_shot(blender_cg=recipe))
            render.assert_not_called()


if __name__ == "__main__":
    unittest.main()

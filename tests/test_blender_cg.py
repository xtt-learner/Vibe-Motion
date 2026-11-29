"""Contract tests for opt-in CG rendering and protection of the existing pipeline."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from studio.config import get_config
from studio.episode import EpisodeWorkspace
from studio import blender_runner


class CGContracts(unittest.TestCase):
    def test_presets_and_invalid_inputs(self):
        from studio.cg_config import resolve_cg_config
        self.assertEqual(resolve_cg_config("still")["samples"], 32)
        self.assertEqual(resolve_cg_config("draft")["resolution"], [1280, 720])
        self.assertEqual(resolve_cg_config("cg_final")["samples"], 128)
        final = resolve_cg_config("cg_final", {"resolution": [3840, 2160], "fps": 24})
        self.assertTrue(final["motion_blur"])
        self.assertEqual(final["fps"], 24)
        for kwargs in ({"samples": 0}, {"fps": 25}, {"frames": [0]},
                       {"resolution": [100, 100]}, {"engine": "oops"},
                       {"frame_count": 0}, {"frame_count": True}, {"unknown": 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                resolve_cg_config("cg_final", kwargs)

    def test_frame_selection_and_environment(self):
        from studio.cg_config import resolve_cg_config, parse_frames
        self.assertEqual(parse_frames("1,45,90"), [1, 45, 90])
        self.assertEqual(parse_frames("1,1,3"), [1, 3])
        with patch.dict("os.environ", {"STUDIO_CG_CONFIG": '{"samples":64}', "STUDIO_CG_PRESET": "still"}):
            self.assertEqual(resolve_cg_config(None)["samples"], 64)
            self.assertEqual(resolve_cg_config("still", {"samples": 8})["samples"], 8)
        with self.assertRaises(ValueError):
            parse_frames("1,-3")

    def test_png_validation_rejects_empty_truncated_and_wrong_size(self):
        from studio.cg_config import valid_png
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.png"
            self.assertFalse(valid_png(path, [16, 9]))
            path.touch()
            self.assertFalse(valid_png(path, [16, 9]))
            Image.new("RGB", (16, 9), "blue").save(path)
            self.assertTrue(valid_png(path, [16, 9]))
            self.assertFalse(valid_png(path, [32, 18]))
            path.write_bytes(path.read_bytes()[:-8])
            self.assertFalse(valid_png(path, [16, 9]))
            # A valid zlib stream/CRC is insufficient if pixel rows are missing.
            import struct
            import zlib
            def chunk(kind, data):
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
            path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 9, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"short pixels")) + chunk(b"IEND", b""))
            self.assertFalse(valid_png(path, [16, 9]))

    def test_reject_cross_episode_output_and_script_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = replace(get_config(), workspace_root=root, episodes_dir=root / "episodes")
            ep = EpisodeWorkspace("test", cfg)
            other = root / "episodes" / "other" / "scene.py"
            other.parent.mkdir(parents=True)
            other.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                blender_runner.render_cg_script(ep, other, "still")
            with self.assertRaises(ValueError):
                blender_runner.render_cg_script(EpisodeWorkspace("../escape", cfg), other, "still")

    def test_cache_invalidation_and_repair_of_incomplete_sequence(self):
        from PIL import Image
        from studio.cg_config import valid_png
        with tempfile.TemporaryDirectory() as tmp:
            cfg = replace(get_config(), workspace_root=Path(tmp), episodes_dir=Path(tmp) / "episodes", blender_bin="test-blender")
            ep = EpisodeWorkspace("test", cfg)
            ep.init_episode("CG state recovery test")
            script = ep.root / "blender" / "scene.py"
            script.write_text("# first scene", encoding="utf-8")
            rendered = []

            def simulate_blender(workspace, job_path, log_path):
                job = json.loads(job_path.read_text(encoding="utf-8"))
                config = job["config"]
                for frame in config["frames"]:
                    path = Path(job["frames_dir"]) / f"frame_{frame:04d}.png"
                    if not valid_png(path, config["resolution"]):
                        Image.new("RGB", config["resolution"], "blue").save(path)
                        rendered.append(frame)
                Path(job["report"]).write_text(json.dumps({"frames_total": len(config["frames"])}), encoding="utf-8")

            with patch.object(blender_runner, "_run_cg_blender", side_effect=simulate_blender):
                first = blender_runner.render_cg_script(ep, script, "still", {"frames": [1, 3]})
                valid_frame = Path(first["outputs"][0])
                before = valid_frame.stat().st_mtime_ns
                state = ep.load_state()
                state["shots"] = {}
                ep.save_state(state)
                self.assertTrue(blender_runner.render_cg_script(ep, script, "still", {"frames": [1, 3]})["skipped"])
                self.assertEqual(ep.load_state()["shots"]["scene"]["cg_still"]["source_hash"], first["source_hash"])
                (valid_frame.parent.parent / "result.json").write_text('{"partial', encoding="utf-8")
                blender_runner.render_cg_script(ep, script, "still", {"frames": [1, 3]})
                Path(first["outputs"][1]).write_bytes(b"broken placeholder")
                repaired = blender_runner.render_cg_script(ep, script, "still", {"frames": [1, 3]})
                self.assertFalse(repaired["skipped"])
                self.assertEqual(rendered, [1, 3, 3])
                self.assertEqual(valid_frame.stat().st_mtime_ns, before)
                self.assertTrue(valid_png(Path(first["outputs"][1]), [1280, 720]))
                script.write_text("# changed scene", encoding="utf-8")
                changed = blender_runner.render_cg_script(ep, script, "still", {"frames": [1, 3]})
                self.assertNotEqual(first["frames_dir"], changed["frames_dir"])
                new_settings = blender_runner.render_cg_script(ep, script, "still", {"samples": 64, "frames": [1, 3]})
                self.assertNotEqual(changed["frames_dir"], new_settings["frames_dir"])

    def test_refuses_encoding_incomplete_renderer_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = replace(get_config(), workspace_root=Path(tmp), episodes_dir=Path(tmp) / "episodes", blender_bin="test-blender", ffmpeg_bin="ffmpeg", ffprobe_bin="ffprobe")
            ep = EpisodeWorkspace("test", cfg)
            ep.ensure_dirs()
            script = ep.root / "blender" / "scene.py"
            script.write_text("# scene", encoding="utf-8")
            with patch.object(blender_runner, "_run_cg_blender"), self.assertRaisesRegex(RuntimeError, "Incomplete PNG"):
                blender_runner.render_cg_script(ep, script, "cg_final", {"frame_count": 2})

    def test_legacy_call_and_cache_unchanged_even_with_cg_environment(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            cfg = replace(get_config(), workspace_root=Path(tmp), episodes_dir=Path(tmp) / "episodes", blender_bin="blender")
            ep = EpisodeWorkspace("001_3dgs", cfg)
            ep.init_episode("test")
            script = ep.root / "blender" / "shot.py"
            script.write_text("# legacy", encoding="utf-8")
            shot = SimpleNamespace(shot_id="s02", script_path="blender/shot.py", duration_sec=2)
            with patch.dict("os.environ", {"STUDIO_CG_PRESET": "cg_final"}), patch.object(blender_runner.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run, patch.object(blender_runner, "probe_video_stream", return_value={"width": 1920}):
                result = blender_runner.render_blender_shot(ep, shot)
                cmd = run.call_args.args[0]
                self.assertEqual(cmd[cmd.index("--") + 1:], ["--output", result["output"], "--frames", "60", "--fps", "30"])
                Path(result["output"]).write_bytes(b"x" * 2048)
                self.assertTrue(blender_runner.render_blender_shot(ep, shot)["skipped"])
                self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()

"""Exercise the skill's offline inspection sheet independently of Blender."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / ".agents/skills/produce-blender-cg/scripts/inspect_stills.py"


class StillReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.episode = self.root / "episodes" / "case"
        self.preview = self.episode / "preview"
        self.preview.mkdir(parents=True)
        self.current = self.preview / "f215.png"
        self.other = self.episode / "blender/renders/shot/still/old/frames/frame_0215.png"
        self.other.parent.mkdir(parents=True)
        Image.new("RGB", (640, 360), "red").save(self.current)
        Image.new("RGB", (640, 360), "blue").save(self.other)

    def run_sheet(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "case", *args], cwd=self.root,
                              text=True, capture_output=True)

    def test_comparison_keeps_sources_and_exposes_grayscale_and_native_detail(self):
        im = Image.open(self.current).copy()
        im.putpixel((555, 300), (1, 222, 3))
        im.save(self.current)
        original = self.current.read_bytes()
        run = self.run_sheet("preview/f215.png", "--compare", str(self.other.parent.relative_to(self.episode)),
                             "--focus", "0.9", "0.85")
        self.assertEqual(run.returncode, 0, run.stderr)
        proof = Path(run.stdout.strip())
        self.assertEqual(proof.parent, self.episode / "reports" / "still_review")
        with Image.open(proof) as sheet:
            # Color, monochrome and unfiltered native crop. Compare like for like.
            self.assertIn((1, 222, 3), {rgb for _, rgb in sheet.getcolors(65536)})
            for x, y in [(100, 100), (100, sheet.height - 70)]:
                expected = (255, 0, 0) if y == 100 else (0, 0, 255)
                self.assertEqual(sheet.getpixel((x, y)), expected)
                gray = sheet.getpixel((sheet.width // 2, y))
                self.assertEqual(len(set(gray)), 1)
                self.assertGreater(gray[0], 0)
        self.assertEqual(self.current.read_bytes(), original)
        self.assertFalse((self.episode / "state.json").exists())

    def test_rejects_missing_mismatched_or_damaged_pairs_before_writing(self):
        source = str(self.other.relative_to(self.episode))
        for mode in ("missing", "dimensions", "damaged"):
            with self.subTest(mode=mode):
                if mode == "missing":
                    self.current.rename(self.preview / "f216.png")
                elif mode == "dimensions":
                    Image.new("RGB", (500, 300)).save(self.current)
                else:
                    self.current.write_bytes(self.other.read_bytes()[:-16])
                run = self.run_sheet(source, "--compare", "preview")
                self.assertNotEqual(run.returncode, 0)
                self.assertFalse(list((self.episode / "reports").rglob("*.png")))

    def test_paths_cannot_cross_episodes_or_write_through_symlinks(self):
        peer = self.root / "episodes" / "other"
        peer.mkdir()
        Image.new("RGB", (100, 100)).save(peer / "f215.png")
        for args in [("../other/f215.png",), ("preview/f215.png", "--compare", "../other"),
                     ("preview/f215.png", "--focus", "1.1", "0")]:
            with self.subTest(args=args):
                self.assertNotEqual(self.run_sheet(*args).returncode, 0)
        try:
            (self.episode / "reports").symlink_to(peer, target_is_directory=True)
        except OSError:
            self.skipTest("Host does not permit symlinks")
        self.assertNotEqual(self.run_sheet("preview/f215.png").returncode, 0)
        self.assertEqual(list(peer.iterdir()), [peer / "f215.png"])

    def test_sheet_sorts_shot_frames_by_number_and_does_not_overwrite_a_prior_review(self):
        Image.new("RGB", (640, 360), "green").save(self.preview / "f9.png")
        run = self.run_sheet("preview/f215.png", "preview/f9.png")
        self.assertEqual(run.returncode, 0, run.stderr)
        proof = Path(run.stdout.strip())
        with Image.open(proof) as sheet:
            self.assertEqual(sheet.getpixel((100, 100)), (0, 128, 0))
        first = proof.read_bytes()
        Image.new("RGB", (640, 360), "white").save(self.current)
        new = self.run_sheet("preview/f215.png", "preview/f9.png")
        self.assertEqual(new.returncode, 0, new.stderr)
        self.assertNotEqual(proof, Path(new.stdout.strip()))
        self.assertEqual(first, proof.read_bytes())

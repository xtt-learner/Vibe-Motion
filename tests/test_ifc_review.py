"""Checks for the local IFC renderer. No bpy, asset library or GPU required."""
import importlib.util
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


def load(name):
    tools = Path(__file__).resolve().parents[1]/'episodes/008_hk_fpv_run/tools'
    spec = importlib.util.spec_from_file_location(name, tools/f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review = load('render_ifc_material_review')
cache = load('ifc_scene_cache')


class ReviewTests(unittest.TestCase):
    def test_frames(self):
        self.assertEqual(review.parse_args([]).frames, [330,310,256,343])
        self.assertEqual(review.parse_args(['--profile','compare']).frames,[330])
        self.assertEqual(review.parse_args(['--frames','1,840,1']).frames,[1,840])
        with self.assertRaises(SystemExit):
            review.parse_args(['--frames','841'])

    def test_profiles_reset_and_do_not_change_the_cap(self):
        c = SimpleNamespace()
        for profile, bounces, adaptive in [('fast',(4,2,2),True), ('balanced',(8,4,4),True),
                                            ('baseline',(8,4,4),False)]:
            review.apply_profile(c,profile,128,True)
            self.assertEqual((c.max_bounces,c.diffuse_bounces,c.glossy_bounces),bounces)
            self.assertEqual(c.samples,128)
            self.assertEqual(c.use_adaptive_sampling,adaptive)
            self.assertEqual(c.denoising_use_gpu,adaptive)
        review.apply_profile(c,'balanced',64,False)
        self.assertFalse(c.denoising_use_gpu)
        self.assertEqual(c.adaptive_threshold,.02)

    def test_device_selection(self):
        self.assertEqual(review.select_backend(1500),'CPU')
        self.assertEqual(review.select_backend(6400),'OPTIX')
        self.assertEqual(review.select_backend(None),'AUTO')

    def test_oom_retries_are_bounded(self):
        c = SimpleNamespace(denoising_use_gpu=True)
        state = dict(device={'backend':'OPTIX'},gpu_oidn=True,retries=[])
        render = Mock(side_effect=RuntimeError('Out of GPU memory'))
        cpu = Mock(return_value={'backend':'CPU'})
        with self.assertRaisesRegex(RuntimeError,'memory'):
            review.render_with_retry(render,c,state,cpu)
        self.assertEqual(render.call_count,3)
        cpu.assert_called_once()
        self.assertFalse(c.denoising_use_gpu)
        self.assertFalse(state['gpu_oidn'])

    def test_oidn_retry_does_not_disable_gpu_tracing(self):
        c = SimpleNamespace(denoising_use_gpu=True)
        state = dict(device={'backend':'OPTIX'},gpu_oidn=True,retries=[])
        cpu = Mock()
        render = Mock(side_effect=[RuntimeError('OIDN failed'),None])
        review.render_with_retry(render,c,state,cpu)
        cpu.assert_not_called()
        self.assertEqual(render.call_count,2)
        self.assertFalse(c.denoising_use_gpu)
        with self.assertRaisesRegex(RuntimeError,'permission'):
            review.render_with_retry(Mock(side_effect=RuntimeError('permission denied')),c,state,cpu)

    def test_only_shading_can_change_without_invalidating_city(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ep = root/'episodes/008'
            code = ep/'blender'
            assets = root/'assets'
            code.mkdir(parents=True)
            (assets/'official/full_detail').mkdir(parents=True)
            (assets/'manifest.json').write_text('{"models":[{"path":"tile.glb"}]}')
            for f in ['official/corridor_index.json','osm_hk_corridor.json','tile.glb']:
                (assets/f).write_bytes(b'test')
            for f in ['camera_pre_kowloon.json','cwb_camera_locked.json',
                      'spiral_motion.npz','harbour_land_mask.png']:
                (code/f).write_bytes(b'test')
            src = code/'ifc_curtain.py'
            def key():
                return cache.scene_key(ep,assets,'4.4')
            src.write_text('def make_palette(): return 1\nheight=415')
            start = key()
            src.write_text('def make_palette(): return 2\nheight=415')
            self.assertEqual(start,key())
            src.write_text('def make_palette(): return 2\nheight=396')
            self.assertNotEqual(start,key())
            for file in [code/'spiral_motion.npz', assets/'tile.glb',
                         assets/'official/full_detail/tile.blend',assets/'textures_sharp/t.png']:
                before = key()
                file.parent.mkdir(exist_ok=True)
                file.write_bytes(b'changed input')
                self.assertNotEqual(before,key())
            self.assertNotEqual(key(),cache.scene_key(ep,assets,'other build'))

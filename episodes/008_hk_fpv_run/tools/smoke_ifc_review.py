"""Blender integration test. Uses the factory cube and never opens the city assets."""
import json
from pathlib import Path
import sys
import tempfile

import bpy

EP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EP/'tools'),str(EP/'blender'),str(EP.parents[1])]
import ifc_curtain
import ifc_scene_cache
import render_ifc_material_review as review
import urban_scene
from studio.cg_config import valid_png


def cube(config):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    ob = bpy.data.objects['Cube']
    ob['survey_tile'] = 'IFC_OFFICIAL_EXTERIOR'
    mats, layout = ifc_curtain.make_palette()
    ob['ifc_palette_layout'] = json.dumps(layout)
    ob.data.materials.clear()
    for material in mats:
        ob.data.materials.append(material)
    bpy.context.scene.frame_end = 840
    bpy.context.scene.render.motion_blur_shutter = .15


def main():
    with tempfile.TemporaryDirectory() as tmp:
        review.EP = Path(tmp)
        review.SIZE = [128, 72]
        urban_scene.build_scene = cube
        ifc_scene_cache.scene_key = lambda *args: 'smoke-test'
        review.main(['--profile','compare'])
        root = review.EP/'blender/renders/ifc_material_review'
        reports = list(root.glob('*/timings.json'))
        first = json.loads(reports[0].read_text())
        assert first['cache'] == 'saved'
        assert [row['profile'] for row in first['frames']] == list(review.PROFILES)
        assert all(valid_png(Path(row['path']), review.SIZE) for row in first['frames'])
        original = ifc_curtain.make_palette

        def recolor():
            mats, layout = original()
            mats[0]['refreshed'] = True
            return mats, layout

        ifc_curtain.make_palette = recolor
        review.main(['--frames','256'])
        second, = set(root.glob('*/timings.json')) - set(reports)
        hit = json.loads(second.read_text())
        assert hit['cache'] == 'hit' and hit['frames'][0]['frame'] == 256
        assert bpy.data.objects['Cube'].data.materials[0].get('refreshed')
        print('[IFC SMOKE PASSED]',bpy.app.version_string,first['device'],flush=True)


if __name__ == '__main__':
    main()

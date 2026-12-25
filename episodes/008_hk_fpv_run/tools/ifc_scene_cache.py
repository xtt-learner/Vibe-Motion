"""One local, versioned snapshot of the audited city for IFC still reviews."""
import ast
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


def scene_key(ep, assets, blender_build):
    """Hash small inputs. Track the large local tile library by path, size and mtime."""
    code = ep/'blender'
    helpers = ep.parents[1]/'studio/blender_cg'
    digest = hashlib.sha256()
    def add(value):
        digest.update(str(value).encode('utf-8') + b'\0')

    add(blender_build)
    add(assets.resolve())
    add(ep.resolve())
    files = [*code.glob('*.py'), *helpers.glob('*.py'), Path(__file__)]
    files += [code/name for name in ('camera_pre_kowloon.json','cwb_camera_locked.json',
                                     'spiral_motion.npz','harbour_land_mask.png')]
    manifest = assets/'manifest.json'
    files += [manifest, assets/'official/corridor_index.json', assets/'osm_hk_corridor.json']
    for path in sorted(files):
        add(path)
        if path.name == 'ifc_curtain.py':
            # Only the material factory is rerun on cache hits. Occupancy,
            # geometry and assignment changes must still trigger a full audit.
            tree = ast.parse(path.read_text(encoding='utf-8-sig'))
            tree.body = [n for n in tree.body if not (
                isinstance(n, ast.FunctionDef) and n.name == 'make_palette')]
            add(ast.dump(tree))
        else:
            digest.update(hashlib.sha256(path.read_bytes()).digest())

    large = [assets/item['path'] for item in json.loads(manifest.read_text('utf-8'))['models']]
    large.extend((assets/'official/full_detail').glob('*.blend'))
    large.extend((assets/'textures_sharp').rglob('*.png'))
    for path in sorted(large):
        add(path)
        if path.exists():
            stat = path.stat()
            add((stat.st_size,stat.st_mtime_ns))
        else:
            add('absent')
    return digest.hexdigest()


def restore(bpy, path, key, palette):
    if not path.is_file():
        return False
    try:
        result = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        scene = bpy.context.scene
        if 'FINISHED' not in result or scene.get('ifc_review_key') != key or not scene.camera:
            return False
        hero, = [o for o in scene.objects if o.get('survey_tile') == 'IFC_OFFICIAL_EXTERIOR']
        slots = hero.data.materials
        current = [(i,m['ifc_role']) for i,m in enumerate(slots) if m and 'ifc_role' in m]
        fresh, layout = palette()
        if (hero['ifc_palette_layout'] != json.dumps(layout)
                or [name for _,name in current] != [m['ifc_role'] for m in fresh]):
            return False
        for (index,_), material in zip(current,fresh):
            slots[index] = material
        bpy.context.view_layer.update()
        return True
    except (RuntimeError, OSError, KeyError, ValueError, TypeError) as exc:
        print('[IFC] Rebuilding unreadable cache:',exc,flush=True)
        return False


def save(bpy, path, key):
    # Never overwrite a known-good snapshot with a partial write.
    path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(path.parent).free < 5 * 1024**3:
        print('[IFC] Cache write skipped, less than 5 GiB free',flush=True)
        return False
    scene = bpy.context.scene
    scene['ifc_review_key'] = key
    try:
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            pending = Path(tmp)/'city.blend'
            result = bpy.ops.wm.save_as_mainfile(filepath=str(pending), copy=True,
                                                  compress=True, relative_remap=False)
            if 'FINISHED' in result and pending.stat().st_size > 0:
                pending.replace(path)
                return True
    except (RuntimeError, OSError) as exc:
        print('[IFC] Snapshot unavailable, continuing in memory:',exc,flush=True)
    return False

"""Local IFC still review. No movie, publication or handoff writes."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
PROFILES = ('baseline', 'balanced', 'fast')
SIZE = [1920, 1080]


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=(*PROFILES, 'compare'), default='balanced')
    parser.add_argument('--cache', choices=('auto', 'refresh', 'off'), default='auto')
    parser.add_argument('--frames', help='Comma-separated frame numbers in 1..840')
    args = parser.parse_args(argv)
    if args.frames is None:
        args.frames = [330] if args.profile == 'compare' else [330, 310, 256, 343]
    else:
        try:
            args.frames = list(dict.fromkeys(int(f) for f in args.frames.split(',')))
        except ValueError:
            parser.error('Expected e.g. --frames 330,343')
        if not all(1 <= f <= 840 for f in args.frames):
            parser.error('Frames must be in 1..840')
    return args


def free_vram():
    try:
        output = subprocess.check_output(
            ['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
            text=True, timeout=8, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return int(output.splitlines()[0])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def select_backend(free):
    # The full city with 2K atlases used ~3.9 GiB on the review laptop.
    if free is None:
        return 'AUTO'
    return 'OPTIX' if free >= 3950 else 'CPU'


def apply_profile(cycles, profile, samples, gpu_oidn):
    cycles.samples = samples
    cycles.use_adaptive_sampling = profile != 'baseline'
    cycles.adaptive_threshold = .02
    cycles.denoising_use_gpu = profile != 'baseline' and gpu_oidn
    bounces = (4, 2, 2) if profile == 'fast' else (8, 4, 4)
    cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = bounces


def render_with_retry(render, cycles, state, select_cpu):
    # Keep GPU tracing when just the denoiser cannot allocate its buffers.
    while True:
        try:
            render()
            return
        except RuntimeError as exc:
            msg = str(exc).lower()
            oom = any(s in msg for s in ('out of memory', 'out of gpu memory',
                                         'cuda_error_out_of_memory', 'failed to allocate'))
            if cycles.denoising_use_gpu and (oom or 'denois' in msg or 'oidn' in msg):
                cycles.denoising_use_gpu = state['gpu_oidn'] = False
                reason = 'Retrying with CPU denoising'
            elif oom and state['device']['backend'] != 'CPU':
                state['device'] = select_cpu()
                state['gpu_oidn'] = False
                reason = 'Retrying on CPU'
            else:
                raise
            print('[IFC]', reason, exc, flush=True)
            state['retries'].append(f'{reason}: {exc}')


def load_city(bpy, args):
    from urban_scene import build_scene
    from studio.blender_cg.paths import resolve_asset_path
    from ifc_curtain import make_palette
    import ifc_scene_cache as cache

    (EP/'reports').mkdir(exist_ok=True)
    key = None
    if args.cache != 'off':
        key = cache.scene_key(EP, resolve_asset_path('3d/hongkong'), bpy.app.build_hash)
        path = EP/'blender/renders/ifc_cache/city.blend'
        if args.cache == 'auto' and cache.restore(bpy, path, key, make_palette):
            print('[IFC] Reused city and refreshed IFC shading', flush=True)
            return 'hit'
    build_scene(dict(preset='still', frame_count=840, fps=30, frames=args.frames, samples=128,
                     resolution=SIZE, engine='cycles', motion_blur=True, backend='OPTIX',
                     render_pass='beauty'))
    if key and cache.save(bpy, path, key):
        return 'saved'
    return 'uncached'


def main(argv):
    args = parse_args(argv)
    sys.path[:0] = [str(ROOT), str(EP/'blender'), str(EP/'tools')]
    import bpy
    from studio.blender_cg.render_setup import configure_cycles_gpu, select_cycles_device, configure_agx_color
    from studio.cg_config import valid_png

    start = time.perf_counter()
    out = EP/'blender/renders/ifc_material_review'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    out.mkdir(parents=True)
    cache_status = load_city(bpy, args)
    built = time.perf_counter()
    scene = bpy.context.scene
    configure_cycles_gpu(scene, 128, SIZE, 30, True)
    configure_agx_color(scene, exposure=scene.get('cg_exposure', 0.))
    c = scene.cycles
    c.use_auto_tile = True
    c.tile_size = 512
    scene.render.use_simplify = True
    c.texture_limit_render = '2048'
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.use_placeholder = False
    report = dict(denoising=c.denoiser, inputs=c.denoising_input_passes, cache=cache_status,
                  max_texture_resolution=c.texture_limit_render, shutter=scene.render.motion_blur_shutter,
                  resolution=SIZE, scene_build_sec=round(built-start, 3), frames=[])

    def choose_device():
        free = free_vram()
        device = select_cycles_device(scene, select_backend(free))
        # Reserve extra room for OIDN. The option requests acceleration on
        # supported hardware, it does not prove which device OIDN used.
        gpu_oidn = device['backend'] == 'OPTIX' and free is not None and free >= 5100
        print('[IFC] free MiB:', free, 'device:', device, 'GPU OIDN eligible:', gpu_oidn, flush=True)
        return dict(device=device, gpu_oidn=gpu_oidn, retries=[])

    state = choose_device()
    report['device'] = state['device']
    compare = args.profile == 'compare'
    profiles = PROFILES if compare else [args.profile]
    print('[IFC REVIEW]', out, report, flush=True)
    for i, frame in enumerate(args.frames):
        if i and state['device']['backend'] == 'CPU':
            state = choose_device()
        scene.frame_set(frame)
        if compare:
            # Charge initial BVH/device synchronisation to a separate dry run.
            apply_profile(c, 'baseline', 1, False)
            t = time.perf_counter()
            render_with_retry(lambda: bpy.ops.render.render(write_still=False), c, state,
                              lambda: select_cycles_device(scene, 'CPU'))
            report.setdefault('warmup_sec', {})[frame] = round(time.perf_counter()-t, 3)
        for profile in profiles:
            folder = out/profile if compare else out
            folder.mkdir(exist_ok=True)
            image = folder/f'frame_{frame:04d}.png'
            scene.render.filepath = str(image)
            apply_profile(c, profile, 128 if frame == 330 else 64, state['gpu_oidn'])
            t = time.perf_counter()
            render_with_retry(lambda: bpy.ops.render.render(write_still=True), c, state,
                              lambda: select_cycles_device(scene, 'CPU'))
            elapsed = time.perf_counter()-t
            if not valid_png(image, SIZE):
                raise RuntimeError(f'Incomplete render: {image}')
            record = dict(frame=frame, profile=profile, device=state['device'], samples=c.samples,
                          adaptive=c.use_adaptive_sampling, gpu_oidn_requested=c.denoising_use_gpu,
                          bounces=[c.max_bounces,c.diffuse_bounces,c.glossy_bounces],
                          retries=state['retries'], render_sec=round(elapsed,3),
                          elapsed_sec=round(time.perf_counter()-start,3), path=str(image),
                          sha256=hashlib.sha256(image.read_bytes()).hexdigest())
            report['frames'].append(record)
            state['retries'] = []
            (out/'timings.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')
            print('[IFC SAVED]',record,flush=True)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])

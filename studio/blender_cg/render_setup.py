"""Cycles devices, AgX and a restrained cinematic compositor for Blender 4.4."""
import bpy

BACKENDS = ("OPTIX", "CUDA", "HIP", "METAL")


def select_cycles_device(scene, backend="AUTO"):
    """Return actual enabled devices; unavailable GPU backends fall back to CPU."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    attempts = []
    for candidate in BACKENDS if backend == "AUTO" else (() if backend == "CPU" else (backend,)):
        try:
            prefs.compute_device_type = candidate
            prefs.refresh_devices()
            devices = [d for d in prefs.devices if d.type == candidate]
            if devices:
                for device in prefs.devices:
                    device.use = device.type == candidate
                scene.cycles.device = "GPU"
                result = {"backend": candidate, "devices": [d.name for d in devices], "attempts": attempts}
                print(f"[CG] Cycles {candidate}: {', '.join(result['devices'])}", flush=True)
                return result
            attempts.append(f"{candidate}: no compatible GPU")
        except (TypeError, RuntimeError, ValueError) as exc:
            attempts.append(f"{candidate}: {exc}")
    prefs.compute_device_type = "NONE"
    prefs.refresh_devices()
    for device in prefs.devices:
        device.use = device.type == "CPU"
    scene.cycles.device = "CPU"
    result = {"backend": "CPU", "devices": [d.name for d in prefs.devices if d.type == "CPU"], "attempts": attempts}
    print("[CG] Cycles CPU" + (" fallback: " + "; ".join(attempts) if attempts else " (requested)"), flush=True)
    return result


def configure_cycles_gpu(scene, samples, resolution, fps, motion_blur=True):
    scene.render.engine = "CYCLES"
    info = select_cycles_device(scene)
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    for layer in scene.view_layers:
        layer.cycles.denoising_store_passes = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.volume_bounces = 2
    scene.cycles.sample_clamp_indirect = 10.0
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.fps, scene.render.fps_base = fps, 1.0
    scene.render.use_motion_blur = motion_blur
    return info


def configure_agx_color(scene, look="AgX - Medium High Contrast", exposure=0.0):
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = look
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1.0


def setup_cinematic_compositor(scene, glare_threshold=1.2, glare_size=7, vignette_strength=0.25):
    """Replace scene compositor: denoised render -> glow -> soft ellipse vignette."""
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.glare_type, glare.quality = "FOG_GLOW", "HIGH"
    # Blender 4.4 moved Glare controls to sockets. Size is now normalized.
    glare.inputs["Threshold"].default_value = glare_threshold
    glare.inputs["Size"].default_value = max(0.0, min(1.0, (glare_size - 1) / 8))
    mask = tree.nodes.new("CompositorNodeEllipseMask")
    mask.width, mask.height = 0.85, 0.85
    blur = tree.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.size_x, blur.size_y = 250, 250
    ramp = tree.nodes.new("CompositorNodeMapRange")
    ramp.inputs["To Min"].default_value = 1.0 - vignette_strength
    ramp.inputs["To Max"].default_value = 1.0
    multiply = tree.nodes.new("CompositorNodeMixRGB")
    multiply.blend_type = "MULTIPLY"
    multiply.inputs[0].default_value = 1
    composite = tree.nodes.new("CompositorNodeComposite")
    for source, target in ((layers.outputs["Image"], glare.inputs["Image"]),
                           (mask.outputs["Mask"], blur.inputs["Image"]),
                           (blur.outputs["Image"], ramp.inputs["Value"]),
                           (glare.outputs["Image"], multiply.inputs[1]),
                           (ramp.outputs["Value"], multiply.inputs[2]),
                           (multiply.outputs[0], composite.inputs["Image"])):
        tree.links.new(source, target)
    for index, node in enumerate((layers, glare, mask, blur, ramp, multiply, composite)):
        node.location = (index * 200, -200 if node in (mask, blur, ramp) else 0)
    return tree
